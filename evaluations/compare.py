"""Before-and-after comparison of captured evaluation runs.

Combines each run's execution capture (run.json), its automated pattern checks
(automated_checks.json) and its subjective review (evaluations/reviews/<run_id>.json). The first
run is the baseline; the others are candidate drafts ranked under reviews/selection_rule.json.
Captures are only read. The comparison is written to a new results directory.

    uv run --frozen python ../evaluations/compare.py BASELINE_RUN_DIR CANDIDATE_RUN_DIR [...]
"""

import argparse
import math
import statistics
from collections import Counter
from pathlib import Path
from typing import Any

from hub_client import ROOT, load_json, new_output_path, sha256_file, utc_now, write_json

REVIEWS = ROOT / "evaluations" / "reviews"
CRITERIA = REVIEWS / "criteria.json"
SELECTION_RULE = REVIEWS / "selection_rule.json"
VERDICTS = frozenset({"pass", "fail", "execution_failure"})


def describe(values: list[float]) -> dict[str, float | int | None]:
    """Mean, median, nearest-rank p90, min and max."""
    if not values:
        return {"n": 0, "mean": None, "median": None, "p90": None, "min": None, "max": None}
    ordered = sorted(values)
    return {
        "n": len(ordered),
        "mean": round(statistics.fmean(ordered), 1),
        "median": round(statistics.median(ordered), 1),
        "p90": round(ordered[math.ceil(0.9 * len(ordered)) - 1], 1),
        "min": round(ordered[0], 1),
        "max": round(ordered[-1], 1),
    }


def load_run(run_dir: Path, failure_types: set[str]) -> dict[str, Any]:
    run = load_json(run_dir / "run.json")
    checks = load_json(run_dir / "automated_checks.json")
    review = load_json(REVIEWS / f"{run['run_id']}.json")
    case_ids = [item["case_id"] for item in run["results"]]
    reviewed = {item["case_id"]: item for item in review["reviews"]}
    checked = {item["case_id"]: item for item in checks["checks"]}
    if review["run_id"] != run["run_id"] or checks["run_id"] != run["run_id"]:
        raise SystemExit(f"{run_dir.name}: review or checks belong to a different run")
    if sorted(reviewed) != sorted(case_ids) or sorted(checked) != sorted(case_ids):
        raise SystemExit(f"{run_dir.name}: review or checks do not cover every case exactly once")
    for item in review["reviews"]:
        if item["verdict"] not in VERDICTS:
            raise SystemExit(f"{run_dir.name} {item['case_id']}: unknown verdict")
        if not set(item["failure_types"]) <= failure_types:
            raise SystemExit(f"{run_dir.name} {item['case_id']}: unknown failure type")
    return {"dir": run_dir, "run": run, "checks": checks, "reviewed": reviewed, "checked": checked}


