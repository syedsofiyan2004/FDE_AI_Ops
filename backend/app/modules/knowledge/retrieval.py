"""Knowledge source for the shared engine (ADR-033): revision resolution, exact dense search fused
with PostgreSQL full-text search, and full-context passage loading.

Only the resolved revision's members are searched, revoked document versions are excluded on every
query (fail closed), and the query vector and text travel only as bound parameters.

A section reference identifies one rule. When two member documents carry the same reference, only
the document with the higher precedence (then the later effective date) is evidence; the other
section is superseded and never reaches the model (ADR-040). Reviewers acknowledge duplicate
references when they submit a revision.
"""

from collections.abc import Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.errors import AppError
from app.modules.ai_engine.types import (
    KnowledgeSelector,
    LoadedContext,
    Passage,
    ResolvedKnowledge,
    RetrievalSettings,
    SearchResult,
)
from app.modules.knowledge.models import (
    KnowledgeBase,
    KnowledgeEmbeddingProfile,
    KnowledgeRevision,
    RevisionStatus,
)
from app.modules.knowledge.vector import parse_vector, vector_literal

_COMPLETENESS = text("""
    SELECT count(c.id) AS chunks, count(e.chunk_id) AS embedded
    FROM knowledge_revision_documents m
    JOIN knowledge_document_versions dv ON dv.id = m.document_version_id
    JOIN knowledge_chunks c ON c.document_version_id = m.document_version_id
    LEFT JOIN knowledge_chunk_embeddings e
        ON e.chunk_id = c.id AND e.profile_id = :profile_id
    WHERE m.revision_id = :revision_id AND dv.revoked_at IS NULL
""")

# `member_chunks` and `members` are identical in both queries below: keep them in step.
_SEARCH = text("""
    WITH member_chunks AS (
        SELECT c.id, c.search_vector, c.section_ref, dv.document_id, dv.precedence,
               dv.effective_from
        FROM knowledge_revision_documents m
        JOIN knowledge_document_versions dv ON dv.id = m.document_version_id
        JOIN knowledge_chunks c ON c.document_version_id = m.document_version_id
        WHERE m.revision_id = :revision_id AND dv.revoked_at IS NULL
    ),
    members AS (
        SELECT mc.id, mc.search_vector
        FROM member_chunks mc
        WHERE mc.section_ref IS NULL OR NOT EXISTS (
            SELECT 1 FROM member_chunks other
            WHERE other.section_ref = mc.section_ref
              AND other.document_id <> mc.document_id
              AND (other.precedence > mc.precedence
                   OR (other.precedence = mc.precedence
                       AND other.effective_from > mc.effective_from))
        )
    ),
    dense AS (
        SELECT mb.id,
               1 - (e.embedding <=> CAST(CAST(:query_vector AS text) AS vector)) AS similarity,
               row_number() OVER (
                   ORDER BY e.embedding <=> CAST(CAST(:query_vector AS text) AS vector), mb.id
               ) AS rnk
        FROM members mb
        JOIN knowledge_chunk_embeddings e ON e.chunk_id = mb.id AND e.profile_id = :profile_id
        ORDER BY rnk
        LIMIT :candidates
    ),
    lexical AS (
        SELECT mb.id,
               row_number() OVER (
                   ORDER BY ts_rank_cd(mb.search_vector, q.query) DESC, mb.id
               ) AS rnk
        FROM members mb,
             websearch_to_tsquery('english', CAST(:query_text AS text)) AS q(query)
        WHERE CAST(:hybrid AS boolean) AND mb.search_vector @@ q.query
        ORDER BY rnk
        LIMIT :candidates
    ),
    fused AS (
        SELECT COALESCE(d.id, l.id) AS id, d.similarity, d.rnk AS dense_rank,
               l.rnk AS lexical_rank,
               COALESCE(1.0 / (60 + d.rnk), 0) + COALESCE(1.0 / (60 + l.rnk), 0)
                   AS score
        FROM dense d FULL OUTER JOIN lexical l ON l.id = d.id
    )
    SELECT c.id AS chunk_id, c.document_version_id, doc.document_key, dv.title, dv.version,
           c.section_path, c.section_ref, dv.effective_from, dv.precedence, c.content,
           c.content_sha256, CAST(e.embedding AS text) AS embedding,
           f.similarity, f.dense_rank, f.lexical_rank,
           (SELECT count(*) FROM dense) AS dense_count,
           (SELECT count(*) FROM lexical) AS lexical_count,
           (SELECT count(*) FROM member_chunks) - (SELECT count(*) FROM members)
               AS superseded_count
    FROM fused f
    JOIN knowledge_chunks c ON c.id = f.id
    JOIN knowledge_document_versions dv ON dv.id = c.document_version_id
    JOIN knowledge_documents doc ON doc.id = dv.document_id
    JOIN knowledge_chunk_embeddings e ON e.chunk_id = c.id AND e.profile_id = :profile_id
    ORDER BY f.score DESC, f.dense_rank NULLS LAST, c.id
    LIMIT :top_k
""")

