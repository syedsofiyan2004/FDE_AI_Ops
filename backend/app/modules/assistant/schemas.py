from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

MAX_MESSAGE_CHARS = 2000
MAX_HISTORY_ITEM_CHARS = 4000
MAX_HISTORY_ITEMS = 10

MessageText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_MESSAGE_CHARS)
]
HistoryText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_HISTORY_ITEM_CHARS)
]


class HistoryMessage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    role: Literal["user", "assistant"]
    content: HistoryText


class AssistantMessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    message: MessageText
    history: list[HistoryMessage] = Field(default_factory=list, max_length=MAX_HISTORY_ITEMS)


class PromptReference(BaseModel):
    key: str
    version: int


class TokenUsage(BaseModel):
    input_tokens: int | None
    output_tokens: int | None


GroundingStatusName = Literal[
    "verified", "partially_verified", "unverified", "abstained", "suppressed"
]


class SourceReference(BaseModel):
    """A readable citation for the reference application: no internal identifiers or scores."""

    label: str
    number: int
    document_title: str
    document_version: int
    section: str
    effective_from: date
    excerpt: str


class GroundingSummary(BaseModel):
    status: GroundingStatusName
    knowledge_revision: int
    sources: list[SourceReference]
    related_sections: list[SourceReference]
    unverified_labels: list[str]


class AssistantMessageResponse(BaseModel):
    reply: str
    prompt: PromptReference
    model: str | None
    finish_reason: str | None
    usage: TokenUsage
    latency_ms: int
    trace_id: str
    grounding: GroundingSummary | None = None
