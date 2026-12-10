"""Trace Explorer request and response models. Responses never expose Jaeger's OTLP format."""

from datetime import datetime, timedelta
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator

# Jaeger keeps spans for 168 hours (infra/jaeger/config.yaml), so a wider search finds nothing more.
MAX_SEARCH_WINDOW = timedelta(hours=168)
DEFAULT_SEARCH_WINDOW = timedelta(hours=1)
MAX_RESULTS = 50
PROMPT_KEY_PATTERN = r"^[a-z0-9][a-z0-9-]*[a-z0-9]$"

Source = Literal["employee_assistant", "admin_playground"]
Outcome = Literal["succeeded", "failed", "unknown"]
SpanStatus = Literal["unset", "ok", "error"]
SpanKind = Literal["unspecified", "internal", "server", "client", "producer", "consumer"]
SpanCategory = Literal[
    "http_request",
    "execution",
    "prompt_lookup",
    "database",
    "model_call",
    "model_check",
    "model_generation",
    "http_client",
    "internal",
]
VersionNumber = Annotated[int, Field(ge=1, le=2_147_483_647)]
DurationMs = Annotated[int, Field(ge=0, le=3_600_000)]
PromptKey = Annotated[str, StringConstraints(pattern=PROMPT_KEY_PATTERN, max_length=100)]
AttributeValue = str | int | float | bool | list[str | int | float | bool]


class TraceSearchParams(BaseModel):
    """Query string of `GET /api/v1/admin/traces`. Unknown parameters are rejected."""

    model_config = ConfigDict(extra="forbid")

    start: AwareDatetime | None = None
    end: AwareDatetime | None = None
    outcome: Outcome | None = None
    source: Source | None = None
    min_duration_ms: DurationMs | None = None
    max_duration_ms: DurationMs | None = None
    prompt_key: PromptKey | None = None
    prompt_version: VersionNumber | None = None
    config_version: VersionNumber | None = None
    limit: int = Field(default=20, ge=1, le=MAX_RESULTS)

    @model_validator(mode="after")
    def _bounded(self) -> Self:
        if self.start is not None and self.end is not None:
            if self.start >= self.end:
                raise ValueError("The start of the time range must be before the end.")
            if self.end - self.start > MAX_SEARCH_WINDOW:
                raise ValueError("The time range can be at most 7 days.")
        if (
            self.min_duration_ms is not None
            and self.max_duration_ms is not None
            and self.min_duration_ms > self.max_duration_ms
        ):
            raise ValueError("The minimum duration cannot exceed the maximum duration.")
        return self


class PromptReference(BaseModel):
    key: str
    version: int | None
    version_id: str | None = None


class TraceSummary(BaseModel):
    trace_id: str
    started_at: datetime
    duration_ms: float
    source: Source | None
    outcome: Outcome
    error_code: str | None
    http_status: int | None
    prompt: PromptReference | None
    configuration_version: int | None
    model: str | None
    span_count: int
    complete: bool


class TraceSearchResult(BaseModel):
    window_start: datetime
    window_end: datetime
    items: list[TraceSummary]
    examined: int
    limited: bool


class SpanAttribute(BaseModel):
    key: str
    value: AttributeValue


class SpanView(BaseModel):
    span_id: str
    parent_span_id: str | None
    depth: int
    name: str
    category: SpanCategory
    kind: SpanKind
    start_offset_ms: float
    duration_ms: float
    self_time_ms: float
    status: SpanStatus
    error_code: str | None
    orphan: bool
    attributes: list[SpanAttribute]


class ExecutionConfiguration(BaseModel):
    version: int | None
    version_id: str | None
    model: str | None
    temperature: float | None
    max_output_tokens: int | None
    timeout_seconds: float | None
    keep_alive: str | None
    provider: Literal["ollama", "bedrock"] | None = None


class ExecutionResponse(BaseModel):
    model: str | None
    finish_reason: str | None
    input_tokens: int | None
    output_tokens: int | None


class ExecutionTimings(BaseModel):
    total_ms: float
    model_call_ms: float | None
    model_load_ms: float | None
    prompt_evaluation_ms: float | None
    generation_ms: float | None
    engine_overhead_ms: float | None


class ExecutionDetail(BaseModel):
    prompt: PromptReference | None
    configuration: ExecutionConfiguration
    response: ExecutionResponse
    timings: ExecutionTimings
    history_messages: int | None


class Finding(BaseModel):
    kind: Literal[
        "failure", "recovered", "bottleneck", "cold_start", "incomplete", "not_an_execution"
    ]
    span_id: str | None = None
    error_code: str | None = None
    duration_ms: float | None = None
    share: float | None = None
    count: int | None = None
    recent: bool | None = None


class ServiceInfo(BaseModel):
    name: str | None
    version: str | None
    environment: str | None


class TraceDetail(BaseModel):
    summary: TraceSummary
    service: ServiceInfo
    execution: ExecutionDetail | None
    spans: list[SpanView]
    findings: list[Finding]
    truncated: bool
