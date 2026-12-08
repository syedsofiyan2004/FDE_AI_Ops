"""API tests through the real application factory, with Ollama and the prompt source replaced."""

import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import SpanKind, StatusCode

from app.dependencies import AppServices
from app.main import create_app
from app.modules.ai_engine.engine import ExecutionEngine
from app.modules.ai_engine.ollama import OllamaChatBackend
from tests.support import (
    CONTENT_ATTRIBUTES,
    MODEL,
    FakeConfiguration,
    FakeOllama,
    FakePromptSource,
    make_settings,
    span_named,
    span_text,
)

MARKER = "api-marker-3f8a27"
UPSTREAM_MARKER = "upstream-marker-c41b09"
MESSAGES_URL = "/api/v1/assistant/messages"
SERVER_SPAN = f"POST {MESSAGES_URL}"


@dataclass
class Harness:
    client: httpx.AsyncClient
    app: FastAPI
    exporter: InMemorySpanExporter
    ollama: FakeOllama

    def spans(self) -> tuple[ReadableSpan, ...]:
        self.app.state.tracer_provider.force_flush()
        return self.exporter.get_finished_spans()


@asynccontextmanager
async def running_api(
    prompts: FakePromptSource | None = None, ollama: FakeOllama | None = None
) -> AsyncIterator[Harness]:
    settings = make_settings()
    exporter = InMemorySpanExporter()
    app = create_app(settings, span_exporter=exporter)
    fake = ollama or FakeOllama()
    prompt_source = prompts or FakePromptSource()
    async with app.router.lifespan_context(app), fake.client() as ollama_http:
        backend = OllamaChatBackend(ollama_http)
        services: AppServices = app.state.services
        app.state.services = replace(
            services,
            ollama=backend,
            prompts=prompt_source,
            engine=ExecutionEngine(
                prompts=prompt_source,
                backend=backend,
                configuration=FakeConfiguration(),
                tracer_provider=app.state.tracer_provider,
            ),
        )
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            yield Harness(client=client, app=app, exporter=exporter, ollama=fake)


def _assert_no_marker(text: str, *markers: str) -> None:
    for marker in markers:
        assert marker not in text


async def test_assistant_message_returns_the_reply_and_metadata() -> None:
    async with running_api() as api:
        response = await api.client.post(
            MESSAGES_URL,
            json={
                "message": f"  How do I reset my password? {MARKER}  ",
                "history": [
                    {"role": "user", "content": "Hello"},
                    {"role": "assistant", "content": "Hi, how can I help?"},
                ],
            },
        )
        spans = api.spans()

    assert response.status_code == 200
    body = response.json()
    assert body["reply"] == "Restart the VPN client."
    assert body["prompt"] == {"key": "employee-it-support", "version": 1}
    assert body["model"] == MODEL
    assert body["finish_reason"] == "stop"
    assert body["usage"] == {"input_tokens": 421, "output_tokens": 77}
    assert isinstance(body["latency_ms"], int)
    assert len(body["trace_id"]) == 32

    sent = json.loads(api.ollama.requests[-1].content)
    assert [m["role"] for m in sent["messages"]] == ["system", "user", "assistant", "user"]
    assert sent["messages"][0]["content"].startswith("You provide advice only.")
    assert "Business instructions:\nYou are the synthetic" in sent["messages"][0]["content"]
    assert "tools" not in sent
    assert sent["messages"][-1]["content"] == f"How do I reset my password? {MARKER}"

    server = span_named(spans, SERVER_SPAN)
    engine = span_named(spans, "ai_engine.execute")
    chat = span_named(spans, f"chat {MODEL}")
    assert server.kind is SpanKind.SERVER
    assert engine.parent is not None
    assert engine.parent.span_id == server.context.span_id
    assert chat.parent is not None
    assert chat.parent.span_id == engine.context.span_id
    assert format(server.context.trace_id, "032x") == body["trace_id"]
    for span in spans:
        assert not set(CONTENT_ATTRIBUTES) & set((span.attributes or {}).keys())
    _assert_no_marker(span_text(spans), MARKER, "Restart the VPN client.")


