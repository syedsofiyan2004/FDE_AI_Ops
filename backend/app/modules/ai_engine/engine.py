import math
import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Protocol

from opentelemetry import trace
from opentelemetry.trace import Span, SpanKind, TracerProvider
from opentelemetry.util.types import AttributeValue

from app.core import semconv
from app.core.errors import AppError, ModelNotPermittedError
from app.core.telemetry import format_trace_id, mark_span_error
from app.modules.ai_engine.policy import SYSTEM_GUIDANCE
from app.modules.ai_engine.types import (
    ChatBackend,
    ChatCompletion,
    ChatMessage,
    ExecutionRequest,
    ExecutionResult,
    ModelSettings,
)
from app.modules.prompts.resolver import ResolvedPrompt


class PromptSource(Protocol):
    async def resolve_active(self, key: str) -> ResolvedPrompt: ...

    async def resolve_version(self, key: str, version: int) -> ResolvedPrompt: ...


class ModelSettingsSource(Protocol):
    async def resolve_model_settings(self) -> ModelSettings: ...


@contextmanager
def _span_errors(span: Span) -> Iterator[None]:
    """Record failures as a stable `error.type` code instead of an exception event."""
    try:
        yield
    except AppError as exc:
        mark_span_error(span, exc.code)
        raise
    except Exception:
        mark_span_error(span, AppError.code)
        raise


class ExecutionEngine:
    """The single AI execution path shared by the employee assistant and the admin portal.

    It resolves the active prompt version, calls the model backend and records OpenTelemetry
    spans for both steps. Message content is never attached to spans (ADR-007).
    """

    def __init__(
        self,
        *,
        prompts: PromptSource,
        backend: ChatBackend,
        configuration: ModelSettingsSource,
        tracer_provider: TracerProvider | None = None,
        bedrock: ChatBackend | None = None,
    ) -> None:
        self._prompts = prompts
        self._backend = backend
        self._bedrock = bedrock
        self._configuration = configuration
        self._tracer = trace.get_tracer("aiops_hub.ai_engine", tracer_provider=tracer_provider)

    async def execute(self, request: ExecutionRequest) -> ExecutionResult:
        with (
            self._tracer.start_as_current_span(
                semconv.EXECUTE_SPAN,
                attributes={
                    semconv.AIOPS_CHANNEL: request.channel,
                    semconv.AIOPS_PROMPT_KEY: request.prompt_key,
                    semconv.AIOPS_HISTORY_MESSAGES: len(request.history),
                },
                record_exception=False,
                set_status_on_exception=False,
            ) as span,
            _span_errors(span),
        ):
            started = time.perf_counter()
            prompt = (
                await self._prompts.resolve_active(request.prompt_key)
                if request.prompt_version is None
                else await self._prompts.resolve_version(request.prompt_key, request.prompt_version)
            )
            settings = await self._configuration.resolve_model_settings()
            execution_attributes: dict[str, AttributeValue] = {
                semconv.AIOPS_CHANNEL: request.channel,
                semconv.AIOPS_PROMPT_KEY: prompt.key,
                semconv.AIOPS_PROMPT_VERSION: prompt.version,
                semconv.AIOPS_PROMPT_VERSION_ID: str(prompt.version_id),
                semconv.AIOPS_CONFIG_VERSION: settings.version,
                semconv.AIOPS_CONFIG_TIMEOUT_SECONDS: settings.timeout_seconds,
                semconv.GEN_AI_REQUEST_MODEL: settings.model,
                semconv.GEN_AI_REQUEST_MAX_TOKENS: settings.max_output_tokens,
            }
            if settings.temperature is not None:
                execution_attributes[semconv.GEN_AI_REQUEST_TEMPERATURE] = settings.temperature
            if settings.keep_alive is not None:
                execution_attributes[semconv.AIOPS_CONFIG_KEEP_ALIVE] = settings.keep_alive
            if settings.version_id is not None:
                execution_attributes[semconv.AIOPS_CONFIG_VERSION_ID] = str(settings.version_id)
            span.set_attributes(execution_attributes)
            completion = await self._invoke_model(prompt, request, settings, execution_attributes)
            latency_ms = round((time.perf_counter() - started) * 1000)
            return ExecutionResult(
                output_text=completion.text,
                prompt_key=prompt.key,
                prompt_version=prompt.version,
                configuration=settings,
                model=completion.response_model or settings.model,
                finish_reason=semconv.safe_finish_reason(completion.finish_reason),
                input_tokens=completion.input_tokens,
                output_tokens=completion.output_tokens,
                latency_ms=latency_ms,
                trace_id=format_trace_id(span.get_span_context().trace_id),
            )

    async def _invoke_model(
        self,
        prompt: ResolvedPrompt,
        request: ExecutionRequest,
        settings: ModelSettings,
        execution_attributes: dict[str, AttributeValue],
    ) -> ChatCompletion:
        conversation = [*request.history, ChatMessage(role="user", content=request.user_message)]
        messages = [
            ChatMessage(
                role="system",
                content=f"{SYSTEM_GUIDANCE}\n\nBusiness instructions:\n{prompt.system_prompt}",
            ),
            *conversation,
        ]

        backend = self._backend if settings.provider == "ollama" else self._bedrock
        if backend is None:
            raise ModelNotPermittedError()

        with (
            self._tracer.start_as_current_span(
                f"{semconv.OPERATION_CHAT} {settings.model}",
                kind=SpanKind.CLIENT,
                attributes={
                    semconv.GEN_AI_OPERATION_NAME: semconv.OPERATION_CHAT,
                    semconv.GEN_AI_PROVIDER_NAME: backend.provider_name,
                    semconv.SERVER_ADDRESS: backend.server_address,
                    semconv.SERVER_PORT: backend.server_port,
                    **execution_attributes,
                },
                record_exception=False,
                set_status_on_exception=False,
            ) as span,
            _span_errors(span),
        ):
            completion = await backend.chat(settings=settings, messages=messages)
            if completion.response_model == settings.model:
                span.set_attribute(semconv.GEN_AI_RESPONSE_MODEL, settings.model)
            reason = semconv.safe_finish_reason(completion.finish_reason)
            if reason is not None:
                span.set_attribute(semconv.GEN_AI_RESPONSE_FINISH_REASONS, [reason])
            if completion.input_tokens is not None:
                span.set_attribute(semconv.GEN_AI_USAGE_INPUT_TOKENS, completion.input_tokens)
            if completion.output_tokens is not None:
                span.set_attribute(semconv.GEN_AI_USAGE_OUTPUT_TOKENS, completion.output_tokens)
            span.set_attributes(
                {
                    key: value
                    for key, value in completion.provider_attributes.items()
                    if key in semconv.PROVIDER_TIMING_ATTRIBUTES[settings.provider]
                    and type(value) in (int, float)
                    and isinstance(value, int | float)
                    and 0 <= value <= 1e15
                    and math.isfinite(value)
                }
            )
            return completion
