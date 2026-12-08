"""Jaeger 2.23.0 API v3 response contracts (ADR-006).

Verified against `cmd/jaeger/internal/extension/jaegerquery/internal/apiv3` in the v2.23.0 source
and against live responses:

- `GET /api/v3/traces/{trace_id}` and `GET /api/v3/traces` return OTLP JSON wrapped as
  `{"result": {"resourceSpans": [...]}}`. IDs are lowercase hex, 64-bit integers and timestamps are
  decimal strings, and enums (span kind, status code) are integers.
- When nothing matches, both routes answer HTTP 404 with `{"error": {"httpCode": 404, ...}}`.

Unknown fields are ignored; missing or mistyped required fields fail validation.
"""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints
from pydantic.alias_generators import to_camel

SPAN_KIND_NAMES = {
    "SPAN_KIND_UNSPECIFIED": 0,
    "SPAN_KIND_INTERNAL": 1,
    "SPAN_KIND_SERVER": 2,
    "SPAN_KIND_CLIENT": 3,
    "SPAN_KIND_PRODUCER": 4,
    "SPAN_KIND_CONSUMER": 5,
}
STATUS_CODE_NAMES = {"STATUS_CODE_UNSET": 0, "STATUS_CODE_OK": 1, "STATUS_CODE_ERROR": 2}


def _enum(names: dict[str, int]) -> BeforeValidator:
    def parse(value: Any) -> Any:
        return names.get(value, value) if isinstance(value, str) else value

    return BeforeValidator(parse)


def _optional_id(value: Any) -> Any:
    return None if value == "" else value


TraceId = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32}$")]
SpanId = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{16}$")]
UnixNano = Annotated[int, Field(ge=0)]


class _Contract(BaseModel):
    model_config = ConfigDict(
        extra="ignore", frozen=True, alias_generator=to_camel, populate_by_name=True
    )


class ArrayValue(_Contract):
    values: list[AnyValue] = []


class AnyValue(_Contract):
    string_value: str | None = None
    bool_value: bool | None = None
    int_value: int | None = None
    double_value: float | None = None
    array_value: ArrayValue | None = None


class KeyValue(_Contract):
    key: str = Field(min_length=1, max_length=256)
    value: AnyValue = AnyValue()


class Status(_Contract):
    code: Annotated[int, _enum(STATUS_CODE_NAMES), Field(ge=0, le=2)] = 0
    message: str = ""


class Span(_Contract):
    trace_id: TraceId
    span_id: SpanId
    parent_span_id: Annotated[SpanId | None, BeforeValidator(_optional_id)] = None
    name: str
    kind: Annotated[int, _enum(SPAN_KIND_NAMES), Field(ge=0, le=5)] = 0
    start_time_unix_nano: UnixNano
    end_time_unix_nano: UnixNano
    attributes: list[KeyValue] = []
    status: Status = Status()


class Resource(_Contract):
    attributes: list[KeyValue] = []


class ScopeSpans(_Contract):
    spans: list[Span] = []


class ResourceSpans(_Contract):
    resource: Resource = Resource()
    scope_spans: list[ScopeSpans] = []


class TracesData(_Contract):
    resource_spans: list[ResourceSpans] = []


class TracesResponse(_Contract):
    result: TracesData


class GatewayErrorDetails(_Contract):
    http_code: int
    message: str = ""


class GatewayError(_Contract):
    error: GatewayErrorDetails


ArrayValue.model_rebuild()
