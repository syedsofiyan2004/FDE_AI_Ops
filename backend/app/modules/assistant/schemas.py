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


class AssistantMessageResponse(BaseModel):
    reply: str
    prompt: PromptReference
    model: str
    finish_reason: str | None
    usage: TokenUsage
    latency_ms: int
    trace_id: str
