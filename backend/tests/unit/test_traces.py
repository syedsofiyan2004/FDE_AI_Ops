"""Trace Explorer unit tests. Jaeger is replaced by `httpx.MockTransport` serving payloads in the
API v3 shape recorded from Jaeger 2.23.0 (see docs/ARCHITECTURE.md section 7.7)."""

import json
import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from pydantic import ValidationError

from app.dependencies import AppServices
from app.main import create_app
from app.modules.iam.http import SESSION_COOKIE
from app.modules.iam.permissions import Permission
from app.modules.iam.schemas import CurrentUser
from app.modules.iam.security import new_session_token
from app.modules.iam.service import IdentityService
from app.modules.trace_query import analysis
from app.modules.trace_query.analysis import describe, group_traces
from app.modules.trace_query.client import (
    JaegerQueryClient,
    TraceSearch,
    TraceStoreContractError,
    TraceStoreUnavailableError,
    search_parameters,
)
from app.modules.trace_query.contracts import TracesData, TracesResponse
from app.modules.trace_query.schemas import TraceDetail, TraceSearchParams
from app.modules.trace_query.service import (
    SCAN_DEPTH,
    InvalidTraceSearchError,
    TraceExplorer,
    TraceNotFoundError,
)
from tests.support import CONTENT_ATTRIBUTES, MODEL, make_settings

MARKER = "trace-marker-7d41c2"
TRACE_ID = "4bf92f3577b34da6a3ce929d0e0e4736"
OTHER_TRACE_ID = "0af7651916cd43dd8448eb211c80319c"
NOW = datetime(2026, 12, 8, 6, 0, tzinfo=UTC)
T0 = int(NOW.timestamp()) * 1_000_000_000
SERVER, ENGINE, PROMPT, CONNECT, SELECT, CHAT, TAGS, GENERATE = (
    f"{index:016x}" for index in range(1, 9)
)
JAEGER = "http://localhost:16686"


def _attribute(key: str, value: Any) -> dict[str, Any]:
    if isinstance(value, bool):
        encoded: dict[str, Any] = {"boolValue": value}
    elif isinstance(value, int):
        encoded = {"intValue": str(value)}
    elif isinstance(value, float):
        encoded = {"doubleValue": value}
    else:
        encoded = {"stringValue": value}
    return {"key": key, "value": encoded}


def otlp_span(
    span_id: str,
    name: str,
    start_ms: float,
    end_ms: float,
    *,
    parent: str | None = None,
    kind: int = 1,
    attributes: dict[str, Any] | None = None,
    status: dict[str, Any] | None = None,
    trace_id: str = TRACE_ID,
) -> dict[str, Any]:
    span: dict[str, Any] = {
        "traceId": trace_id,
        "spanId": span_id,
        "name": name,
        "kind": kind,
        "startTimeUnixNano": str(T0 + round(start_ms * 1_000_000)),
        "endTimeUnixNano": str(T0 + round(end_ms * 1_000_000)),
        "attributes": [_attribute(key, value) for key, value in (attributes or {}).items()],
        "status": status or {},
    }
    if parent is not None:
        span["parentSpanId"] = parent
    return span


def jaeger_body(*spans: dict[str, Any]) -> dict[str, Any]:
    resource = {
        "service.name": "aiops-hub-api",
        "service.version": "0.1.0",
        "deployment.environment.name": "local",
        "host.name": MARKER,
    }
    return {
        "result": {
            "resourceSpans": [
                {
                    "resource": {
                        "attributes": [_attribute(key, value) for key, value in resource.items()]
                    },
                    "scopeSpans": [{"scope": {"name": "aiops_hub"}, "spans": list(spans)}],
                }
            ]
        }
    }


