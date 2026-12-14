import json
from dataclasses import replace
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr, ValidationError

from app.core import semconv
from app.core.errors import (
    LLMContractError,
    LLMTimeoutError,
    LLMUnavailableError,
    ModelNotPermittedError,
)
from app.modules.ai_engine.bedrock import (
    BEDROCK_HOST,
    BedrockAccessDeniedError,
    BedrockAuthenticationError,
    BedrockChatBackend,
    BedrockThrottledError,
)
from app.modules.ai_engine.engine import ExecutionEngine
from app.modules.ai_engine.ollama import OllamaChatBackend
from app.modules.ai_engine.policy import BEDROCK_MODEL, BEDROCK_SONNET_5, bedrock_targets
from app.modules.ai_engine.types import ChatMessage, ExecutionRequest, ModelSettings
from app.modules.runtime_config.schemas import RuntimeValues
from tests.support import (
    PROMPT_KEY,
    FakeConfiguration,
    FakePromptSource,
    in_memory_tracing,
    span_named,
    span_text,
)

API_KEY = SecretStr("synthetic-test-key")
MESSAGES = (
    ChatMessage(role="system", content="Synthetic travel policy"),
    ChatMessage(role="user", content="Synthetic meal allowance question"),
)
SETTINGS = ModelSettings(
    model=BEDROCK_MODEL,
    provider="bedrock",
    temperature=0.2,
    max_output_tokens=256,
    timeout_seconds=30,
    keep_alive=None,
    version=2,
    version_id=uuid4(),
)


async def test_shared_engine_dispatches_bedrock_without_exporting_content() -> None:
    request_count = 0

    def converse(request: httpx.Request) -> httpx.Response:
        nonlocal request_count
        request_count += 1
        assert request.url.host == BEDROCK_HOST
        assert request.url.path == f"/model/{BEDROCK_MODEL}/converse"
        assert request.headers["Authorization"] == "Bearer synthetic-test-key"
        body = json.loads(request.content)
        assert set(body) == {"system", "messages", "inferenceConfig"}
        assert body["messages"][0]["content"][0]["text"] == MESSAGES[1].content
        assert body["inferenceConfig"] == {"maxTokens": 256, "temperature": 0.2}
        return httpx.Response(
            200,
            json={
                "output": {"message": {"role": "assistant", "content": [{"text": "EUR 60."}]}},
                "usage": {"inputTokens": 40, "outputTokens": 5},
                "metrics": {"latencyMs": 92},
                "stopReason": "end_turn",
            },
        )

    tracing, exporter = in_memory_tracing()
    configuration = FakeConfiguration()
    configuration.settings = SETTINGS
    prompt = FakePromptSource()
    async with httpx.AsyncClient(transport=httpx.MockTransport(converse)) as http:
        engine = ExecutionEngine(
            backend=OllamaChatBackend(http),
            bedrock=BedrockChatBackend(http, API_KEY),
            prompts=prompt,
            configuration=configuration,
            tracer_provider=tracing,
        )
        result = await engine.execute(
            ExecutionRequest(PROMPT_KEY, MESSAGES[1].content, "employee_assistant")
        )
    assert request_count == 1
    assert result.output_text == "EUR 60."
    assert result.model == BEDROCK_MODEL  # UI uses the requested identifier.
    spans = exporter.get_finished_spans()
    attributes = span_named(spans, f"chat {BEDROCK_MODEL}").attributes or {}
    assert attributes[semconv.GEN_AI_PROVIDER_NAME] == "aws.bedrock"
    assert attributes[semconv.GEN_AI_REQUEST_MODEL] == BEDROCK_MODEL
    assert attributes[semconv.AIOPS_CONFIG_VERSION_ID] == str(SETTINGS.version_id)
    assert attributes[semconv.AIOPS_PROMPT_VERSION_ID] == str(prompt.prompt.version_id)
    assert attributes[semconv.BEDROCK_LATENCY_MS] == 92
    assert attributes[semconv.GEN_AI_RESPONSE_FINISH_REASONS] == ("end_turn",)
    assert attributes[semconv.GEN_AI_USAGE_INPUT_TOKENS] == 40
    assert semconv.GEN_AI_RESPONSE_MODEL not in attributes
    assert semconv.AIOPS_CONFIG_KEEP_ALIVE not in attributes
    assert not semconv.OLLAMA_TIMING_ATTRIBUTES.intersection(attributes)
    exported = span_text(spans)
    assert "synthetic-test-key" not in exported
    assert MESSAGES[1].content not in exported
    assert "EUR 60." not in exported


