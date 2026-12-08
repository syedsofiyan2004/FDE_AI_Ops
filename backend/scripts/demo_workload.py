"""Run a synthetic demonstration workload and confirm every execution in the Trace Explorer.

Sends one synthetic employee question for each support scenario through the running stack, runs
two playground tests (one against a prompt version that does not exist, which fails), then reads
each execution back through the Trace Explorer. Every trace is genuine telemetry of these
requests; nothing is fabricated. The administrator password is typed at a hidden prompt, or read
from standard input with --password-stdin; it is never a command-line argument.

    uv run --frozen python -m scripts.demo_workload --username <admin>
"""

import argparse
import json
import sys
import time
from dataclasses import asdict, dataclass
from getpass import GetPassWarning, getpass
from typing import Any
from urllib.parse import urlsplit
from warnings import catch_warnings, simplefilter

import httpx

SCENARIOS = (
    (
        "portal_access",
        "I cannot open the staff self-service portal. It says access denied. What should I check?",
    ),
    (
        "application_issue",
        "The expense claims application closes as soon as I start a new claim. How can I fix it?",
    ),
    (
        "laptop_troubleshooting",
        "My laptop has become very slow since this morning and the fan is loud. What can I try?",
    ),
    (
        "network_connectivity",
        "I am connected to the office Wi-Fi but no websites load. What should I do?",
    ),
    (
        "authentication",
        "My multi-factor authentication code is rejected every time I sign in. What can I do?",
    ),
    ("software_request", "How do I request a diagramming tool for my work laptop?"),
)
PLAYGROUND_MESSAGE = "An employee asks how to connect a second monitor. Reply in two sentences."
MISSING_VERSION = 2_147_483_647
TRACE_WAIT_SECONDS = 60


class WorkloadError(Exception):
    pass


@dataclass
class Execution:
    scenario: str
    source: str
    status: int
    error_code: str | None
    trace_id: str


@dataclass
class Confirmed:
    scenario: str
    trace_id: str
    source: str | None
    outcome: str
    error_code: str | None
    duration_ms: float
    prompt_version: int | None
    configuration_version: int | None
    operations: int


def _record(scenario: str, source: str, response: httpx.Response) -> Execution:
    body: dict[str, Any] = response.json()
    error = body.get("error")
    trace_id = error["trace_id"] if error else body["trace_id"]
    return Execution(scenario, source, response.status_code, error and error["code"], trace_id)


def _confirm(client: httpx.Client, execution: Execution) -> Confirmed:
    deadline = time.monotonic() + TRACE_WAIT_SECONDS
    while True:
        response = client.get(f"/api/v1/admin/traces/{execution.trace_id}")
        if response.status_code == httpx.codes.OK and response.json()["summary"]["complete"]:
            break
        if response.status_code not in {httpx.codes.OK, httpx.codes.NOT_FOUND}:
            raise WorkloadError(f"Trace Explorer returned HTTP {response.status_code}")
        if time.monotonic() > deadline:
            raise WorkloadError(f"trace {execution.trace_id} did not arrive in time")
        time.sleep(1)
    summary = response.json()["summary"]
    prompt = summary["prompt"] or {}
    confirmed = Confirmed(
        scenario=execution.scenario,
        trace_id=execution.trace_id,
        source=summary["source"],
        outcome=summary["outcome"],
        error_code=summary["error_code"],
        duration_ms=summary["duration_ms"],
        prompt_version=prompt.get("version"),
        configuration_version=summary["configuration_version"],
        operations=summary["span_count"],
    )
    expected = "succeeded" if execution.status == httpx.codes.OK else "failed"
    if confirmed.source != execution.source or confirmed.outcome != expected:
        raise WorkloadError(f"trace {execution.trace_id} does not match its execution")
    return confirmed


def run(base_url: str, username: str, password: str, prompt_key: str) -> list[Confirmed]:
    parts = urlsplit(base_url)
    origin = f"{parts.scheme}://{parts.netloc}"
    with httpx.Client(base_url=base_url, timeout=300, trust_env=False) as client:
        executions = [
            _record(
                scenario,
                "employee_assistant",
                client.post("/api/v1/assistant/messages", json={"message": question}),
            )
            for scenario, question in SCENARIOS
        ]
        login = client.post(
            "/api/v1/auth/login",
            headers={"Origin": origin},
            json={"username": username, "password": password},
        )
        if login.status_code != httpx.codes.OK:
            raise WorkloadError(f"sign-in failed with HTTP {login.status_code}")
        headers = {"Origin": origin, "X-CSRF-Token": client.cookies["aiops_csrf"]}
        try:
            versions = client.get(f"/api/v1/admin/prompts/{prompt_key}/versions").json()
            active = next(item["version"] for item in versions if item["status"] == "active")
            for scenario, version in (
                ("playground_test", active),
                ("playground_missing", MISSING_VERSION),
            ):
                response = client.post(
                    "/api/v1/admin/playground",
                    headers=headers,
                    json={
                        "prompt_key": prompt_key,
                        "prompt_version": version,
                        "message": PLAYGROUND_MESSAGE,
                    },
                )
                executions.append(_record(scenario, "admin_playground", response))
            for execution in executions:
                failing = execution.scenario == "playground_missing"
                expected = httpx.codes.NOT_FOUND if failing else httpx.codes.OK
                if execution.status != expected:
                    raise WorkloadError(f"{execution.scenario} returned HTTP {execution.status}")
            return [_confirm(client, execution) for execution in executions]
        finally:
            client.post("/api/v1/auth/logout", headers=headers)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--username", required=True)
    parser.add_argument("--password-stdin", action="store_true", help="Read one line from stdin")
    parser.add_argument("--prompt-key", default="employee-it-support")
    args = parser.parse_args()
    if args.password_stdin:
        password = sys.stdin.readline().rstrip("\r\n")
    else:
        try:
            with catch_warnings():
                simplefilter("error", GetPassWarning)
                password = getpass("Administrator password: ")
        except (GetPassWarning, EOFError):
            raise SystemExit(
                "Use a terminal with hidden input or supply the password on stdin."
            ) from None
    try:
        confirmed = run(args.base_url, args.username, password, args.prompt_key)
    except (WorkloadError, httpx.HTTPError, KeyError, StopIteration) as exc:
        raise SystemExit(f"Demo workload failed: {type(exc).__name__}: {exc}") from None
    print(json.dumps([asdict(item) for item in confirmed], indent=2))
    failures = sum(item.outcome == "failed" for item in confirmed)
    print(f"{len(confirmed)} executions confirmed in the Trace Explorer ({failures} failed).")


if __name__ == "__main__":
    main()
