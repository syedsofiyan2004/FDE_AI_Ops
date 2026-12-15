"""Ollama adapter. The response models encode the `/api/chat` and `/api/tags` contracts that were
validated against a live Ollama 0.40.19 server (see docs/DECISIONS.md, ADR-006)."""

import asyncio
import math
import re
from collections.abc import Sequence
from datetime import datetime
from typing import Literal
from urllib.parse import urlsplit

import httpx
from opentelemetry.util.types import AttributeValue
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.core import semconv
from app.core.config import MODEL_NAME_PATTERN, Settings
from app.core.errors import (
    LLMContractError,
    LLMTimeoutError,
    LLMUnavailableError,
    ModelNotPermittedError,
)
from app.modules.ai_engine.types import (
    ChatCompletion,
    ChatMessage,
    EmbeddingPurpose,
    EmbeddingResult,
    ModelSettings,
)

NS_PER_MS = 1_000_000
CLOUD_MODEL_SUFFIXES = (":cloud", "-cloud")
CONNECT_TIMEOUT_SECONDS = 5.0
EMBED_TIMEOUT_SECONDS = 60.0
MAX_EMBED_INPUTS = 32
RESEARCH_ONLY_NAME = re.compile(r"(?:^|/)qwen2\.5:3b(?:$|[-_.])", re.IGNORECASE)
RESEARCH_ONLY_DIGESTS = frozenset(
    {
        "357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b",
    }
)


class ModelNotInstalledError(LLMUnavailableError):
    """Keep the execution error code; allow configuration writes to report a field error."""


class EmbeddingInputRejectedError(LLMUnavailableError):
    status_code = 502
    code = "embedding_input_rejected"
    public_message = "The local embedding model rejected the input. Contact the operator."


