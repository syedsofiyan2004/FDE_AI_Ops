from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Literal, Protocol
from uuid import UUID

from opentelemetry.util.types import AttributeValue

ChatRole = Literal["system", "user", "assistant"]
Channel = Literal["employee_assistant", "admin_playground"]
Provider = Literal["ollama", "bedrock"]


@dataclass(frozen=True, slots=True)
class ChatMessage:
    role: ChatRole
    content: str


@dataclass(frozen=True, slots=True)
class ChatCompletion:
    text: str
    response_model: str | None
    finish_reason: str | None
    input_tokens: int | None
    output_tokens: int | None
    provider_attributes: Mapping[str, AttributeValue] = field(default_factory=dict)


class ChatBackend(Protocol):
    """A model provider the engine can call. Implementations raise `LLM*Error` on failure."""

    @property
    def provider_name(self) -> str: ...

    @property
    def server_address(self) -> str: ...

    @property
    def server_port(self) -> int: ...

    async def chat(
        self,
        *,
        settings: ModelSettings,
        messages: Sequence[ChatMessage],
    ) -> ChatCompletion: ...


@dataclass(frozen=True, slots=True)
class ModelSettings:
    model: str
    temperature: float | None
    max_output_tokens: int
    timeout_seconds: float
    keep_alive: str | None
    version: int
    version_id: UUID | None = None
    provider: Provider = "ollama"


@dataclass(frozen=True, slots=True)
class ExecutionRequest:
    prompt_key: str
    user_message: str
    channel: Channel
    history: Sequence[ChatMessage] = ()
    prompt_version: int | None = None


@dataclass(frozen=True, slots=True)
class ExecutionResult:
    output_text: str
    prompt_key: str
    prompt_version: int
    configuration: ModelSettings
    model: str
    finish_reason: str | None
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: int
    trace_id: str
