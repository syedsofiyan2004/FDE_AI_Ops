"""Confirm that creating and evaluating drafts left the active employee prompt unchanged.

Compares the registry's active state, read through the admin API, with the state recorded before
the baseline run, and checks every other version is an unactivated draft whose text matches its
creation record. Then sends one synthetic question through the anonymous employee assistant and
reads its trace back, to show the employee channel still executes the active prompt version and
runtime configuration. That execution stores no conversation. Nothing is published.

    uv run --frozen python ../evaluations/verify_active_prompt.py \
        --baseline-run ../evaluations/results/<baseline_run_id> --username <admin> --password-stdin
"""

import argparse
import sys
import time
from pathlib import Path
from typing import Any

import httpx
from hub_client import (
    PROMPT_KEY,
    RESULTS,
    AdminSession,
    active_state,
    load_json,
    loopback_url,
    new_output_path,
    read_password,
    registry_snapshot,
    utc_now,
    write_json,
)

EMPLOYEE_QUESTION = "What hours is the IT service desk open?"
TRACE_WAIT_SECONDS = 120


def ask_employee_assistant(base_url: str) -> dict[str, Any]:
    with httpx.Client(base_url=base_url, timeout=660, trust_env=False) as client:
        response = client.post("/api/v1/assistant/messages", json={"message": EMPLOYEE_QUESTION})
    payload: dict[str, Any] = response.json()
    if response.status_code != httpx.codes.OK:
        error = payload.get("error") or {}
        return {
            "http_status": response.status_code,
            "error_code": error.get("code"),
            "trace_id": error.get("trace_id"),
        }
    return {
        "http_status": response.status_code,
        "reply": payload["reply"],
        "prompt": payload["prompt"],
        "model": payload["model"],
        "finish_reason": payload["finish_reason"],
        "usage": payload["usage"],
        "latency_ms": payload["latency_ms"],
        "trace_id": payload["trace_id"],
    }


def read_trace(session: AdminSession, trace_id: str) -> dict[str, Any]:
    deadline = time.monotonic() + TRACE_WAIT_SECONDS
    while True:
        response = session.client.get(f"/api/v1/admin/traces/{trace_id}")
        if response.status_code == httpx.codes.OK and response.json()["summary"]["complete"]:
            break
        if response.status_code not in {httpx.codes.OK, httpx.codes.NOT_FOUND}:
            return {"found": False, "error": f"Trace Explorer returned HTTP {response.status_code}"}
        if time.monotonic() > deadline:
            return {"found": response.status_code == httpx.codes.OK, "complete": False}
        time.sleep(1)
    summary = response.json()["summary"]
    return {
        "found": True,
        "complete": summary["complete"],
        "source": summary["source"],
        "outcome": summary["outcome"],
        "prompt_version": (summary["prompt"] or {}).get("version"),
        "configuration_version": summary["configuration_version"],
        "model": summary["model"],
        "span_count": summary["span_count"],
    }


def draft_records() -> dict[int, str]:
    records: dict[int, str] = {}
    for path in sorted(RESULTS.glob("*-draft-creation.json")):
        created = load_json(path)["created"]
        records[created["version"]] = created["system_prompt_sha256"]
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-run", required=True, type=Path)
    parser.add_argument("--username", required=True)
    parser.add_argument("--password-stdin", action="store_true")
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    args = parser.parse_args()
    base_url = loopback_url(args.base_url)
    password = read_password(args.password_stdin)

    baseline = load_json(args.baseline_run / "run.json")
    reference = active_state(baseline["registry_before"])
    records = draft_records()

    with AdminSession(base_url, args.username, password, timeout=60) as session:
        before = registry_snapshot(session, PROMPT_KEY)
        employee = ask_employee_assistant(base_url)
        trace = read_trace(session, employee["trace_id"]) if employee.get("trace_id") else {}
        after = registry_snapshot(session, PROMPT_KEY)

    active_version = before["active_version"]
    active_sha = next(
        item["system_prompt_sha256"]
        for item in before["versions"]
        if item["version"] == active_version
    )
    others = [item for item in before["versions"] if item["version"] != active_version]
    checks = {
        "active_state_matches_baseline_start": active_state(before) == reference,
        "active_prompt_text_matches_baseline_prompt": (
            baseline["prompt"]["version"] == active_version
            and active_sha == baseline["prompt"]["system_prompt_sha256"]
        ),
        "other_versions_are_unactivated_drafts": all(
            item["status"] == "draft" and item["activated_at"] is None for item in others
        ),
        "draft_texts_match_creation_records": all(
            records.get(item["version"]) == item["system_prompt_sha256"] for item in others
        ),
        "employee_reply_succeeded": employee["http_status"] == httpx.codes.OK,
        "employee_reply_used_active_version": (employee.get("prompt") or {}).get("version")
        == active_version,
        "employee_trace_complete": bool(trace.get("complete")),
        "employee_trace_source_is_employee_assistant": trace.get("source") == "employee_assistant",
        "employee_trace_used_active_version": trace.get("prompt_version") == active_version,
        "employee_trace_used_active_configuration": trace.get("configuration_version")
        == before["runtime_config"]["version"],
        "registry_unchanged_by_this_check": before == after,
    }
    out = new_output_path("active-prompt-verification.json")
    write_json(
        out,
        {
            "schema_version": 1,
            "checked_at": utc_now(),
            "baseline_run": baseline["run_id"],
            "reference_active_state": reference,
            "registry": before,
            "draft_creation_records": {str(key): value for key, value in records.items()},
            "employee_question": EMPLOYEE_QUESTION,
            "employee_response": employee,
            "employee_trace": trace,
            "checks": checks,
            "all_passed": all(checks.values()),
        },
    )
    print(f"Captured {out.name}")
    for key, value in checks.items():
        print(f"{key}: {value}")
    sys.exit(0 if all(checks.values()) else 1)


if __name__ == "__main__":
    main()
