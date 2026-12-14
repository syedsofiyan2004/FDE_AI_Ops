"""Knowledge Base tables (ADR-032, ADR-035). Content is immutable once written; revisions freeze
on submission. Cross-row lifecycle rules are also enforced by triggers in migration 0004."""

from datetime import date, datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    PrimaryKeyConstraint,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import KNOWLEDGE_KEY_PATTERN
from app.db.base import Base
from app.modules.knowledge.vector import Vector

SHA256_PATTERN = "^[0-9a-f]{64}$"
MEDIA_TYPES = (
    "text/markdown",
    "text/plain",
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
)
MAX_SOURCE_BYTES = 196_608
MAX_NORMALIZED_BYTES = 393_216


class DocumentState(StrEnum):
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class RevisionStatus(StrEnum):
    DRAFT = "draft"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    PUBLISHED = "published"
    SUPERSEDED = "superseded"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


def _in(column: str, values: tuple[str, ...]) -> str:
    quoted = ", ".join(f"'{value}'" for value in values)
    return f"{column} IN ({quoted})"


class KnowledgeBase(Base):
    __tablename__ = "knowledge_bases"
    __table_args__ = (
        CheckConstraint(f"key ~ '{KNOWLEDGE_KEY_PATTERN}'", name="key_format"),
        CheckConstraint("length(btrim(name)) > 0", name="name_not_blank"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    key: Mapped[str] = mapped_column(String(100), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, server_default="")
    created_by: Mapped[UUID]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"
    __table_args__ = (
        UniqueConstraint("knowledge_base_id", "document_key"),
        UniqueConstraint("id", "knowledge_base_id", name="uq_knowledge_documents_id_base"),
        CheckConstraint(f"document_key ~ '{KNOWLEDGE_KEY_PATTERN}'", name="document_key_format"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    knowledge_base_id: Mapped[UUID] = mapped_column(
        ForeignKey("knowledge_bases.id", ondelete="RESTRICT")
    )
    document_key: Mapped[str] = mapped_column(String(100))
    created_by: Mapped[UUID]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class KnowledgeDocumentVersion(Base):
    __tablename__ = "knowledge_document_versions"
    __table_args__ = (
        UniqueConstraint("document_id", "version"),
        UniqueConstraint("id", "document_id", name="uq_knowledge_document_versions_id_document"),
        UniqueConstraint("id", "state", name="uq_knowledge_document_versions_id_state"),
        CheckConstraint("version >= 1", name="version_positive"),
        CheckConstraint(_in("media_type", MEDIA_TYPES), name="media_type_valid"),
        CheckConstraint("classification IN ('synthetic')", name="classification_synthetic_only"),
        CheckConstraint(
            f"octet_length(normalized_text) BETWEEN 1 AND {MAX_NORMALIZED_BYTES}",
            name="normalized_text_size",
        ),
        CheckConstraint(
            f"source_bytes BETWEEN 1 AND {MAX_SOURCE_BYTES}", name="source_bytes_range"
        ),
        CheckConstraint(f"original_sha256 ~ '{SHA256_PATTERN}'", name="original_sha256_format"),
        CheckConstraint(f"normalized_sha256 ~ '{SHA256_PATTERN}'", name="normalized_sha256_format"),
        CheckConstraint("length(btrim(title)) > 0", name="title_not_blank"),
        CheckConstraint("precedence BETWEEN 1 AND 1000", name="precedence_range"),
        CheckConstraint(
            "review_due IS NULL OR review_due >= effective_from", name="review_after_effective"
        ),
        CheckConstraint(
            _in("state", tuple(state.value for state in DocumentState)), name="state_valid"
        ),
        CheckConstraint("chunk_count >= 0", name="chunk_count_nonnegative"),
        CheckConstraint("jsonb_typeof(findings) = 'object'", name="findings_object"),
        CheckConstraint(
            "(revoked_at IS NULL) = (revoked_by IS NULL) "
            "AND (revoked_at IS NULL) = (revocation_reason IS NULL)",
            name="revocation_complete",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    document_id: Mapped[UUID] = mapped_column(
        ForeignKey("knowledge_documents.id", ondelete="RESTRICT")
    )
    version: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(200))
    media_type: Mapped[str] = mapped_column(String(100))
    classification: Mapped[str] = mapped_column(String(20))
    source_bytes: Mapped[int] = mapped_column(Integer)
    original_sha256: Mapped[str] = mapped_column(String(64))
    normalized_text: Mapped[str] = mapped_column(Text)
    normalized_sha256: Mapped[str] = mapped_column(String(64))
    effective_from: Mapped[date] = mapped_column(Date)
    review_due: Mapped[date | None] = mapped_column(Date)
    precedence: Mapped[int] = mapped_column(SmallInteger)
    state: Mapped[str] = mapped_column(String(20))
    failure_code: Mapped[str | None] = mapped_column(String(64))
    findings: Mapped[dict[str, object]] = mapped_column(JSONB, server_default=text("'{}'"))
    chunker_version: Mapped[str] = mapped_column(String(32))
    chunk_count: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    change_note: Mapped[str] = mapped_column(Text, server_default="")
    created_by: Mapped[UUID]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ingest_trace_id: Mapped[str | None] = mapped_column(String(32))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_by: Mapped[UUID | None]
    revocation_reason: Mapped[str | None] = mapped_column(String(64))


class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"
    __table_args__ = (
        UniqueConstraint("document_version_id", "ordinal"),
        CheckConstraint("ordinal >= 1", name="ordinal_positive"),
        CheckConstraint("char_start >= 0 AND char_end > char_start", name="offsets_valid"),
        CheckConstraint(f"content_sha256 ~ '{SHA256_PATTERN}'", name="content_sha256_format"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    document_version_id: Mapped[UUID] = mapped_column(
        ForeignKey(
            "knowledge_document_versions.id",
            ondelete="RESTRICT",
            name="fk_knowledge_chunks_document_version",
        )
    )
    ordinal: Mapped[int] = mapped_column(Integer)
    section_path: Mapped[str] = mapped_column(Text)
    section_ref: Mapped[str | None] = mapped_column(String(40))
    char_start: Mapped[int] = mapped_column(Integer)
    char_end: Mapped[int] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(Text)
    content_sha256: Mapped[str] = mapped_column(String(64))
    search_vector: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed("to_tsvector('english', section_path || ' ' || content)", persisted=True),
    )


class KnowledgeEmbeddingProfile(Base):
    __tablename__ = "knowledge_embedding_profiles"
    __table_args__ = (
        CheckConstraint("provider = 'ollama'", name="provider_local_only"),
        CheckConstraint("dimensions BETWEEN 1 AND 4000", name="dimensions_range"),
        CheckConstraint("status IN ('active', 'retired')", name="status_valid"),
        Index(
            "uq_knowledge_embedding_profiles_one_active",
            "status",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    key: Mapped[str] = mapped_column(String(240), unique=True)
    provider: Mapped[str] = mapped_column(String(20))
    model: Mapped[str] = mapped_column(String(200))
    dimensions: Mapped[int] = mapped_column(SmallInteger)
    query_prefix: Mapped[str] = mapped_column(String(64))
    document_prefix: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class KnowledgeChunkEmbedding(Base):
    __tablename__ = "knowledge_chunk_embeddings"
    __table_args__ = (
        PrimaryKeyConstraint("chunk_id", "profile_id"),
        CheckConstraint("vector_dims(embedding) = dimensions", name="dimensions_match"),
    )

    chunk_id: Mapped[UUID] = mapped_column(ForeignKey("knowledge_chunks.id", ondelete="RESTRICT"))
    profile_id: Mapped[UUID] = mapped_column(
        ForeignKey(
            "knowledge_embedding_profiles.id",
            ondelete="RESTRICT",
            name="fk_knowledge_chunk_embeddings_profile",
        )
    )
    dimensions: Mapped[int] = mapped_column(SmallInteger)
    embedding: Mapped[tuple[float, ...]] = mapped_column(Vector())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class KnowledgeRevision(Base):
    __tablename__ = "knowledge_revisions"
    __table_args__ = (
        UniqueConstraint("knowledge_base_id", "version"),
        UniqueConstraint("id", "knowledge_base_id", name="uq_knowledge_revisions_id_base"),
        CheckConstraint("version >= 1", name="version_positive"),
        CheckConstraint(
            _in("status", tuple(status.value for status in RevisionStatus)), name="status_valid"
        ),
        CheckConstraint(
            "status IN ('draft', 'withdrawn') OR "
            "(manifest_sha256 IS NOT NULL AND embedding_profile_id IS NOT NULL)",
            name="frozen_revision_has_manifest",
        ),
        CheckConstraint(
            f"manifest_sha256 IS NULL OR manifest_sha256 ~ '{SHA256_PATTERN}'",
            name="manifest_format",
        ),
        Index(
            "uq_knowledge_revisions_one_published",
            "knowledge_base_id",
            unique=True,
            postgresql_where=text("status = 'published'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    knowledge_base_id: Mapped[UUID] = mapped_column(
        ForeignKey("knowledge_bases.id", ondelete="RESTRICT")
    )
    version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20))
    source_version: Mapped[int | None] = mapped_column(Integer)
    change_note: Mapped[str] = mapped_column(Text, server_default="")
    created_by: Mapped[UUID]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    submitted_by: Mapped[UUID | None]
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    manifest_sha256: Mapped[str | None] = mapped_column(String(64))
    base_published_revision_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(
            "knowledge_revisions.id",
            ondelete="RESTRICT",
            name="fk_knowledge_revisions_base_published",
        )
    )
    embedding_profile_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(
            "knowledge_embedding_profiles.id",
            ondelete="RESTRICT",
            name="fk_knowledge_revisions_embedding_profile",
        )
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_by: Mapped[UUID | None]
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class KnowledgeRevisionDocument(Base):
    __tablename__ = "knowledge_revision_documents"
    __table_args__ = (
        PrimaryKeyConstraint("revision_id", "document_id"),
        CheckConstraint("document_state = 'ready'", name="member_ready"),
        ForeignKeyConstraint(
            ["revision_id", "knowledge_base_id"],
            ["knowledge_revisions.id", "knowledge_revisions.knowledge_base_id"],
            name="fk_knowledge_revision_documents_revision_base",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["document_id", "knowledge_base_id"],
            ["knowledge_documents.id", "knowledge_documents.knowledge_base_id"],
            name="fk_knowledge_revision_documents_document_base",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["document_version_id", "document_id"],
            ["knowledge_document_versions.id", "knowledge_document_versions.document_id"],
            name="fk_knowledge_revision_documents_version_document",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["document_version_id", "document_state"],
            ["knowledge_document_versions.id", "knowledge_document_versions.state"],
            name="fk_knowledge_revision_documents_version_ready",
            ondelete="RESTRICT",
        ),
    )

    revision_id: Mapped[UUID]
    knowledge_base_id: Mapped[UUID]
    document_id: Mapped[UUID]
    document_version_id: Mapped[UUID]
    document_state: Mapped[str] = mapped_column(String(20), server_default="ready")
    added_by: Mapped[UUID]
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class KnowledgeRevisionContributor(Base):
    __tablename__ = "knowledge_revision_contributors"
    __table_args__ = (
        PrimaryKeyConstraint("revision_id", "user_id"),
        CheckConstraint(
            "reason IN ('created', 'edited_membership', 'authored_document', 'submitted')",
            name="reason_valid",
        ),
    )

    revision_id: Mapped[UUID] = mapped_column(
        ForeignKey(
            "knowledge_revisions.id",
            ondelete="RESTRICT",
            name="fk_knowledge_revision_contributors_revision",
        )
    )
    user_id: Mapped[UUID]
    reason: Mapped[str] = mapped_column(String(32))
    contributed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class KnowledgeReview(Base):
    __tablename__ = "knowledge_reviews"
    __table_args__ = (
        CheckConstraint("decision IN ('approved', 'rejected')", name="decision_valid"),
        CheckConstraint("length(btrim(note)) > 0", name="note_not_blank"),
        CheckConstraint(f"manifest_sha256 ~ '{SHA256_PATTERN}'", name="manifest_format"),
        CheckConstraint("cardinality(evidence_trace_ids) <= 10", name="evidence_trace_ids_bounded"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    revision_id: Mapped[UUID] = mapped_column(
        ForeignKey("knowledge_revisions.id", ondelete="RESTRICT"), unique=True
    )
    reviewer_id: Mapped[UUID]
    decision: Mapped[str] = mapped_column(String(20))
    manifest_sha256: Mapped[str] = mapped_column(String(64))
    note: Mapped[str] = mapped_column(Text)
    evidence_trace_ids: Mapped[list[str]] = mapped_column(
        ARRAY(String(32)), server_default=text("'{}'")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