def execution_spans(
    *,
    trace_id: str = TRACE_ID,
    channel: str = "employee_assistant",
    offset_ms: float = 0,
    generate_ms: float = 1600,
    load_ms: float = 20.0,
    prompt_version: int = 2,
    config_version: int = 3,
) -> list[dict[str, Any]]:
    """Spans of one successful execution, as the assistant endpoint exports them."""
    o = offset_ms
    end = o + 85 + generate_ms
    execution = {
        "aiops.channel": channel,
        "aiops.prompt.key": "employee-it-support",
        "aiops.prompt.version": prompt_version,
        "aiops.prompt.version_id": "f1c737df-d669-46e5-bdc2-be62885e2416",
        "aiops.config.version": config_version,
        "aiops.config.version_id": "dbbe2221-9af0-4314-939b-30b78f691a5f",
        "aiops.config.timeout_seconds": 120.0,
        "aiops.config.keep_alive": "10m",
        "gen_ai.request.model": MODEL,
        "gen_ai.request.temperature": 0.2,
        "gen_ai.request.max_tokens": 512,
    }
    span = otlp_span
    return [
        span(
            SERVER,
            "POST /api/v1/assistant/messages",
            o,
            end + 15,
            kind=2,
            trace_id=trace_id,
            attributes={
                "http.method": "POST",
                "http.route": "/api/v1/assistant/messages",
                "http.status_code": 200,
                "http.user_agent": MARKER,
            },
        ),
        span(
            ENGINE,
            "ai_engine.execute",
            o + 1,
            end + 14,
            parent=SERVER,
            trace_id=trace_id,
            attributes={**execution, "aiops.request.history_messages": 0},
        ),
        span(PROMPT, "prompt.resolve_active", o + 2, o + 8, parent=ENGINE, trace_id=trace_id),
        span(
            CONNECT,
            "connect",
            o + 3,
            o + 4,
            parent=PROMPT,
            kind=3,
            trace_id=trace_id,
            attributes={"db.system": "postgresql"},
        ),
        span(
            SELECT,
            "SELECT",
            o + 4,
            o + 6,
            parent=PROMPT,
            kind=3,
            trace_id=trace_id,
            attributes={"db.system": "postgresql", "db.statement": f"SELECT '{MARKER}'"},
        ),
        span(
            CHAT,
            f"chat {MODEL}",
            o + 10,
            end + 5,
            parent=ENGINE,
            kind=3,
            trace_id=trace_id,
            attributes={
                **execution,
                "gen_ai.operation.name": "chat",
                "gen_ai.provider.name": "ollama",
                "gen_ai.response.model": MODEL,
                "gen_ai.response.finish_reasons": '["stop"]',
                "gen_ai.usage.input_tokens": 421,
                "gen_ai.usage.output_tokens": 77,
                "ollama.load_duration_ms": load_ms,
                "ollama.prompt_eval_duration_ms": 150.5,
                "ollama.eval_duration_ms": 1400.25,
                "ollama.total_duration_ms": 1580.0,
                "server.address": "localhost",
                "server.port": 11434,
                CONTENT_ATTRIBUTES[1]: MARKER,
            },
        ),
        span(
            TAGS,
            "GET",
            o + 12,
            o + 80,
            parent=CHAT,
            kind=3,
            trace_id=trace_id,
            attributes={
                "http.method": "GET",
                "http.url": f"http://localhost:11434/api/tags?q={MARKER}",
                "http.status_code": 200,
            },
        ),
        span(
            GENERATE,
            "POST",
            o + 85,
            end,
            parent=CHAT,
            kind=3,
            trace_id=trace_id,
            attributes={
                "http.method": "POST",
                "http.url": f"http://{MARKER}@localhost:11434/api/chat",
                "http.status_code": 200,
            },
        ),
    ]


def failed_spans() -> list[dict[str, Any]]:
    """An execution whose model call timed out."""
    spans = execution_spans()
    error = {"code": 2, "message": "ai_backend_timeout"}
    for item in spans:
        if item["spanId"] in {SERVER, ENGINE, CHAT}:
            item["status"] = {"code": 2} if item["spanId"] == SERVER else error
        if item["spanId"] in {ENGINE, CHAT}:
            item["attributes"].append(_attribute("error.type", "ai_backend_timeout"))
        if item["spanId"] == SERVER:
            item["attributes"] = [
                _attribute("http.method", "POST"),
                _attribute("http.status_code", 504),
            ]
        if item["spanId"] == GENERATE:
            item["status"] = {"code": 2, "message": f"read cancelled {MARKER}"}
            item["attributes"].append(_attribute("error.type", "CancelledError"))
    return spans


