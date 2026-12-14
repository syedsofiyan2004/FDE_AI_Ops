"""In-process embedding worker (ADR-034). Restart-safe: document versions stay `processing` until
every chunk has an embedding for the active profile, and the loop resumes them after a restart.

The packaged API runs one worker process, so one loop handles jobs in order. The embedding call is
made through the injected `ai_engine` port; this module performs no model I/O itself.
"""

import asyncio
import contextlib
import logging
from datetime import UTC, datetime
from uuid import UUID

from opentelemetry import trace
from opentelemetry.trace import SpanKind, TracerProvider
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core import semconv
from app.core.errors import AppError
from app.core.telemetry import format_trace_id, mark_span_error
from app.modules.ai_engine.types import EmbeddingBackend
from app.modules.knowledge.ingestion import embedding_text
from app.modules.knowledge.models import DocumentState, KnowledgeDocumentVersion
from app.modules.knowledge.retrieval import active_profile
from app.modules.knowledge.vector import vector_literal

logger = logging.getLogger("aiops_hub.knowledge.worker")
BATCH_SIZE = 16

_MISSING = text("""
    SELECT c.id, c.section_path, c.content
    FROM knowledge_chunks c
    LEFT JOIN knowledge_chunk_embeddings e ON e.chunk_id = c.id AND e.profile_id = :profile_id
    WHERE c.document_version_id = :version_id AND e.chunk_id IS NULL
    ORDER BY c.ordinal
""")

_INSERT = text("""
    INSERT INTO knowledge_chunk_embeddings (chunk_id, profile_id, dimensions, embedding)
    VALUES (:chunk_id, :profile_id, :dimensions, CAST(CAST(:embedding AS text) AS vector))
    ON CONFLICT DO NOTHING
""")


class EmbeddingWorker:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        embeddings: EmbeddingBackend,
        *,
        poll_seconds: float,
        tracer_provider: TracerProvider | None = None,
    ) -> None:
        self._sessions = sessions
        self._embeddings = embeddings
        self._poll = poll_seconds
        self._event = asyncio.Event()
        self._tracer = trace.get_tracer("aiops_hub.knowledge", tracer_provider=tracer_provider)

    def wake(self) -> None:
        self._event.set()

    async def run(self) -> None:
        while True:
            try:
                handled = await self.process_next()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # the loop must survive; details stay out of logs
                logger.error("knowledge worker iteration failed type=%s", type(exc).__qualname__)
                handled = False
            if handled:
                continue
            self._event.clear()
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._event.wait(), timeout=self._poll)

    async def process_next(self) -> bool:
        async with self._sessions() as session:
            version_id = await session.scalar(
                select(KnowledgeDocumentVersion.id)
                .where(KnowledgeDocumentVersion.state == DocumentState.PROCESSING.value)
                .order_by(KnowledgeDocumentVersion.created_at)
                .limit(1)
            )
            profile = await active_profile(session)
        if version_id is None or profile is None:
            return False
        await self._process(version_id, profile.id)
        return True

    async def _process(self, version_id: UUID, profile_id: UUID) -> None:
        with self._tracer.start_as_current_span(
            semconv.KNOWLEDGE_INGEST_SPAN,
            kind=SpanKind.INTERNAL,
            attributes={
                semconv.AIOPS_KNOWLEDGE_DOCUMENT_VERSION_ID: str(version_id),
                semconv.AIOPS_KNOWLEDGE_PROFILE_ID: str(profile_id),
            },
            record_exception=False,
            set_status_on_exception=False,
        ) as span:
            trace_id = format_trace_id(span.get_span_context().trace_id)
            failure: str | None = None
            embedded = 0
            try:
                async with self._sessions() as session:
                    rows = (
                        await session.execute(
                            _MISSING, {"version_id": version_id, "profile_id": profile_id}
                        )
                    ).all()
                for start in range(0, len(rows), BATCH_SIZE):
                    batch = rows[start : start + BATCH_SIZE]
                    inputs = [embedding_text(row.section_path, row.content) for row in batch]
                    result = await self._embed(inputs)
                    async with self._sessions.begin() as session:
                        for row, vector in zip(batch, result, strict=True):
                            await session.execute(
                                _INSERT,
                                {
                                    "chunk_id": row.id,
                                    "profile_id": profile_id,
                                    "dimensions": len(vector),
                                    "embedding": vector_literal(vector),
                                },
                            )
                    embedded += len(batch)
            except AppError as exc:
                failure = exc.code
            except Exception as exc:
                failure = "embedding_failed"
                logger.error("knowledge embedding failed type=%s", type(exc).__qualname__)
            span.set_attribute(semconv.AIOPS_KNOWLEDGE_CHUNKS, embedded)
            if failure is not None:
                mark_span_error(span, failure)
            async with self._sessions.begin() as session:
                version = await session.get(
                    KnowledgeDocumentVersion, version_id, with_for_update=True
                )
                if version is not None and version.state == DocumentState.PROCESSING.value:
                    version.state = (
                        DocumentState.FAILED.value if failure else DocumentState.READY.value
                    )
                    version.failure_code = failure
                    version.processed_at = datetime.now(UTC)
                    version.ingest_trace_id = trace_id

    async def _embed(self, inputs: list[str]) -> tuple[tuple[float, ...], ...]:
        backend = self._embeddings
        with self._tracer.start_as_current_span(
            f"{semconv.OPERATION_EMBEDDINGS} {backend.model}",
            kind=SpanKind.CLIENT,
            attributes={
                semconv.GEN_AI_OPERATION_NAME: semconv.OPERATION_EMBEDDINGS,
                semconv.GEN_AI_PROVIDER_NAME: backend.provider_name,
                semconv.GEN_AI_REQUEST_MODEL: backend.model,
                semconv.SERVER_ADDRESS: backend.server_address,
                semconv.SERVER_PORT: backend.server_port,
                semconv.AIOPS_EMBEDDING_PURPOSE: "document",
                semconv.AIOPS_EMBEDDING_INPUTS: len(inputs),
                semconv.AIOPS_EMBEDDING_DIMENSIONS: backend.dimensions,
            },
            record_exception=False,
            set_status_on_exception=False,
        ) as span:
            try:
                result = await backend.embed(inputs=inputs, purpose="document")
            except AppError as exc:
                mark_span_error(span, exc.code)
                raise
            if result.input_tokens is not None:
                span.set_attribute(semconv.GEN_AI_USAGE_INPUT_TOKENS, result.input_tokens)
            return result.vectors
