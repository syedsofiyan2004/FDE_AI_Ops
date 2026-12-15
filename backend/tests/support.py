"""Shared test helpers: synthetic data, span inspection and an in-process Ollama double."""

import hashlib
import json
import math
import re
import uuid
from collections.abc import Iterable, Sequence
from typing import Any

import httpx
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from pydantic import SecretStr

from app.core.config import Settings
from app.modules.ai_engine.types import ModelSettings
from app.modules.prompts.resolver import ResolvedPrompt

MODEL = "qwen2.5:1.5b"
PROMPT_KEY = "business-policy-assistant"
UNIT_TEST_DB_PASSWORD = "unit-test-placeholder"
CONTENT_ATTRIBUTES = (
    "gen_ai.system_instructions",
    "gen_ai.input.messages",
    "gen_ai.output.messages",
)


def make_settings(**overrides: Any) -> Settings:
    """Settings for unit tests: never reads the repository `.env`."""
    values: dict[str, Any] = {
        "postgres_password": SecretStr(UNIT_TEST_DB_PASSWORD),
        "postgres_app_password": SecretStr("unit-test-runtime-placeholder"),
        "ollama_base_url": "http://localhost:11434",
        "ollama_model": MODEL,
        "assistant_prompt_key": PROMPT_KEY,
        # Unit tests drive the embedding worker directly; no background polling without a database.
        "knowledge_worker_enabled": False,
        **overrides,
    }
    return Settings(_env_file=None, **values)


def in_memory_tracing() -> tuple[TracerProvider, InMemorySpanExporter]:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    return provider, exporter


def span_named(spans: Iterable[ReadableSpan], name: str) -> ReadableSpan:
    matches = [span for span in spans if span.name == name]
    assert len(matches) == 1, f"expected one span named {name!r}, got {len(matches)}"
    return matches[0]


def span_text(spans: Iterable[ReadableSpan]) -> str:
    """Everything a span exports as text: names, attributes, status descriptions and events."""
    parts: list[str] = []
    for span in spans:
        parts.append(span.name)
        parts.append(span.status.description or "")
        parts.append(json.dumps(dict(span.attributes or {}), default=str))
        for event in span.events:
            parts.append(event.name)
            parts.append(json.dumps(dict(event.attributes or {}), default=str))
    return "\n".join(parts)


def active_prompt(version: int = 1) -> ResolvedPrompt:
    return ResolvedPrompt(
        prompt_id=uuid.uuid4(),
        key=PROMPT_KEY,
        version_id=uuid.uuid4(),
        version=version,
        system_prompt="You are the synthetic travel and expense policy assistant.",
    )


class FakePromptSource:
    def __init__(
        self, prompt: ResolvedPrompt | None = None, error: Exception | None = None
    ) -> None:
        self.prompt = prompt or active_prompt()
        self.error = error
        self.calls: list[str] = []

    async def resolve_active(self, key: str) -> ResolvedPrompt:
        self.calls.append(key)
        if self.error is not None:
            raise self.error
        return self.prompt

    async def resolve_version(self, key: str, version: int) -> ResolvedPrompt:
        return active_prompt(version)


class FakeConfiguration:
    def __init__(self, model: str = MODEL) -> None:
        self.settings = ModelSettings(
            model=model,
            temperature=0.2,
            max_output_tokens=512,
            timeout_seconds=120,
            keep_alive="10m",
            version=1,
        )

    async def resolve_model_settings(self) -> ModelSettings:
        return self.settings


def local_model_entry(name: str = MODEL) -> dict[str, Any]:
    """A `/api/tags` entry in the shape returned by Ollama 0.40.19 for a local model."""
    return {
        "name": name,
        "model": name,
        "modified_at": "2026-12-01T09:30:12.1234567+05:30",
        "size": 986061892,
        "digest": "a" * 64,
        "details": {
            "parent_model": "",
            "format": "gguf",
            "family": "qwen2",
            "families": ["qwen2"],
            "parameter_size": "1.5B",
            "quantization_level": "Q4_K_M",
        },
    }