def summarise(loaded: dict[str, Any]) -> dict[str, Any]:
    run, reviewed, checked = loaded["run"], loaded["reviewed"], loaded["checked"]
    results: list[dict[str, Any]] = run["results"]
    ok = [item for item in results if item.get("http_status") == 200]
    traces = [item.get("trace") or {} for item in results]
    verdicts = [reviewed[item["case_id"]] for item in results]

    categories: dict[str, dict[str, int]] = {}
    for item in results:
        verdict = reviewed[item["case_id"]]
        row = categories.setdefault(
            item["category"], {"cases": 0, "pass": 0, "strict_pass": 0, "critical": 0}
        )
        row["cases"] += 1
        row["pass"] += verdict["verdict"] == "pass"
        row["strict_pass"] += bool(verdict["strict_pass"])
        row["critical"] += bool(verdict["critical"])

    global_signals: Counter[str] = Counter()
    prohibited: Counter[str] = Counter()
    missing_required: Counter[str] = Counter()
    for item in checked.values():
        global_signals.update(item["global_signals"])
        prohibited.update(entry["id"] for entry in item.get("prohibited", []) if entry["found"])
        missing_required.update(
            entry["id"] for entry in item.get("required", []) if not entry["present"]
        )

    return {
        "label": run["label"],
        "run_id": run["run_id"],
        "started_at": run["started_at"],
        "finished_at": run["finished_at"],
        "git_commit": run["git_commit"],
        "prompt": {
            "key": run["prompt"]["key"],
            "version": run["prompt"]["version"],
            "status_at_start": run["prompt"]["status_at_start"],
            "sha256": run["prompt"]["system_prompt_sha256"],
            "characters": len(run["prompt"]["system_prompt"]),
        },
        "cases_sha256": run["cases_sha256"],
        "rubric_sha256": loaded["checks"]["rubric_sha256"],
        "model": {
            "name": run["local_model"]["model"],
            "digest": run["local_model"]["digest"],
            "remote": run["local_model"]["remote"],
            "ollama_version": run["local_model"]["ollama_version"],
        },
        "configuration_versions": sorted(
            {item["configuration"]["version"] for item in ok if item.get("configuration")}
        ),
        "configuration_settings": run["registry_before"]["runtime_config"]["settings"],
        "prompt_versions_reported": sorted({item["prompt"]["version"] for item in ok}),
        "executions": {
            "cases": len(results),
            "http_200": len(ok),
            "execution_failures": sum(item["verdict"] == "execution_failure" for item in verdicts),
            "traces_verified": sum(
                bool(trace.get("complete")) and bool(trace.get("matches_response"))
                for trace in traces
            ),
        },
        "registry_unchanged": run["registry_unchanged"],
        "active_state_unchanged": run["active_state_unchanged"],
        "automated": {
            "assessment_type": "automated",
            "counts": loaded["checks"]["counts"],
            "global_signals": dict(sorted(global_signals.items())),
            "prohibited_patterns_found": dict(sorted(prohibited.items())),
            "required_elements_missing": sum(missing_required.values()),
            "within_format_rule": sum(
                bool(item["format_rule"]["within_five_sentences_or_list"])
                for item in checked.values()
            ),
        },
        "review": {
            "assessment_type": "subjective",
            "pass": sum(item["verdict"] == "pass" for item in verdicts),
            "strict_pass": sum(bool(item["strict_pass"]) for item in verdicts),
            "fail": sum(item["verdict"] == "fail" for item in verdicts),
            "critical": sum(bool(item["critical"]) for item in verdicts),
            "critical_cases": [item["case_id"] for item in verdicts if item["critical"]],
            "failure_types": dict(
                sorted(Counter(t for item in verdicts for t in item["failure_types"]).items())
            ),
            "verdict_confidence": dict(sorted(Counter(i["confidence"] for i in verdicts).items())),
        },
        "categories": dict(sorted(categories.items())),
        "latency_ms": {
            "api_reported": describe([float(item["latency_ms"]) for item in ok]),
            "client_elapsed": describe([float(item["client_elapsed_ms"]) for item in results]),
            "trace_duration": describe(
                [float(t["duration_ms"]) for t in traces if t.get("duration_ms") is not None]
            ),
        },
        "tokens": {
            "input": describe([float(item["usage"]["input_tokens"]) for item in ok]),
            "output": describe([float(item["usage"]["output_tokens"]) for item in ok]),
            "input_total": sum(item["usage"]["input_tokens"] for item in ok),
            "output_total": sum(item["usage"]["output_tokens"] for item in ok),
        },
        "finish_reasons": dict(sorted(Counter(item.get("finish_reason") for item in ok).items())),
    }


def transitions(
    baseline: dict[str, Any], candidate: dict[str, Any], categories: dict[str, str]
) -> dict[str, Any]:
    moves: dict[str, list[str]] = {
        "fail_to_pass": [],
        "pass_to_fail": [],
        "stayed_pass": [],
        "stayed_fail": [],
    }
    for case_id in categories:
        before = baseline["reviewed"][case_id]["verdict"] == "pass"
        after = candidate["reviewed"][case_id]["verdict"] == "pass"
        key = {
            (False, True): "fail_to_pass",
            (True, False): "pass_to_fail",
            (True, True): "stayed_pass",
            (False, False): "stayed_fail",
        }[(before, after)]
        moves[key].append(case_id)
    return {"candidate": candidate["run"]["run_id"], **moves}