def stored(*spans: dict[str, Any], trace_id: str = TRACE_ID) -> analysis.StoredTrace:
    data = TracesResponse.model_validate(jaeger_body(*spans)).result
    return group_traces(data)[trace_id]


def detail_of(*spans: dict[str, Any], now: datetime = NOW) -> TraceDetail:
    return describe(stored(*spans), now=now)


def view(detail: TraceDetail, span_id: str) -> Any:
    return next(span for span in detail.spans if span.span_id == span_id)


# Contracts


def test_jaeger_v3_payload_is_parsed_with_typed_values() -> None:
    body = jaeger_body(*execution_spans())
    body["result"]["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["status"] = {
        "code": "STATUS_CODE_ERROR"
    }
    body["result"]["resourceSpans"][0]["scopeSpans"][0]["spans"][1]["kind"] = "SPAN_KIND_INTERNAL"
    body["result"]["resourceSpans"][0]["scopeSpans"][0]["spans"][2]["parentSpanId"] = ""

    data = TracesResponse.model_validate(body).result
    spans = data.resource_spans[0].scope_spans[0].spans

    assert spans[0].parent_span_id is None
    assert spans[1].parent_span_id == SERVER
    assert spans[2].parent_span_id is None
    assert spans[0].status.code == 2
    assert spans[1].kind == 1
    assert spans[0].start_time_unix_nano == T0
    assert spans[5].attributes[-1].value.string_value == MARKER


@pytest.mark.parametrize(
    "change",
    [
        {"traceId": "not-a-trace-id"},
        {"spanId": "XYZ"},
        {"startTimeUnixNano": "-1"},
        {"kind": 9},
    ],
)
def test_malformed_spans_are_rejected(change: dict[str, Any]) -> None:
    span = {**execution_spans()[0], **change}

    with pytest.raises(ValidationError):
        TracesResponse.model_validate(jaeger_body(span))


# Client


def test_search_uses_the_verified_jaeger_parameter_names() -> None:
    params = search_parameters(
        TraceSearch(
            service="aiops-hub-api",
            operation="ai_engine.execute",
            start=datetime(2026, 12, 8, 5, 0, tzinfo=UTC),
            end=datetime(2026, 12, 8, 11, 30, tzinfo=UTC) - timedelta(hours=5, minutes=30),
            depth=20,
            attributes={"error": "true", "aiops.channel": "admin_playground"},
            min_duration=timedelta(milliseconds=1500),
            max_duration=timedelta(seconds=2),
        )
    )

    assert params == {
        "query.serviceName": "aiops-hub-api",
        "query.operationName": "ai_engine.execute",
        "query.startTimeMin": "2026-12-08T05:00:00Z",
        "query.startTimeMax": "2026-12-08T06:00:00Z",
        "query.searchDepth": "20",
        "query.attributes": '{"aiops.channel":"admin_playground","error":"true"}',
        "query.durationMin": "1500000us",
        "query.durationMax": "2000000us",
    }


def jaeger_client(handler: Callable[[httpx.Request], httpx.Response]) -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url=JAEGER, transport=httpx.MockTransport(handler))


NOT_FOUND = {"error": {"httpCode": 404, "message": "No traces found"}}


async def test_empty_search_and_unknown_trace_are_not_errors() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(404, json=NOT_FOUND)

    async with jaeger_client(handler) as http:
        client = JaegerQueryClient(http)
        found = await client.find_traces(
            TraceSearch("aiops-hub-api", "ai_engine.execute", NOW - timedelta(hours=1), NOW, 5)
        )
        missing = await client.get_trace(TRACE_ID)

    assert found.resource_spans == []
    assert missing is None
    assert [request.url.path for request in requests] == [
        "/api/v3/traces",
        f"/api/v3/traces/{TRACE_ID}",
    ]


