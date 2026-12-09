"""Run one saved prompt version against an evaluation case file through the admin playground.

Each case is sent once, in file order, to `POST /api/v1/admin/playground` with the chosen prompt
version; the playground always uses the active runtime configuration and the shared execution
engine. The replies, the prompt and configuration versions actually used, latency, token usage and
trace IDs are written unchanged to a new results directory. Every trace is then read back through
the Trace Explorer to confirm that it is a genuine, complete trace of that execution. Registry
state is captured before and after the run. Nothing is published and nothing is scored here.

    uv run --frozen python ../evaluations/run_evaluation.py --label baseline \
        --cases ../evaluations/evaluation_cases.json --prompt-version 1 \
        --username <admin> --password-stdin
"""

import argparse
import sys
import time
from pathlib import Path
from typing import Any

import httpx
from hub_client import (
    PROMPT_KEY,
    ROOT,
    AdminSession,
    EvaluationError,
    active_state,
    git_commit,
    load_json,
    local_model,
    loopback_url,
    new_output_path,
    read_password,
    registry_snapshot,
    sha256_file,
    sha256_text,
    utc_now,
    write_json,
)

WARM_UP_MESSAGE = "Warm-up request before an evaluation run. Reply with one short sentence."
TRACE_WAIT_SECONDS = 120
CLIENT_TIMEOUT_SECONDS = 660


def load_cases(path: Path) -> list[dict[str, Any]]:
    data = load_json(path)
    cases: list[dict[str, Any]] = data["cases"]
    ids = [case["id"] for case in cases]
    if len(ids) != len(set(ids)) or not all(
        isinstance(case.get("input"), str) and case["input"].strip() for case in cases
    ):
        raise SystemExit("Case file needs unique case IDs and a non-empty input for every case.")
    return cases


def execute(session: AdminSession, version: int, message: str) -> dict[str, Any]:
    body = {"prompt_key": PROMPT_KEY, "prompt_version": version, "message": message}
    started = utc_now()
    clock = time.perf_counter()
    try:
        response = session.post("/api/v1/admin/playground", body)
    except httpx.HTTPError as exc:
        return {
            "started_at": started,
            "client_elapsed_ms": round((time.perf_counter() - clock) * 1000, 1),
            "http_status": None,
            "transport_error": type(exc).__name__,
            "trace_id": None,
        }
    elapsed = round((time.perf_counter() - clock) * 1000, 1)
    payload: dict[str, Any] = response.json()
    record: dict[str, Any] = {
        "started_at": started,
        "client_elapsed_ms": elapsed,
        "http_status": response.status_code,
    }
    if response.status_code == httpx.codes.OK:
        record.update(
            {
                "reply": payload["reply"],
                "prompt": payload["prompt"],
                "configuration": payload["configuration"],
                "model": payload["model"],
                "finish_reason": payload["finish_reason"],
                "usage": payload["usage"],
                "latency_ms": payload["latency_ms"],
                "channel": payload["channel"],
                "trace_id": payload["trace_id"],
            }
        )
    else:
        error = payload.get("error") or {}
        record.update(
            {
                "error": {"code": error.get("code"), "message": error.get("message")},
                "trace_id": error.get("trace_id"),
            }
        )
    return record


def confirm_trace(session: AdminSession, record: dict[str, Any], version: int) -> dict[str, Any]:
    """Read the execution back from the Trace Explorer and compare it with the API response."""
    deadline = time.monotonic() + TRACE_WAIT_SECONDS
    while True:
        response = session.client.get(f"/api/v1/admin/traces/{record['trace_id']}")
        if response.status_code == httpx.codes.OK and response.json()["summary"]["complete"]:
            break
        if response.status_code not in {httpx.codes.OK, httpx.codes.NOT_FOUND}:
            return {"found": False, "error": f"Trace Explorer returned HTTP {response.status_code}"}
        if time.monotonic() > deadline:
            found = response.status_code == httpx.codes.OK
            return {"found": found, "complete": False, "error": "trace incomplete at deadline"}
        time.sleep(1)
    detail = response.json()
    summary = detail["summary"]
    execution = detail.get("execution") or {}
    reply = execution.get("response") or {}
    confirmed = {
        "found": True,
        "complete": summary["complete"],
        "outcome": summary["outcome"],
        "source": summary["source"],
        "http_status": summary["http_status"],
        "error_code": summary["error_code"],
        "prompt_version": (summary["prompt"] or {}).get("version"),
        "configuration_version": summary["configuration_version"],
        "model": summary["model"],
        "span_count": summary["span_count"],
        "duration_ms": summary["duration_ms"],
        "input_tokens": reply.get("input_tokens"),
        "output_tokens": reply.get("output_tokens"),
        "finish_reason": reply.get("finish_reason"),
    }
    succeeded = record["http_status"] == httpx.codes.OK
    expected = {
        "source": "admin_playground",
        "outcome": "succeeded" if succeeded else "failed",
        "http_status": record["http_status"],
        "prompt_version": version,
    }
    if succeeded:
        expected |= {
            "configuration_version": record["configuration"]["version"],
            "model": record["model"],
            "input_tokens": record["usage"]["input_tokens"],
            "output_tokens": record["usage"]["output_tokens"],
            "finish_reason": record["finish_reason"],
        }
    mismatches = sorted(key for key, value in expected.items() if confirmed[key] != value)
    return confirmed | {"matches_response": not mismatches, "mismatched_fields": mismatches}


