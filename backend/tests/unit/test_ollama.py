import json
from dataclasses import replace

import httpx
import pytest

from app.core.errors import (
    LLMContractError,
    LLMTimeoutError,
    LLMUnavailableError,
    ModelNotPermittedError,
)
from app.modules.ai_engine.ollama import (
    RESEARCH_ONLY_DIGESTS,
    OllamaChatBackend,
    OllamaChatResponse,
    OllamaTagsResponse,
    verify_local_model,
)
from app.modules.ai_engine.types import ChatCompletion, ChatMessage
from tests.support import (
    MODEL,
    FakeConfiguration,
    FakeOllama,
    chat_response_body,
    local_model_entry,
    make_settings,
    remote_model_entry,
)

UPSTREAM_MARKER = "upstream-marker-5b1f0c"
MESSAGES = [
    ChatMessage(role="system", content="synthetic system prompt"),
    ChatMessage(role="user", content="How do I reset my password?"),
]


async def _chat(fake: FakeOllama, model: str = MODEL) -> ChatCompletion:
    async with fake.client() as http:
        backend = OllamaChatBackend(http)
        return await backend.chat(
            settings=replace(
                FakeConfiguration(model).settings, timeout_seconds=13, keep_alive="3m"
            ),
            messages=MESSAGES,
        )


def test_chat_contract_accepts_the_verified_shape_with_7_digit_fractional_seconds() -> None:
    body = OllamaChatResponse.model_validate_json(json.dumps(chat_response_body()))

    assert body.created_at.microsecond == 456789
    assert body.message.content == "Restart the VPN client."
    assert body.eval_count == 77


@pytest.mark.parametrize(
    "mutation",
    [
        {"done": False},
        {"message": {"role": "user", "content": "x"}},
        {"message": None},
        {"eval_count": -1},
    ],
    ids=["not-done", "wrong-role", "no-message", "negative-count"],
)
def test_chat_contract_rejects_malformed_bodies(mutation: dict[str, object]) -> None:
    with pytest.raises(ValueError, match="validation error"):
        OllamaChatResponse.model_validate_json(json.dumps({**chat_response_body(), **mutation}))


def test_tags_contract_flags_remote_models() -> None:
    tags = OllamaTagsResponse.model_validate(
        {"models": [local_model_entry(), remote_model_entry("kimi-k2.6:cloud")]}
    )

    assert [m.is_remote for m in tags.models] == [False, True]


async def test_customer_catalog_and_each_chat_require_current_eligible_digest() -> None:
    research = "qwen2.5:3b-instruct-q4_K_M"
    alias = "research-alias:local"
    cloud = "otherwise-approved:local"
    digest = next(iter(RESEARCH_ONLY_DIGESTS))
    fake = FakeOllama(
        models=[
            local_model_entry(),
            {**local_model_entry(research), "digest": digest},
            {**local_model_entry(alias), "digest": digest},
            remote_model_entry(cloud),
        ]
    )
    settings = make_settings(
        model_deployment_mode="customer",
        customer_model_digests={
            MODEL: "a" * 64,
            research: digest,
            alias: digest,
            cloud: "b" * 64,
        },
    )
    async with fake.client() as http:
        backend = OllamaChatBackend(http, settings)
        assert await backend.local_model_names() == [MODEL]
        assert (await backend.chat(settings=FakeConfiguration().settings, messages=MESSAGES)).text
        fake.models[0]["digest"] = "b" * 64
        assert await backend.local_model_names() == []
        with pytest.raises(ModelNotPermittedError):
            await backend.chat(settings=FakeConfiguration().settings, messages=MESSAGES)
        for tag in (research, alias, cloud):
            with pytest.raises(ModelNotPermittedError):
                await backend.ensure_local_model(tag)
        assert fake.paths.count("/api/chat") == 1


async def test_chat_checks_the_model_then_sends_a_non_streaming_request() -> None:
    fake = FakeOllama()

    completion = await _chat(fake)

    assert fake.paths == ["/api/tags", "/api/chat"]
    payload = json.loads(fake.requests[1].content)
    assert payload["stream"] is False
    assert payload["model"] == MODEL
    assert payload["options"] == {"temperature": 0.2, "num_predict": 512}
    assert payload["keep_alive"] == "3m"
    assert fake.requests[1].extensions["timeout"]["read"] == 13
    assert completion.text == "Restart the VPN client."
    assert completion.response_model == MODEL
    assert completion.finish_reason == "stop"
    assert (completion.input_tokens, completion.output_tokens) == (421, 77)
    assert completion.provider_attributes["ollama.total_duration_ms"] == 12345.679


