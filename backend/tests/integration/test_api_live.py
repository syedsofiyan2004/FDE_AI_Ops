"""The real application against real PostgreSQL and real Ollama (AC-S4 to AC-S7, AC-S9, AC-S10)."""

from urllib.parse import urlsplit

import pytest
from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.trace import SpanKind, StatusCode
from pydantic import AnyHttpUrl
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.modules.prompts import seed_data
from app.modules.runtime_config.models import RuntimeConfigVersion
from app.modules.runtime_config.service import initial_runtime_values
from tests.integration.harness import (
    MESSAGES_URL,
    activate_new_version,
    archive_active_version,
    running_api,
)
from tests.support import CONTENT_ATTRIBUTES, span_named, span_text

pytestmark = pytest.mark.integration

MARKER = "integration-marker-6e0d93"
UNREACHABLE_OLLAMA = AnyHttpUrl("http://127.0.0.1:9")
MISSING_MODEL = "aiops-missing-model:0.5b"
CLOUD_MODEL = "kimi-k2.6:cloud"


async def _override_active_model(
    seeded: async_sessionmaker[AsyncSession], settings: Settings, model: object
) -> None:
    if not isinstance(model, str):
        return
    values = initial_runtime_values(settings).model_dump()
    values["model"] = model
    async with seeded.begin() as session:
        await session.execute(
            update(RuntimeConfigVersion)
            .where(RuntimeConfigVersion.is_active.is_(True))
            .values(settings=values)
        )


def _http_client_spans(spans: list[ReadableSpan]) -> list[ReadableSpan]:
    return [
        span
        for span in spans
        if span.kind is SpanKind.CLIENT
        and {"http.method", "http.request.method"} & set((span.attributes or {}).keys())
    ]


def _http_paths(spans: list[ReadableSpan]) -> list[str]:
    paths = []
    for span in _http_client_spans(spans):
        attributes = span.attributes or {}
        paths.append(urlsplit(str(attributes.get("url.full") or attributes.get("http.url"))).path)
    return paths


async def test_a_newly_activated_version_is_used_without_restart(
    settings: Settings, seeded: async_sessionmaker[AsyncSession]
) -> None:
    async with running_api(settings) as api:
        first = await api.client.post(MESSAGES_URL, json={"message": "How do I map a printer?"})
        await activate_new_version(
            seeded,
            version=2,
            system_prompt="You are the synthetic travel and expense policy assistant. Be brief.",
        )
        second = await api.client.post(MESSAGES_URL, json={"message": "How do I map a printer?"})
        assert second.status_code == 200, second.text
        spans = api.spans(second.json()["trace_id"])

    assert first.status_code == 200, first.text
    assert first.json()["prompt"]["version"] == 1
    assert second.json()["prompt"] == {"key": seed_data.BUSINESS_POLICY_ASSISTANT_KEY, "version": 2}
    assert (span_named(spans, "ai_engine.execute").attributes or {})["aiops.prompt.version"] == 2
    chat = span_named(spans, f"chat {settings.ollama_model}")
    assert (chat.attributes or {})["aiops.prompt.version"] == 2


async def test_real_request_spans_never_contain_message_content(
    settings: Settings, seeded: async_sessionmaker[AsyncSession]
) -> None:
    async with running_api(settings) as api:
        response = await api.client.post(
            MESSAGES_URL,
            json={
                "message": f"My VPN disconnects every hour. Reference {MARKER}.",
                "history": [
                    {"role": "user", "content": f"Earlier question {MARKER}"},
                    {"role": "assistant", "content": "Earlier answer."},
                ],
            },
        )
        assert response.status_code == 200, response.text
        body = response.json()
        spans = api.spans(body["trace_id"])

    names = {span.name for span in spans}
    assert {
        "POST /api/v1/assistant/messages",
        "ai_engine.execute",
        "prompt.resolve_active",
    } <= names
    assert _http_paths(spans) == ["/api/tags", "/api/chat"]
    for span in spans:
        assert not set(CONTENT_ATTRIBUTES) & set((span.attributes or {}).keys())
    exported = span_text(spans)
    assert MARKER not in exported
    assert body["reply"] not in exported
    assert seed_data.BUSINESS_POLICY_ASSISTANT_SYSTEM_PROMPT_V1 not in exported
    assert "[TE-01]" not in exported


