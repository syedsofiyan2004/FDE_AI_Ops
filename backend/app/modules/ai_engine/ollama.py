"""Ollama adapter. The response models encode the `/api/chat` and `/api/tags` contracts that were
validated against a live Ollama 0.40.19 server (see docs/DECISIONS.md, ADR-006)."""

from collections.abc import Sequence
from datetime import datetime
from typing import Any, Literal
from urllib.parse import urlsplit

import httpx
from opentelemetry.util.types import AttributeValue
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.core.errors import (
    LLMContractError,
    LLMTimeoutError,
    LLMUnavailableError,
    ModelNotPermittedError,
)
from app.modules.ai_engine.types import ChatCompletion, ChatMessage

NS_PER_MS = 1_000_000


class OllamaChatMessage(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    role: Literal["assistant"]
    content: str


class OllamaChatResponse(BaseModel):
    """Non-streaming `POST /api/chat` response body."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    model: str
    created_at: datetime
    message: OllamaChatMessage
    done: Literal[True]
    done_reason: str | None = None
    total_duration: int | None = Field(default=None, ge=0)
    load_duration: int | None = Field(default=None, ge=0)
    prompt_eval_count: int | None = Field(default=None, ge=0)
    prompt_eval_duration: int | None = Field(default=None, ge=0)
    eval_count: int | None = Field(default=None, ge=0)
    eval_duration: int | None = Field(default=None, ge=0)


class OllamaModelEntry(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    name: str
    model: str
    remote_host: str | None = None
    remote_model: str | None = None

    @property
    def is_remote(self) -> bool:
        return bool(self.remote_host or self.remote_model)


class OllamaTagsResponse(BaseModel):
    """`GET /api/tags` response body."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    models: list[OllamaModelEntry]


def _error_message(response: httpx.Response) -> str:
    try:
        body: Any = response.json()
    except ValueError:
        return f"HTTP {response.status_code}"
    if isinstance(body, dict) and isinstance(body.get("error"), str):
        return f"HTTP {response.status_code}: {body['error']}"
    return f"HTTP {response.status_code}"


class OllamaChatBackend:
    """`ChatBackend` implementation backed by the Ollama REST API.

    Ollama can proxy "cloud" models to ollama.com. Those would send prompts off the machine, so
    every model is checked against `/api/tags` before first use and remote models are refused.
    """

    def __init__(self, http: httpx.AsyncClient, *, keep_alive: str) -> None:
        self._http = http
        self._keep_alive = keep_alive
        self._verified_local_models: set[str] = set()
        parts = urlsplit(str(http.base_url))
        self._server_address = parts.hostname or ""
        self._server_port = parts.port or (443 if parts.scheme == "https" else 80)

    @property
    def provider_name(self) -> str:
        return "ollama"

    @property
    def server_address(self) -> str:
        return self._server_address

    @property
    def server_port(self) -> int:
        return self._server_port

    async def list_models(self) -> list[OllamaModelEntry]:
        try:
            response = await self._http.get("/api/tags", timeout=5.0)
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError("ollama /api/tags timed out") from exc
        except httpx.TransportError as exc:
            raise LLMUnavailableError(f"ollama unreachable: {type(exc).__name__}") from exc
        if response.status_code != httpx.codes.OK:
            raise LLMUnavailableError(f"ollama /api/tags failed: {_error_message(response)}")
        try:
            return OllamaTagsResponse.model_validate_json(response.content).models
        except ValidationError as exc:
            raise LLMContractError("ollama /api/tags response failed contract validation") from exc

    async def ensure_local_model(self, model: str) -> None:
        if model in self._verified_local_models:
            return
        entry = next((m for m in await self.list_models() if model in (m.name, m.model)), None)
        if entry is None:
            raise LLMUnavailableError(f"ollama model {model!r} is not installed")
        if entry.is_remote:
            raise ModelNotPermittedError(f"ollama model {model!r} is remote ({entry.remote_host})")
        self._verified_local_models.add(model)

    async def chat(
        self,
        *,
        model: str,
        messages: Sequence[ChatMessage],
        temperature: float,
        max_output_tokens: int,
    ) -> ChatCompletion:
        await self.ensure_local_model(model)
        payload = {
            "model": model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": False,
            "keep_alive": self._keep_alive,
            "options": {"temperature": temperature, "num_predict": max_output_tokens},
        }
        try:
            response = await self._http.post("/api/chat", json=payload)
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError("ollama /api/chat timed out") from exc
        except httpx.TransportError as exc:
            raise LLMUnavailableError(f"ollama unreachable: {type(exc).__name__}") from exc

        if response.status_code != httpx.codes.OK:
            raise LLMUnavailableError(f"ollama /api/chat failed: {_error_message(response)}")
        try:
            body = OllamaChatResponse.model_validate_json(response.content)
        except ValidationError as exc:
            raise LLMContractError("ollama /api/chat response failed contract validation") from exc

        return ChatCompletion(
            text=body.message.content,
            response_model=body.model,
            finish_reason=body.done_reason,
            input_tokens=body.prompt_eval_count,
            output_tokens=body.eval_count,
            provider_attributes=_timing_attributes(body),
        )


def _timing_attributes(body: OllamaChatResponse) -> dict[str, AttributeValue]:
    durations = {
        "ollama.total_duration_ms": body.total_duration,
        "ollama.load_duration_ms": body.load_duration,
        "ollama.prompt_eval_duration_ms": body.prompt_eval_duration,
        "ollama.eval_duration_ms": body.eval_duration,
    }
    return {name: round(ns / NS_PER_MS, 3) for name, ns in durations.items() if ns is not None}
