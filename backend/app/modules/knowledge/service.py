"""Knowledge lifecycle (ADR-035): uploads, immutable revisions, contributor-independent review and
publication, restoration and revocation. Every change writes its audit event in the same
transaction; refusals write none."""

import hashlib
import json
import logging
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID

from sqlalchemy import delete, func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.errors import AppError
from app.modules.audit.service import record_event
from app.modules.knowledge import ingestion
from app.modules.knowledge.models import (
    DocumentState,
    KnowledgeBase,
    KnowledgeChunk,
    KnowledgeChunkEmbedding,
    KnowledgeDocument,
    KnowledgeDocumentVersion,
    KnowledgeEmbeddingProfile,
    KnowledgeReview,
    KnowledgeRevision,
    KnowledgeRevisionContributor,
    KnowledgeRevisionDocument,
    RevisionStatus,
)
from app.modules.knowledge.retrieval import (
    KnowledgeIndexIncompleteError,
    active_profile,
    embedding_complete,
)
from app.modules.knowledge.schemas import (
    ChunkDetail,
    ChunkView,
    ContributorView,
    CreateKnowledgeBase,
    CreateRevision,
    DocumentSummary,
    DocumentVersionDetail,
    DocumentVersionSummary,
    KnowledgeBaseSummary,
    PublishRevision,
    ReviewDecision,
    ReviewView,
    RevisionDetail,
    RevisionMember,
    RevisionSummary,
    RevokeDocumentVersion,
    SubmitRevision,
    UploadDocument,
)

logger = logging.getLogger("aiops_hub.knowledge")

_DUPLICATE_REFS = text("""
    SELECT c.section_ref
    FROM knowledge_revision_documents m
    JOIN knowledge_chunks c ON c.document_version_id = m.document_version_id
    WHERE m.revision_id = :revision_id AND c.section_ref IS NOT NULL
    GROUP BY c.section_ref
    HAVING count(DISTINCT m.document_id) > 1
    ORDER BY c.section_ref
""")


class KnowledgeResourceNotFoundError(AppError):
    status_code = 404
    code = "knowledge_resource_not_found"
    public_message = "The knowledge base, document or revision was not found."


class KnowledgeConflictError(AppError):
    status_code = 409
    code = "knowledge_conflict"
    public_message = "A knowledge base with this key already exists."


class KnowledgeStateConflictError(AppError):
    status_code = 409
    code = "knowledge_revision_state_conflict"
    public_message = "This action is not allowed for the revision in its current state."


class KnowledgeRevisionEmptyError(AppError):
    status_code = 409
    code = "knowledge_revision_empty"
    public_message = "Add at least one document before submitting the revision."


class KnowledgeMemberUnavailableError(AppError):
    status_code = 409
    code = "knowledge_member_unavailable"
    public_message = "Only processed, unrevoked document versions can be added to a revision."


class KnowledgeRevokedContentError(AppError):
    status_code = 409
    code = "knowledge_revoked_content"
    public_message = "The revision contains revoked document versions and cannot be used."


class KnowledgeFindingsUnacknowledgedError(AppError):
    status_code = 422
    code = "knowledge_findings_unacknowledged"
    public_message = "Review and acknowledge the document findings before submitting."


class KnowledgeSelfApprovalError(AppError):
    status_code = 403
    code = "knowledge_self_approval_forbidden"
    public_message = (
        "You contributed to this revision, so you can't review it. Ask another knowledge "
        "reviewer or an administrator."
    )


class KnowledgeSelfPublishError(AppError):
    status_code = 403
    code = "knowledge_self_publish_forbidden"
    public_message = (
        "You contributed to this revision, so you can't publish it. Ask another knowledge "
        "publisher or an administrator."
    )


class KnowledgeManifestMismatchError(AppError):
    status_code = 409
    code = "knowledge_manifest_mismatch"
    public_message = "The revision differs from the one you reviewed. Reload it and review again."


class KnowledgePublishedChangedError(AppError):
    status_code = 409
    code = "knowledge_published_changed"
    public_message = "The published revision changed. Reload the history before confirming again."


class KnowledgeBaselineChangedError(AppError):
    status_code = 409
    code = "knowledge_baseline_changed"
    public_message = (
        "Another revision was published after this one was submitted. Create a new revision from "
        "the current published revision so its changes can be reviewed again."
    )


class AccountNames(Protocol):
    async def account_usernames(self, ids: set[UUID]) -> dict[UUID, str]: ...


class Wakeable(Protocol):
    def wake(self) -> None: ...


def profile_key(settings: Settings) -> str:
    return f"ollama:{settings.knowledge_embedding_model}:{settings.knowledge_embedding_dimensions}"