@pytest.mark.parametrize(
    ("response", "error"),
    [
        (httpx.Response(503, text=MARKER), TraceStoreUnavailableError),
        (
            httpx.Response(500, json={"error": {"httpCode": 500, "message": MARKER}}),
            TraceStoreUnavailableError,
        ),
        (httpx.Response(404, text=MARKER), TraceStoreContractError),
        (
            httpx.Response(404, json={"error": {"httpCode": 400, "message": MARKER}}),
            TraceStoreContractError,
        ),
        (
            httpx.Response(400, json={"error": {"httpCode": 400, "message": MARKER}}),
            TraceStoreContractError,
        ),
        (
            httpx.Response(501, json={"error": {"httpCode": 501, "message": MARKER}}),
            TraceStoreContractError,
        ),
        (httpx.Response(200, text=f"{{{MARKER}"), TraceStoreContractError),
        (
            httpx.Response(
                200,
                json={
                    "result": {
                        "resourceSpans": [{"scopeSpans": [{"spans": [{"traceId": MARKER}]}]}]
                    }
                },
            ),
            TraceStoreContractError,
        ),
        (
            httpx.Response(302, headers={"Location": "http://example.invalid/"}),
            TraceStoreContractError,
        ),
    ],
)
async def test_jaeger_failures_never_carry_upstream_content(
    response: httpx.Response, error: type[Exception]
) -> None:
    async with jaeger_client(lambda _: response) as http:
        with pytest.raises(error) as caught:
            await JaegerQueryClient(http).get_trace(TRACE_ID)

    assert MARKER not in str(caught.value)
    assert caught.value.__cause__ is None
    assert caught.value.__context__ is None or caught.value.__suppress_context__


async def test_unreachable_jaeger_is_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(MARKER, request=request)

    async with jaeger_client(handler) as http:
        with pytest.raises(TraceStoreUnavailableError) as caught:
            await JaegerQueryClient(http).get_trace(TRACE_ID)

    assert str(caught.value) == "trace store request failed: ConnectError"


async def test_oversized_jaeger_response_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.modules.trace_query import client as client_module

    monkeypatch.setattr(client_module, "MAX_RESPONSE_BYTES", 64)
    body = json.dumps(jaeger_body(*execution_spans()))

    async with jaeger_client(lambda _: httpx.Response(200, text=body)) as http:
        with pytest.raises(TraceStoreContractError):
            await JaegerQueryClient(http).get_trace(TRACE_ID)


# Analysis


def test_detail_orders_the_span_tree_and_measures_self_time() -> None:
    detail = detail_of(*execution_spans())

    assert [(span.name, span.depth) for span in detail.spans] == [
        ("POST /api/v1/assistant/messages", 0),
        ("ai_engine.execute", 1),
        ("prompt.resolve_active", 2),
        ("connect", 3),
        ("SELECT", 3),
        (f"chat {MODEL}", 2),
        ("GET", 3),
        ("POST", 3),
    ]
    assert [span.category for span in detail.spans] == [
        "http_request",
        "execution",
        "prompt_lookup",
        "database",
        "database",
        "model_call",
        "model_check",
        "model_generation",
    ]
    engine = view(detail, ENGINE)
    assert engine.start_offset_ms == 1.0
    assert engine.duration_ms == 1698.0
    assert engine.self_time_ms == 12.0
    assert view(detail, SERVER).kind == "server"
    assert detail.truncated is False


def test_detail_explains_the_execution_and_its_bottleneck() -> None:
    detail = detail_of(*execution_spans())

    assert detail.summary.model_dump() == {
        "trace_id": TRACE_ID,
        "started_at": NOW,
        "duration_ms": 1698.0,
        "source": "employee_assistant",
        "outcome": "succeeded",
        "error_code": None,
        "http_status": 200,
        "prompt": {
            "key": "employee-it-support",
            "version": 2,
            "version_id": "f1c737df-d669-46e5-bdc2-be62885e2416",
        },
        "configuration_version": 3,
        "model": MODEL,
        "span_count": 8,
        "complete": True,
        "knowledge_revision": None,
        "grounding": None,
    }
    assert detail.service.model_dump() == {
        "name": "aiops-hub-api",
        "version": "0.1.0",
        "environment": "local",
    }
    execution = detail.execution
    assert execution is not None
    assert execution.configuration.model_dump() == {
        "version": 3,
        "version_id": "dbbe2221-9af0-4314-939b-30b78f691a5f",
        "model": MODEL,
        "temperature": 0.2,
        "max_output_tokens": 512,
        "timeout_seconds": 120.0,
        "keep_alive": "10m",
        "provider": "ollama",
    }
    assert execution.response.model_dump() == {
        "model": MODEL,
        "finish_reason": "stop",
        "input_tokens": 421,
        "output_tokens": 77,
    }
    assert execution.timings.model_dump() == {
        "total_ms": 1698.0,
        "model_call_ms": 1680.0,
        "model_load_ms": 20.0,
        "prompt_evaluation_ms": 150.5,
        "generation_ms": 1400.25,
        "engine_overhead_ms": 18.0,
        "retrieval_ms": None,
        "embedding_ms": None,
        "grounding_ms": None,
    }
    assert execution.history_messages == 0
    assert execution.knowledge is None
    assert [finding.model_dump(exclude_none=True) for finding in detail.findings] == [
        {"kind": "bottleneck", "span_id": GENERATE, "duration_ms": 1600.0, "share": 0.9412}
    ]


