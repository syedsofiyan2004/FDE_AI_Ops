"""Typed text-only wire contract for the Bedrock Converse API."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

from app.core.errors import LLMContractError
from app.modules.ai_engine.types import ChatMessage

ModelIdentifier = Annotated[
    str, StringConstraints(min_length=1, max_length=2048, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]*$")
]
FailureCategory = Literal[
    "authentication",
    "access_denied",
    "target_not_found",
    "invalid_request",
    "throttled",
    "timeout",
    "service_failure",
]

_FAILURE_CATEGORIES: dict[str, FailureCategory] = {
    "ExpiredTokenException": "authentication",
    "InvalidClientTokenId": "authentication",
    "InvalidSignatureException": "authentication",
    "UnrecognizedClientException": "authentication",
    "AccessDeniedException": "access_denied",
    "ResourceNotFoundException": "target_not_found",
    "ValidationException": "invalid_request",
    "ThrottlingException": "throttled",
    "ModelTimeoutException": "timeout",
}
_STOP_REASONS = frozenset(
    {
        "end_turn",
        "max_tokens",
        "stop_sequence",
        "guardrail_intervened",
        "content_filtered",
        "model_context_window_exceeded",
    }
)
_UNSUPPORTED_STOP_REASONS = frozenset({"tool_use", "malformed_model_output", "malformed_tool_use"})


class _WireModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, hide_input_in_errors=True)


class _ResponseMetadata(_WireModel):
    # Strip SDK metadata and non-contract fields from every enclosing response object.
    model_config = ConfigDict(extra="ignore")


class _TextBlock(_WireModel):
    text: str = Field(repr=False, min_length=1)


class _ConversationTurn(_WireModel):
    role: Literal["user", "assistant"]
    content: list[_TextBlock] = Field(min_length=1)


class _InferenceConfig(_WireModel):
    max_tokens: int = Field(serialization_alias="maxTokens", ge=1, le=4096)
    temperature: float | None = Field(default=None, ge=0, le=1, allow_inf_nan=False)


class _DisabledThinking(_WireModel):
    type: Literal["disabled"] = "disabled"


class _ClaudeOptions(_WireModel):
    thinking: _DisabledThinking = Field(default_factory=_DisabledThinking)


class ConverseRequest(_WireModel):
    """Supported text-only SDK arguments. This model does not authorize the identifier."""

    model_id: ModelIdentifier = Field(serialization_alias="modelId")
    system: list[_TextBlock] = Field(min_length=1, max_length=1)
    messages: list[_ConversationTurn] = Field(min_length=1)
    inference_config: _InferenceConfig = Field(serialization_alias="inferenceConfig")
    claude_options: _ClaudeOptions | None = Field(
        default=None, serialization_alias="additionalModelRequestFields"
    )

    def sdk_arguments(self) -> dict[str, object]:
        return self.model_dump(mode="json", by_alias=True, exclude_none=True)


class _ReasoningBlock(_WireModel):
    # Reasoning is discarded unread: never rendered, verified, logged or recorded.
    model_config = ConfigDict(extra="ignore", frozen=True, hide_input_in_errors=True)

    reasoning_content: dict[str, object] = Field(alias="reasoningContent", repr=False)


class _AssistantMessage(_WireModel):
    role: Literal["assistant"]
    # Only text blocks form the answer. Tool blocks or any other content fail validation.
    content: list[_TextBlock | _ReasoningBlock] = Field(min_length=1)


class _Output(_WireModel):
    message: _AssistantMessage


class _Usage(_ResponseMetadata):
    input_tokens: int = Field(validation_alias="inputTokens", ge=0)
    output_tokens: int = Field(validation_alias="outputTokens", ge=0)


class _Metrics(_ResponseMetadata):
    latency_ms: int = Field(validation_alias="latencyMs", ge=0)


class _ConverseResponse(_ResponseMetadata):
    output: _Output
    usage: _Usage
    metrics: _Metrics
    stop_reason: str = Field(validation_alias="stopReason", repr=False)


@dataclass(frozen=True, slots=True)
class ConverseResult:
    """Selected response fields. The standard Converse body has no reported model ID."""

    text: str = field(repr=False)
    input_tokens: int
    output_tokens: int
    service_latency_ms: int
    stop_reason: str | None


def build_converse_request(
    *,
    model_id: str,
    messages: Sequence[ChatMessage],
    max_output_tokens: int,
    temperature: float | None,
    disable_thinking: bool = False,
) -> ConverseRequest:
    """Translate the existing engine's system-plus-conversation shape to SDK arguments."""
    if len(messages) < 2 or messages[0].role != "system" or messages[-1].role != "user":
        raise LLMContractError("invalid Bedrock Converse message sequence")

    turns: list[_ConversationTurn] = []
    try:
        for message in messages[1:]:
            if message.role == "system":
                raise LLMContractError("invalid Bedrock Converse message sequence")
            turns.append(
                _ConversationTurn(role=message.role, content=[_TextBlock(text=message.content)])
            )
        return ConverseRequest(
            model_id=model_id,
            system=[_TextBlock(text=messages[0].content)],
            messages=turns,
            inference_config=_InferenceConfig(
                max_tokens=max_output_tokens, temperature=temperature
            ),
            claude_options=_ClaudeOptions() if disable_thinking else None,
        )
    except ValidationError:
        raise LLMContractError("invalid Bedrock Converse arguments") from None


def parse_converse_response(raw: object) -> ConverseResult:
    """Decode a text response without retaining SDK metadata or unrecognized stop reasons."""
    try:
        body = _ConverseResponse.model_validate(raw)
    except ValidationError:
        raise LLMContractError("Bedrock Converse response failed contract validation") from None

    if body.stop_reason in _UNSUPPORTED_STOP_REASONS:
        raise LLMContractError("Bedrock Converse returned an unsupported output")
    text = "".join(
        block.text for block in body.output.message.content if isinstance(block, _TextBlock)
    )
    if not text.strip():
        raise LLMContractError("Bedrock Converse returned empty text")
    return ConverseResult(
        text=text,
        input_tokens=body.usage.input_tokens,
        output_tokens=body.usage.output_tokens,
        service_latency_ms=body.metrics.latency_ms,
        stop_reason=body.stop_reason if body.stop_reason in _STOP_REASONS else None,
    )


def converse_failure_category(code: object) -> FailureCategory:
    """Classify an SDK error code without returning any raw provider text."""
    if isinstance(code, str):
        return _FAILURE_CATEGORIES.get(code, "service_failure")
    return "service_failure"
