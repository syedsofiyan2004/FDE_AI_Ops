import re
from collections.abc import Sequence

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SpanExporter, SpanExportResult
from opentelemetry.sdk.trace.sampling import ALWAYS_ON
from opentelemetry.trace import Span, SpanKind, Status, StatusCode
from opentelemetry.util.types import Attributes, AttributeValue

from app.core import semconv
from app.core.config import Settings

ERROR_CODE_PATTERN = re.compile(r"[a-z][a-z0-9_]{0,63}")
EXCEPTION_EVENT_NAME = "exception"

# HTTP server span attributes whose values come straight from the client (query string, headers,
# raw URL) and can therefore carry arbitrary user text. Both old and new HTTP semconv names.
CLIENT_CONTROLLED_SERVER_ATTRIBUTES = frozenset(
    {
        "http.url",
        "url.full",
        "url.query",
        "http.user_agent",
        "user_agent.original",
        "http.server_name",
        "http.host",
        "server.address",
        "http.client_ip",
    }
)
# Raw request paths are client-controlled too; they are replaced by the matched route template
# and dropped when no route matched.
SERVER_PATH_ATTRIBUTES = frozenset({"http.target", "url.path"})
HTTP_ROUTE = "http.route"
PRIVATE_ATTRIBUTES = frozenset(
    {
        "gen_ai.system_instructions",
        "gen_ai.input.messages",
        "gen_ai.output.messages",
        "db.statement",
        "db.query.text",
    }
)


def build_resource(settings: Settings) -> Resource:
    return Resource.create(
        {
            "service.name": settings.otel_service_name,
            "service.version": settings.service_version,
            "deployment.environment.name": settings.app_env,
        }
    )


def build_tracer_provider(
    settings: Settings, exporter: SpanExporter | None = None
) -> TracerProvider:
    provider = TracerProvider(resource=build_resource(settings), sampler=ALWAYS_ON)
    inner = exporter or OTLPSpanExporter(endpoint=settings.otlp_traces_endpoint, timeout=10)
    provider.add_span_processor(BatchSpanProcessor(SanitizingSpanExporter(inner)))
    return provider


def format_trace_id(trace_id: int) -> str:
    return format(trace_id, "032x")


def current_trace_id() -> str | None:
    context = trace.get_current_span().get_span_context()
    return format_trace_id(context.trace_id) if context.is_valid else None


def mark_span_error(span: Span, code: str) -> None:
    """Flag a span as failed using only a stable error code, never an exception message."""
    span.set_attribute(semconv.ERROR_TYPE, code)
    span.set_status(Status(StatusCode.ERROR, code))


def _sanitized_server_attributes(attributes: Attributes) -> dict[str, AttributeValue] | None:
    """Return scrubbed attributes for an HTTP server span, or None if nothing needed removing."""
    if not attributes:
        return None
    route = attributes.get(HTTP_ROUTE)
    changed = False
    result: dict[str, AttributeValue] = {}
    for key, value in attributes.items():
        if key in CLIENT_CONTROLLED_SERVER_ATTRIBUTES:
            changed = True
            continue
        if key in SERVER_PATH_ATTRIBUTES:
            if route is None:
                changed = True
                continue
            if value != route:
                changed = True
                value = route
        result[key] = value
    return result if changed else None


def sanitize_span(span: ReadableSpan) -> ReadableSpan:
    """Remove content that may carry user input or raw error text before a span leaves the process.

    Drops exception events, any status description that is not a stable error code, and
    client-controlled attributes of HTTP server spans.
    """
    description = span.status.description
    description_is_safe = (
        description is None or ERROR_CODE_PATTERN.fullmatch(description) is not None
    )
    has_exception_events = any(event.name == EXCEPTION_EVENT_NAME for event in span.events)
    server_attributes = (
        _sanitized_server_attributes(span.attributes) if span.kind is SpanKind.SERVER else None
    )
    attributes = dict(server_attributes if server_attributes is not None else span.attributes or {})
    for key in list(attributes):
        if key in PRIVATE_ATTRIBUTES or key.startswith(
            ("http.request.header.", "http.response.header.", "exception.")
        ):
            attributes.pop(key)
    if semconv.GEN_AI_RESPONSE_FINISH_REASONS in attributes:
        raw = attributes.pop(semconv.GEN_AI_RESPONSE_FINISH_REASONS)
        if isinstance(raw, (tuple, list)):
            allowed = tuple(
                reason for value in raw if (reason := semconv.safe_finish_reason(value))
            )
            if allowed:
                attributes[semconv.GEN_AI_RESPONSE_FINISH_REASONS] = allowed
    if description_is_safe and not has_exception_events and attributes == (span.attributes or {}):
        return span
    return ReadableSpan(
        name=span.name,
        context=span.context,
        parent=span.parent,
        resource=span.resource,
        attributes=attributes,
        events=tuple(event for event in span.events if event.name != EXCEPTION_EVENT_NAME),
        links=span.links,
        kind=span.kind,
        status=Status(span.status.status_code, description if description_is_safe else None),
        start_time=span.start_time,
        end_time=span.end_time,
        instrumentation_scope=span.instrumentation_scope,
    )


class SanitizingSpanExporter(SpanExporter):
    """Applies `sanitize_span` before export.

    Library instrumentations can attach raw error text to spans (the SQLAlchemy instrumentation
    copies the database error message into the status description, the HTTPX instrumentation
    records exception events) and copy client-supplied URL parts and headers into attributes.
    """

    def __init__(self, inner: SpanExporter) -> None:
        self._inner = inner

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        return self._inner.export([sanitize_span(span) for span in spans])

    def shutdown(self) -> None:
        self._inner.shutdown()

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        return self._inner.force_flush(timeout_millis)