def test_only_allow_listed_metadata_leaves_the_explorer() -> None:
    detail = detail_of(*execution_spans())
    exported = detail.model_dump_json()

    assert MARKER not in exported
    for attribute in (*CONTENT_ATTRIBUTES, "db.statement", "http.url", "http.user_agent"):
        assert attribute not in exported
    assert "host.name" not in exported
    tags = {attribute.key: attribute.value for attribute in view(detail, TAGS).attributes}
    assert tags == {"http.method": "GET", "http.status_code": 200, "url.path": "/api/tags"}
    generate = {attribute.key: attribute.value for attribute in view(detail, GENERATE).attributes}
    assert generate["url.path"] == "/api/chat"


def test_unexpected_stored_provider_metadata_is_hidden() -> None:
    spans = execution_spans()
    chat = next(span for span in spans if span["spanId"] == CHAT)
    chat["attributes"].extend(
        [
            {"key": "gen_ai.response.finish_reasons", "value": {"stringValue": f'["{MARKER}"]'}},
            {"key": "gen_ai.provider.name", "value": {"stringValue": MARKER}},
            {"key": "ollama.load_duration_ms", "value": {"stringValue": MARKER}},
        ]
    )
    detail = detail_of(*spans)
    assert detail.execution is not None
    assert detail.execution.response.finish_reason is None
    assert MARKER not in detail.model_dump_json()


def test_unsafe_names_and_values_are_withheld() -> None:
    spans = execution_spans()
    spans[4]["name"] = f"lookup <{MARKER}> 'quoted'"
    replaced = {
        "aiops.config.keep_alive": f"10m\n{MARKER}",
        "gen_ai.request.model": "x" * 201,
    }
    spans[1]["attributes"] = [
        _attribute(item["key"], replaced[item["key"]]) if item["key"] in replaced else item
        for item in spans[1]["attributes"]
    ]

    detail = detail_of(*spans)

    assert view(detail, SELECT).name == "Unnamed operation"
    assert detail.execution is not None
    assert detail.execution.configuration.keep_alive is None
    assert detail.execution.configuration.model is None
    engine_keys = {attribute.key for attribute in view(detail, ENGINE).attributes}
    assert "aiops.config.keep_alive" not in engine_keys
    assert MARKER not in detail.model_dump_json()


def test_failure_points_at_the_operation_with_the_application_error() -> None:
    detail = detail_of(*failed_spans())

    assert detail.summary.outcome == "failed"
    assert detail.summary.error_code == "ai_backend_timeout"
    assert detail.summary.http_status == 504
    assert detail.findings[0].model_dump(exclude_none=True) == {
        "kind": "failure",
        "span_id": CHAT,
        "error_code": "ai_backend_timeout",
    }
    assert view(detail, GENERATE).status == "error"
    assert view(detail, GENERATE).error_code == "CancelledError"
    assert view(detail, SERVER).error_code is None
    assert MARKER not in detail.model_dump_json()


def test_free_text_status_descriptions_are_never_shown() -> None:
    spans = execution_spans()
    spans[7]["status"] = {"code": 2, "message": f"connect failed {MARKER}"}

    detail = detail_of(*spans)

    assert view(detail, GENERATE).error_code is None
    assert detail.findings[0].model_dump(exclude_none=True) == {
        "kind": "recovered",
        "span_id": GENERATE,
        "count": 1,
    }
    assert detail.summary.outcome == "succeeded"
    assert detail.summary.error_code is None
    assert MARKER not in detail.model_dump_json()


