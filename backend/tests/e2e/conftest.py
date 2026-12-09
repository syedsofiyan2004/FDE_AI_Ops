"""End-to-end fixtures. The full Compose stack must be running; if it is not, tests fail."""

import json
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest

from scripts.test_target import COMPOSE_ARGS, Target, docker

SPAN_KINDS = {"SPAN_KIND_INTERNAL": 1, "SPAN_KIND_SERVER": 2, "SPAN_KIND_CLIENT": 3}


@pytest.fixture(scope="session")
def stack_target() -> Target:
    target = Target.load()
    target.verify_stack(jaeger=True)
    return target


@pytest.fixture(scope="session")
def web(stack_target: Target) -> Iterator[httpx.Client]:
    with httpx.Client(
        base_url=stack_target.settings.regression_web_url, timeout=180, trust_env=False
    ) as client:
        client.get("/api/v1/health/live").raise_for_status()
        yield client


@pytest.fixture(scope="session")
def jaeger(stack_target: Target) -> Iterator[httpx.Client]:
    with httpx.Client(
        base_url=stack_target.settings.regression_jaeger_url, timeout=10, trust_env=False
    ) as client:
        client.get("/").raise_for_status()
        yield client


@pytest.fixture(scope="session")
def direct_api(stack_target: Target) -> Iterator[httpx.Client]:
    with httpx.Client(
        base_url=stack_target.settings.regression_api_url, timeout=180, trust_env=False
    ) as client:
        yield client


def docker_compose(*args: str) -> str:
    target = Target.load()
    target.verify_stack(jaeger=True)
    return docker(*COMPOSE_ARGS, "-p", target.project, *args)


def attribute_value(value: dict[str, Any]) -> Any:
    """Decode an OTLP JSON `AnyValue`."""
    if "stringValue" in value:
        return value["stringValue"]
    if "intValue" in value:
        return int(value["intValue"])
    if "doubleValue" in value:
        return float(value["doubleValue"])
    if "boolValue" in value:
        return bool(value["boolValue"])
    if "arrayValue" in value:
        return [attribute_value(item) for item in value["arrayValue"].get("values", [])]
    raise AssertionError(f"unsupported attribute value: {sorted(value)}")


def flatten_spans(trace: dict[str, Any]) -> list[dict[str, Any]]:
    """Spans from a Jaeger API v3 (OTLP JSON) trace, with decoded attributes and service name."""
    spans = []
    for resource_spans in trace["result"]["resourceSpans"]:
        resource = {
            item["key"]: attribute_value(item["value"])
            for item in resource_spans["resource"].get("attributes", [])
        }
        for scope_spans in resource_spans.get("scopeSpans", []):
            for span in scope_spans.get("spans", []):
                kind = span.get("kind", 0)
                spans.append(
                    {
                        **span,
                        "kind": SPAN_KINDS.get(kind, kind) if isinstance(kind, str) else kind,
                        "parentSpanId": span.get("parentSpanId", ""),
                        "attrs": {
                            item["key"]: attribute_value(item["value"])
                            for item in span.get("attributes", [])
                        },
                        "service": resource.get("service.name"),
                    }
                )
    return spans


def wait_for_trace(
    jaeger: httpx.Client, trace_id: str, required_names: set[str], timeout: float = 30
) -> dict[str, Any]:
    """Poll Jaeger until the trace contains every required span (spans arrive in batches)."""
    deadline = time.monotonic() + timeout
    names: set[str] = set()
    while time.monotonic() < deadline:
        response = jaeger.get(f"/api/v3/traces/{trace_id}")
        if response.status_code == 200:
            trace: dict[str, Any] = response.json()
            names = {span["name"] for span in flatten_spans(trace)}
            if required_names <= names:
                return trace
        time.sleep(1)
    raise AssertionError(f"trace {trace_id} incomplete after {timeout}s; spans seen: {names}")


def write_evidence(directory: Path | None, name: str, payload: Any) -> None:
    if directory is None:
        return
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / name).open("x", encoding="utf-8") as capture:
        capture.write(json.dumps(payload, indent=2) + "\n")
