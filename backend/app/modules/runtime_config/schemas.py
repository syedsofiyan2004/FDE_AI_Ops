from datetime import datetime
from typing import Annotated, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.core.config import MODEL_NAME_PATTERN
from app.modules.ai_engine.policy import (
    BEDROCK_MAX_OUTPUT_TOKENS,
    BEDROCK_MAX_TIMEOUT_SECONDS,
    bedrock_uses_temperature,
)
from app.modules.ai_engine.types import (
    ModelSettings,
    Provider,
    RetrievalMode,
    RetrievalSettings,
)

# Ollama interprets bare numbers as seconds and negative durations as indefinite.
KEEP_ALIVE_PATTERN = r"^-?[0-9]{1,9}[smh]?$"
# Ollama's Go duration is a signed 64-bit count of nanoseconds.
MAX_KEEP_ALIVE_SECONDS = (2**63 - 1) // 1_000_000_000
SECONDS_PER_UNIT = {"s": 1, "m": 60, "h": 3600}
ChangeNote = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=1000, pattern=r"^[^\x00]*$"),
]


class RetrievalValues(BaseModel):
    """Retrieval and grounding settings (ADR-036). Older revisions decode with these defaults."""

    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    mode: RetrievalMode = "hybrid"
    top_k: int = Field(default=4, strict=True, ge=1, le=8)
    candidates: int = Field(default=20, strict=True, ge=5, le=50)
    min_similarity: float = Field(default=0.55, strict=True, ge=0, le=1, allow_inf_nan=False)
    min_support: float = Field(default=0.6, strict=True, ge=0, le=1, allow_inf_nan=False)
    max_context_chars: int = Field(default=8000, strict=True, ge=500, le=60_000)

    def to_settings(self) -> RetrievalSettings:
        return RetrievalSettings(**self.model_dump())


class RuntimeValues(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    model: Annotated[str, StringConstraints(pattern=MODEL_NAME_PATTERN)]
    provider: Provider = "ollama"
    temperature: float | None = Field(strict=True, ge=0, le=2, allow_inf_nan=False)
    max_output_tokens: int = Field(strict=True, ge=1, le=4096)
    timeout_seconds: float = Field(strict=True, ge=1, le=600, allow_inf_nan=False)
    keep_alive: Annotated[str, StringConstraints(pattern=KEEP_ALIVE_PATTERN)] | None = None
    # Sent to Ollama only when set, so earlier revisions keep their exact request (ADR-039).
    context_window: int | None = Field(default=None, strict=True, ge=2048, le=32768)
    seed: int | None = Field(default=None, strict=True, ge=0, le=2_147_483_647)
    retrieval: RetrievalValues = Field(default_factory=RetrievalValues)

    @classmethod
    def from_model_settings(cls, settings: ModelSettings) -> "RuntimeValues":
        retrieval = settings.retrieval
        return cls(
            model=settings.model,
            temperature=settings.temperature,
            max_output_tokens=settings.max_output_tokens,
            timeout_seconds=settings.timeout_seconds,
            keep_alive=settings.keep_alive,
            provider=settings.provider,
            context_window=settings.context_window,
            seed=settings.seed,
            retrieval=RetrievalValues(
                mode=retrieval.mode,
                top_k=retrieval.top_k,
                candidates=retrieval.candidates,
                min_similarity=retrieval.min_similarity,
                min_support=retrieval.min_support,
                max_context_chars=retrieval.max_context_chars,
            ),
        )

    @field_validator("keep_alive")
    @classmethod
    def _keep_alive_fits_ollama_duration(cls, value: str | None) -> str | None:
        if value is None:
            return value
        unit = value[-1]
        seconds = (
            int(value[:-1]) * SECONDS_PER_UNIT[unit] if unit in SECONDS_PER_UNIT else int(value)
        )
        if seconds > MAX_KEEP_ALIVE_SECONDS:
            raise ValueError("Keep-alive duration is too large.")
        return value

    @model_validator(mode="after")
    def _provider_limits(self) -> Self:
        if self.provider == "ollama" and (self.keep_alive is None or self.temperature is None):
            raise ValueError("Ollama requires keep-alive and temperature.")
        if self.provider == "bedrock" and (
            self.keep_alive is not None
            or self.context_window is not None
            or self.seed is not None
            or (self.temperature is not None) != bedrock_uses_temperature(self.model)
            or (self.temperature is not None and self.temperature > 1)
            or self.max_output_tokens > BEDROCK_MAX_OUTPUT_TOKENS
            or self.timeout_seconds > BEDROCK_MAX_TIMEOUT_SECONDS
        ):
            raise ValueError("Settings are outside the Bedrock trial limits.")
        return self


class UpdateRuntimeConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    settings: RuntimeValues
    change_note: ChangeNote
    expected_version: int = Field(strict=True, ge=1, le=2_147_483_647)


class RestoreRuntimeConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    change_note: ChangeNote
    expected_version: int = Field(strict=True, ge=1, le=2_147_483_647)


class RuntimeVersion(BaseModel):
    id: UUID
    version: int
    is_active: bool
    settings: RuntimeValues
    change_note: str
    created_by: UUID | None
    created_at: datetime
    restored_from_version: int | None


class BedrockModelOption(BaseModel):
    id: str
    label: str
    routing: str
    temperature_supported: bool
    # Knowledge bases whose excerpts this target may receive; empty means knowledge-bound
    # prompts are refused on this target (ADR-041).
    knowledge_bases: list[str] = Field(default_factory=list)


class BedrockOption(BaseModel):
    model: str
    models: list[BedrockModelOption]
    region: str
    max_output_tokens: int
    max_timeout_seconds: int


class LocalModels(BaseModel):
    models: list[str]
    ollama_available: bool = True
    bedrock: BedrockOption | None = None
