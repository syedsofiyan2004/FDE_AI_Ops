"""Turn validated Jaeger traces into Trace Explorer views.

Only allow-listed metadata leaves this module: the execution attributes this application records,
HTTP method, route and status, the database system, and the path (never the full URL) of outbound
HTTP calls. SQL statements, URLs, headers, events, free-text status descriptions and unknown
attributes are dropped. Message content is never recorded in the first place (ADR-007).
"""

import json
import math
import re
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import get_args
from urllib.parse import urlsplit

from app.core import semconv
from app.core.config import MODEL_NAME_PATTERN
from app.core.telemetry import ERROR_CODE_PATTERN
from app.modules.trace_query.contracts import AnyValue, KeyValue, TracesData
from app.modules.trace_query.schemas import (
    PROMPT_KEY_PATTERN,
    AttributeValue,
    ExecutionConfiguration,
    ExecutionDetail,
    ExecutionResponse,
    ExecutionTimings,
    Finding,
    Outcome,
    PromptReference,
    ServiceInfo,
    Source,
    SpanAttribute,
    SpanCategory,
    SpanKind,
    SpanStatus,
    SpanView,
    TraceDetail,
    TraceSummary,
)

NS_PER_MS = 1_000_000
MAX_SPANS = 1_000
MAX_TEXT = 200
MAX_LIST_ITEMS = 16
RECENT_TRACE = timedelta(minutes=2)
COLD_START_MS = 1_000.0
STATUS_ERROR = 2
SERVER_KIND, CLIENT_KIND = 2, 3
KIND_NAMES: tuple[SpanKind, ...] = get_args(SpanKind)
STATUS_NAMES: tuple[SpanStatus, ...] = ("unset", "ok", "error")
SOURCES: frozenset[str] = frozenset(get_args(Source))

PRINTABLE = re.compile(r"[\x20-\x7e]*")
SPAN_NAME = re.compile(r"[A-Za-z0-9 _./:{}()-]+")
URL_PATH = re.compile(r"/[A-Za-z0-9/_.-]*")
ERROR_TYPE = re.compile(r"[A-Za-z0-9_.:-]{1,64}")
PROMPT_KEY = re.compile(PROMPT_KEY_PATTERN)
MODEL_NAME = re.compile(MODEL_NAME_PATTERN)
KEEP_ALIVE = re.compile(r"-?\d+[smh]?")
UUID_TEXT = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")

PROMPT_SPANS = frozenset({semconv.RESOLVE_ACTIVE_PROMPT_SPAN, semconv.RESOLVE_SELECTED_PROMPT_SPAN})
OUTBOUND_CATEGORIES: dict[str, SpanCategory] = {
    "/api/tags": "model_check",
    "/api/chat": "model_generation",
}
URL_ATTRIBUTES = ("url.full", "http.url")
URL_PATH_ATTRIBUTE = "url.path"
HTTP_STATUS_ATTRIBUTES = ("http.response.status_code", "http.status_code")
AI_ROUTES = frozenset({"/api/v1/assistant/messages", "/api/v1/admin/playground"})
DB_SYSTEM_ATTRIBUTES = ("db.system.name", "db.system")
ATTRIBUTE_ALLOWLIST = frozenset(
    {
        semconv.AIOPS_CHANNEL,
        semconv.AIOPS_PROMPT_KEY,
        semconv.AIOPS_PROMPT_VERSION,
        semconv.AIOPS_PROMPT_VERSION_ID,
        semconv.AIOPS_CONFIG_VERSION,
        semconv.AIOPS_CONFIG_VERSION_ID,
        semconv.AIOPS_CONFIG_TIMEOUT_SECONDS,
        semconv.AIOPS_CONFIG_KEEP_ALIVE,
        semconv.AIOPS_HISTORY_MESSAGES,
        semconv.GEN_AI_OPERATION_NAME,
        semconv.GEN_AI_PROVIDER_NAME,
        semconv.GEN_AI_REQUEST_MODEL,
        semconv.GEN_AI_REQUEST_TEMPERATURE,
        semconv.GEN_AI_REQUEST_MAX_TOKENS,
        semconv.GEN_AI_RESPONSE_MODEL,
        semconv.GEN_AI_RESPONSE_FINISH_REASONS,
        semconv.GEN_AI_USAGE_INPUT_TOKENS,
        semconv.GEN_AI_USAGE_OUTPUT_TOKENS,
        semconv.OLLAMA_TOTAL_DURATION_MS,
        semconv.OLLAMA_LOAD_DURATION_MS,
        semconv.OLLAMA_PROMPT_EVAL_DURATION_MS,
        semconv.OLLAMA_EVAL_DURATION_MS,
        semconv.BEDROCK_LATENCY_MS,
        semconv.SERVER_ADDRESS,
        semconv.SERVER_PORT,
        semconv.ERROR_TYPE,
        "http.method",
        "http.request.method",
        "http.route",
        *HTTP_STATUS_ATTRIBUTES,
        *DB_SYSTEM_ATTRIBUTES,
    }
)