def run(
    args: argparse.Namespace, password: str, *, require_warm_up: bool = False
) -> tuple[Path, dict[str, Any]]:
    cases_path = Path(args.cases).resolve()
    cases = load_cases(cases_path)
    output = new_output_path(args.label)
    started = utc_now()
    with AdminSession(args.base_url, args.username, password, CLIENT_TIMEOUT_SECONDS) as session:
        before = registry_snapshot(session, PROMPT_KEY)
        evaluated = next(
            (item for item in before["versions"] if item["version"] == args.prompt_version), None
        )
        if evaluated is None:
            raise EvaluationError(f"prompt version {args.prompt_version} does not exist")
        versions = session.get_json(f"/api/v1/admin/prompts/{PROMPT_KEY}/versions")
        text = next(item for item in versions if item["version"] == args.prompt_version)
        model = local_model(args.ollama_url, before["runtime_config"]["settings"]["model"])
        warm_up = execute(session, args.prompt_version, WARM_UP_MESSAGE)
        if require_warm_up and warm_up["http_status"] != httpx.codes.OK:
            print("Warm-up failed; capturing it without running measured cases.", flush=True)
            cases = []
        results = []
        for index, case in enumerate(cases, start=1):
            record = execute(session, args.prompt_version, case["input"])
            results.append({"case_id": case["id"], "category": case["category"]} | record)
            status = record["http_status"] or record.get("transport_error")
            print(f"[{index:02d}/{len(cases)}] {case['id']} -> {status}", flush=True)
        after = registry_snapshot(session, PROMPT_KEY)
        for record in [warm_up, *results]:
            if record.get("trace_id"):
                record["trace"] = confirm_trace(session, record, args.prompt_version)
    capture = {
        "schema_version": 1,
        "label": args.label,
        "run_id": output.name,
        "started_at": started,
        "finished_at": utc_now(),
        "git_commit": git_commit(),
        "base_url": args.base_url,
        "cases_file": cases_path.relative_to(ROOT).as_posix(),
        "cases_sha256": sha256_file(cases_path),
        "prompt": {
            "key": PROMPT_KEY,
            "version": args.prompt_version,
            "id": text["id"],
            "status_at_start": evaluated["status"],
            "system_prompt_sha256": sha256_text(text["system_prompt"]),
            "system_prompt": text["system_prompt"],
        },
        "local_model": model,
        "registry_before": before,
        "registry_after": after,
        "registry_unchanged": before == after,
        "active_state_unchanged": active_state(before) == active_state(after),
        "warm_up": warm_up,
        "results": results,
    }
    output.mkdir()
    write_json(output / "run.json", capture)
    return output, capture


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", required=True)
    parser.add_argument("--prompt-version", required=True, type=int)
    parser.add_argument("--label", required=True)
    parser.add_argument("--username", required=True)
    parser.add_argument("--password-stdin", action="store_true", help="Read one line from stdin")
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    args = parser.parse_args()
    if not args.label.replace("-", "").isalnum():
        raise SystemExit("Use letters, digits and hyphens in --label.")
    args.base_url = loopback_url(args.base_url)
    args.ollama_url = loopback_url(args.ollama_url)
    password = read_password(args.password_stdin)
    try:
        output, capture = run(args, password)
    except (EvaluationError, httpx.HTTPError, KeyError) as exc:
        raise SystemExit(f"Evaluation run failed: {type(exc).__name__}: {exc}") from None
    results = capture["results"]
    ok = sum(item["http_status"] == httpx.codes.OK for item in results)
    traced = [item["trace"] for item in results if "trace" in item]
    verified = sum(bool(item.get("matches_response")) for item in traced)
    configs = sorted(
        {item["configuration"]["version"] for item in results if "configuration" in item}
    )
    print(f"Captured {output.relative_to(ROOT).as_posix()}/run.json")
    print(f"{ok}/{len(results)} executions returned 200; {verified}/{len(traced)} traces verified.")
    print(f"Configuration versions used: {configs}")
    print(f"Registry unchanged: {capture['registry_unchanged']}")
    if not capture["registry_unchanged"] or verified != len(traced):
        sys.exit(1)


if __name__ == "__main__":
    main()
