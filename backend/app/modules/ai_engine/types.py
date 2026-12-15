from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Literal, Protocol
from uuid import UUID

from opentelemetry.util.types import AttributeValue

ChatRole = Literal["system", "user", "assistant"]
Channel = Literal["employee_assistant", "admin_playground"]
Provider = Literal["ollama", "bedrock"]
KnowledgeStrategy = Literal["full_context", "retrieval"]
RetrievalMode = Literal["dense", "hybrid"]
EmbeddingPurpose = Literal["query", "document"]
GroundingStatus = Literal["verified", "partially_verified", "unverified", "abstained", "suppressed"]


@dataclass(frozen=True, slots=True)
class ChatMessage:
    role: ChatRole
    content: str


@dataclass(frozen=True, slots=True)
class ChatCompletion:
    text: str
    response_model: str | None
    finish_reason: str | None
    input_tokens: int | None
    output_tokens: int | None
    provider_attributes: Mapping[str, AttributeValue] = field(default_factory=dict)


class ChatBackend(Protocol):
    """A model provider the engine can call. Implementations raise `LLM*Error` on failure."""

    @property
    def provider_name(self) -> str: ...

    @property
    def server_address(self) -> str: ...

    @property
    def server_port(self) -> int: ...

    async def chat(
        self,
        *,
        settings: ModelSettings,
        messages: Sequence[ChatMessage],
    ) -> ChatCompletion: ...


@dataclass(frozen=True, slots=True)
class EmbeddingResult:
    vectors: tuple[tuple[float, ...], ...] = field(repr=False)
    model: str
    input_tokens: int | None
    provider_attributes: Mapping[str, AttributeValue] = field(default_factory=dict)


class EmbeddingBackend(Protocol):
    """A local embedding model. Only `ai_engine` adapters perform the model I/O (ADR-034)."""

    @property
    def model(self) -> str: ...

    @property
    def dimensions(self) -> int: ...

    @property
    def provider_name(self) -> str: ...

    @property
    def server_address(self) -> str: ...

    @property
    def server_port(self) -> int: ...

    async def embed(
        self, *, inputs: Sequence[str], purpose: EmbeddingPurpose
    ) -> EmbeddingResult: ...


@dataclass(frozen=True, slots=True)
class RetrievalSettings:
    mode: RetrievalMode = "hybrid"
    top_k: int = 4
    candidates: int = 20
    min_similarity: float = 0.55
    min_support: float = 0.6
    max_context_chars: int = 8000


@dataclass(frozen=True, slots=True)
class ModelSettings:
    model: str
    temperature: float | None
    max_output_tokens: int
    timeout_seconds: float
    keep_alive: str | None
    version: int
    version_id: UUID | None = None
    provider: Provider = "ollama"
    context_window: int | None = None
    seed: int | None = None
    retrieval: RetrievalSettings = field(default_factory=RetrievalSettings)


@dataclass(frozen=True, slots=True)
class KnowledgeBinding:
    base_id: UUID
    strategy: KnowledgeStrategy


@dataclass(frozen=True, slots=True)
class KnowledgeSelector:
    """`revision=None` selects the published revision; a number is allowed only in Playground."""

    revision: int | None = None


@dataclass(frozen=True, slots=True)
class ResolvedKnowledge:
    base_id: UUID
    base_key: str
    revision_id: UUID
    revision: int
    status: str
    profile_id: UUID

    @property
    def state(self) -> Literal["published", "unpublished"]:
        return "published" if self.status == "published" else "unpublished"


@dataclass(frozen=True, slots=True)
class Passage:
    chunk_id: UUID
    document_version_id: UUID
    document_key: str
    document_title: str
    document_version: int
    section: str
    section_ref: str | None
    effective_from: date
    precedence: int
    content: str = field(repr=False)
    content_sha256: str
    embedding: tuple[float, ...] = field(default=(), repr=False)
    similarity: float | None = None
    dense_rank: int | None = None
    lexical_rank: int | None = None


@dataclass(frozen=True, slots=True)
class SearchResult:
    passages: tuple[Passage, ...]
    dense_candidates: int
    lexical_candidates: int
    # Sections excluded because a higher-precedence member document has the same reference.
    superseded: int = 0


@dataclass(frozen=True, slots=True)
class LoadedContext:
    passages: tuple[Passage, ...]
    superseded: int = 0


class KnowledgeSource(Protocol):
    async def resolve(self, base_id: UUID, selector: KnowledgeSelector) -> ResolvedKnowledge: ...

    async def search(
        self,
        knowledge: ResolvedKnowledge,
        *,
        query_text: str,
        query_vector: Sequence[float],
        settings: RetrievalSettings,
    ) -> SearchResult: ...

    async def passages(self, knowledge: ResolvedKnowledge) -> LoadedContext: ...


@dataclass(frozen=True, slots=True)
class Citation:
    label: str
    passage: Passage
    origin: Literal["model", "matched"]
    supported: bool
    support: float | None


@dataclass(frozen=True, slots=True)
class Grounding:
    status: GroundingStatus
    knowledge: ResolvedKnowledge
    strategy: KnowledgeStrategy
    retrieval_mode: RetrievalMode | None
    passages: tuple[Passage, ...]
    citations: tuple[Citation, ...] = ()
    invalid_labels: tuple[str, ...] = ()
    unsupported_figures: tuple[str, ...] = ()
    reasons: tuple[str, ...] = ()
    withheld_reply: str | None = field(default=None, repr=False)
    best_similarity: float | None = None
    min_similarity: float | None = None
    min_support: float | None = None
    context_chars: int = 0
    dropped_for_budget: int = 0
    sentences: int = 0
    supported_sentences: int = 0


@dataclass(frozen=True, slots=True)
class RetrievalPreview:
    knowledge: ResolvedKnowledge
    passages: tuple[Passage, ...]
    best_similarity: float | None
    abstained: bool
    settings: RetrievalSettings
    trace_id: str


@dataclass(frozen=True, slots=True)
class ExecutionRequest:
    prompt_key: str
    user_message: str
    channel: Channel
    history: Sequence[ChatMessage] = ()
    prompt_version: int | None = None
    knowledge: KnowledgeSelector | None = None


@dataclass(frozen=True, slots=True)
class ExecutionResult:
    output_text: str
    prompt_key: str
    prompt_version: int
    configuration: ModelSettings
    model: str | None
    finish_reason: str | None
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: int
    trace_id: str
    grounding: Grounding | None = None