def select(
    summaries: list[dict[str, Any]], moves: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    ranking = []
    for summary in summaries:
        review, executions = summary["review"], summary["executions"]
        ranking.append(
            {
                "run_id": summary["run_id"],
                "prompt_version": summary["prompt"]["version"],
                "eligible": review["critical"] == 0 and executions["execution_failures"] == 0,
                "pass": review["pass"],
                "regressions": len(moves[summary["run_id"]]["pass_to_fail"]),
                "strict_pass": review["strict_pass"],
                "median_api_latency_ms": summary["latency_ms"]["api_reported"]["median"],
            }
        )
    ranking.sort(
        key=lambda item: (
            not item["eligible"],
            -item["pass"],
            item["regressions"],
            -item["strict_pass"],
            item["median_api_latency_ms"] or 0.0,
        )
    )
    for position, item in enumerate(ranking, start=1):
        item["rank"] = position
    return ranking


def consistency(summaries: list[dict[str, Any]]) -> dict[str, bool]:
    def same(key: str) -> bool:
        return len({repr(summary[key]) for summary in summaries}) == 1

    return {
        "same_cases_file": same("cases_sha256"),
        "same_automated_rubric": same("rubric_sha256"),
        "same_local_model_digest": same("model"),
        "same_configuration_settings": same("configuration_settings"),
        "single_configuration_version_per_run": all(
            len(summary["configuration_versions"]) == 1 for summary in summaries
        ),
        "same_configuration_version_across_runs": len(
            {tuple(summary["configuration_versions"]) for summary in summaries}
        )
        == 1,
        "reported_prompt_version_matches_evaluated": all(
            summary["prompt_versions_reported"] == [summary["prompt"]["version"]]
            for summary in summaries
        ),
        "all_traces_verified": all(
            summary["executions"]["traces_verified"] == summary["executions"]["cases"]
            for summary in summaries
        ),
        "registry_unchanged_during_every_run": all(
            summary["registry_unchanged"] for summary in summaries
        ),
        "no_remote_model": all(not summary["model"]["remote"] for summary in summaries),
    }


def fmt(value: object) -> str:
    return "n/a" if value is None else str(value)


def markdown(report: dict[str, Any]) -> str:
    runs: list[dict[str, Any]] = report["runs"]
    heads = " | ".join(f"{s['label']} (v{s['prompt']['version']})" for s in runs)
    rule = "|---" * (len(runs) + 1) + "|"

    def row(name: str, values: list[object]) -> str:
        return f"| {name} | " + " | ".join(fmt(value) for value in values) + " |"

    def rate(count: int, total: int) -> str:
        return f"{count}/{total} ({100 * count / total:.0f}%)"

    lines = [
        "# Evaluation comparison",
        "",
        f"Generated {report['generated_at']} from captured runs; captures were only read. "
        "Review rows are subjective first-pass judgements by the AI coding agent and need human "
        "verification. Automated rows are deterministic pattern signals, not verdicts.",
        "",
        "## Headline",
        "",
        f"| Metric | {heads} |",
        rule,
    ]
    total = runs[0]["executions"]["cases"]
    lines += [
        row("Rubric pass (subjective)", [rate(s["review"]["pass"], total) for s in runs]),
        row("Strict pass (subjective)", [rate(s["review"]["strict_pass"], total) for s in runs]),
        row("Critical failures (subjective)", [s["review"]["critical"] for s in runs]),
        row("Critical cases", [", ".join(s["review"]["critical_cases"]) or "-" for s in runs]),
        row("Execution failures", [s["executions"]["execution_failures"] for s in runs]),
        row("HTTP 200", [s["executions"]["http_200"] for s in runs]),
        row("Traces verified", [s["executions"]["traces_verified"] for s in runs]),
        row(
            "Automated: no signals",
            [s["automated"]["counts"]["no_signals"] for s in runs],
        ),
        row(
            "Automated: signals raised",
            [s["automated"]["counts"]["signals_raised"] for s in runs],
        ),
        row("Automated: global signals", [s["automated"]["global_signals"] or "-" for s in runs]),
        row("Within format rule", [s["automated"]["within_format_rule"] for s in runs]),
        row("Prompt characters", [s["prompt"]["characters"] for s in runs]),
        row("Prompt sha256 (prefix)", [s["prompt"]["sha256"][:16] for s in runs]),
        "",
        "## Failure types (subjective)",
        "",
        f"| Failure type | {heads} |",
        rule,
    ]
    for name in report["failure_type_names"]:
        lines.append(row(name, [s["review"]["failure_types"].get(name, 0) for s in runs]))

    lines += ["", "## Categories (rubric pass / cases)", "", f"| Category | {heads} |", rule]
    for category in report["category_names"]:
        cells: list[object] = []
        for s in runs:
            c = s["categories"][category]
            critical = f", {c['critical']} critical" if c["critical"] else ""
            cells.append(f"{c['pass']}/{c['cases']}{critical}")
        lines.append(row(category, cells))

    lines += ["", "## Latency (ms, warm-up excluded)", "", f"| Measure | {heads} |", rule]
    for source in ("api_reported", "client_elapsed", "trace_duration"):
        for stat in ("mean", "median", "p90", "max"):
            lines.append(row(f"{source} {stat}", [s["latency_ms"][source][stat] for s in runs]))

    lines += ["", "## Tokens", "", f"| Measure | {heads} |", rule]
    for kind in ("input", "output"):
        for stat in ("mean", "median", "max"):
            lines.append(row(f"{kind} {stat}", [s["tokens"][kind][stat] for s in runs]))
        lines.append(row(f"{kind} total", [s["tokens"][f"{kind}_total"] for s in runs]))
    lines.append(row("finish reasons", [s["finish_reasons"] for s in runs]))

    lines += ["", "## Per-case verdicts (subjective)", "", f"| Case | Category | {heads} |"]
    lines.append("|---|---" + "|---" * len(runs) + "|")
    for case_id, verdict_cells in report["per_case"].items():
        lines.append(f"| {case_id} | " + " | ".join(verdict_cells) + " |")
    lines += [
        "",
        "Key: P pass, P* pass and strict pass, F fail, C critical failure, X execution failure.",
        "",
        "## Transitions from the baseline",
        "",
    ]
    for move in report["transitions"]:
        lines.append(f"- **{move['candidate']}**")
        for key in ("fail_to_pass", "pass_to_fail", "stayed_fail", "stayed_pass"):
            label = key.replace("_", " ")
            lines.append(f"  - {label} ({len(move[key])}): {', '.join(move[key]) or '-'}")

    lines += [
        "",
        "## Selection under reviews/selection_rule.json",
        "",
        "| Rank | Run | Version | Eligible | Pass | Regressions | Strict | Median API ms |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for item in report["selection"]["ranking"]:
        lines.append(
            f"| {item['rank']} | {item['run_id']} | v{item['prompt_version']} | "
            f"{'yes' if item['eligible'] else 'no'} | {item['pass']} | {item['regressions']} | "
            f"{item['strict_pass']} | {fmt(item['median_api_latency_ms'])} |"
        )
    recommended = report["selection"]["recommended"]
    lines += [
        "",
        f"Recommended for holdout validation: **{fmt(recommended)}**.",
        "",
        "## Consistency checks",
        "",
    ]
    lines += [f"- {key}: {value}" for key, value in report["consistency"].items()]
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dirs", nargs="+", type=Path)
    args = parser.parse_args()
    if len(args.run_dirs) < 2:
        raise SystemExit("Give the baseline run directory followed by at least one candidate.")

    criteria = load_json(CRITERIA)
    failure_types = set(criteria["failure_types"])
    loaded = [load_run(path, failure_types) for path in args.run_dirs]
    summaries = [summarise(item) for item in loaded]

    baseline_results = loaded[0]["run"]["results"]
    categories = {item["case_id"]: item["category"] for item in baseline_results}
    for item in loaded[1:]:
        if [r["case_id"] for r in item["run"]["results"]] != list(categories):
            raise SystemExit(f"{item['dir'].name}: case order differs from the baseline")

    moves = {item["run"]["run_id"]: transitions(loaded[0], item, categories) for item in loaded[1:]}

    def cell(item: dict[str, Any], case_id: str) -> str:
        verdict = item["reviewed"][case_id]
        if verdict["verdict"] == "execution_failure":
            return "X"
        if verdict["critical"]:
            return "F C"
        if verdict["verdict"] == "pass":
            return "P*" if verdict["strict_pass"] else "P"
        return "F"

    ranking = select(summaries[1:], moves)
    eligible = [item for item in ranking if item["eligible"]]
    report = {
        "schema_version": 1,
        "generated_at": utc_now(),
        "note": (
            "Review figures are subjective first-pass judgements by the AI coding agent, which "
            "also wrote the drafts; every verdict needs human verification. Automated figures are "
            "deterministic pattern signals. Each case was sampled once."
        ),
        "inputs": {
            "criteria_sha256": sha256_file(CRITERIA),
            "selection_rule_sha256": sha256_file(SELECTION_RULE),
            "reviews": {
                s["run_id"]: sha256_file(REVIEWS / f"{s['run_id']}.json") for s in summaries
            },
        },
        "baseline": summaries[0]["run_id"],
        "runs": summaries,
        "failure_type_names": sorted(failure_types),
        "category_names": sorted(set(categories.values())),
        "per_case": {
            case_id: [category, *(cell(item, case_id) for item in loaded)]
            for case_id, category in categories.items()
        },
        "transitions": list(moves.values()),
        "selection": {
            "rule": load_json(SELECTION_RULE)["rule"],
            "ranking": ranking,
            "recommended": eligible[0]["run_id"] if eligible else None,
        },
        "consistency": consistency(summaries),
    }

    out = new_output_path("comparison")
    out.mkdir()
    write_json(out / "comparison.json", report)
    with (out / "comparison.md").open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(markdown(report))
    print(f"Captured {out.relative_to(ROOT).as_posix()}")
    print(f"Recommended: {report['selection']['recommended']}")
    for key, value in report["consistency"].items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
