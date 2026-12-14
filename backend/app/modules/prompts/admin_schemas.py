from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.modules.prompts.models import PROMPT_KEY_PATTERN, PromptVersionStatus

PromptKey = Annotated[str, StringConstraints(pattern=PROMPT_KEY_PATTERN, max_length=100)]
Note = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=1000, pattern=r"^[^\x00]*$")
]


class CreatePrompt(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: PromptKey
    name: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=200, pattern=r"^[^\x00]*$"
        ),
    ]
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=1000, pattern=r"^[^\x00]*$")
    ] = ""


class KnowledgeBindingInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    base_key: Annotated[str, StringConstraints(pattern=PROMPT_KEY_PATTERN, max_length=100)]
    strategy: Literal["full_context", "retrieval"]


class CreateVersion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    system_prompt: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=12000, pattern=r"^[^\x00]*$"
        ),
    ]
    change_note: Note = ""
    source_version: Annotated[int, Field(strict=True, ge=1, le=2_147_483_647)] | None = None
    knowledge: KnowledgeBindingInput | None = None


class PublishVersion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    change_note: Annotated[Note, StringConstraints(min_length=1)]
    expected_active_id: UUID | None


class PromptSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    key: str
    name: str
    description: str
    active_version: int | None
    latest_version: int | None
    updated_at: datetime


class KnowledgeBindingView(BaseModel):
    base_id: UUID
    base_key: str | None
    strategy: Literal["full_context", "retrieval"]


class VersionDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    version: int
    status: PromptVersionStatus
    system_prompt: str
    change_note: str
    created_by: str
    created_at: datetime
    activated_at: datetime | None
    knowledge: KnowledgeBindingView | None = None
