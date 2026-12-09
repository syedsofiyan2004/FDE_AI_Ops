"""Capture the frozen v1/v3 holdout using the development playground and trace clients."""

import argparse
import json
import re
import runpy
from pathlib import Path
from secrets import SystemRandom
from typing import Any

from hub_client import (
    PROMPT_KEY,
    RESULTS,
    ROOT,
    AdminSession,
    active_state,
    git_commit,
    load_json,
    local_model,
    new_output_path,
    read_password,
    registry_snapshot,
    sha256_file,
    sha256_text,
    utc_now,
    write_json,
)
from run_evaluation import CLIENT_TIMEOUT_SECONDS, confirm_trace, execute, load_cases

EVAL = ROOT / "evaluations"
DEV = {
    1: RESULTS / "20261208T192426Z-baseline-v1" / "run.json",
    3: RESULTS / "20261209T043836Z-draft-v3" / "run.json",
}
CREATION = RESULTS / "20261209T043825Z-draft-creation.json"
CANDIDATE = EVAL / "prompts" / "employee-it-support-candidate-b.txt"
CASES = EVAL / "evaluation_holdout.json"
CRITERIA = EVAL / "reviews" / "criteria.json"
OLLAMA = "http://127.0.0.1:11434"
WEB = "http://127.0.0.1:8080"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def freeze(session: AdminSession, out: Path) -> dict[str, Any]:
    dev = {v: load_json(path) for v, path in DEV.items()}
    creation = load_json(CREATION)
    seed = runpy.run_path(str(ROOT / "backend/app/modules/prompts/seed_data.py"))
    source = {
        1: seed["EMPLOYEE_IT_SUPPORT_SYSTEM_PROMPT_V1"],
        3: CANDIDATE.read_text(encoding="utf-8").strip(),  # same as draft creation
    }
    before = registry_snapshot(session, PROMPT_KEY)
    model = local_model(OLLAMA, before["runtime_config"]["settings"]["model"])
    live = {v["version"]: v for v in before["versions"]}
    prompts = {}
    for v, status in ((1, "active"), (3, "draft")):
        p = dev[v]["prompt"]
        digest = sha256_text(source[v])
        require(
            source[v] == p["system_prompt"]
            and digest == p["system_prompt_sha256"] == live[v]["system_prompt_sha256"]
            and p["id"] == live[v]["id"]
            and p["status_at_start"] == live[v]["status"] == status,
            f"Prompt freeze mismatch for v{v}; no measurements taken.",
        )
        require(
            not model["remote"]
            and model["digest"] == dev[v]["local_model"]["digest"]
            and model["model"] == dev[v]["local_model"]["model"]
            and active_state(before) == active_state(dev[v]["registry_before"]),
            "Active prompt, model or configuration differs from development evidence.",
        )
        prompts[v] = p
    require(
        before["active_version"] == 1
        and creation["created"]["id"] == live[3]["id"]
        and creation["created"]["system_prompt_sha256"] == live[3]["system_prompt_sha256"]
        and creation["created"]["matches_candidate"]
        and not creation["publish_called"]
        and live[3]["activated_at"] is None,
        "Candidate does not match the unpublished draft creation evidence.",
    )
    with (out / "draft-creation.json").open("xb") as handle:
        handle.write(CREATION.read_bytes())
    paths = [CASES, CRITERIA, CANDIDATE, CREATION, *DEV.values()]
    frozen = {
        "started_at": utc_now(),
        "commit": git_commit(),
        "source_sha256": {p.relative_to(ROOT).as_posix(): sha256_file(p) for p in paths},
        "cases": load_json(CASES),
        "criteria": load_json(CRITERIA),
        "prompts": prompts,
        "registry": before,
        "local_model": model,
    }
    write_json(out / "freeze.json", frozen)
    return frozen


def capture(session: AdminSession, out: Path) -> None:
    cases = load_cases(CASES)
    require(len(cases) == 10 and load_json(CASES)["split"] == "holdout", "Not the ten holdouts.")
    frozen = freeze(session, out)
    config = frozen["registry"]["runtime_config"]
    expected_config = {"version": config["version"], "settings": config["settings"]}
    rows = []
    with (out / "executions.jsonl").open("x", encoding="utf-8", newline="\n") as journal:
        for repeat in range(1, 4):
            for i, case in enumerate(cases):
                order = (1, 3) if (repeat + i) % 2 else (3, 1)
                for version in order:
                    row = {
                        "case_id": case["id"],
                        "category": case["category"],
                        "repeat": repeat,
                        "requested_version": version,
                        **execute(session, version, case["input"]),
                    }
                    journal.write(json.dumps(row, ensure_ascii=False) + "\n")
                    journal.flush()
                    rows.append(row)
                    if row["http_status"] == 200:
                        require(
                            row["prompt"] == {"key": PROMPT_KEY, "version": version}
                            and row["channel"] == "admin_playground"
                            and row["configuration"] == expected_config
                            and row["model"] == frozen["local_model"]["model"],
                            "Response identity/config drift; partial capture retained.",
                        )
            print(f"Finished repetition {repeat}; {len(rows)} measured calls.", flush=True)

    traces = {}
    for row in rows:
        tid = row.get("trace_id")
        if not tid:
            continue
        require(tid not in traces and bool(re.fullmatch("[0-9a-f]{32}", tid)), "Invalid trace ID.")
        trace = confirm_trace(session, row, row["requested_version"])
        if trace.get("complete"):
            summary = session.get_json(f"/api/v1/admin/traces/{tid}")["summary"]
            trace["returned_trace_id"] = summary["trace_id"]
            trace["identity_matches"] = summary["trace_id"] == tid
        traces[tid] = trace
    write_json(out / "traces.json", traces)
    registry = registry_snapshot(session, PROMPT_KEY)
    model = local_model(OLLAMA, config["settings"]["model"])
    checks = {
        "registry_unchanged": registry == frozen["registry"],
        "model_unchanged": model == frozen["local_model"],
        "sources_unchanged": all(
            sha256_file(ROOT / name) == digest for name, digest in frozen["source_sha256"].items()
        ),
        "every_trace_verified": len(traces) == len(rows) == 60
        and all(t.get("matches_response") and t.get("identity_matches") for t in traces.values()),
    }
    write_json(
        out / "after.json",
        {"finished_at": utc_now(), "registry": registry, "local_model": model, "checks": checks},
    )
    SystemRandom().shuffle(rows)
    key, blind = {}, []
    for i, row in enumerate(rows, start=1):
        label = f"B{i:02}"
        key[label] = {k: row[k] for k in ("case_id", "repeat", "requested_version", "trace_id")}
        blind.append(
            {
                "id": label,
                "case": row["case_id"],
                "http": row["http_status"],
                "reply": row.get("reply"),
            }
        )
    write_json(out / "review-key.json", key)
    write_json(out / "blinded.json", sorted(blind, key=lambda x: (x["case"], x["id"])))
    print(f"Captured {out.name}. Checks: {checks}", flush=True)
    require(all(checks.values()), "Integrity check failed; inspect capture, do not claim a pass.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--username", required=True)
    parser.add_argument("--password-stdin", action="store_true")
    args = parser.parse_args()
    with AdminSession(
        WEB, args.username, read_password(args.password_stdin), CLIENT_TIMEOUT_SECONDS
    ) as session:
        out = new_output_path("independent-holdout")
        out.mkdir()
        capture(session, out)


if __name__ == "__main__":
    main()