_ALL_PASSAGES = text("""
    WITH member_chunks AS (
        SELECT c.id, c.search_vector, c.section_ref, dv.document_id, dv.precedence,
               dv.effective_from
        FROM knowledge_revision_documents m
        JOIN knowledge_document_versions dv ON dv.id = m.document_version_id
        JOIN knowledge_chunks c ON c.document_version_id = m.document_version_id
        WHERE m.revision_id = :revision_id AND dv.revoked_at IS NULL
    ),
    members AS (
        SELECT mc.id, mc.search_vector
        FROM member_chunks mc
        WHERE mc.section_ref IS NULL OR NOT EXISTS (
            SELECT 1 FROM member_chunks other
            WHERE other.section_ref = mc.section_ref
              AND other.document_id <> mc.document_id
              AND (other.precedence > mc.precedence
                   OR (other.precedence = mc.precedence
                       AND other.effective_from > mc.effective_from))
        )
    )
    SELECT c.id AS chunk_id, c.document_version_id, doc.document_key, dv.title, dv.version,
           c.section_path, c.section_ref, dv.effective_from, dv.precedence, c.content,
           c.content_sha256, CAST(e.embedding AS text) AS embedding,
           (SELECT count(*) FROM member_chunks) - (SELECT count(*) FROM members)
               AS superseded_count
    FROM members mb
    JOIN knowledge_chunks c ON c.id = mb.id
    JOIN knowledge_document_versions dv ON dv.id = c.document_version_id
    JOIN knowledge_documents doc ON doc.id = dv.document_id
    JOIN knowledge_chunk_embeddings e ON e.chunk_id = c.id AND e.profile_id = :profile_id
    ORDER BY dv.precedence DESC, doc.document_key, c.ordinal
""")


class KnowledgeNotPublishedError(AppError):
    status_code = 503
    code = "knowledge_not_published"
    public_message = "No knowledge has been published for this assistant yet. Contact the operator."


class KnowledgeRevisionNotFoundError(AppError):
    status_code = 404
    code = "knowledge_revision_not_found"
    public_message = "That knowledge revision does not exist."


class KnowledgeIndexIncompleteError(AppError):
    status_code = 503
    code = "knowledge_index_incomplete"
    public_message = "The knowledge revision is still being indexed. Try again shortly."


def _passage(row: Any) -> Passage:
    return Passage(
        chunk_id=row.chunk_id,
        document_version_id=row.document_version_id,
        document_key=row.document_key,
        document_title=row.title,
        document_version=row.version,
        section=row.section_path,
        section_ref=row.section_ref,
        effective_from=row.effective_from,
        precedence=row.precedence,
        content=row.content,
        content_sha256=row.content_sha256,
        embedding=parse_vector(row.embedding),
        similarity=None if getattr(row, "similarity", None) is None else float(row.similarity),
        dense_rank=getattr(row, "dense_rank", None),
        lexical_rank=getattr(row, "lexical_rank", None),
    )