def test_partial_trace_is_reported_as_incomplete() -> None:
    without_server = execution_spans()[1:]

    recent = detail_of(*without_server, now=NOW + timedelta(seconds=30))
    old = detail_of(*without_server, now=NOW + timedelta(hours=2))

    assert recent.summary.complete is False
    assert recent.summary.outcome == "unknown"
    assert view(recent, ENGINE).orphan is True
    assert view(recent, ENGINE).depth == 0
    incomplete = [finding for finding in recent.findings if finding.kind == "incomplete"]
    assert incomplete[0].model_dump(exclude_none=True) == {
        "kind": "incomplete",
        "count": 1,
        "recent": True,
    }
    assert [finding.recent for finding in old.findings if finding.kind == "incomplete"] == [False]


def test_trace_without_an_execution_is_identified() -> None:
    request = otlp_span(
        SERVER,
        "POST /api/v1/admin/runtime-config",
        0,
        10,
        kind=2,
        attributes={"http.response.status_code": 201},
    )
    detail = detail_of(request)

    assert detail.execution is None
    assert detail.summary.source is None
    assert detail.summary.outcome == "succeeded"
    assert [finding.kind for finding in detail.findings] == ["not_an_execution"]


@pytest.mark.parametrize("http_status", [422, 429, 503])
def test_http_failure_without_engine_or_otel_error(http_status: int) -> None:
    request = otlp_span(
        SERVER,
        "POST /api/v1/assistant/messages",
        0,
        10,
        kind=2,
        attributes={"http.response.status_code": http_status},
    )
    detail = detail_of(request)
    assert detail.summary.outcome == "failed"
    assert detail.summary.http_status == http_status
    assert detail.summary.complete
    assert view(detail, SERVER).status == "error"
    assert detail.findings[0].span_id == SERVER


def test_successful_http_response_without_its_expected_engine_is_partial() -> None:
    detail = detail_of(execution_spans()[0])
    assert detail.summary.outcome == "unknown"
    assert not detail.summary.complete
    assert "incomplete" in {finding.kind for finding in detail.findings}


def test_terminal_engine_failure_is_known_even_if_the_server_span_is_missing() -> None:
    detail = detail_of(*failed_spans()[1:])
    assert detail.summary.outcome == "failed"
    assert not detail.summary.complete
    assert detail.summary.error_code == "ai_backend_timeout"


def test_cold_start_is_flagged() -> None:
    detail = detail_of(*execution_spans(load_ms=4200.0))

    assert {"kind": "cold_start", "span_id": CHAT, "duration_ms": 4200.0} in [
        finding.model_dump(exclude_none=True) for finding in detail.findings
    ]


def test_parent_cycles_and_oversized_traces_are_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    first = otlp_span(SERVER, "loop-a", 0, 10, parent=ENGINE)
    second = otlp_span(ENGINE, "loop-b", 1, 9, parent=SERVER)
    cyclic = detail_of(first, second)
    assert {span.span_id for span in cyclic.spans} == {SERVER, ENGINE}
    assert all(span.orphan for span in cyclic.spans)
    assert cyclic.summary.complete is False

    monkeypatch.setattr(analysis, "MAX_SPANS", 3)
    truncated = detail_of(*execution_spans())
    assert len(truncated.spans) == 3
    assert truncated.truncated is True
    assert truncated.summary.span_count == 8
    assert truncated.summary.complete is False


# Search service


class RecordingClient:
    def __init__(self, *bodies: dict[str, Any] | None) -> None:
        self.bodies = list(bodies)
        self.searches: list[TraceSearch] = []

    async def find_traces(self, search: TraceSearch) -> TracesData:
        self.searches.append(search)
        body = self.bodies.pop(0)
        return TracesResponse.model_validate(body or {"result": {}}).result

    async def get_trace(self, trace_id: str) -> TracesData | None:
        body = self.bodies.pop(0)
        return TracesResponse.model_validate(body).result if body is not None else None


def explorer(client: RecordingClient) -> TraceExplorer:
    return TraceExplorer(client, "aiops-hub-api", clock=lambda: NOW)


def two_executions() -> dict[str, Any]:
    slow_playground = execution_spans(
        trace_id=OTHER_TRACE_ID, channel="admin_playground", offset_ms=5_000, generate_ms=3_000
    )
    return jaeger_body(*failed_spans(), *slow_playground)