@pytest.mark.parametrize(
    ("status", "category", "error"),
    [
        (403, "ExpiredTokenException", BedrockAuthenticationError),
        (403, "AccessDeniedException", BedrockAccessDeniedError),
        (429, "ThrottlingException", BedrockThrottledError),
        (408, "ModelTimeoutException", LLMTimeoutError),
        (404, "ResourceNotFoundException", ModelNotPermittedError),
        (503, "ServiceUnavailableException", LLMUnavailableError),
        (200, "", LLMContractError),
    ],
)
async def test_response_failures_are_safe(
    status: int, category: str, error: type[Exception]
) -> None:
    def converse(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status, headers={"x-amzn-errortype": category}, text="synthetic upstream marker"
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(converse)) as http:
        with pytest.raises(error) as caught:
            await BedrockChatBackend(http, API_KEY).chat(settings=SETTINGS, messages=MESSAGES)
    assert "synthetic upstream marker" not in str(caught.value)


async def test_timeout_and_exact_model_guard() -> None:
    def timeout(_: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("synthetic upstream marker")

    async with httpx.AsyncClient(transport=httpx.MockTransport(timeout)) as http:
        backend = BedrockChatBackend(http, API_KEY)
        with pytest.raises(LLMTimeoutError):
            await backend.chat(settings=SETTINGS, messages=MESSAGES)
        settings = FakeConfiguration(model=f"apac.{BEDROCK_MODEL}").settings
        with pytest.raises(ModelNotPermittedError):
            await backend.chat(settings=settings, messages=MESSAGES)


async def test_approved_profile_uses_the_exact_encoded_target() -> None:
    profile = "apac.amazon.nova-lite-v1:0"
    requested = replace(SETTINGS, model=profile)

    def unavailable(request: httpx.Request) -> httpx.Response:
        assert request.url.host == BEDROCK_HOST
        assert request.url.raw_path == b"/model/apac.amazon.nova-lite-v1%3A0/converse"
        return httpx.Response(503)

    async with httpx.AsyncClient(transport=httpx.MockTransport(unavailable)) as http:
        with pytest.raises(ModelNotPermittedError):
            await BedrockChatBackend(http, API_KEY).chat(settings=requested, messages=MESSAGES)
        approved = BedrockChatBackend(http, API_KEY, bedrock_targets((profile,)))
        with pytest.raises(LLMUnavailableError):
            await approved.chat(settings=requested, messages=MESSAGES)


def test_only_owner_approved_targets_can_be_enabled() -> None:
    added = (
        "mistral.mistral-large-3-675b-instruct",
        "mistral.ministral-3-14b-instruct",
        "qwen.qwen3-235b-a22b-2507-v1:0",
        "deepseek.v3.2",
        "apac.amazon.nova-pro-v1:0",
        "apac.amazon.nova-micro-v1:0",
    )
    enabled = [target.id for target in bedrock_targets(added)]
    assert enabled[0] == BEDROCK_MODEL
    assert set(enabled[1:]) == set(added)
    assert [target.id for target in bedrock_targets(())] == [BEDROCK_MODEL]
    for discovered_but_not_approved in ("openai.gpt-oss-120b-1:0", "global.xai.grok-4.7"):
        with pytest.raises(ValueError, match="Unknown Bedrock"):
            bedrock_targets((discovered_but_not_approved,))


async def test_sonnet_5_uses_default_sampling_and_disables_thinking() -> None:
    def unavailable(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body["inferenceConfig"] == {"maxTokens": 256}
        assert body["additionalModelRequestFields"] == {"thinking": {"type": "disabled"}}
        return httpx.Response(503)

    async with httpx.AsyncClient(transport=httpx.MockTransport(unavailable)) as http:
        approved = BedrockChatBackend(http, API_KEY, bedrock_targets((BEDROCK_SONNET_5,)))
        settings = replace(SETTINGS, model=BEDROCK_SONNET_5, temperature=None)
        with pytest.raises(LLMUnavailableError):
            await approved.chat(settings=settings, messages=MESSAGES)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("keep_alive", "10m"),
        ("temperature", 2),
        ("max_output_tokens", 257),
        ("timeout_seconds", 61),
    ],
)
def test_bedrock_rejects_ollama_settings_and_enforces_bounds(field: str, value: object) -> None:
    values = {
        "provider": "bedrock",
        "model": BEDROCK_MODEL,
        "temperature": 0.2,
        "max_output_tokens": 256,
        "timeout_seconds": 30,
    }
    assert RuntimeValues.model_validate(values).keep_alive is None
    with pytest.raises(ValidationError):
        RuntimeValues.model_validate({**values, field: value})
