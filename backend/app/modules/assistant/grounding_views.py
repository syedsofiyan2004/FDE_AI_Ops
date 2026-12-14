"""Turn the engine's grounding result into the reference-application and Playground views."""

from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from app.modules.ai_engine.types import Grounding, Passage
from app.modules.assistant.schemas import GroundingStatusName, GroundingSummary, SourceReference

PUBLIC_EXCERPT_CHARS = 1200
RELATED_SECTIONS = 3


class PlaygroundPassage(BaseModel):
    label: str
    chunk_id: UUID
    document_version_id: UUID
    document_key: str
    document_title: str
    document_version: int
    section: str
    effective_from: date
    content_sha256: str
    similarity: float | None
    dense_rank: int | None
    lexical_rank: int | None
    excerpt: str


class PlaygroundCitation(BaseModel):
    label: str
    origin: Literal["model", "matched"]
    supported: bool
    support: float | None
    chunk_id: UUID


class PlaygroundKnowledge(BaseModel):
    base_key: str
    revision: int
    revision_id: UUID
    status: str
    strategy: Literal["full_context", "retrieval"]
    retrieval_mode: Literal["dense", "hybrid"] | None


class PlaygroundGrounding(BaseModel):
    status: GroundingStatusName
    reasons: list[str]
    knowledge: PlaygroundKnowledge
    passages: list[PlaygroundPassage]
    citations: list[PlaygroundCitation]
    invalid_labels: list[str]
    unsupported_figures: list[str]
    withheld_reply: str | None
    best_similarity: float | None
    min_similarity: float | None
    min_support: float | None
    context_chars: int
    dropped_for_budget: int
    sentences: int
    supported_sentences: int


def _source(label: str, passage: Passage) -> SourceReference:
    return SourceReference(
        label=label,
        number=int(label[1:]),
        document_title=passage.document_title,
        document_version=passage.document_version,
        section=passage.section,
        effective_from=passage.effective_from,
        excerpt=passage.content[:PUBLIC_EXCERPT_CHARS],
    )


def public_grounding(grounding: Grounding | None) -> GroundingSummary | None:
    if grounding is None:
        return None
    sources = [_source(c.label, c.passage) for c in grounding.citations if c.supported]
    related: list[SourceReference] = []
    if grounding.status == "suppressed":
        cited = {source.label for source in sources}
        related = [
            _source(f"S{index}", passage)
            for index, passage in enumerate(grounding.passages, start=1)
            if f"S{index}" not in cited
        ][:RELATED_SECTIONS]
    return GroundingSummary(
        status=grounding.status,
        knowledge_revision=grounding.knowledge.revision,
        sources=sources,
        related_sections=related,
        unverified_labels=[
            *grounding.invalid_labels,
            *(c.label for c in grounding.citations if c.origin == "model" and not c.supported),
        ],
    )


def playground_grounding(grounding: Grounding | None) -> PlaygroundGrounding | None:
    if grounding is None:
        return None
    knowledge = grounding.knowledge
    return PlaygroundGrounding(
        status=grounding.status,
        reasons=list(grounding.reasons),
        knowledge=PlaygroundKnowledge(
            base_key=knowledge.base_key,
            revision=knowledge.revision,
            revision_id=knowledge.revision_id,
            status=knowledge.status,
            strategy=grounding.strategy,
            retrieval_mode=grounding.retrieval_mode,
        ),
        passages=[
            PlaygroundPassage(
                label=f"S{index}",
                chunk_id=passage.chunk_id,
                document_version_id=passage.document_version_id,
                document_key=passage.document_key,
                document_title=passage.document_title,
                document_version=passage.document_version,
                section=passage.section,
                effective_from=passage.effective_from,
                content_sha256=passage.content_sha256,
                similarity=None if passage.similarity is None else round(passage.similarity, 4),
                dense_rank=passage.dense_rank,
                lexical_rank=passage.lexical_rank,
                excerpt=passage.content[:PUBLIC_EXCERPT_CHARS],
            )
            for index, passage in enumerate(grounding.passages, start=1)
        ],
        citations=[
            PlaygroundCitation(
                label=citation.label,
                origin=citation.origin,
                supported=citation.supported,
                support=citation.support,
                chunk_id=citation.passage.chunk_id,
            )
            for citation in grounding.citations
        ],
        invalid_labels=list(grounding.invalid_labels),
        unsupported_figures=list(grounding.unsupported_figures),
        withheld_reply=grounding.withheld_reply,
        best_similarity=(
            None if grounding.best_similarity is None else round(grounding.best_similarity, 4)
        ),
        min_similarity=grounding.min_similarity,
        min_support=grounding.min_support,
        context_chars=grounding.context_chars,
        dropped_for_budget=grounding.dropped_for_budget,
        sentences=grounding.sentences,
        supported_sentences=grounding.supported_sentences,
    )