async def test_search_defaults_to_the_last_hour_and_pushes_filters_to_jaeger() -> None:
    client = RecordingClient(jaeger_body(*failed_spans()))

    result = await explorer(client).search(
        TraceSearchParams(outcome="failed", source="employee_assistant", prompt_version=2)
    )

    search = client.searches[0]
    assert (search.service, search.operation) == ("aiops-hub-api", "ai_engine.execute")
    assert (search.start, search.end) == (NOW - timedelta(hours=1), NOW)
    assert search.depth == SCAN_DEPTH
    assert dict(search.attributes) == {
        "aiops.channel": "employee_assistant",
        "aiops.prompt.version": "2",
    }
    assert [item.trace_id for item in result.items] == [TRACE_ID]
    assert (result.examined, result.limited) == (1, False)


async def test_search_rechecks_every_filter_and_sorts_newest_first() -> None:
    newest_first = await explorer(RecordingClient(two_executions())).search(TraceSearchParams())
    succeeded = await explorer(RecordingClient(two_executions())).search(
        TraceSearchParams(outcome="succeeded")
    )
    playground = await explorer(RecordingClient(two_executions())).search(
        TraceSearchParams(source="admin_playground")
    )

    assert [item.trace_id for item in newest_first.items] == [OTHER_TRACE_ID, TRACE_ID]
    assert [item.trace_id for item in succeeded.items] == [OTHER_TRACE_ID]
    assert [item.source for item in playground.items] == ["admin_playground"]


async def test_latency_filters_use_the_execution_span() -> None:
    client = RecordingClient(two_executions())

    result = await explorer(client).search(
        TraceSearchParams(min_duration_ms=2000, max_duration_ms=5000, limit=1)
    )

    search = client.searches[0]
    assert search.depth == SCAN_DEPTH
    assert (search.min_duration, search.max_duration) == (
        timedelta(seconds=2),
        timedelta(seconds=5),
    )
    assert [(item.trace_id, item.duration_ms) for item in result.items] == [
        (OTHER_TRACE_ID, 3098.0)
    ]
    assert (result.examined, result.limited) == (2, False)


async def test_search_reports_when_more_traces_may_exist() -> None:
    result = await explorer(RecordingClient(two_executions())).search(TraceSearchParams(limit=1))

    assert len(result.items) == 1
    assert result.limited is True


async def test_defaulted_window_is_still_bounded() -> None:
    client = RecordingClient()

    with pytest.raises(InvalidTraceSearchError):
        await explorer(client).search(TraceSearchParams(start=NOW + timedelta(minutes=5)))
    with pytest.raises(InvalidTraceSearchError):
        await explorer(client).search(TraceSearchParams(start=NOW - timedelta(days=8)))
    assert client.searches == []


async def test_unknown_trace_is_not_found() -> None:
    with pytest.raises(TraceNotFoundError):
        await explorer(RecordingClient(None)).get(TRACE_ID)


@pytest.mark.parametrize(
    "query",
    [
        {"start": "2026-12-08T06:00:00Z", "end": "2026-12-08T05:00:00Z"},
        {"start": "2026-11-30T06:00:00Z", "end": "2026-12-08T06:00:01Z"},
        {"start": "2026-12-08T05:00:00"},
        {"min_duration_ms": 10, "max_duration_ms": 5},
        {"max_duration_ms": 3_600_001},
        {"limit": 51},
        {"limit": 0},
        {"prompt_key": "Not A Key"},
        {"source": "email"},
        {"message": MARKER},
    ],
)
def test_search_parameters_are_bounded(query: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        TraceSearchParams.model_validate(query)


# HTTP


class FakeIdentity(IdentityService):
    """Authenticates any well-formed session token as a synthetic user, without a database."""

    def __init__(self, permissions: tuple[Permission, ...]) -> None:
        self.permissions = permissions

    async def authenticate(self, token: str) -> CurrentUser:
        return CurrentUser(
            id=uuid.uuid4(),
            username="synthetic.analyst",
            display_name="Synthetic Analyst",
            disabled=False,
            bundles=(),
            permissions=self.permissions,
            expires_at=NOW + timedelta(hours=8),
        )


@dataclass
class Api:
    client: httpx.AsyncClient
    jaeger: list[httpx.Request]


@asynccontextmanager
async def running_api(
    jaeger: Callable[[httpx.Request], httpx.Response],
    permissions: tuple[Permission, ...] = (Permission.TRACES_READ,),
) -> AsyncIterator[Api]:
    app = create_app(make_settings(), span_exporter=InMemorySpanExporter())
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return jaeger(request)

    async with app.router.lifespan_context(app), jaeger_client(handler) as jaeger_http:
        services: AppServices = app.state.services
        app.state.services = replace(
            services,
            identity=FakeIdentity(permissions),
            traces=TraceExplorer(JaegerQueryClient(jaeger_http), "aiops-hub-api"),
        )
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver",
            cookies={SESSION_COOKIE: new_session_token()},
        ) as client:
            yield Api(client, seen)


