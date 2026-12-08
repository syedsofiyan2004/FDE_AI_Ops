import httpx
import pytest

from app.core.config import Settings
from app.core.errors import ModelNotPermittedError
from app.modules.ai_engine.ollama import OllamaChatBackend, verify_local_model
from app.modules.ai_engine.types import ChatMessage, ModelSettings

pytestmark = pytest.mark.integration


async def test_live_tags_contract_lists_the_configured_model_as_local(settings: Settings) -> None:
    async with httpx.AsyncClient(base_url=settings.ollama_base_url_str) as http:
        models = await OllamaChatBackend(http).list_models()

    verify_local_model(settings.ollama_model, models)
    configured = next(m for m in models if settings.ollama_model in (m.name, m.model))
    assert configured.is_remote is False


@pytest.mark.parametrize("keep_alive", ["10m", "600", "-1", "0"])
async def test_live_chat_contract(settings: Settings, keep_alive: str) -> None:
    async with httpx.AsyncClient(base_url=settings.ollama_base_url_str, timeout=180) as http:
        completion = await OllamaChatBackend(http).chat(
            settings=ModelSettings(
                model=settings.ollama_model,
                temperature=0.0,
                max_output_tokens=8,
                timeout_seconds=180,
                keep_alive=keep_alive,
                version=1,
            ),
            messages=[
                ChatMessage(role="system", content="Answer with one word."),
                ChatMessage(role="user", content="Say ok."),
            ],
        )

    assert completion.response_model == settings.ollama_model
    assert completion.text.strip() != ""
    assert completion.input_tokens is not None
    assert completion.input_tokens > 0
    assert completion.output_tokens is not None
    assert 0 < completion.output_tokens <= 8
    total_ms = completion.provider_attributes["ollama.total_duration_ms"]
    assert isinstance(total_ms, float)
    assert total_ms > 0


async def test_installed_remote_models_are_reported_as_remote_and_refused(
    settings: Settings,
) -> None:
    async with httpx.AsyncClient(base_url=settings.ollama_base_url_str) as http:
        backend = OllamaChatBackend(http)
        models = await backend.list_models()
        picker = await backend.local_model_names()

    remote = [m for m in models if m.is_remote]
    assert settings.ollama_model in picker
    for entry in remote:
        assert entry.model not in picker
        with pytest.raises(ModelNotPermittedError):
            verify_local_model(entry.name, models)