async def seed_embedding_profile(
    sessions: async_sessionmaker[AsyncSession], settings: Settings
) -> bool:
    """Create the active embedding profile from bootstrap settings when none exists."""
    async with sessions.begin() as session:
        current = await active_profile(session)
        if current is not None:
            if current.key != profile_key(settings):
                logger.warning("embedding profile differs from bootstrap settings; not changed")
            return False
        session.add(
            KnowledgeEmbeddingProfile(
                key=profile_key(settings),
                provider="ollama",
                model=settings.knowledge_embedding_model,
                dimensions=settings.knowledge_embedding_dimensions,
                query_prefix=settings.knowledge_embedding_query_prefix,
                document_prefix=settings.knowledge_embedding_document_prefix,
                status="active",
            )
        )
        return True


def manifest_digest(entries: list[tuple[str, int, str, str]], profile: str) -> str:
    payload = json.dumps(
        {"documents": sorted(entries), "profile": profile}, separators=(",", ":"), sort_keys=True
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _version_view(document_key: str, row: KnowledgeDocumentVersion) -> DocumentVersionSummary:
    return DocumentVersionSummary(
        id=row.id,
        document_key=document_key,
        version=row.version,
        title=row.title,
        media_type=row.media_type,
        classification=row.classification,
        state=row.state,
        failure_code=row.failure_code,
        source_bytes=row.source_bytes,
        original_sha256=row.original_sha256,
        normalized_sha256=row.normalized_sha256,
        effective_from=row.effective_from,
        review_due=row.review_due,
        precedence=row.precedence,
        chunk_count=row.chunk_count,
        findings=dict(row.findings),
        change_note=row.change_note,
        created_by=row.created_by,
        created_at=row.created_at,
        processed_at=row.processed_at,
        ingest_trace_id=row.ingest_trace_id,
        revoked=row.revoked_at is not None,
        revoked_at=row.revoked_at,
        revocation_reason=row.revocation_reason,
    )


def _revision_view(row: KnowledgeRevision, documents: int) -> RevisionSummary:
    return RevisionSummary(
        id=row.id,
        version=row.version,
        status=RevisionStatus(row.status).value,
        source_version=row.source_version,
        change_note=row.change_note,
        created_by=row.created_by,
        created_at=row.created_at,
        submitted_at=row.submitted_at,
        published_at=row.published_at,
        manifest_sha256=row.manifest_sha256,
        document_count=documents,
    )


async def _base(session: AsyncSession, key: str, *, lock: bool = False) -> KnowledgeBase:
    query = select(KnowledgeBase).where(KnowledgeBase.key == key)
    if lock:
        query = query.with_for_update()
    base = await session.scalar(query)
    if base is None:
        raise KnowledgeResourceNotFoundError()
    return base


async def _document(session: AsyncSession, base: KnowledgeBase, key: str) -> KnowledgeDocument:
    document = await session.scalar(
        select(KnowledgeDocument).where(
            KnowledgeDocument.knowledge_base_id == base.id, KnowledgeDocument.document_key == key
        )
    )
    if document is None:
        raise KnowledgeResourceNotFoundError()
    return document


async def _document_version(
    session: AsyncSession, document: KnowledgeDocument, number: int, *, lock: bool = False
) -> KnowledgeDocumentVersion:
    query = select(KnowledgeDocumentVersion).where(
        KnowledgeDocumentVersion.document_id == document.id,
        KnowledgeDocumentVersion.version == number,
    )
    if lock:
        query = query.with_for_update()
    version = await session.scalar(query)
    if version is None:
        raise KnowledgeResourceNotFoundError()
    return version


async def _revision(
    session: AsyncSession, base: KnowledgeBase, number: int, *, lock: bool = False
) -> KnowledgeRevision:
    query = select(KnowledgeRevision).where(
        KnowledgeRevision.knowledge_base_id == base.id, KnowledgeRevision.version == number
    )
    if lock:
        query = query.with_for_update()
    revision = await session.scalar(query)
    if revision is None:
        raise KnowledgeResourceNotFoundError()
    return revision


async def _published(session: AsyncSession, base: KnowledgeBase) -> KnowledgeRevision | None:
    published: KnowledgeRevision | None = await session.scalar(
        select(KnowledgeRevision)
        .where(
            KnowledgeRevision.knowledge_base_id == base.id,
            KnowledgeRevision.status == RevisionStatus.PUBLISHED.value,
        )
        .with_for_update()
    )
    return published


async def _members(
    session: AsyncSession, revision_id: UUID
) -> list[tuple[KnowledgeDocument, KnowledgeDocumentVersion]]:
    rows = await session.execute(
        select(KnowledgeDocument, KnowledgeDocumentVersion)
        .join(
            KnowledgeRevisionDocument,
            KnowledgeRevisionDocument.document_id == KnowledgeDocument.id,
        )
        .join(
            KnowledgeDocumentVersion,
            KnowledgeDocumentVersion.id == KnowledgeRevisionDocument.document_version_id,
        )
        .where(KnowledgeRevisionDocument.revision_id == revision_id)
        .order_by(KnowledgeDocumentVersion.precedence.desc(), KnowledgeDocument.document_key)
    )
    return [(document, version) for document, version in rows]


async def _contributors(session: AsyncSession, revision_id: UUID) -> set[UUID]:
    rows = await session.scalars(
        select(KnowledgeRevisionContributor.user_id).where(
            KnowledgeRevisionContributor.revision_id == revision_id
        )
    )
    return set(rows)


async def _contribute(session: AsyncSession, revision_id: UUID, user: UUID, reason: str) -> None:
    await session.execute(
        insert(KnowledgeRevisionContributor)
        .values(revision_id=revision_id, user_id=user, reason=reason)
        .on_conflict_do_nothing(
            index_elements=[
                KnowledgeRevisionContributor.revision_id,
                KnowledgeRevisionContributor.user_id,
            ]
        )
    )


async def _require_usable(
    session: AsyncSession, revision: KnowledgeRevision
) -> KnowledgeEmbeddingProfile:
    members = await _members(session, revision.id)
    if any(version.revoked_at is not None for _, version in members):
        raise KnowledgeRevokedContentError()
    profile = await active_profile(session)
    if profile is None or not await embedding_complete(session, revision.id, profile.id):
        raise KnowledgeIndexIncompleteError()
    return profile


class KnowledgeAdminService:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        accounts: AccountNames,
        worker: Wakeable | None = None,
    ) -> None:
        self.sessions = sessions
        self.accounts = accounts
        self.worker = worker

    # Directory used by prompt publication and readiness (public interface).
    async def base_id_for_key(self, key: str) -> UUID | None:
        async with self.sessions() as session:
            return await session.scalar(select(KnowledgeBase.id).where(KnowledgeBase.key == key))

    async def base_keys(self, ids: set[UUID]) -> dict[UUID, str]:
        if not ids:
            return {}
        async with self.sessions() as session:
            rows = await session.execute(
                select(KnowledgeBase.id, KnowledgeBase.key).where(KnowledgeBase.id.in_(ids))
            )
            return {base_id: key for base_id, key in rows}

    async def is_published(self, base_id: UUID) -> bool:
        async with self.sessions() as session:
            found = await session.scalar(
                select(KnowledgeRevision.id).where(
                    KnowledgeRevision.knowledge_base_id == base_id,
                    KnowledgeRevision.status == RevisionStatus.PUBLISHED.value,
                )
            )
            return found is not None

    async def list_bases(self) -> list[KnowledgeBaseSummary]:
        async with self.sessions() as session:
            bases = list(await session.scalars(select(KnowledgeBase).order_by(KnowledgeBase.name)))
            summaries = []
            for base in bases:
                revisions = list(
                    await session.scalars(
                        select(KnowledgeRevision).where(
                            KnowledgeRevision.knowledge_base_id == base.id
                        )
                    )
                )
                published = next(
                    (r for r in revisions if r.status == RevisionStatus.PUBLISHED.value), None
                )
                documents = await session.scalar(
                    select(func.count())
                    .select_from(KnowledgeDocument)
                    .where(KnowledgeDocument.knowledge_base_id == base.id)
                )
                revoked = 0
                if published is not None:
                    revoked = sum(
                        1
                        for _, version in await _members(session, published.id)
                        if version.revoked_at is not None
                    )
                summaries.append(
                    KnowledgeBaseSummary(
                        id=base.id,
                        key=base.key,
                        name=base.name,
                        description=base.description,
                        published_revision=published.version if published else None,
                        published_revision_id=published.id if published else None,
                        latest_revision=max((r.version for r in revisions), default=None),
                        documents=int(documents or 0),
                        awaiting_review=sum(
                            1 for r in revisions if r.status in ("in_review", "approved")
                        ),
                        revoked_in_published=revoked,
                        created_at=base.created_at,
                        updated_at=base.updated_at,
                    )
                )
            return summaries

    async def create_base(self, data: CreateKnowledgeBase, actor: UUID) -> KnowledgeBaseSummary:
        async with self.sessions.begin() as session:
            base = await session.scalar(
                insert(KnowledgeBase)
                .values(
                    key=data.key, name=data.name, description=data.description, created_by=actor
                )
                .on_conflict_do_nothing(index_elements=[KnowledgeBase.key])
                .returning(KnowledgeBase)
            )
            if base is None:
                raise KnowledgeConflictError()
            record_event(
                session,
                actor_id=actor,
                action="knowledge.base_created",
                target_type="knowledge_base",
                target_id=base.id,
            )
            return KnowledgeBaseSummary(
                id=base.id,
                key=base.key,
                name=base.name,
                description=base.description,
                published_revision=None,
                published_revision_id=None,
                latest_revision=None,
                documents=0,
                awaiting_review=0,
                revoked_in_published=0,
                created_at=base.created_at,
                updated_at=base.updated_at,
            )

    async def documents(self, key: str) -> list[DocumentSummary]:
        async with self.sessions() as session:
            base = await _base(session, key)
            documents = list(
                await session.scalars(
                    select(KnowledgeDocument)
                    .where(KnowledgeDocument.knowledge_base_id == base.id)
                    .order_by(KnowledgeDocument.document_key)
                )
            )
            result = []
            for document in documents:
                versions = list(
                    await session.scalars(
                        select(KnowledgeDocumentVersion)
                        .where(KnowledgeDocumentVersion.document_id == document.id)
                        .order_by(KnowledgeDocumentVersion.version.desc())
                    )
                )
                if versions:
                    result.append(
                        DocumentSummary(
                            id=document.id,
                            document_key=document.document_key,
                            latest=_version_view(document.document_key, versions[0]),
                            versions=len(versions),
                        )
                    )
            return result

    async def upload(self, key: str, data: UploadDocument, actor: UUID) -> DocumentVersionSummary:
        prepared = await ingestion.prepare(data.source_bytes(), data.media_type, data.title)
        async with self.sessions.begin() as session:
            base = await _base(session, key, lock=True)
            document = await session.scalar(
                select(KnowledgeDocument).where(
                    KnowledgeDocument.knowledge_base_id == base.id,
                    KnowledgeDocument.document_key == data.document_key,
                )
            )
            if document is None:
                document = KnowledgeDocument(
                    knowledge_base_id=base.id, document_key=data.document_key, created_by=actor
                )
                session.add(document)
                await session.flush()
            latest = await session.scalar(
                select(func.max(KnowledgeDocumentVersion.version)).where(
                    KnowledgeDocumentVersion.document_id == document.id
                )
            )
            version = KnowledgeDocumentVersion(
                document_id=document.id,
                version=(latest or 0) + 1,
                title=data.title,
                media_type=data.media_type,
                classification=data.classification,
                source_bytes=prepared.source_bytes,
                original_sha256=prepared.original_sha256,
                normalized_text=prepared.text,
                normalized_sha256=prepared.normalized_sha256,
                effective_from=data.effective_from,
                review_due=data.review_due,
                precedence=data.precedence,
                state=DocumentState.PROCESSING.value,
                findings=prepared.findings,
                chunker_version=ingestion.CHUNKER_VERSION,
                chunk_count=len(prepared.chunks),
                change_note=data.change_note,
                created_by=actor,
            )
            session.add(version)
            await session.flush()
            session.add_all(
                KnowledgeChunk(
                    document_version_id=version.id,
                    ordinal=chunk.ordinal,
                    section_path=chunk.section_path,
                    section_ref=chunk.section_ref,
                    char_start=chunk.char_start,
                    char_end=chunk.char_end,
                    content=chunk.content,
                    content_sha256=chunk.content_sha256,
                )
                for chunk in prepared.chunks
            )
            base.updated_at = datetime.now(UTC)
            record_event(
                session,
                actor_id=actor,
                action="knowledge.document_uploaded",
                target_type="knowledge_document_version",
                target_id=version.id,
                after={
                    "version": version.version,
                    "state": version.state,
                    "chunk_count": version.chunk_count,
                    "normalized_sha256": version.normalized_sha256,
                },
                change_note=data.change_note or None,
            )
            view = _version_view(document.document_key, version)
        if self.worker is not None:
            self.worker.wake()
        return view

    async def versions(self, key: str, document_key: str) -> list[DocumentVersionSummary]:
        async with self.sessions() as session:
            base = await _base(session, key)
            document = await _document(session, base, document_key)
            rows = await session.scalars(
                select(KnowledgeDocumentVersion)
                .where(KnowledgeDocumentVersion.document_id == document.id)
                .order_by(KnowledgeDocumentVersion.version.desc())
            )
            return [_version_view(document.document_key, row) for row in rows]

    async def version_detail(
        self, key: str, document_key: str, number: int
    ) -> DocumentVersionDetail:
        async with self.sessions() as session:
            base = await _base(session, key)
            document = await _document(session, base, document_key)
            version = await _document_version(session, document, number)
            return DocumentVersionDetail(
                **_version_view(document_key, version).model_dump(), text=version.normalized_text
            )

    async def chunks(self, key: str, document_key: str, number: int) -> list[ChunkView]:
        async with self.sessions() as session:
            base = await _base(session, key)
            document = await _document(session, base, document_key)
            version = await _document_version(session, document, number)
            profile = await active_profile(session)
            embedded: set[UUID] = set()
            if profile is not None:
                embedded = set(
                    await session.scalars(
                        select(KnowledgeChunkEmbedding.chunk_id)
                        .join(KnowledgeChunk, KnowledgeChunk.id == KnowledgeChunkEmbedding.chunk_id)
                        .where(
                            KnowledgeChunk.document_version_id == version.id,
                            KnowledgeChunkEmbedding.profile_id == profile.id,
                        )
                    )
                )
            rows = await session.scalars(
                select(KnowledgeChunk)
                .where(KnowledgeChunk.document_version_id == version.id)
                .order_by(KnowledgeChunk.ordinal)
            )
            return [
                ChunkView(
                    id=row.id,
                    ordinal=row.ordinal,
                    section_path=row.section_path,
                    section_ref=row.section_ref,
                    char_start=row.char_start,
                    char_end=row.char_end,
                    content=row.content,
                    content_sha256=row.content_sha256,
                    embedded=row.id in embedded,
                )
                for row in rows
            ]

    async def chunk_detail(self, chunk_id: UUID) -> ChunkDetail:
        async with self.sessions() as session:
            row = (
                await session.execute(
                    select(
                        KnowledgeChunk, KnowledgeDocumentVersion, KnowledgeDocument, KnowledgeBase
                    )
                    .join(
                        KnowledgeDocumentVersion,
                        KnowledgeDocumentVersion.id == KnowledgeChunk.document_version_id,
                    )
                    .join(
                        KnowledgeDocument,
                        KnowledgeDocument.id == KnowledgeDocumentVersion.document_id,
                    )
                    .join(KnowledgeBase, KnowledgeBase.id == KnowledgeDocument.knowledge_base_id)
                    .where(KnowledgeChunk.id == chunk_id)
                )
            ).one_or_none()
            if row is None:
                raise KnowledgeResourceNotFoundError()
            chunk, version, document, base = row
            revisions = await session.scalars(
                select(KnowledgeRevision.version)
                .join(
                    KnowledgeRevisionDocument,
                    KnowledgeRevisionDocument.revision_id == KnowledgeRevision.id,
                )
                .where(KnowledgeRevisionDocument.document_version_id == version.id)
                .order_by(KnowledgeRevision.version)
            )
            profile = await active_profile(session)
            embedded = profile is not None and (
                await session.scalar(
                    select(KnowledgeChunkEmbedding.chunk_id).where(
                        KnowledgeChunkEmbedding.chunk_id == chunk.id,
                        KnowledgeChunkEmbedding.profile_id == profile.id,
                    )
                )
                is not None
            )
            return ChunkDetail(
                id=chunk.id,
                ordinal=chunk.ordinal,
                section_path=chunk.section_path,
                section_ref=chunk.section_ref,
                char_start=chunk.char_start,
                char_end=chunk.char_end,
                content=chunk.content,
                content_sha256=chunk.content_sha256,
                embedded=embedded,
                document_key=document.document_key,
                document_title=version.title,
                document_version=version.version,
                document_version_id=version.id,
                knowledge_base_key=base.key,
                revoked=version.revoked_at is not None,
                revisions=list(revisions),
            )

    async def reprocess(
        self, key: str, document_key: str, number: int, note: str, actor: UUID
    ) -> DocumentVersionSummary:
        async with self.sessions.begin() as session:
            base = await _base(session, key)
            document = await _document(session, base, document_key)
            version = await _document_version(session, document, number, lock=True)
            if version.state != DocumentState.FAILED.value:
                raise KnowledgeStateConflictError()
            version.state = DocumentState.PROCESSING.value
            version.failure_code = None
            record_event(
                session,
                actor_id=actor,
                action="knowledge.document_reprocessed",
                target_type="knowledge_document_version",
                target_id=version.id,
                before={"version": version.version, "state": DocumentState.FAILED.value},
                after={"version": version.version, "state": version.state},
                change_note=note,
            )
            view = _version_view(document_key, version)
        if self.worker is not None:
            self.worker.wake()
        return view

    async def revoke(
        self, key: str, document_key: str, number: int, data: RevokeDocumentVersion, actor: UUID
    ) -> DocumentVersionSummary:
        async with self.sessions.begin() as session:
            base = await _base(session, key, lock=True)
            document = await _document(session, base, document_key)
            version = await _document_version(session, document, number, lock=True)
            if version.revoked_at is not None:
                raise KnowledgeStateConflictError()
            version.revoked_at = datetime.now(UTC)
            version.revoked_by = actor
            version.revocation_reason = data.reason
            base.updated_at = version.revoked_at
            record_event(
                session,
                actor_id=actor,
                action="knowledge.document_revoked",
                target_type="knowledge_document_version",
                target_id=version.id,
                before={"version": version.version, "revoked": False},
                after={"version": version.version, "revoked": True},
                change_note=data.change_note,
            )
            return _version_view(document_key, version)

    async def revisions(self, key: str) -> list[RevisionSummary]:
        async with self.sessions() as session:
            base = await _base(session, key)
            grouped = await session.execute(
                select(
                    KnowledgeRevisionDocument.revision_id,
                    func.count(KnowledgeRevisionDocument.document_id),
                )
                .where(KnowledgeRevisionDocument.knowledge_base_id == base.id)
                .group_by(KnowledgeRevisionDocument.revision_id)
            )
            counts = {revision_id: count for revision_id, count in grouped}
            rows = await session.scalars(
                select(KnowledgeRevision)
                .where(KnowledgeRevision.knowledge_base_id == base.id)
                .order_by(KnowledgeRevision.version.desc())
            )
            return [_revision_view(row, counts.get(row.id, 0)) for row in rows]

    async def revision_detail(self, key: str, number: int) -> RevisionDetail:
        async with self.sessions() as session:
            base = await _base(session, key)
            revision = await _revision(session, base, number)
            members = await _members(session, revision.id)
            contributor_rows = list(
                await session.scalars(
                    select(KnowledgeRevisionContributor)
                    .where(KnowledgeRevisionContributor.revision_id == revision.id)
                    .order_by(KnowledgeRevisionContributor.contributed_at)
                )
            )
            review = await session.scalar(
                select(KnowledgeReview).where(KnowledgeReview.revision_id == revision.id)
            )
            base_version = None
            if revision.base_published_revision_id is not None:
                base_version = await session.scalar(
                    select(KnowledgeRevision.version).where(
                        KnowledgeRevision.id == revision.base_published_revision_id
                    )
                )
            profile = await active_profile(session)
            complete = profile is not None and await embedding_complete(
                session, revision.id, profile.id
            )
            duplicates = list(await session.scalars(_DUPLICATE_REFS, {"revision_id": revision.id}))
        ids = {row.user_id for row in contributor_rows}
        if review is not None:
            ids.add(review.reviewer_id)
        names = await self.accounts.account_usernames(ids)
        summary = _revision_view(revision, len(members))
        return RevisionDetail(
            **summary.model_dump(),
            members=[
                RevisionMember(
                    document_id=document.id,
                    document_key=document.document_key,
                    document_version_id=version.id,
                    document_version=version.version,
                    title=version.title,
                    effective_from=version.effective_from,
                    precedence=version.precedence,
                    chunk_count=version.chunk_count,
                    revoked=version.revoked_at is not None,
                    findings=dict(version.findings),
                )
                for document, version in members
            ],
            contributors=[
                ContributorView(
                    user_id=row.user_id, username=names.get(row.user_id), reason=row.reason
                )
                for row in contributor_rows
            ],
            review=(
                ReviewView(
                    reviewer_id=review.reviewer_id,
                    reviewer_username=names.get(review.reviewer_id),
                    decision="approved" if review.decision == "approved" else "rejected",
                    note=review.note,
                    manifest_sha256=review.manifest_sha256,
                    evidence_trace_ids=list(review.evidence_trace_ids),
                    created_at=review.created_at,
                )
                if review is not None
                else None
            ),
            base_published_revision_id=revision.base_published_revision_id,
            base_published_version=base_version,
            published_by=revision.published_by,
            embedding_complete=complete,
            duplicate_section_refs=duplicates,
            revoked_members=sum(1 for _, version in members if version.revoked_at is not None),
        )

    async def create_revision(self, key: str, data: CreateRevision, actor: UUID) -> RevisionSummary:
        async with self.sessions.begin() as session:
            base = await _base(session, key, lock=True)
            members: list[tuple[KnowledgeDocument, KnowledgeDocumentVersion]] = []
            if data.source_version is not None:
                source = await _revision(session, base, data.source_version)
                members = [
                    (document, version)
                    for document, version in await _members(session, source.id)
                    if version.revoked_at is None
                ]
            latest = await session.scalar(
                select(func.max(KnowledgeRevision.version)).where(
                    KnowledgeRevision.knowledge_base_id == base.id
                )
            )
            revision = KnowledgeRevision(
                knowledge_base_id=base.id,
                version=(latest or 0) + 1,
                status=RevisionStatus.DRAFT.value,
                source_version=data.source_version,
                change_note=data.change_note,
                created_by=actor,
            )
            session.add(revision)
            await session.flush()
            session.add_all(
                KnowledgeRevisionDocument(
                    revision_id=revision.id,
                    knowledge_base_id=base.id,
                    document_id=document.id,
                    document_version_id=version.id,
                    added_by=actor,
                )
                for document, version in members
            )
            await _contribute(session, revision.id, actor, "created")
            base.updated_at = datetime.now(UTC)
            record_event(
                session,
                actor_id=actor,
                action="knowledge.revision_created",
                target_type="knowledge_revision",
                target_id=revision.id,
                after={
                    "version": revision.version,
                    "status": revision.status,
                    "source_version": data.source_version,
                    "document_count": len(members),
                },
                change_note=data.change_note or None,
            )
            return _revision_view(revision, len(members))

    async def set_member(
        self, key: str, number: int, document_key: str, document_version: int, actor: UUID
    ) -> RevisionSummary:
        async with self.sessions.begin() as session:
            base = await _base(session, key)
            revision = await _revision(session, base, number, lock=True)
            if revision.status != RevisionStatus.DRAFT.value:
                raise KnowledgeStateConflictError()
            document = await _document(session, base, document_key)
            version = await _document_version(session, document, document_version)
            if version.state != DocumentState.READY.value or version.revoked_at is not None:
                raise KnowledgeMemberUnavailableError()
            existing = await session.scalar(
                select(KnowledgeRevisionDocument).where(
                    KnowledgeRevisionDocument.revision_id == revision.id,
                    KnowledgeRevisionDocument.document_id == document.id,
                )
            )
            previous = None
            if existing is not None:
                if existing.document_version_id == version.id:
                    return _revision_view(revision, len(await _members(session, revision.id)))
                previous = existing.document_version_id
                await session.execute(
                    delete(KnowledgeRevisionDocument).where(
                        KnowledgeRevisionDocument.revision_id == revision.id,
                        KnowledgeRevisionDocument.document_id == document.id,
                    )
                )
            session.add(
                KnowledgeRevisionDocument(
                    revision_id=revision.id,
                    knowledge_base_id=base.id,
                    document_id=document.id,
                    document_version_id=version.id,
                    added_by=actor,
                )
            )
            await _contribute(session, revision.id, actor, "edited_membership")
            await session.flush()
            record_event(
                session,
                actor_id=actor,
                action="knowledge.member_set",
                target_type="knowledge_revision",
                target_id=revision.id,
                before={"version": revision.version, "replaced": previous is not None},
                after={"version": revision.version, "document_version": version.version},
            )
            return _revision_view(revision, len(await _members(session, revision.id)))

    async def remove_member(
        self, key: str, number: int, document_key: str, actor: UUID
    ) -> RevisionSummary:
        async with self.sessions.begin() as session:
            base = await _base(session, key)
            revision = await _revision(session, base, number, lock=True)
            if revision.status != RevisionStatus.DRAFT.value:
                raise KnowledgeStateConflictError()
            document = await _document(session, base, document_key)
            removed = await session.scalar(
                delete(KnowledgeRevisionDocument)
                .where(
                    KnowledgeRevisionDocument.revision_id == revision.id,
                    KnowledgeRevisionDocument.document_id == document.id,
                )
                .returning(KnowledgeRevisionDocument.document_version_id)
            )
            if removed is None:
                raise KnowledgeResourceNotFoundError()
            await _contribute(session, revision.id, actor, "edited_membership")
            record_event(
                session,
                actor_id=actor,
                action="knowledge.member_removed",
                target_type="knowledge_revision",
                target_id=revision.id,
                after={"version": revision.version},
            )
            return _revision_view(revision, len(await _members(session, revision.id)))

    async def submit(
        self, key: str, number: int, data: SubmitRevision, actor: UUID
    ) -> RevisionSummary:
        async with self.sessions.begin() as session:
            base = await _base(session, key, lock=True)
            revision = await _revision(session, base, number, lock=True)
            if revision.status != RevisionStatus.DRAFT.value:
                raise KnowledgeStateConflictError()
            members = await _members(session, revision.id)
            if not members:
                raise KnowledgeRevisionEmptyError()
            profile = await _require_usable(session, revision)
            acknowledged = set(data.acknowledged_findings)
            duplicates = list(await session.scalars(_DUPLICATE_REFS, {"revision_id": revision.id}))
            instruction_like = any("instruction_like" in v.findings for _, v in members)
            if (duplicates and "duplicate_section_refs" not in acknowledged) or (
                instruction_like and "instruction_like" not in acknowledged
            ):
                raise KnowledgeFindingsUnacknowledgedError()
            published = await _published(session, base)
            baseline: set[UUID] = set()
            if published is not None:
                baseline = {version.id for _, version in await _members(session, published.id)}
            await _contribute(session, revision.id, actor, "submitted")
            for _, version in members:
                if version.id not in baseline:
                    await _contribute(session, revision.id, version.created_by, "authored_document")
            revision.manifest_sha256 = manifest_digest(
                [
                    (
                        document.document_key,
                        version.version,
                        version.normalized_sha256,
                        version.chunker_version,
                    )
                    for document, version in members
                ],
                profile.key,
            )
            revision.base_published_revision_id = published.id if published else None
            revision.embedding_profile_id = profile.id
            revision.submitted_by = actor
            revision.submitted_at = datetime.now(UTC)
            revision.status = RevisionStatus.IN_REVIEW.value
            base.updated_at = revision.submitted_at
            await session.flush()
            record_event(
                session,
                actor_id=actor,
                action="knowledge.revision_submitted",
                target_type="knowledge_revision",
                target_id=revision.id,
                before={"version": revision.version, "status": RevisionStatus.DRAFT.value},
                after={
                    "version": revision.version,
                    "status": revision.status,
                    "document_count": len(members),
                    "manifest_sha256": revision.manifest_sha256,
                },
                change_note=data.change_note or None,
            )
            return _revision_view(revision, len(members))

    async def withdraw(self, key: str, number: int, note: str, actor: UUID) -> RevisionSummary:
        async with self.sessions.begin() as session:
            base = await _base(session, key, lock=True)
            revision = await _revision(session, base, number, lock=True)
            if revision.status not in ("draft", "in_review", "approved"):
                raise KnowledgeStateConflictError()
            before = revision.status
            revision.status = RevisionStatus.WITHDRAWN.value
            await session.flush()
            record_event(
                session,
                actor_id=actor,
                action="knowledge.revision_withdrawn",
                target_type="knowledge_revision",
                target_id=revision.id,
                before={"version": revision.version, "status": before},
                after={"version": revision.version, "status": revision.status},
                change_note=note,
            )
            return _revision_view(revision, len(await _members(session, revision.id)))

    async def review(
        self, key: str, number: int, data: ReviewDecision, actor: UUID, *, approve: bool
    ) -> RevisionSummary:
        async with self.sessions.begin() as session:
            base = await _base(session, key, lock=True)
            revision = await _revision(session, base, number, lock=True)
            if revision.status != RevisionStatus.IN_REVIEW.value:
                raise KnowledgeStateConflictError()
            if actor in await _contributors(session, revision.id):
                raise KnowledgeSelfApprovalError()
            if data.manifest_sha256 != revision.manifest_sha256:
                raise KnowledgeManifestMismatchError()
            decision = "approved" if approve else "rejected"
            session.add(
                KnowledgeReview(
                    revision_id=revision.id,
                    reviewer_id=actor,
                    decision=decision,
                    manifest_sha256=data.manifest_sha256,
                    note=data.note,
                    evidence_trace_ids=list(data.evidence_trace_ids),
                )
            )
            await session.flush()
            revision.status = (
                RevisionStatus.APPROVED.value if approve else RevisionStatus.REJECTED.value
            )
            await session.flush()
            record_event(
                session,
                actor_id=actor,
                action=f"knowledge.revision_{decision}",
                target_type="knowledge_revision",
                target_id=revision.id,
                before={"version": revision.version, "status": RevisionStatus.IN_REVIEW.value},
                after={
                    "version": revision.version,
                    "status": revision.status,
                    "manifest_sha256": revision.manifest_sha256,
                    "evidence_count": len(data.evidence_trace_ids),
                },
                change_note=data.note,
            )
            return _revision_view(revision, len(await _members(session, revision.id)))

    async def publish(
        self, key: str, number: int, data: PublishRevision, actor: UUID
    ) -> RevisionSummary:
        return await self._activate(key, number, data, actor, restore=False)

    async def restore(
        self, key: str, number: int, data: PublishRevision, actor: UUID
    ) -> RevisionSummary:
        return await self._activate(key, number, data, actor, restore=True)

    async def _activate(
        self, key: str, number: int, data: PublishRevision, actor: UUID, *, restore: bool
    ) -> RevisionSummary:
        async with self.sessions.begin() as session:
            base = await _base(session, key, lock=True)
            revision = await _revision(session, base, number, lock=True)
            expected = RevisionStatus.SUPERSEDED if restore else RevisionStatus.APPROVED
            if revision.status != expected.value:
                raise KnowledgeStateConflictError()
            # A restored revision was independently approved when first published (ADR-035).
            if not restore and actor in await _contributors(session, revision.id):
                raise KnowledgeSelfPublishError()
            current = await _published(session, base)
            current_id = current.id if current is not None else None
            if current_id != data.expected_published_id:
                raise KnowledgePublishedChangedError()
            if not restore and revision.base_published_revision_id != current_id:
                raise KnowledgeBaselineChangedError()
            await _require_usable(session, revision)
            now = datetime.now(UTC)
            if current is not None:
                current.status = RevisionStatus.SUPERSEDED.value
                current.superseded_at = now
                await session.flush()  # release the one-published index before activating
            revision.status = RevisionStatus.PUBLISHED.value
            revision.published_at = now
            revision.published_by = actor
            revision.superseded_at = None
            base.updated_at = now
            await session.flush()
            record_event(
                session,
                actor_id=actor,
                action="knowledge.restored" if restore else "knowledge.published",
                target_type="knowledge_revision",
                target_id=revision.id,
                before={"published_version": current.version if current is not None else None},
                after={"published_version": revision.version},
                change_note=data.change_note,
            )
            return _revision_view(revision, len(await _members(session, revision.id)))
