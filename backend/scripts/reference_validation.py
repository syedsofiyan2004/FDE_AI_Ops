"""Run reference-application scenarios against a disposable stack and record what happened.

Each question is sent once, in file order, to the public reference endpoint
(`POST /api/v1/assistant/messages`), so it uses the active prompt and runtime revisions exactly as
a colleague would. Transport success, execution metadata and the bounded meaning checks are
recorded separately: an HTTP 200 is never counted as a useful answer on its own.

Usage (from `backend/`):
    uv run --frozen python -m scripts.reference_validation --base-url http://127.0.0.1:<web-port> \
        --scenarios ../docs/reference-application/development-scenarios.json \
        --output ../docs/evidence/project12/reference-validation/dev-v1.json

The output file must not exist yet; captured evidence is never overwritten.
"""

import argparse
import json
import re
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from pydantic import BaseModel, ConfigDict, Field

MESSAGES_PATH = "/api/v1/assistant/messages"
LOOPBACK = re.compile(r"^http://127\.0\.0\.1:\d{2,5}$")
REQUEST_TIMEOUT_SECONDS = 660.0


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Expectations(_Strict):
    expect_all: tuple[tuple[str, ...], ...]
    expect_none: tuple[str, ...] = ()


class Scenario(Expectations):
    id: str = Field(pattern=r"^[A-Z]{3}-\d{2}$")
    category: str
    question: str = Field(min_length=1, max_length=2000)
    rules: tuple[str, ...]
    overrides: dict[str, Expectations] = {}


class ScenarioSet(_Strict):
    scenario_set: str
    knowledge_set_id: str
    role: str
    provenance: str
    check_method: str
    cases: tuple[Scenario, ...]


class MeaningCheck(_Strict):
    passed: bool
    missing: tuple[tuple[str, ...], ...]
    forbidden_found: tuple[str, ...]


def load(path: Path) -> ScenarioSet:
    return ScenarioSet.model_validate_json(path.read_text(encoding="utf-8"))


def check_meaning(reply: str, scenario: Scenario, knowledge_version: str) -> MeaningCheck:
    expected: Expectations = scenario.overrides.get(knowledge_version, scenario)
    text = reply.casefold()
    missing = tuple(
        group
        for group in expected.expect_all
        if not any(option.casefold() in text for option in group)
    )
    forbidden = tuple(item for item in expected.expect_none if item.casefold() in text)
    return MeaningCheck(
        passed=not missing and not forbidden, missing=missing, forbidden_found=forbidden
    )


def run_case(client: httpx.Client, scenario: Scenario, knowledge_version: str) -> dict[str, Any]:
    started = time.perf_counter()
    response = client.post(MESSAGES_PATH, json={"message": scenario.question})
    elapsed_ms = round((time.perf_counter() - started) * 1000)
    body: Any = (
        response.json()
        if response.headers.get("content-type", "").startswith("application/json")
        else None
    )
    record: dict[str, Any] = {
        "id": scenario.id,
        "category": scenario.category,
        "question": scenario.question,
        "rules": list(scenario.rules),
        "http_status": response.status_code,
        "client_elapsed_ms": elapsed_ms,
    }
    if response.status_code == 200 and isinstance(body, dict):
        reply = str(body.get("reply", ""))
        meaning = check_meaning(reply, scenario, knowledge_version)
        record.update(
            executed=True,
            trace_id=body.get("trace_id"),
            prompt=body.get("prompt"),
            model=body.get("model"),
            finish_reason=body.get("finish_reason"),
            latency_ms=body.get("latency_ms"),
            reply=reply,
            meaning=meaning.model_dump(),
        )
    else:
        error = body.get("error") if isinstance(body, dict) else None
        record.update(
            executed=False,
            error_code=error.get("code") if isinstance(error, dict) else None,
            trace_id=error.get("trace_id") if isinstance(error, dict) else None,
            meaning=None,
        )
    return record


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--scenarios", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--knowledge-version", default="1.0")
    parser.add_argument("--only", nargs="*", default=None, help="Run only these scenario IDs.")
    args = parser.parse_args()
    if not LOOPBACK.match(args.base_url):
        raise SystemExit("--base-url must be a loopback http://127.0.0.1:<port> address.")
    scenarios = load(args.scenarios)
    cases = [case for case in scenarios.cases if args.only is None or case.id in args.only]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    started_at = datetime.now(UTC).isoformat()
    with httpx.Client(
        base_url=args.base_url, timeout=REQUEST_TIMEOUT_SECONDS, trust_env=False
    ) as client:
        results = [run_case(client, case, args.knowledge_version) for case in cases]
    executed = [item for item in results if item["executed"]]
    summary = {
        "cases": len(results),
        "executed": len(executed),
        "not_executed": len(results) - len(executed),
        "meaning_checks_passed": sum(1 for item in executed if item["meaning"]["passed"]),
        "meaning_checks_failed": sum(1 for item in executed if not item["meaning"]["passed"]),
    }
    capture = {
        "scenario_set": scenarios.scenario_set,
        "role": scenarios.role,
        "provenance": scenarios.provenance,
        "check_method": scenarios.check_method,
        "knowledge_version_expected": args.knowledge_version,
        "base_url": args.base_url,
        "started_at": started_at,
        "finished_at": datetime.now(UTC).isoformat(),
        "summary": summary,
        "results": results,
    }
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(capture, stream, indent=2)
        stream.write("\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
