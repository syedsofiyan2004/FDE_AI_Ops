"""Jaeger API v3 client. This module is the only code that calls Jaeger's query API.

Query parameter names are the canonical camelCase names of Jaeger 2.23.0 (`query.serviceName`,
`query.startTimeMin`, `query.searchDepth`, `query.attributes` as a JSON object of strings, and so
on), checked against `query_parser.go` and a live server. Jaeger requires the service name and both
time bounds, and refuses a search depth above 10,000.

Upstream bodies and error messages are never copied into exceptions (ADR-021).
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import httpx
from pydantic import ValidationError

from app.core.errors import AppError
from app.modules.trace_query.contracts import GatewayError, TracesData, TracesResponse

MAX_RESPONSE_BYTES = 32 * 1024 * 1024
TRACES_PATH = "/api/v3/traces"


class TraceStoreUnavailableError(AppError):
    status_code = 503
    code = "trace_store_unavailable"
    public_message = (
        "Trace data is unavailable because the trace store cannot be reached. "
        "No trace data is shown."
    )


class TraceStoreContractError(AppError):
    status_code = 502
    code = "trace_store_invalid_response"
    public_message = "The trace store returned an unexpected response. No trace data is shown."


@dataclass(frozen=True, slots=True)
class TraceSearch:
    service: str
    operation: str
    start: datetime
    end: datetime
    depth: int
    attributes: Mapping[str, str] = field(default_factory=dict)
    min_duration: timedelta | None = None
    max_duration: timedelta | None = None


def _rfc3339(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _go_duration(value: timedelta) -> str:
    return f"{round(value.total_seconds() * 1_000_000)}us"


def search_parameters(search: TraceSearch) -> dict[str, str]:
    params = {
        "query.serviceName": search.service,
        "query.operationName": search.operation,
        "query.startTimeMin": _rfc3339(search.start),
        "query.startTimeMax": _rfc3339(search.end),
        "query.searchDepth": str(search.depth),
    }
    if search.attributes:
        params["query.attributes"] = json.dumps(
            dict(search.attributes), sort_keys=True, separators=(",", ":")
        )
    if search.min_duration is not None:
        params["query.durationMin"] = _go_duration(search.min_duration)
    if search.max_duration is not None:
        params["query.durationMax"] = _go_duration(search.max_duration)
    return params


class JaegerQueryClient:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    async def get_trace(self, trace_id: str) -> TracesData | None:
        """Return the stored trace, or None when Jaeger has no spans for it."""
        return await self._traces(f"{TRACES_PATH}/{trace_id}", {})

    async def find_traces(self, search: TraceSearch) -> TracesData:
        return await self._traces(TRACES_PATH, search_parameters(search)) or TracesData()

    async def _traces(self, path: str, params: dict[str, str]) -> TracesData | None:
        try:
            async with self._http.stream("GET", path, params=params) as response:
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > MAX_RESPONSE_BYTES:
                        raise TraceStoreContractError("trace store response exceeded the limit")
                status = response.status_code
        except httpx.HTTPError as exc:
            raise TraceStoreUnavailableError(
                f"trace store request failed: {type(exc).__name__}"
            ) from None
        if status == httpx.codes.OK:
            try:
                return TracesResponse.model_validate_json(body).result
            except ValidationError:
                raise TraceStoreContractError("trace response failed validation") from None
        if status == httpx.codes.NOT_FOUND:
            try:
                error = GatewayError.model_validate_json(body).error
            except ValidationError:
                raise TraceStoreContractError("404 without the gateway error contract") from None
            if error.http_code == httpx.codes.NOT_FOUND:
                return None
        if status >= httpx.codes.INTERNAL_SERVER_ERROR and status != httpx.codes.NOT_IMPLEMENTED:
            raise TraceStoreUnavailableError(f"trace store failed: HTTP {status}")
        raise TraceStoreContractError(f"trace store refused the query: HTTP {status}")