def serve(body: dict[str, Any], status: int = 200) -> Callable[[httpx.Request], httpx.Response]:
    return lambda _: httpx.Response(status, json=body)


async def test_trace_detail_endpoint_returns_the_explorer_view() -> None:
    async with running_api(serve(jaeger_body(*execution_spans()))) as api:
        response = await api.client.get(f"/api/v1/admin/traces/{TRACE_ID.upper()}")

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["summary"]["trace_id"] == TRACE_ID
    assert body["spans"][0]["name"] == "POST /api/v1/assistant/messages"
    assert MARKER not in response.text
    assert api.jaeger[0].url.path == f"/api/v3/traces/{TRACE_ID}"


async def test_search_endpoint_returns_summaries() -> None:
    async with running_api(serve(two_executions())) as api:
        response = await api.client.get(
            "/api/v1/admin/traces",
            params={
                "outcome": "failed",
                "start": "2026-12-08T05:00:00Z",
                "end": "2026-12-08T07:00:00Z",
            },
        )

    assert response.status_code == 200
    assert [item["trace_id"] for item in response.json()["items"]] == [TRACE_ID]
    sent = api.jaeger[0].url.params
    assert "query.attributes" not in sent
    assert sent["query.searchDepth"] == str(SCAN_DEPTH)
    assert sent["query.startTimeMin"] == "2026-12-08T05:00:00Z"


async def test_trace_endpoints_require_the_traces_permission() -> None:
    async with running_api(serve(NOT_FOUND, 404), permissions=(Permission.AUDIT_READ,)) as api:
        denied = await api.client.get("/api/v1/admin/traces")
        api.client.cookies.clear()
        anonymous = await api.client.get(f"/api/v1/admin/traces/{TRACE_ID}")

    assert denied.status_code == 403
    assert anonymous.status_code == 401
    assert api.jaeger == []


async def test_invalid_queries_never_reach_jaeger() -> None:
    async with running_api(serve(NOT_FOUND, 404)) as api:
        bad_id = await api.client.get(f"/api/v1/admin/traces/{MARKER}")
        unknown = await api.client.get("/api/v1/admin/traces", params={MARKER: "1"})
        wide = await api.client.get(
            "/api/v1/admin/traces",
            params={"start": "2026-11-01T00:00:00Z", "end": "2026-12-08T00:00:00Z"},
        )

    assert bad_id.status_code == 422
    assert unknown.status_code == 422
    assert unknown.json()["error"]["details"][0]["loc"] == ["query", "<unknown>"]
    assert wide.status_code == 422
    for response in (bad_id, unknown, wide):
        assert response.json()["error"]["code"] == "validation_error"
        assert MARKER not in response.text
    assert api.jaeger == []


async def test_missing_trace_and_unavailable_store_use_the_error_envelope() -> None:
    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(MARKER, request=request)

    async with running_api(serve(NOT_FOUND, 404)) as api:
        missing = await api.client.get(f"/api/v1/admin/traces/{TRACE_ID}")
    async with running_api(down) as api:
        unavailable = await api.client.get("/api/v1/admin/traces")

    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "trace_not_found"
    assert unavailable.status_code == 503
    error = unavailable.json()["error"]
    assert error["code"] == "trace_store_unavailable"
    assert len(error["trace_id"]) == 32
    assert MARKER not in unavailable.text
