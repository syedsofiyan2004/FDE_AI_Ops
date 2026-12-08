import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import SpanKind, Status, StatusCode
from opentelemetry.util.types import AttributeValue

from app.core.telemetry import build_tracer_provider, sanitize_span
from tests.support import in_memory_tracing, make_settings, span_text

MARKER = "telemetry-marker-91d3"


def test_clean_spans_are_exported_unchanged() -> None:
    provider, exporter = in_memory_tracing()
    with provider.get_tracer("test").start_as_current_span("ok", attributes={"a": 1}):
        pass
    (span,) = exporter.get_finished_spans()

    assert sanitize_span(span) is span


def test_exception_events_and_free_text_status_descriptions_are_removed() -> None:
    provider, exporter = in_memory_tracing()
    with provider.get_tracer("test").start_as_current_span("db") as span:
        span.add_event("exception", {"exception.message": MARKER})
        span.add_event("retry", {"attempt": 2})
        span.set_status(Status(StatusCode.ERROR, f'relation "x" does not exist: {MARKER}'))
    (raw,) = exporter.get_finished_spans()

    clean = sanitize_span(raw)

    assert [event.name for event in clean.events] == ["retry"]
    assert clean.status.status_code is StatusCode.ERROR
    assert clean.status.description is None
    assert MARKER not in span_text([clean])


def test_stable_error_codes_survive_as_status_descriptions() -> None:
    provider, exporter = in_memory_tracing()
    with provider.get_tracer("test").start_as_current_span("x") as span:
        span.set_status(Status(StatusCode.ERROR, "ai_backend_unavailable"))
    (raw,) = exporter.get_finished_spans()

    assert sanitize_span(raw).status.description == "ai_backend_unavailable"


def test_client_controlled_server_attributes_are_scrubbed() -> None:
    provider, exporter = in_memory_tracing()
    attributes: dict[str, AttributeValue] = {
        "http.method": "POST",
        "http.route": "/api/v1/assistant/messages",
        "http.target": f"/api/v1/assistant/messages?q={MARKER}",
        "http.url": f"http://127.0.0.1:8001/api/v1/assistant/messages?q={MARKER}",
        "url.query": f"q={MARKER}",
        "http.user_agent": MARKER,
        "http.host": MARKER,
        "http.status_code": 200,
    }
    with provider.get_tracer("test").start_as_current_span(
        "POST /api/v1/assistant/messages", kind=SpanKind.SERVER, attributes=attributes
    ):
        pass
    (raw,) = exporter.get_finished_spans()

    clean = sanitize_span(raw)

    assert dict(clean.attributes or {}) == {
        "http.method": "POST",
        "http.route": "/api/v1/assistant/messages",
        "http.target": "/api/v1/assistant/messages",
        "http.status_code": 200,
    }


def test_raw_path_is_dropped_when_no_route_matched() -> None:
    provider, exporter = in_memory_tracing()
    with provider.get_tracer("test").start_as_current_span(
        "GET", kind=SpanKind.SERVER, attributes={"http.target": f"/{MARKER}", "url.path": MARKER}
    ):
        pass
    (raw,) = exporter.get_finished_spans()

    assert MARKER not in span_text([sanitize_span(raw)])


def test_client_span_attributes_are_not_scrubbed() -> None:
    provider, exporter = in_memory_tracing()
    attributes = {"url.full": "http://localhost:11434/api/chat", "server.address": "localhost"}
    with provider.get_tracer("test").start_as_current_span(
        "POST", kind=SpanKind.CLIENT, attributes=attributes
    ):
        pass
    (raw,) = exporter.get_finished_spans()

    assert dict(sanitize_span(raw).attributes or {}) == attributes


def test_the_application_provider_sanitizes_before_export() -> None:
    exporter = InMemorySpanExporter()
    provider = build_tracer_provider(make_settings(), exporter)
    with (
        pytest.raises(RuntimeError),
        provider.get_tracer("test").start_as_current_span("library-span"),
    ):
        raise RuntimeError(MARKER)
    provider.force_flush()

    (span,) = exporter.get_finished_spans()
    assert span.status.status_code is StatusCode.ERROR
    assert span.events == ()
    assert MARKER not in span_text([span])
    assert span.resource.attributes["service.name"] == "aiops-hub-api"
    provider.shutdown()