async def test_cloud_style_model_name_is_refused_before_any_request() -> None:
    fake = FakeOllama(models=[remote_model_entry("kimi-k2.6:cloud")])

    with pytest.raises(ModelNotPermittedError):
        await _chat(fake, model="kimi-k2.6:cloud")

    assert fake.requests == []


async def test_model_reported_as_remote_is_refused_without_a_chat_request() -> None:
    fake = FakeOllama(models=[remote_model_entry("shared-model:7b")])

    with pytest.raises(ModelNotPermittedError):
        await _chat(fake, model="shared-model:7b")

    assert fake.paths == ["/api/tags"]


async def test_model_that_turns_remote_after_a_successful_request_is_refused() -> None:
    fake = FakeOllama()
    await _chat(fake)

    fake.models = [remote_model_entry(MODEL)]
    with pytest.raises(ModelNotPermittedError):
        await _chat(fake)

    assert fake.paths == ["/api/tags", "/api/chat", "/api/tags"]


async def test_model_that_is_not_installed_is_unavailable() -> None:
    fake = FakeOllama(models=[local_model_entry("llama3.2:1b")])

    with pytest.raises(LLMUnavailableError):
        await _chat(fake)

    assert fake.paths == ["/api/tags"]


async def test_reply_naming_a_different_model_is_rejected() -> None:
    fake = FakeOllama(chat_body=json.dumps(chat_response_body(model="llama3.2:1b")).encode())

    with pytest.raises(LLMContractError):
        await _chat(fake)


@pytest.mark.parametrize(
    ("status", "error_type"),
    [(500, LLMUnavailableError), (200, LLMContractError)],
    ids=["error-status", "malformed-body"],
)
async def test_upstream_body_never_reaches_the_exception(
    status: int, error_type: type[Exception]
) -> None:
    body = json.dumps({"error": f"model crashed: {UPSTREAM_MARKER}"}).encode()
    fake = FakeOllama(chat_status=status, chat_body=body)

    with pytest.raises(error_type) as caught:
        await _chat(fake)

    assert UPSTREAM_MARKER not in str(caught.value)
    assert UPSTREAM_MARKER not in repr(caught.value)
    assert caught.value.__cause__ is None


async def test_tags_timeout_maps_to_timeout_error() -> None:
    fake = FakeOllama(tags_error=httpx.ReadTimeout("timed out"))

    with pytest.raises(LLMTimeoutError):
        await _chat(fake)


async def test_unreachable_ollama_maps_to_unavailable_with_only_the_error_type() -> None:
    fake = FakeOllama(tags_error=httpx.ConnectError(f"refused {UPSTREAM_MARKER}"))

    with pytest.raises(LLMUnavailableError) as caught:
        await _chat(fake)

    assert str(caught.value) == "ollama unreachable: ConnectError"


async def test_chat_timeout_maps_to_timeout_error() -> None:
    fake = FakeOllama(chat_error=httpx.ReadTimeout("timed out"))

    with pytest.raises(LLMTimeoutError):
        await _chat(fake)


def test_verify_local_model_matches_on_name_or_model_field() -> None:
    entries = OllamaTagsResponse.model_validate({"models": [local_model_entry()]}).models

    verify_local_model(MODEL, entries)
    with pytest.raises(LLMUnavailableError):
        verify_local_model("qwen2.5:7b", entries)


async def test_local_picker_filters_remote_aliases_and_cloud_names() -> None:
    fake = FakeOllama(
        models=[
            local_model_entry(),
            local_model_entry("ambiguous:7b"),
            remote_model_entry("ambiguous:7b"),
            remote_model_entry("shared-model:7b"),
            local_model_entry("looks-local:cloud"),
            {**local_model_entry("aliased:7b"), "name": "alias-cloud"},
        ]
    )
    async with fake.client() as http:
        assert await OllamaChatBackend(http).local_model_names() == [MODEL]
    # One capability lookup for the only eligible model, so embedding-only models are excluded.
    assert fake.paths == ["/api/tags", "/api/show"]