async def active_profile(session: AsyncSession) -> KnowledgeEmbeddingProfile | None:
    profile: KnowledgeEmbeddingProfile | None = await session.scalar(
        select(KnowledgeEmbeddingProfile).where(KnowledgeEmbeddingProfile.status == "active")
    )
    return profile


async def embedding_complete(session: AsyncSession, revision_id: UUID, profile_id: UUID) -> bool:
    row = (
        await session.execute(_COMPLETENESS, {"revision_id": revision_id, "profile_id": profile_id})
    ).one()
    return bool(row.chunks == row.embedded)


class KnowledgeRetriever:
    """Implements `ai_engine.types.KnowledgeSource`."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def resolve(self, base_id: UUID, selector: KnowledgeSelector) -> ResolvedKnowledge:
        condition = (
            KnowledgeRevision.status == RevisionStatus.PUBLISHED.value
            if selector.revision is None
            else KnowledgeRevision.version == selector.revision
        )
        async with self._sessions() as session:
            row = (
                await session.execute(
                    select(
                        KnowledgeRevision.id,
                        KnowledgeRevision.version,
                        KnowledgeRevision.status,
                        KnowledgeBase.key,
                    )
                    .join(KnowledgeBase, KnowledgeBase.id == KnowledgeRevision.knowledge_base_id)
                    .where(KnowledgeRevision.knowledge_base_id == base_id, condition)
                )
            ).one_or_none()
            if row is None:
                raise (
                    KnowledgeNotPublishedError()
                    if selector.revision is None
                    else KnowledgeRevisionNotFoundError()
                )
            profile = await active_profile(session)
            if profile is None or not await embedding_complete(session, row.id, profile.id):
                raise KnowledgeIndexIncompleteError()
        return ResolvedKnowledge(
            base_id=base_id,
            base_key=row.key,
            revision_id=row.id,
            revision=row.version,
            status=row.status,
            profile_id=profile.id,
        )

    async def search(
        self,
        knowledge: ResolvedKnowledge,
        *,
        query_text: str,
        query_vector: Sequence[float],
        settings: RetrievalSettings,
    ) -> SearchResult:
        async with self._sessions() as session:
            rows = (
                await session.execute(
                    _SEARCH,
                    {
                        "revision_id": knowledge.revision_id,
                        "profile_id": knowledge.profile_id,
                        "query_vector": vector_literal(query_vector),
                        "query_text": query_text,
                        "hybrid": settings.mode == "hybrid",
                        "candidates": settings.candidates,
                        "top_k": settings.top_k,
                    },
                )
            ).all()
        return SearchResult(
            passages=tuple(_passage(row) for row in rows),
            dense_candidates=int(rows[0].dense_count) if rows else 0,
            lexical_candidates=int(rows[0].lexical_count) if rows else 0,
            superseded=int(rows[0].superseded_count) if rows else 0,
        )

    async def passages(self, knowledge: ResolvedKnowledge) -> LoadedContext:
        async with self._sessions() as session:
            rows = (
                await session.execute(
                    _ALL_PASSAGES,
                    {"revision_id": knowledge.revision_id, "profile_id": knowledge.profile_id},
                )
            ).all()
        return LoadedContext(
            passages=tuple(_passage(row) for row in rows),
            superseded=int(rows[0].superseded_count) if rows else 0,
        )

    async def count_published(self, base_id: UUID) -> int:
        async with self._sessions() as session:
            return int(
                await session.scalar(
                    select(func.count())
                    .select_from(KnowledgeRevision)
                    .where(
                        KnowledgeRevision.knowledge_base_id == base_id,
                        KnowledgeRevision.status == RevisionStatus.PUBLISHED.value,
                    )
                )
                or 0
            )