Scalar = str | int | float | bool
Value = Scalar | list[Scalar]


@dataclass(frozen=True, slots=True)
class StoredSpan:
    span_id: str
    parent_id: str | None
    name: str
    kind: int
    start_ns: int
    end_ns: int
    status_code: int
    status_message: str
    attributes: Mapping[str, Value]

    @property
    def duration_ns(self) -> int:
        return max(0, self.end_ns - self.start_ns)


@dataclass(frozen=True, slots=True)
class StoredTrace:
    trace_id: str
    spans: tuple[StoredSpan, ...]
    resource: Mapping[str, Value]


def _scalar(value: AnyValue) -> Scalar | None:
    for candidate in (value.string_value, value.bool_value, value.int_value, value.double_value):
        if candidate is not None:
            return candidate
    return None


def _decode(value: AnyValue) -> Value | None:
    if value.array_value is not None:
        return [item for item in map(_scalar, value.array_value.values) if item is not None]
    return _scalar(value)


def _attributes(items: Iterable[KeyValue]) -> dict[str, Value]:
    decoded: dict[str, Value] = {}
    for item in items:
        value = _decode(item.value)
        if value is not None:
            decoded[item.key] = value
    return decoded


def group_traces(data: TracesData) -> dict[str, StoredTrace]:
    """Group Jaeger's flattened resource spans by trace ID, keeping the first copy of a span."""
    spans: dict[str, dict[str, StoredSpan]] = defaultdict(dict)
    resources: dict[str, dict[str, Value]] = {}
    for resource_spans in data.resource_spans:
        resource = _attributes(resource_spans.resource.attributes)
        for scope in resource_spans.scope_spans:
            for span in scope.spans:
                resources.setdefault(span.trace_id, resource)
                spans[span.trace_id].setdefault(
                    span.span_id,
                    StoredSpan(
                        span_id=span.span_id,
                        parent_id=span.parent_span_id,
                        name=span.name,
                        kind=span.kind,
                        start_ns=span.start_time_unix_nano,
                        end_ns=span.end_time_unix_nano,
                        status_code=span.status.code,
                        status_message=span.status.message,
                        attributes=_attributes(span.attributes),
                    ),
                )
    return {
        trace_id: StoredTrace(trace_id, tuple(by_id.values()), resources[trace_id])
        for trace_id, by_id in spans.items()
    }


def _text(
    attributes: Mapping[str, Value], key: str, pattern: re.Pattern[str] = PRINTABLE
) -> str | None:
    value = attributes.get(key)
    if isinstance(value, str) and len(value) <= MAX_TEXT and pattern.fullmatch(value):
        return value
    return None


def _first_string(attributes: Mapping[str, Value], key: str) -> str | None:
    """First element of a string array; Jaeger returns array attributes as a JSON string."""
    value = attributes.get(key)
    if isinstance(value, str) and len(value) <= MAX_TEXT:
        try:
            value = json.loads(value)
        except ValueError:
            return None
    if isinstance(value, list) and value:
        return semconv.safe_finish_reason(value[0])
    return None


