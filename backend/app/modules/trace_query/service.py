"""Trace Explorer: bounded Jaeger searches and metadata-only trace views."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Protocol

from app.core import semconv
from app.core.errors import AppError
from app.modules.trace_query.analysis import describe, group_traces, summarize
from app.modules.trace_query.client import TraceSearch
from app.modules.trace_query.contracts import TracesData
from app.modules.trace_query.schemas import (
    DEFAULT_SEARCH_WINDOW,
    MAX_SEARCH_WINDOW,
    TraceDetail,
    TraceSearchParams,
    TraceSearchResult,
    TraceSummary,
)

# Jaeger matches failed spans, not the final request outcome. Duration likewise matches spans
# other than the execution span. Apply these filters to a bounded set of candidates here.
SCAN_DEPTH = 200


class TraceNotFoundError(AppError):
    status_code = 404
    code = "trace_not_found"
    public_message = (
        "No trace was found for this reference ID. It may still be arriving, so wait a few "
        "seconds and try again, or it may be older than the 7-day retention period."
    )


class InvalidTraceSearchError(AppError):
    status_code = 422
    code = "invalid_trace_search"
    public_message = "The time range must start before it ends and cover at most 7 days."
    field_path = ("query", "start")


class TraceStore(Protocol):
    async def get_trace(self, trace_id: str) -> TracesData | None: ...

    async def find_traces(self, search: TraceSearch) -> TracesData: ...


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _jaeger_attributes(params: TraceSearchParams) -> dict[str, str]:
    attributes: dict[str, str] = {}
    if params.source is not None:
        attributes[semconv.AIOPS_CHANNEL] = params.source
    if params.prompt_key is not None:
        attributes[semconv.AIOPS_PROMPT_KEY] = params.prompt_key
    if params.prompt_version is not None:
        attributes[semconv.AIOPS_PROMPT_VERSION] = str(params.prompt_version)
    if params.config_version is not None:
        attributes[semconv.AIOPS_CONFIG_VERSION] = str(params.config_version)
    if params.knowledge_revision is not None:
        attributes[semconv.AIOPS_KNOWLEDGE_REVISION] = str(params.knowledge_revision)
    return attributes


def _matches(summary: TraceSummary, params: TraceSearchParams) -> bool:
    prompt = summary.prompt
    return all(
        (
            params.outcome is None or summary.outcome == params.outcome,
            params.source is None or summary.source == params.source,
            params.prompt_key is None or (prompt is not None and prompt.key == params.prompt_key),
            params.prompt_version is None
            or (prompt is not None and prompt.version == params.prompt_version),
            params.config_version is None or summary.configuration_version == params.config_version,
            params.knowledge_revision is None
            or summary.knowledge_revision == params.knowledge_revision,
            params.min_duration_ms is None or summary.duration_ms >= params.min_duration_ms,
            params.max_duration_ms is None or summary.duration_ms <= params.max_duration_ms,
        )
    )


class TraceExplorer:
    def __init__(
        self,
        client: TraceStore,
        service_name: str,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._client = client
        self._service_name = service_name
        self._clock = clock

    async def get(self, trace_id: str) -> TraceDetail:
        data = await self._client.get_trace(trace_id)
        trace = group_traces(data).get(trace_id) if data is not None else None
        if trace is None:
            raise TraceNotFoundError("the trace store has no spans for this trace")
        return describe(trace, now=self._clock())

    async def search(self, params: TraceSearchParams) -> TraceSearchResult:
        end = params.end or self._clock()
        start = params.start or end - DEFAULT_SEARCH_WINDOW
        if start >= end or end - start > MAX_SEARCH_WINDOW:
            raise InvalidTraceSearchError("the defaulted time range is empty or too wide")
        scanning = params.outcome is not None or (
            params.min_duration_ms is not None or params.max_duration_ms is not None
        )
        depth = SCAN_DEPTH if scanning else params.limit
        data = await self._client.find_traces(
            TraceSearch(
                service=self._service_name,
                operation=semconv.EXECUTE_SPAN,
                start=start,
                end=end,
                depth=depth,
                attributes=_jaeger_attributes(params),
                min_duration=_milliseconds(params.min_duration_ms),
                max_duration=_milliseconds(params.max_duration_ms),
            )
        )
        summaries = sorted(
            (summarize(trace) for trace in group_traces(data).values()),
            key=lambda summary: summary.started_at,
            reverse=True,
        )
        matching = [summary for summary in summaries if _matches(summary, params)]
        return TraceSearchResult(
            window_start=start,
            window_end=end,
            items=matching[: params.limit],
            examined=len(summaries),
            limited=len(summaries) >= depth or len(matching) > params.limit,
        )


def _milliseconds(value: int | None) -> timedelta | None:
    return timedelta(milliseconds=value) if value is not None else None