def remote_model_entry(name: str) -> dict[str, Any]:
    """A `/api/tags` entry for a model that Ollama proxies to a remote host."""
    return {
        "name": name,
        "model": name,
        "remote_model": name.split(":")[0],
        "remote_host": "https://ollama.com:443",
        "modified_at": "2026-12-01T09:30:12.1234567+05:30",
        "size": 384,
        "digest": "b" * 64,
        "details": {"format": "", "family": "", "parameter_size": "", "quantization_level": ""},
    }


def chat_response_body(
    model: str = MODEL, content: str = "Restart the VPN client."
) -> dict[str, Any]:
    """A non-streaming `/api/chat` body in the shape returned by Ollama 0.40.19."""
    return {
        "model": model,
        "created_at": "2026-12-08T06:45:12.4567891Z",
        "message": {"role": "assistant", "content": content},
        "done": True,
        "done_reason": "stop",
        "total_duration": 12_345_678_901,
        "load_duration": 45_678_901,
        "prompt_eval_count": 421,
        "prompt_eval_duration": 2_345_678_901,
        "eval_count": 77,
        "eval_duration": 9_876_543_210,
    }


def word_vector(text: str, dimensions: int = 64) -> list[float]:
    """A deterministic, normalised bag-of-words vector: overlapping wording gives higher cosine."""
    vector = [0.0] * dimensions
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        if word in {"search_query", "search_document", "the", "a", "and", "of", "to", "is"}:
            continue
        vector[int(hashlib.sha256(word.encode()).hexdigest(), 16) % dimensions] += 1.0
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / norm for value in vector]


class FakeOllama:
    """In-process Ollama double served through `httpx.MockTransport`. Records every request."""

    def __init__(
        self,
        *,
        models: Sequence[dict[str, Any]] | None = None,
        chat_status: int = 200,
        chat_body: bytes | None = None,
        tags_error: Exception | None = None,
        chat_error: Exception | None = None,
        capabilities: dict[str, list[str]] | None = None,
        embed_dimensions: int = 64,
        chat_reply: str = "Restart the VPN client.",
    ) -> None:
        self.models = list(models) if models is not None else [local_model_entry()]
        self.chat_status = chat_status
        self.chat_body = chat_body
        self.tags_error = tags_error
        self.chat_error = chat_error
        self.capabilities = capabilities or {}
        self.embed_dimensions = embed_dimensions
        self.chat_reply = chat_reply
        self.requests: list[httpx.Request] = []

    @property
    def paths(self) -> list[str]:
        return [request.url.path for request in self.requests]

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.url.path == "/api/tags":
            if self.tags_error is not None:
                raise self.tags_error
            return httpx.Response(200, json={"models": self.models})
        if request.url.path == "/api/chat":
            if self.chat_error is not None:
                raise self.chat_error
            if self.chat_body is not None:
                return httpx.Response(self.chat_status, content=self.chat_body)
            requested = json.loads(request.content)["model"]
            return httpx.Response(
                self.chat_status,
                json=chat_response_body(model=requested, content=self.chat_reply),
            )
        if request.url.path == "/api/show":
            model = json.loads(request.content)["model"]
            return httpx.Response(
                200, json={"capabilities": self.capabilities.get(model, ["completion"])}
            )
        if request.url.path == "/api/embed":
            body = json.loads(request.content)
            return httpx.Response(
                200,
                json={
                    "model": body["model"],
                    "embeddings": [
                        word_vector(text, self.embed_dimensions) for text in body["input"]
                    ],
                    "total_duration": 12_000_000,
                    "load_duration": 1_000_000,
                    "prompt_eval_count": 7 * len(body["input"]),
                },
            )
        return httpx.Response(404, json={"error": "not found"})

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url="http://localhost:11434", transport=httpx.MockTransport(self._handle)
        )