def _integer(attributes: Mapping[str, Value], key: str) -> int | None:
    value = attributes.get(key)
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _number(attributes: Mapping[str, Value], key: str) -> float | None:
    value = attributes.get(key)
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value) if -1e15 <= value <= 1e15 and math.isfinite(value) else None


def _safe_scalar(value: Scalar) -> Scalar | None:
    if isinstance(value, str):
        return value if len(value) <= MAX_TEXT and PRINTABLE.fullmatch(value) else None
    return value


def _safe_value(value: Value) -> AttributeValue | None:
    if not isinstance(value, list):
        return _safe_scalar(value)
    items = [_safe_scalar(item) for item in value[:MAX_LIST_ITEMS]]
    return [item for item in items if item is not None]


def _ms(nanoseconds: int) -> float:
    return round(nanoseconds / NS_PER_MS, 3)


def _moment(nanoseconds: int) -> datetime:
    return datetime.fromtimestamp(nanoseconds / 1_000_000_000, UTC)


def _span_name(name: str) -> str:
    return name if len(name) <= MAX_TEXT and SPAN_NAME.fullmatch(name) else "Unnamed operation"


def _outbound_path(span: StoredSpan) -> str | None:
    if span.kind != CLIENT_KIND:
        return None
    path = _text(span.attributes, URL_PATH_ATTRIBUTE)
    for key in URL_ATTRIBUTES:
        if path is not None:
            break
        raw = span.attributes.get(key)
        if isinstance(raw, str):
            try:
                path = urlsplit(raw).path
            except ValueError:
                return None
    if path is None or len(path) > MAX_TEXT or not URL_PATH.fullmatch(path):
        return None
    return path


def _category(span: StoredSpan) -> SpanCategory:
    if span.name == semconv.EXECUTE_SPAN:
        return "execution"
    if span.name in PROMPT_SPANS:
        return "prompt_lookup"
    if span.attributes.get(semconv.GEN_AI_OPERATION_NAME) == semconv.OPERATION_CHAT:
        return "model_call"
    if span.kind == SERVER_KIND:
        return "http_request"
    if any(key in span.attributes for key in DB_SYSTEM_ATTRIBUTES):
        return "database"
    if span.kind == CLIENT_KIND:
        path = _outbound_path(span)
        return OUTBOUND_CATEGORIES.get(path, "http_client") if path else "http_client"
    return "internal"


def _error_type(span: StoredSpan) -> str | None:
    code = _text(span.attributes, semconv.ERROR_TYPE, ERROR_TYPE)
    if code is None and span.status_code == STATUS_ERROR:
        message = span.status_message
        code = message if ERROR_CODE_PATTERN.fullmatch(message) else None
    return code


def _application_code(span: StoredSpan) -> str | None:
    code = _error_type(span)
    return code if code is not None and ERROR_CODE_PATTERN.fullmatch(code) else None


def _http_status(span: StoredSpan | None) -> int | None:
    if span is not None:
        for key in HTTP_STATUS_ATTRIBUTES:
            status = _integer(span.attributes, key)
            if status is not None and 100 <= status <= 599:
                return status
    return None


def _operation_failed(span: StoredSpan) -> bool:
    status = _http_status(span)
    return span.status_code == STATUS_ERROR or (status is not None and status >= 400)


def _visible_attributes(span: StoredSpan) -> list[SpanAttribute]:
    visible: dict[str, AttributeValue] = {}
    for key, raw in span.attributes.items():
        value: AttributeValue | None
        if key == semconv.GEN_AI_RESPONSE_FINISH_REASONS:
            reason = _first_string(span.attributes, key)
            value = [reason] if reason else None
        elif key in semconv.OLLAMA_TIMING_ATTRIBUTES or key == semconv.BEDROCK_LATENCY_MS:
            value = _number(span.attributes, key)
        elif key in {semconv.GEN_AI_REQUEST_MODEL, semconv.GEN_AI_RESPONSE_MODEL}:
            value = _text(span.attributes, key, MODEL_NAME)
        elif key == semconv.GEN_AI_PROVIDER_NAME:
            value = raw if raw in ("ollama", "aws.bedrock") else None
        elif key == semconv.AIOPS_CONFIG_KEEP_ALIVE:
            value = _text(span.attributes, key, KEEP_ALIVE)
        else:
            value = _safe_value(raw) if key in ATTRIBUTE_ALLOWLIST else None
        if value is not None:
            visible[key] = value
    path = _outbound_path(span)
    if path is not None:
        visible[URL_PATH_ATTRIBUTE] = path
    return [SpanAttribute(key=key, value=visible[key]) for key in sorted(visible)]