async def test_no_active_prompt_returns_503_prompt_not_configured(
    settings: Settings, seeded: async_sessionmaker[AsyncSession]
) -> None:
    await archive_active_version(seeded)
    async with running_api(settings) as api:
        response = await api.client.post(MESSAGES_URL, json={"message": f"Help {MARKER}"})
        error = response.json()["error"]
        spans = api.spans(error["trace_id"])

    assert response.status_code == 503
    assert error["code"] == "prompt_not_configured"
    engine = span_named(spans, "ai_engine.execute")
    assert engine.status.status_code is StatusCode.ERROR
    assert (engine.attributes or {})["error.type"] == "prompt_not_configured"
    assert not any(span.name.startswith("chat ") for span in spans)
    assert MARKER not in span_text(spans)


@pytest.mark.parametrize(
    "override",
    [{"ollama_base_url": UNREACHABLE_OLLAMA}, {"ollama_model": MISSING_MODEL}],
    ids=["ollama-unreachable", "model-not-installed"],
)
async def test_unavailable_backend_returns_503_and_marks_the_chat_span(
    settings: Settings,
    seeded: async_sessionmaker[AsyncSession],
    override: dict[str, object],
) -> None:
    await _override_active_model(seeded, settings, override.get("ollama_model"))
    async with running_api(settings.model_copy(update=override)) as api:
        response = await api.client.post(MESSAGES_URL, json={"message": f"Help {MARKER}"})
        error = response.json()["error"]
        spans = api.spans(error["trace_id"])

    assert response.status_code == 503
    assert error["code"] == "ai_backend_unavailable"
    chat = next(span for span in spans if span.name.startswith("chat "))
    assert chat.status.status_code is StatusCode.ERROR
    assert (chat.attributes or {})["error.type"] == "ai_backend_unavailable"
    assert _http_paths(spans) == ["/api/tags"]
    for span in spans:
        assert all(event.name != "exception" for event in span.events)
    assert MARKER not in span_text(spans)


async def test_cloud_model_is_refused_without_any_request_to_ollama(
    settings: Settings, seeded: async_sessionmaker[AsyncSession]
) -> None:
    await _override_active_model(seeded, settings, CLOUD_MODEL)
    async with running_api(settings) as api:
        response = await api.client.post(MESSAGES_URL, json={"message": "Help"})
        error = response.json()["error"]
        spans = api.spans(error["trace_id"])

    assert response.status_code == 503
    assert error["code"] == "ai_model_not_permitted"
    assert _http_client_spans(spans) == []
    chat = span_named(spans, f"chat {CLOUD_MODEL}")
    assert (chat.attributes or {})["error.type"] == "ai_model_not_permitted"


async def test_readiness_is_200_when_every_dependency_is_healthy(
    settings: Settings, seeded: async_sessionmaker[AsyncSession]
) -> None:
    async with running_api(settings) as api:
        response = await api.client.get("/api/v1/health/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"database": "ok", "ollama": "ok", "model": "ok", "active_prompt": "ok"},
    }


@pytest.mark.parametrize(
    ("override", "archive", "expected"),
    [
        (
            {"postgres_port": 1},
            False,
            {"database": "failed", "ollama": "ok", "model": "skipped", "active_prompt": "skipped"},
        ),
        (
            {"ollama_base_url": UNREACHABLE_OLLAMA},
            False,
            {"database": "ok", "ollama": "failed", "model": "skipped", "active_prompt": "ok"},
        ),
        (
            {"ollama_model": MISSING_MODEL},
            False,
            {"database": "ok", "ollama": "ok", "model": "failed", "active_prompt": "ok"},
        ),
        (
            {"ollama_model": CLOUD_MODEL},
            False,
            {"database": "ok", "ollama": "ok", "model": "failed", "active_prompt": "ok"},
        ),
        (
            {},
            True,
            {"database": "ok", "ollama": "ok", "model": "ok", "active_prompt": "failed"},
        ),
    ],
    ids=["database-down", "ollama-down", "model-missing", "model-cloud", "no-active-prompt"],
)
async def test_readiness_is_503_and_names_the_failed_check(
    settings: Settings,
    seeded: async_sessionmaker[AsyncSession],
    override: dict[str, object],
    archive: bool,
    expected: dict[str, str],
) -> None:
    if archive:
        await archive_active_version(seeded)
    await _override_active_model(seeded, settings, override.get("ollama_model"))
    async with running_api(settings.model_copy(update=override)) as api:
        response = await api.client.get("/api/v1/health/ready")
        body = response.json()
        spans = api.spans(body["trace_id"])

    assert response.status_code == 503
    assert body["status"] == "not_ready"
    assert body["checks"] == expected
    assert len(body["trace_id"]) == 32
    assert (span_named(spans, "GET /api/v1/health/ready").attributes or {})[
        "error.type"
    ] == "not_ready"