@pytest.mark.parametrize(
    "payload",
    [
        {"message": ""},
        {"message": "     "},
        {"message": f"{MARKER} " + "x" * 2000},
        {"message": "hi", f"field_{MARKER}": MARKER},
        {"message": "hi", "history": [{"role": "system", "content": MARKER}]},
        {"message": "hi", "history": [{"role": "user", "content": "x"}] * 11},
        {"message": "hi", "history": [{"role": "user", "content": "x", "extra": MARKER}]},
        {"message": 42},
        {},
    ],
    ids=[
        "empty",
        "whitespace",
        "too-long",
        "unknown-field",
        "system-role",
        "history-too-long",
        "history-unknown-field",
        "not-a-string",
        "missing-message",
    ],
)
async def test_invalid_requests_get_422_without_echoing_input(payload: dict[str, Any]) -> None:
    async with running_api() as api:
        response = await api.client.post(MESSAGES_URL, json=payload)
        spans = api.spans()

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert len(error["trace_id"]) == 32
    assert all(set(detail) == {"loc", "type", "msg"} for detail in error["details"])
    _assert_no_marker(response.text, MARKER)
    _assert_no_marker(span_text(spans), MARKER)
    assert api.ollama.requests == []


async def test_malformed_json_gets_422_without_echoing_the_body() -> None:
    async with running_api() as api:
        response = await api.client.post(
            MESSAGES_URL,
            content=f'{{"message": "{MARKER}", oops'.encode(),
            headers={"Content-Type": "application/json"},
        )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    _assert_no_marker(response.text, MARKER)


async def test_client_controlled_request_parts_never_reach_spans() -> None:
    async with running_api() as api:
        ok = await api.client.post(
            f"{MESSAGES_URL}?q={MARKER}",
            json={"message": "hello"},
            headers={"User-Agent": MARKER, "X-Forwarded-For": "203.0.113.7"},
        )
        missing = await api.client.get(f"/api/v1/{MARKER}")
        spans = api.spans()

    assert ok.status_code == 200
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"
    _assert_no_marker(missing.text, MARKER)
    _assert_no_marker(span_text(spans), MARKER)


async def test_upstream_failure_body_and_user_text_never_leak(
    caplog: pytest.LogCaptureFixture,
) -> None:
    fake = FakeOllama(chat_status=500, chat_body=f"panic: {UPSTREAM_MARKER}".encode())
    caplog.set_level(logging.DEBUG)
    async with running_api(ollama=fake) as api:
        response = await api.client.post(MESSAGES_URL, json={"message": f"VPN down {MARKER}"})
        spans = api.spans()

    assert response.status_code == 503
    error = response.json()["error"]
    assert error["code"] == "ai_backend_unavailable"
    assert len(error["trace_id"]) == 32
    chat = span_named(spans, f"chat {MODEL}")
    assert chat.status.status_code is StatusCode.ERROR
    assert (chat.attributes or {})["error.type"] == "ai_backend_unavailable"
    for span in spans:
        assert all(event.name != "exception" for event in span.events)
    for text in (response.text, caplog.text, span_text(spans)):
        _assert_no_marker(text, MARKER, UPSTREAM_MARKER)


async def test_unexpected_exception_returns_500_envelope_without_leaking(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    prompts = FakePromptSource(error=RuntimeError(MARKER))
    async with running_api(prompts=prompts) as api:
        response = await api.client.post(MESSAGES_URL, json={"message": f"printer {MARKER}"})
        spans = api.spans()

    assert response.status_code == 500
    error = response.json()["error"]
    assert error == {
        "code": "internal_error",
        "message": "An unexpected error occurred.",
        "trace_id": error["trace_id"],
    }
    assert len(error["trace_id"]) == 32
    assert "unhandled error type=RuntimeError" in caplog.text
    server = span_named(spans, SERVER_SPAN)
    assert server.status.status_code is StatusCode.ERROR
    assert (server.attributes or {})["error.type"] == "internal_error"
    for span in spans:
        assert all(event.name != "exception" for event in span.events)
    for text in (response.text, caplog.text, span_text(spans)):
        _assert_no_marker(text, MARKER)


async def test_wrong_method_uses_the_error_envelope() -> None:
    async with running_api() as api:
        response = await api.client.get(MESSAGES_URL)

    assert response.status_code == 405
    assert response.json()["error"]["code"] == "method_not_allowed"


async def test_liveness_is_not_traced() -> None:
    async with running_api() as api:
        response = await api.client.get("/api/v1/health/live")
        spans = api.spans()

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert spans == ()