class OllamaChatMessage(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    role: Literal["assistant"]
    content: str


class OllamaRequestMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class OllamaOptions(BaseModel):
    temperature: float
    num_predict: int
    num_ctx: int | None = None
    seed: int | None = None


class OllamaChatRequest(BaseModel):
    model: str
    messages: list[OllamaRequestMessage]
    stream: Literal[False] = False
    keep_alive: str | int
    options: OllamaOptions


class OllamaChatResponse(BaseModel):
    """Non-streaming `POST /api/chat` response body."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    model: str
    created_at: datetime
    message: OllamaChatMessage
    done: Literal[True]
    done_reason: object = None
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
    digest: str | None = None
    remote_host: str | None = None
    remote_model: str | None = None

    @property
    def is_remote(self) -> bool:
        return bool(self.remote_host or self.remote_model)


class OllamaTagsResponse(BaseModel):
    """`GET /api/tags` response body."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    models: list[OllamaModelEntry]


class OllamaShowResponse(BaseModel):
    """`POST /api/show`: only the capability list is used (`completion`, `embedding`, ...)."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    capabilities: list[str] | None = None


class OllamaEmbedRequest(BaseModel):
    model: str
    input: list[str]
    # Over-long input must fail instead of being embedded partially.
    truncate: Literal[False] = False
    keep_alive: str | int


class OllamaEmbedResponse(BaseModel):
    """`POST /api/embed` response body, verified against Ollama 0.40.22."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    model: str
    embeddings: list[list[float]]
    total_duration: int | None = Field(default=None, ge=0)
    load_duration: int | None = Field(default=None, ge=0)
    prompt_eval_count: int | None = Field(default=None, ge=0)


def is_cloud_model_name(model: str) -> bool:
    return model.lower().endswith(CLOUD_MODEL_SUFFIXES)


def verify_local_model(model: str, installed: Sequence[OllamaModelEntry]) -> None:
    """Raise unless `model` has a local-style name and is installed without remote markers."""
    if is_cloud_model_name(model):
        raise ModelNotPermittedError("configured model has a cloud-style name")
    matches = [m for m in installed if model in (m.name, m.model)]
    if not matches:
        raise ModelNotInstalledError("configured model is not installed")
    if any(
        m.is_remote or is_cloud_model_name(m.name) or is_cloud_model_name(m.model) for m in matches
    ):
        raise ModelNotPermittedError("configured model is remote")


class OllamaChatBackend:
    """`ChatBackend` implementation backed by the Ollama REST API.

    Ollama can proxy "cloud" models to ollama.com, which would send prompts off the machine.
    Before every chat request the model is checked again (never cached): cloud-style names are
    refused, and the model must be listed by `/api/tags` without remote markers. A reply naming a
    different model is rejected. The base URL itself is restricted to local hosts by `Settings`.

    Upstream error bodies are never copied into exception messages (ADR-021).
    """

    def __init__(self, http: httpx.AsyncClient, settings: Settings | None = None) -> None:
        self._http = http
        self._customer = settings is not None and settings.model_deployment_mode == "customer"
        self._approved = dict(settings.customer_model_digests or {}) if settings else {}
        self._embedding_model = settings.knowledge_embedding_model if settings else None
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
            raise LLMUnavailableError(f"ollama /api/tags failed: HTTP {response.status_code}")
        try:
            return OllamaTagsResponse.model_validate_json(response.content).models
        except ValidationError:
            raise LLMContractError("ollama /api/tags failed contract validation") from None

    def verify_deployment_model(self, model: str, installed: Sequence[OllamaModelEntry]) -> None:
        if self._customer and (RESEARCH_ONLY_NAME.search(model) or model not in self._approved):
            raise ModelNotPermittedError("model is not eligible for customer deployment")
        verify_local_model(model, installed)
        if not self._customer:
            return
        pin = self._approved.get(model)
        matches = [entry for entry in installed if model in (entry.name, entry.model)]
        if (
            pin is None
            or len(matches) != 1
            or any(
                entry.name != model
                or entry.model != model
                or RESEARCH_ONLY_NAME.search(entry.name)
                or entry.digest in RESEARCH_ONLY_DIGESTS
                or entry.digest != pin
                for entry in matches
            )
        ):
            raise ModelNotPermittedError("model is not eligible for customer deployment")

    async def ensure_local_model(self, model: str) -> None:
        if is_cloud_model_name(model):
            raise ModelNotPermittedError("configured model has a cloud-style name")
        self.verify_deployment_model(model, await self.list_models())

    async def capabilities(self, model: str) -> frozenset[str] | None:
        """Capabilities reported by `/api/show`, or None when this Ollama does not report them."""
        try:
            response = await self._http.post("/api/show", json={"model": model}, timeout=5.0)
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError("ollama /api/show timed out") from exc
        except httpx.TransportError as exc:
            raise LLMUnavailableError(f"ollama unreachable: {type(exc).__name__}") from exc
        if response.status_code != httpx.codes.OK:
            raise LLMUnavailableError(f"ollama /api/show failed: HTTP {response.status_code}")
        try:
            body = OllamaShowResponse.model_validate_json(response.content)
        except ValidationError:
            raise LLMContractError("ollama /api/show failed contract validation") from None
        return None if body.capabilities is None else frozenset(body.capabilities)

    def _generation_capable(self, model: str, capabilities: frozenset[str] | None) -> bool:
        if model == self._embedding_model:
            return False
        if capabilities is None:
            return "embed" not in model.lower()
        return "completion" in capabilities

    async def ensure_generation_model(self, model: str) -> None:
        """Configuration writes: local, eligible and able to generate text (not embedding-only)."""
        await self.ensure_local_model(model)
        if not self._generation_capable(model, await self.capabilities(model)):
            raise ModelNotPermittedError("model cannot generate text")

    async def local_model_names(self) -> list[str]:
        installed = await self.list_models()
        names: set[str] = set()
        for entry in installed:
            if not re.fullmatch(MODEL_NAME_PATTERN, entry.model):
                continue
            try:
                self.verify_deployment_model(entry.model, installed)
            except ModelNotPermittedError:
                continue
            if not self._generation_capable(entry.model, await self.capabilities(entry.model)):
                continue
            names.add(entry.model)
        return sorted(names)

    async def chat(
        self,
        *,
        settings: ModelSettings,
        messages: Sequence[ChatMessage],
    ) -> ChatCompletion:
        model = settings.model
        if model == self._embedding_model:
            raise ModelNotPermittedError("embedding models cannot generate replies")
        await self.ensure_local_model(model)
        keep_alive = settings.keep_alive
        temperature = settings.temperature
        if keep_alive is None or temperature is None:
            raise LLMContractError("incomplete Ollama settings")
        # Ollama accepts numeric seconds or a duration string with units; negative means indefinite.
        provider_keep_alive: str | int = keep_alive
        if keep_alive[-1].isdigit():
            provider_keep_alive = max(-1, int(keep_alive))
        elif keep_alive.startswith("-") and int(keep_alive[:-1]) < 0:
            provider_keep_alive = -1
        payload = OllamaChatRequest(
            model=model,
            messages=[OllamaRequestMessage(role=m.role, content=m.content) for m in messages],
            keep_alive=provider_keep_alive,
            options=OllamaOptions(
                temperature=temperature,
                num_predict=settings.max_output_tokens,
                num_ctx=settings.context_window,
                seed=settings.seed,
            ),
        )
        timeout = httpx.Timeout(
            settings.timeout_seconds, connect=min(CONNECT_TIMEOUT_SECONDS, settings.timeout_seconds)
        )
        try:
            async with asyncio.timeout(settings.timeout_seconds):
                response = await self._http.post(
                    "/api/chat", json=payload.model_dump(exclude_none=True), timeout=timeout
                )
        except (TimeoutError, httpx.TimeoutException) as exc:
            raise LLMTimeoutError("ollama /api/chat timed out") from exc
        except httpx.TransportError as exc:
            raise LLMUnavailableError(f"ollama unreachable: {type(exc).__name__}") from exc

        if response.status_code != httpx.codes.OK:
            raise LLMUnavailableError(f"ollama /api/chat failed: HTTP {response.status_code}")
        try:
            body = OllamaChatResponse.model_validate_json(response.content)
        except ValidationError:
            raise LLMContractError("ollama /api/chat failed contract validation") from None
        if body.model != model:
            raise LLMContractError("ollama /api/chat replied with a different model")

        return ChatCompletion(
            text=body.message.content,
            response_model=body.model,
            finish_reason=semconv.safe_finish_reason(body.done_reason),
            input_tokens=body.prompt_eval_count,
            output_tokens=body.eval_count,
            provider_attributes=_timing_attributes(body),
        )


def _timing_attributes(body: OllamaChatResponse) -> dict[str, AttributeValue]:
    durations = {
        semconv.OLLAMA_TOTAL_DURATION_MS: body.total_duration,
        semconv.OLLAMA_LOAD_DURATION_MS: body.load_duration,
        semconv.OLLAMA_PROMPT_EVAL_DURATION_MS: body.prompt_eval_duration,
        semconv.OLLAMA_EVAL_DURATION_MS: body.eval_duration,
    }
    return {name: round(ns / NS_PER_MS, 3) for name, ns in durations.items() if ns is not None}


class OllamaEmbeddingBackend:
    """`EmbeddingBackend` for a local Ollama embedding model (ADR-034).

    Every call repeats the chat guard (ADR-008): no cloud-style name, the model must be listed by
    `/api/tags` without remote markers, customer mode requires the operator-pinned digest, and
    the reply must name the requested model. Input is never truncated by the server.
    """

    def __init__(self, registry: OllamaChatBackend, http: httpx.AsyncClient, settings: Settings):
        self._registry = registry
        self._http = http
        self._model = settings.knowledge_embedding_model
        self._dimensions = settings.knowledge_embedding_dimensions
        self._prefixes: dict[EmbeddingPurpose, str] = {
            "query": settings.knowledge_embedding_query_prefix,
            "document": settings.knowledge_embedding_document_prefix,
        }
        self._keep_alive = settings.knowledge_embedding_keep_alive
        self._customer = settings.model_deployment_mode == "customer"
        self._digest = settings.knowledge_embedding_digest

    @property
    def model(self) -> str:
        return self._model

    @property
    def dimensions(self) -> int:
        return self._dimensions

    @property
    def provider_name(self) -> str:
        return "ollama"

    @property
    def server_address(self) -> str:
        return self._registry.server_address

    @property
    def server_port(self) -> int:
        return self._registry.server_port

    async def ensure_model(self) -> None:
        if is_cloud_model_name(self._model):
            raise ModelNotPermittedError("embedding model has a cloud-style name")
        installed = await self._registry.list_models()
        verify_local_model(self._model, installed)
        if self._customer:
            matches = [entry for entry in installed if self._model in (entry.name, entry.model)]
            if self._digest is None or any(entry.digest != self._digest for entry in matches):
                raise ModelNotPermittedError("embedding model is not eligible for customer mode")

    async def embed(self, *, inputs: Sequence[str], purpose: EmbeddingPurpose) -> EmbeddingResult:
        if not inputs:
            return EmbeddingResult(vectors=(), model=self._model, input_tokens=0)
        if len(inputs) > MAX_EMBED_INPUTS:
            raise LLMContractError("too many embedding inputs in one request")
        await self.ensure_model()
        keep_alive: str | int = self._keep_alive
        if self._keep_alive[-1].isdigit():
            keep_alive = int(self._keep_alive)
        prefix = self._prefixes[purpose]
        payload = OllamaEmbedRequest(
            model=self._model, input=[prefix + text for text in inputs], keep_alive=keep_alive
        )
        timeout = httpx.Timeout(EMBED_TIMEOUT_SECONDS, connect=CONNECT_TIMEOUT_SECONDS)
        try:
            async with asyncio.timeout(EMBED_TIMEOUT_SECONDS):
                response = await self._http.post(
                    "/api/embed", json=payload.model_dump(), timeout=timeout
                )
        except (TimeoutError, httpx.TimeoutException) as exc:
            raise LLMTimeoutError("ollama /api/embed timed out") from exc
        except httpx.TransportError as exc:
            raise LLMUnavailableError(f"ollama unreachable: {type(exc).__name__}") from exc
        if response.status_code == httpx.codes.BAD_REQUEST:
            raise EmbeddingInputRejectedError("ollama /api/embed rejected the input: HTTP 400")
        if response.status_code != httpx.codes.OK:
            raise LLMUnavailableError(f"ollama /api/embed failed: HTTP {response.status_code}")
        try:
            body = OllamaEmbedResponse.model_validate_json(response.content)
        except ValidationError:
            raise LLMContractError("ollama /api/embed failed contract validation") from None
        if body.model != self._model:
            raise LLMContractError("ollama /api/embed replied with a different model")
        if len(body.embeddings) != len(inputs) or any(
            len(vector) != self._dimensions or not all(math.isfinite(value) for value in vector)
            for vector in body.embeddings
        ):
            raise LLMContractError("ollama /api/embed returned unexpected vectors")
        durations = {
            semconv.OLLAMA_TOTAL_DURATION_MS: body.total_duration,
            semconv.OLLAMA_LOAD_DURATION_MS: body.load_duration,
        }
        return EmbeddingResult(
            vectors=tuple(tuple(vector) for vector in body.embeddings),
            model=body.model,
            input_tokens=body.prompt_eval_count,
            provider_attributes={
                name: round(ns / NS_PER_MS, 3) for name, ns in durations.items() if ns is not None
            },
        )
