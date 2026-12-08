import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Protocol

from opentelemetry import trace
from opentelemetry.trace import Span, SpanKind, TracerProvider

from app.core import semconv
from app.core.errors import AppError
from app.core.telemetry import format_trace_id, mark_span_error
from app.modules.ai_engine.types import (
    ChatBackend,
    ChatCompletion,
    ChatMessage,
    ExecutionRequest,
    ExecutionResult,
    ModelSettings,
)
from app.modules.prompts.resolver import ActivePrompt


class ActivePromptSource(Protocol):
    async def resolve_active(self, key: str) -> ActivePrompt: ...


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
        prompts: ActivePromptSource,
        backend: ChatBackend,
        model_settings: ModelSettings,
        tracer_provider: TracerProvider | None = None,
    ) -> None:
        self._prompts = prompts
        self._backend = backend
        self._model_settings = model_settings
        self._tracer = trace.get_tracer("aiops_hub.ai_engine", tracer_provider=tracer_provider)

    async def execute(self, request: ExecutionRequest) -> ExecutionResult:
        with (
            self._tracer.start_as_current_span(
                "ai_engine.execute",
                attributes={
                    semconv.AIOPS_CHANNEL: request.channel,
                    semconv.AIOPS_PROMPT_KEY: request.prompt_key,
                    semconv.AIOPS_HISTORY_MESSAGES: len(request.history),
                    semconv.GEN_AI_REQUEST_MODEL: self._model_settings.model,
                },
                record_exception=False,
                set_status_on_exception=False,
            ) as span,
            _span_errors(span),
        ):
            started = time.perf_counter()
            prompt = await self._prompts.resolve_active(request.prompt_key)
            span.set_attributes(
                {
                    semconv.AIOPS_PROMPT_VERSION: prompt.version,
                    semconv.AIOPS_PROMPT_VERSION_ID: str(prompt.version_id),
                }
            )
            completion = await self._invoke_model(prompt, request)
            latency_ms = round((time.perf_counter() - started) * 1000)
            return ExecutionResult(
                output_text=completion.text,
                prompt_key=prompt.key,
                prompt_version=prompt.version,
                model=completion.response_model,
                finish_reason=completion.finish_reason,
                input_tokens=completion.input_tokens,
                output_tokens=completion.output_tokens,
                latency_ms=latency_ms,
                trace_id=format_trace_id(span.get_span_context().trace_id),
            )

    async def _invoke_model(
        self, prompt: ActivePrompt, request: ExecutionRequest
    ) -> ChatCompletion:
        settings = self._model_settings
        conversation = [*request.history, ChatMessage(role="user", content=request.user_message)]
        messages = [ChatMessage(role="system", content=prompt.system_prompt), *conversation]

        with (
            self._tracer.start_as_current_span(
                f"{semconv.OPERATION_CHAT} {settings.model}",
                kind=SpanKind.CLIENT,
                attributes={
                    semconv.GEN_AI_OPERATION_NAME: semconv.OPERATION_CHAT,
                    semconv.GEN_AI_PROVIDER_NAME: self._backend.provider_name,
                    semconv.GEN_AI_REQUEST_MODEL: settings.model,
                    semconv.GEN_AI_REQUEST_TEMPERATURE: settings.temperature,
                    semconv.GEN_AI_REQUEST_MAX_TOKENS: settings.max_output_tokens,
                    semconv.SERVER_ADDRESS: self._backend.server_address,
                    semconv.SERVER_PORT: self._backend.server_port,
                    semconv.AIOPS_PROMPT_KEY: prompt.key,
                    semconv.AIOPS_PROMPT_VERSION: prompt.version,
                },
                record_exception=False,
                set_status_on_exception=False,
            ) as span,
            _span_errors(span),
        ):
            completion = await self._backend.chat(
                model=settings.model,
                messages=messages,
                temperature=settings.temperature,
                max_output_tokens=settings.max_output_tokens,
            )
            span.set_attribute(semconv.GEN_AI_RESPONSE_MODEL, completion.response_model)
            if completion.finish_reason is not None:
                span.set_attribute(
                    semconv.GEN_AI_RESPONSE_FINISH_REASONS, [completion.finish_reason]
                )
            if completion.input_tokens is not None:
                span.set_attribute(semconv.GEN_AI_USAGE_INPUT_TOKENS, completion.input_tokens)
            if completion.output_tokens is not None:
                span.set_attribute(semconv.GEN_AI_USAGE_OUTPUT_TOKENS, completion.output_tokens)
            span.set_attributes(completion.provider_attributes)
            return completion
