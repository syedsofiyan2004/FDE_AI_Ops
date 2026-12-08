from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.modules.ai_engine.ollama import MODEL_NAME_PATTERN

# Ollama interprets bare numbers as seconds and negative durations as indefinite.
KEEP_ALIVE_PATTERN = r"^-?[0-9]{1,9}[smh]?$"
# Ollama's Go duration is a signed 64-bit count of nanoseconds.
MAX_KEEP_ALIVE_SECONDS = (2**63 - 1) // 1_000_000_000
SECONDS_PER_UNIT = {"s": 1, "m": 60, "h": 3600}
ChangeNote = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=1000, pattern=r"^[^\x00]*$"),
]


class RuntimeValues(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    model: Annotated[str, StringConstraints(pattern=MODEL_NAME_PATTERN)]
    temperature: float = Field(strict=True, ge=0, le=2, allow_inf_nan=False)
    max_output_tokens: int = Field(strict=True, ge=1, le=4096)
    timeout_seconds: float = Field(strict=True, ge=1, le=600, allow_inf_nan=False)
    keep_alive: Annotated[str, StringConstraints(pattern=KEEP_ALIVE_PATTERN)]

    @field_validator("keep_alive")
    @classmethod
    def _keep_alive_fits_ollama_duration(cls, value: str) -> str:
        unit = value[-1]
        seconds = (
            int(value[:-1]) * SECONDS_PER_UNIT[unit] if unit in SECONDS_PER_UNIT else int(value)
        )
        if seconds > MAX_KEEP_ALIVE_SECONDS:
            raise ValueError("Keep-alive duration is too large.")
        return value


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


class LocalModels(BaseModel):
    models: list[str]
