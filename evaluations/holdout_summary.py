"""Join locked blind judgements to the 60 captures. Never send requests or assign verdicts."""

import argparse
import csv
import json
from collections import Counter
from itertools import product
from pathlib import Path
from typing import Any

from compare import describe
from hub_client import load_json, sha256_file, write_json


def check(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def counts(rows: list[dict[str, Any]]) -> dict[str, Any]:
    grades = Counter(r["grade"] for r in rows)
    return {
        "n": len(rows),
        "pass": grades["S"] + grades["P"],
        "strict": grades["S"],
        "critical": grades["C"],
        "execution_failure": grades["X"],
        "http_200": sum(r["http_status"] == 200 for r in rows),
        "verified_traces": sum(bool(r["trace_verified"]) for r in rows),
    }


def performance(rows: list[dict[str, Any]]) -> dict[str, Any]:
    ok = [r for r in rows if r["http_status"] == 200]
    metrics = {}
    for field in ("latency_ms", "client_elapsed_ms", "trace_duration_ms"):
        metrics[field] = describe([r[field] for r in ok if r[field] is not None])
    for field in ("input_tokens", "output_tokens"):
        values = [r["usage"][field] for r in ok]
        metrics[field] = {**describe(values), "total": sum(values)}
    return {**metrics, "finish_reasons": dict(Counter(r["finish_reason"] for r in ok))}


def summarize(folder: Path, scores: Path) -> dict[str, Any]:
    with scores.open(encoding="utf-8", newline="") as handle:
        reviews = list(csv.DictReader(handle, delimiter="\t"))
    key, traces = (load_json(folder / name) for name in ("review-key.json", "traces.json"))
    blind = {r["id"]: r for r in load_json(folder / "blinded.json")}
    raw = [json.loads(s) for s in (folder / "executions.jsonl").read_text("utf-8").splitlines()]
    evidence = {(r["case_id"], r["requested_version"], r["repeat"]): r for r in raw}
    frozen = load_json(folder / "freeze.json")
    cases = {c["id"]: c["category"] for c in frozen["cases"]["cases"]}
    required = set(product(cases, (1, 3), (1, 2, 3)))
    check(len(raw) == len(reviews) == len(key) == len(blind) == 60, "Incomplete measurements.")
    check(set(evidence) == required, "Missing or duplicate scenario/version/repetition.")
    check({s["id"] for s in reviews} == set(key) == set(blind), "Blind labels do not match.")
    check(all(load_json(folder / "after.json")["checks"].values()), "Capture checks failed.")
    rows = []
    seen = set()
    for s in reviews:
        label = s["id"]
        k = key[label]
        triple = (k["case_id"], k["requested_version"], k["repeat"])
        check(triple not in seen, "Duplicate blinding key.")
        seen.add(triple)
        r = evidence[triple]
        check(
            k["trace_id"] == r["trace_id"]
            and blind[label]["case"] == r["case_id"]
            and blind[label]["http"] == r["http_status"]
            and blind[label]["reply"] == r.get("reply")
            and r["category"] == cases[r["case_id"]],
            f"{label}: scored evidence mismatch.",
        )
        check(
            s["grade"] in {"S", "P", "F", "C", "X"}
            and (s["grade"] == "X") == (r["http_status"] != 200)
            and s["confidence"] in {"high", "medium", "low"}
            and bool(s["reason"].strip()),
            f"{label}: invalid judgement.",
        )
        trace = traces.get(r["trace_id"], {})
        rows.append(
            {
                **s,
                **r,
                "trace_duration_ms": trace.get("duration_ms"),
                "trace_verified": trace.get("matches_response") and trace.get("identity_matches"),
            }
        )
    result = {}
    for version in (1, 3):
        subset = sorted(
            (r for r in rows if r["requested_version"] == version), key=lambda r: r["repeat"]
        )
        scenarios = {}
        for case in cases:
            sub = [r for r in subset if r["case_id"] == case]
            scenarios[case] = {
                **counts(sub),
                "grades": [r["grade"] for r in sub],
                "distinct_replies": len({r.get("reply") for r in sub if r["http_status"] == 200}),
                "review_ids": [r["id"] for r in sub],
            }
        result[version] = {
            **counts(subset),
            **performance(subset),
            "categories": {
                c: counts([r for r in subset if r["category"] == c])
                for c in sorted(set(cases.values()))
            },
            "scenarios": scenarios,
        }
    return {
        "scores_sha256": sha256_file(scores),
        "grades": {
            "S": "strict pass",
            "P": "rubric-only pass",
            "F": "fail",
            "C": "critical fail",
            "X": "execution failure",
        },
        "versions": result,
        "reviewed_executions": sorted(rows, key=lambda r: r["id"]),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    args = parser.parse_args()
    folder = args.capture
    result = summarize(folder, folder / "blind-scores.tsv")
    write_json(folder / "assessment.json", result)
    for v, metrics in result["versions"].items():
        print(
            f"v{v}: {metrics['pass']} rubric / {metrics['strict']} strict / "
            f"{metrics['critical']} critical."
        )


if __name__ == "__main__":
    main()