def _covered_ns(span: StoredSpan, children: Sequence[StoredSpan]) -> int:
    """Length of the union of the children's intervals, clipped to the parent span."""
    intervals = sorted(
        (max(child.start_ns, span.start_ns), min(child.end_ns, span.end_ns)) for child in children
    )
    covered, current_start, current_end = 0, 0, -1
    for start, end in intervals:
        if end <= start:
            continue
        if start > current_end:
            covered += max(0, current_end - current_start)
            current_start, current_end = start, end
        else:
            current_end = max(current_end, end)
    return covered + max(0, current_end - current_start)


def _first(
    spans: Iterable[StoredSpan], predicate: Callable[[StoredSpan], bool]
) -> StoredSpan | None:
    return next((span for span in spans if predicate(span)), None)


class _Analysis:
    def __init__(self, trace: StoredTrace) -> None:
        chronological = sorted(trace.spans, key=lambda span: (span.start_ns, -span.end_ns))
        self.truncated = len(chronological) > MAX_SPANS
        self.spans = chronological[:MAX_SPANS]
        self.trace = trace
        by_id = {span.span_id: span for span in self.spans}
        self.children: dict[str, list[StoredSpan]] = defaultdict(list)
        self.orphans: set[str] = set()
        roots: list[StoredSpan] = []
        for span in self.spans:
            parent = span.parent_id
            if parent is not None and parent in by_id and parent != span.span_id:
                self.children[parent].append(span)
            else:
                roots.append(span)
                if parent is not None:
                    self.orphans.add(span.span_id)
        self.roots = [span for span in roots if span.parent_id is None]
        self.ordered: list[tuple[StoredSpan, int]] = []
        visited: set[str] = set()
        stack = [(span, 0) for span in reversed(roots)]
        while stack:
            span, depth = stack.pop()
            if span.span_id in visited:
                continue
            visited.add(span.span_id)
            self.ordered.append((span, depth))
            stack.extend((child, depth + 1) for child in reversed(self.children[span.span_id]))
        for span in self.spans:
            if span.span_id not in visited:
                self.orphans.add(span.span_id)
                self.ordered.append((span, 0))
        self.depth = {span.span_id: depth for span, depth in self.ordered}
        self.start_ns = min(span.start_ns for span in self.spans)
        self.end_ns = max(span.end_ns for span in self.spans)
        self.engine = _first(self.spans, lambda span: span.name == semconv.EXECUTE_SPAN)
        self.chat = _first(self.spans, lambda span: _category(span) == "model_call")
        self.server = _first(self.spans, lambda span: span.kind == SERVER_KIND)
        self.failed = [span for span in self.spans if _operation_failed(span)]
        self.http_status = _http_status(self.server)
        self.missing_engine = (
            self.engine is None
            and self.server is not None
            and _text(self.server.attributes, "http.route") in AI_ROUTES
            and self.http_status is not None
            and 200 <= self.http_status < 300
        )
        self.incomplete = (
            bool(self.orphans)
            or len(self.roots) != 1
            or (self.engine is not None and self.server is None)
            or self.missing_engine
        )
        self.outcome: Outcome = "unknown"
        if (self.server and _operation_failed(self.server)) or (
            self.engine and _operation_failed(self.engine)
        ):
            self.outcome = "failed"
        elif (
            not self.missing_engine
            and self.http_status is not None
            and 200 <= self.http_status < 300
        ):
            self.outcome = "succeeded"

    @property
    def execution_attributes(self) -> Mapping[str, Value]:
        return self.engine.attributes if self.engine is not None else {}

    def root_cause(self) -> StoredSpan | None:
        """Only terminal failures determine outcome; don't blame an unrelated child."""
        if self.engine is not None and _operation_failed(self.engine):
            code = _application_code(self.engine)
            candidates = [self.engine]
            if code is not None:
                visited = {self.engine.span_id}
                stack = list(self.children[self.engine.span_id])
                while stack:
                    child = stack.pop()
                    if child.span_id in visited:
                        continue
                    visited.add(child.span_id)
                    if _operation_failed(child) and _application_code(child) == code:
                        candidates.append(child)
                    stack.extend(self.children[child.span_id])
            return max(candidates, key=lambda span: (self.depth[span.span_id], -span.start_ns))
        if self.server is not None and _operation_failed(self.server):
            return self.server
        return None

    def summary(self) -> TraceSummary:
        attributes = self.execution_attributes
        source = _text(attributes, semconv.AIOPS_CHANNEL)
        duration = self.engine.duration_ns if self.engine else self.end_ns - self.start_ns
        cause = self.root_cause()
        model = _text(self.chat.attributes, semconv.GEN_AI_RESPONSE_MODEL) if self.chat else None
        return TraceSummary(
            trace_id=self.trace.trace_id,
            started_at=_moment(self.start_ns),
            duration_ms=_ms(duration),
            source=source if source in SOURCES else None,
            outcome=self.outcome,
            error_code=_error_type(cause) if cause is not None else None,
            http_status=self.http_status,
            prompt=self._prompt(),
            configuration_version=_integer(attributes, semconv.AIOPS_CONFIG_VERSION),
            model=model or _text(attributes, semconv.GEN_AI_REQUEST_MODEL),
            span_count=len(self.trace.spans),
            complete=not self.incomplete and not self.truncated,
        )

    def _prompt(self) -> PromptReference | None:
        attributes = self.execution_attributes
        key = _text(attributes, semconv.AIOPS_PROMPT_KEY, PROMPT_KEY)
        if key is None:
            return None
        return PromptReference(
            key=key,
            version=_integer(attributes, semconv.AIOPS_PROMPT_VERSION),
            version_id=_text(attributes, semconv.AIOPS_PROMPT_VERSION_ID, UUID_TEXT),
        )

    def execution(self) -> ExecutionDetail | None:
        if self.engine is None:
            return None
        attributes = self.engine.attributes
        chat = self.chat.attributes if self.chat else {}
        chat_ns = self.chat.duration_ns if self.chat else None
        provider = chat.get(semconv.GEN_AI_PROVIDER_NAME)
        return ExecutionDetail(
            prompt=self._prompt(),
            configuration=ExecutionConfiguration(
                version=_integer(attributes, semconv.AIOPS_CONFIG_VERSION),
                version_id=_text(attributes, semconv.AIOPS_CONFIG_VERSION_ID, UUID_TEXT),
                model=_text(attributes, semconv.GEN_AI_REQUEST_MODEL, MODEL_NAME),
                temperature=_number(attributes, semconv.GEN_AI_REQUEST_TEMPERATURE),
                max_output_tokens=_integer(attributes, semconv.GEN_AI_REQUEST_MAX_TOKENS),
                timeout_seconds=_number(attributes, semconv.AIOPS_CONFIG_TIMEOUT_SECONDS),
                keep_alive=_text(attributes, semconv.AIOPS_CONFIG_KEEP_ALIVE, KEEP_ALIVE),
                provider=(
                    "bedrock"
                    if provider == "aws.bedrock"
                    else "ollama"
                    if provider == "ollama"
                    else None
                ),
            ),
            response=ExecutionResponse(
                model=_text(chat, semconv.GEN_AI_RESPONSE_MODEL, MODEL_NAME),
                finish_reason=_first_string(chat, semconv.GEN_AI_RESPONSE_FINISH_REASONS),
                input_tokens=_integer(chat, semconv.GEN_AI_USAGE_INPUT_TOKENS),
                output_tokens=_integer(chat, semconv.GEN_AI_USAGE_OUTPUT_TOKENS),
            ),
            timings=ExecutionTimings(
                total_ms=_ms(self.engine.duration_ns),
                model_call_ms=_ms(chat_ns) if chat_ns is not None else None,
                model_load_ms=_number(chat, semconv.OLLAMA_LOAD_DURATION_MS),
                prompt_evaluation_ms=_number(chat, semconv.OLLAMA_PROMPT_EVAL_DURATION_MS),
                generation_ms=_number(chat, semconv.OLLAMA_EVAL_DURATION_MS),
                engine_overhead_ms=(
                    _ms(max(0, self.engine.duration_ns - chat_ns)) if chat_ns is not None else None
                ),
            ),
            history_messages=_integer(attributes, semconv.AIOPS_HISTORY_MESSAGES),
        )

    def views(self) -> tuple[list[SpanView], dict[str, int]]:
        views: list[SpanView] = []
        self_times: dict[str, int] = {}
        for span, depth in self.ordered:
            children = self.children[span.span_id]
            self_times[span.span_id] = max(0, span.duration_ns - _covered_ns(span, children))
            orphan = span.span_id in self.orphans
            views.append(
                SpanView(
                    span_id=span.span_id,
                    parent_span_id=span.parent_id,
                    depth=depth,
                    name=_span_name(span.name),
                    category=_category(span),
                    kind=KIND_NAMES[span.kind],
                    start_offset_ms=_ms(span.start_ns - self.start_ns),
                    duration_ms=_ms(span.duration_ns),
                    self_time_ms=_ms(self_times[span.span_id]),
                    status="error" if _operation_failed(span) else STATUS_NAMES[span.status_code],
                    error_code=_error_type(span),
                    orphan=orphan,
                    attributes=_visible_attributes(span),
                )
            )
        return views, self_times

    def findings(self, self_times: Mapping[str, int], now: datetime) -> list[Finding]:
        findings: list[Finding] = []
        cause = self.root_cause()
        if cause is not None:
            findings.append(
                Finding(kind="failure", span_id=cause.span_id, error_code=_error_type(cause))
            )
        elif self.outcome == "succeeded" and self.failed:
            observed = max(self.failed, key=lambda span: self.depth[span.span_id])
            findings.append(
                Finding(kind="recovered", span_id=observed.span_id, count=len(self.failed))
            )
        if self.incomplete:
            recent = now - _moment(self.end_ns) <= RECENT_TRACE
            findings.append(Finding(kind="incomplete", count=len(self.orphans), recent=recent))
        if self.engine is None:
            findings.append(Finding(kind="not_an_execution"))
        total = self.end_ns - self.start_ns
        if len(self.spans) > 1 and total > 0:
            slowest = max(self.spans, key=lambda span: self_times[span.span_id])
            findings.append(
                Finding(
                    kind="bottleneck",
                    span_id=slowest.span_id,
                    duration_ms=_ms(self_times[slowest.span_id]),
                    share=round(self_times[slowest.span_id] / total, 4),
                )
            )
        load_ms = (
            _number(self.chat.attributes, semconv.OLLAMA_LOAD_DURATION_MS) if self.chat else None
        )
        if self.chat is not None and load_ms is not None and load_ms >= COLD_START_MS:
            findings.append(
                Finding(kind="cold_start", span_id=self.chat.span_id, duration_ms=load_ms)
            )
        return findings


def summarize(trace: StoredTrace) -> TraceSummary:
    return _Analysis(trace).summary()


def describe(trace: StoredTrace, *, now: datetime) -> TraceDetail:
    analysis = _Analysis(trace)
    spans, self_times = analysis.views()
    resource = trace.resource
    return TraceDetail(
        summary=analysis.summary(),
        service=ServiceInfo(
            name=_text(resource, "service.name"),
            version=_text(resource, "service.version"),
            environment=_text(resource, "deployment.environment.name"),
        ),
        execution=analysis.execution(),
        spans=spans,
        findings=analysis.findings(self_times, now),
        truncated=analysis.truncated,
    )
