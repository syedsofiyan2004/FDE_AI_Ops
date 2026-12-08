from datetime import datetime
from typing import Annotated, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator

FilterKey = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9._]{0,63}$")]
ActorFilter = Annotated[
    str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{2,63}$")
]


class EventQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actor: ActorFilter | None = None
    actor_id: UUID | None = None
    start: AwareDatetime | None = None
    end: AwareDatetime | None = None
    action: FilterKey | None = None
    target_type: FilterKey | None = None
    before_id: UUID | None = None
    limit: int = Field(default=100, ge=1, le=100)

    @model_validator(mode="after")
    def valid_filters(self) -> Self:
        if self.actor is not None and self.actor_id is not None:
            raise ValueError("Choose either an actor username or an actor ID.")
        if self.start is not None and self.end is not None and self.start >= self.end:
            raise ValueError("The start must be before the end.")
        return self


class PromptTarget(BaseModel):
    key: str
    version: int | None


class EventResponse(BaseModel):
    id: UUID
    occurred_at: datetime
    actor_id: UUID | None
    actor_username: str | None
    action: str
    target_type: str
    target_id: UUID | None
    before: dict[str, object] | None
    after: dict[str, object] | None
    change_note: str | None
    trace_id: str | None
    prompt: PromptTarget | None
