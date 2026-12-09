import pytest
from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.trace import SpanKind, StatusCode

from app.core.errors import LLMUnavailableError, PromptNotConfiguredError
from app.core.telemetry import format_trace_id
from app.modules.ai_engine.engine import ExecutionEngine
from app.modules.ai_engine.ollama import OllamaChatBackend
from app.modules.ai_engine.types import (
    ChatMessage,
    ExecutionRequest,
    ExecutionResult,
)
from tests.support import (
    CONTENT_ATTRIBUTES,
    MODEL,
    PROMPT_KEY,
    FakeConfiguration,
    FakeOllama,
    FakePromptSource,
    active_prompt,
    in_memory_tracing,
    span_named,
    span_text,
)

USER_MARKER = "user-marker-7c2e41"
UPSTREAM_MARKER = "upstream-marker-0a9d55"
CHAT_SPAN = f"chat {MODEL}"


def _request() -> ExecutionRequest:
    return ExecutionRequest(
        prompt_key=PROMPT_KEY,
        user_message=f"My laptop will not boot. {USER_MARKER}",
        channel="employee_assistant",
        history=[
            ChatMessage(role="user", content=f"earlier question {USER_MARKER}"),
            ChatMessage(role="assistant", content="earlier answer"),
        ],
    )


async def _execute(
    prompts: FakePromptSource, fake: FakeOllama
) -> tuple[ExecutionResult | Exception, tuple[ReadableSpan, ...]]:
    provider, exporter = in_memory_tracing()
    async with fake.client() as http:
        engine = ExecutionEngine(
            prompts=prompts,
            backend=OllamaChatBackend(http),
            configuration=FakeConfiguration(),
            tracer_provider=provider,
        )
        try:
            outcome: ExecutionResult | Exception = await engine.execute(_request())
        except Exception as exc:
            outcome = exc
    return outcome, exporter.get_finished_spans()


async def test_successful_execution_produces_the_span_tree_and_result() -> None:
    prompt = active_prompt(version=3)
    result, spans = await _execute(FakePromptSource(prompt), FakeOllama())

    assert isinstance(result, ExecutionResult)
    engine_span = span_named(spans, "ai_engine.execute")
    chat_span = span_named(spans, CHAT_SPAN)
    assert engine_span.parent is None
    assert chat_span.parent is not None
    assert chat_span.parent.span_id == engine_span.context.span_id
    assert chat_span.kind is SpanKind.CLIENT
    assert result.trace_id == format_trace_id(engine_span.context.trace_id)
    assert (result.prompt_key, result.prompt_version, result.model) == (PROMPT_KEY, 3, MODEL)
    assert (result.input_tokens, result.output_tokens) == (421, 77)

    assert dict(engine_span.attributes or {}) == {
        "aiops.channel": "employee_assistant",
        "aiops.prompt.key": PROMPT_KEY,
        "aiops.request.history_messages": 2,
        "gen_ai.request.model": MODEL,
        "aiops.prompt.version": 3,
        "aiops.prompt.version_id": str(prompt.version_id),
        "aiops.config.version": 1,
        "aiops.config.timeout_seconds": 120,
        "aiops.config.keep_alive": "10m",
        "gen_ai.request.temperature": 0.2,
        "gen_ai.request.max_tokens": 512,
    }
    chat_attributes = dict(chat_span.attributes or {})
    assert chat_attributes["gen_ai.operation.name"] == "chat"
    assert chat_attributes["gen_ai.provider.name"] == "ollama"
    assert chat_attributes["gen_ai.request.model"] == MODEL
    assert chat_attributes["gen_ai.request.temperature"] == 0.2
    assert chat_attributes["gen_ai.request.max_tokens"] == 512
    assert chat_attributes["gen_ai.response.model"] == MODEL
    assert chat_attributes["gen_ai.response.finish_reasons"] == ("stop",)
    assert chat_attributes["gen_ai.usage.input_tokens"] == 421
    assert chat_attributes["gen_ai.usage.output_tokens"] == 77
    assert chat_attributes["server.address"] == "localhost"
    assert chat_attributes["server.port"] == 11434
    assert chat_attributes["aiops.prompt.version"] == 3
    assert chat_attributes["ollama.eval_duration_ms"] == 9876.543


async def test_no_span_carries_message_content() -> None:
    _, spans = await _execute(FakePromptSource(), FakeOllama())

    for span in spans:
        assert not set(CONTENT_ATTRIBUTES) & set((span.attributes or {}).keys())
    assert USER_MARKER not in span_text(spans)
    assert "Restart the VPN client." not in span_text(spans)
    assert "synthetic travel and expense" not in span_text(spans)


async def test_missing_active_prompt_marks_the_engine_span_and_skips_the_model() -> None:
    fake = FakeOllama()
    error = PromptNotConfiguredError("no active version")
    outcome, spans = await _execute(FakePromptSource(error=error), fake)

    assert outcome is error
    engine_span = span_named(spans, "ai_engine.execute")
    assert engine_span.status.status_code is StatusCode.ERROR
    assert engine_span.status.description == "prompt_not_configured"
    assert (engine_span.attributes or {})["error.type"] == "prompt_not_configured"
    assert engine_span.events == ()
    assert [span.name for span in spans] == ["ai_engine.execute"]
    assert fake.requests == []


async def test_backend_failure_marks_both_spans_with_the_stable_code_only() -> None:
    fake = FakeOllama(chat_status=500, chat_body=f"crash {UPSTREAM_MARKER}".encode())
    outcome, spans = await _execute(FakePromptSource(), fake)

    assert isinstance(outcome, LLMUnavailableError)
    for name in ("ai_engine.execute", CHAT_SPAN):
        span = span_named(spans, name)
        assert span.status.status_code is StatusCode.ERROR
        assert span.status.description == "ai_backend_unavailable"
        assert (span.attributes or {})["error.type"] == "ai_backend_unavailable"
        assert span.events == ()
    assert UPSTREAM_MARKER not in span_text(spans)
    assert USER_MARKER not in span_text(spans)


async def test_unexpected_exception_is_recorded_as_internal_error_without_its_message() -> None:
    outcome, spans = await _execute(FakePromptSource(error=RuntimeError(USER_MARKER)), FakeOllama())

    assert isinstance(outcome, RuntimeError)
    engine_span = span_named(spans, "ai_engine.execute")
    assert engine_span.status.description == "internal_error"
    assert (engine_span.attributes or {})["error.type"] == "internal_error"
    assert engine_span.events == ()
    assert USER_MARKER not in span_text(spans)


@pytest.mark.parametrize("model", ["kimi-k2.6:cloud", "gpt-oss:120b-cloud"])
async def test_cloud_model_is_refused_with_no_request_to_ollama(model: str) -> None:
    provider, exporter = in_memory_tracing()
    fake = FakeOllama()
    async with fake.client() as http:
        engine = ExecutionEngine(
            prompts=FakePromptSource(),
            backend=OllamaChatBackend(http),
            configuration=FakeConfiguration(model),
            tracer_provider=provider,
        )
        with pytest.raises(Exception, match="cloud-style"):
            await engine.execute(_request())

    assert fake.requests == []
    chat_span = span_named(exporter.get_finished_spans(), f"chat {model}")
    assert (chat_span.attributes or {})["error.type"] == "ai_model_not_permitted"
