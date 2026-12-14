"""Knowledge Base: pgvector, immutable documents and revisions, independent review.

ADR-032 to ADR-035. Cross-row lifecycle rules are enforced by triggers so a defect or a direct
write by the runtime role cannot bypass them; column-level grants keep content insert-only.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.modules.knowledge.vector import Vector

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

KEY = "^[a-z0-9][a-z0-9-]*[a-z0-9]$"
SHA = "^[0-9a-f]{64}$"
MEDIA_TYPES = (
    "'text/markdown', 'text/plain', 'application/pdf', "
    "'application/vnd.openxmlformats-officedocument.wordprocessingml.document'"
)
STATUSES = "'draft', 'in_review', 'approved', 'published', 'superseded', 'rejected', 'withdrawn'"


def _id() -> sa.Column[object]:
    return sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), primary_key=True)


def _created() -> sa.Column[object]:
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
    )


TRIGGERS = """
CREATE FUNCTION knowledge_membership_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    target uuid;
    current_status text;
BEGIN
    IF TG_OP = 'DELETE' THEN target := OLD.revision_id; ELSE target := NEW.revision_id; END IF;
    SELECT status INTO current_status FROM knowledge_revisions WHERE id = target FOR SHARE;
    IF current_status IS DISTINCT FROM 'draft' THEN
        RAISE EXCEPTION 'knowledge revision membership is frozen' USING ERRCODE = 'check_violation';
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END
$$;
-- statement --
CREATE TRIGGER knowledge_membership_guard
    BEFORE INSERT OR UPDATE OR DELETE ON knowledge_revision_documents
    FOR EACH ROW EXECUTE FUNCTION knowledge_membership_guard();
-- statement --
CREATE FUNCTION knowledge_contributor_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    current_status text;
BEGIN
    SELECT status INTO current_status FROM knowledge_revisions WHERE id = NEW.revision_id;
    IF current_status IS DISTINCT FROM 'draft' THEN
        RAISE EXCEPTION 'knowledge revision contributors are frozen'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END
$$;
-- statement --
CREATE TRIGGER knowledge_contributor_guard
    BEFORE INSERT ON knowledge_revision_contributors
    FOR EACH ROW EXECUTE FUNCTION knowledge_contributor_guard();
-- statement --
CREATE FUNCTION knowledge_review_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    target record;
BEGIN
    SELECT status, manifest_sha256 INTO target
        FROM knowledge_revisions WHERE id = NEW.revision_id FOR SHARE;
    IF target.status IS DISTINCT FROM 'in_review' THEN
        RAISE EXCEPTION 'knowledge revision is not in review' USING ERRCODE = 'check_violation';
    END IF;
    IF target.manifest_sha256 IS DISTINCT FROM NEW.manifest_sha256 THEN
        RAISE EXCEPTION 'knowledge review manifest differs' USING ERRCODE = 'check_violation';
    END IF;
    IF EXISTS (
        SELECT 1 FROM knowledge_revision_contributors
        WHERE revision_id = NEW.revision_id AND user_id = NEW.reviewer_id
    ) THEN
        RAISE EXCEPTION 'a contributor cannot review this knowledge revision'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END
$$;
-- statement --
CREATE TRIGGER knowledge_review_guard
    BEFORE INSERT ON knowledge_reviews
    FOR EACH ROW EXECUTE FUNCTION knowledge_review_guard();
-- statement --
CREATE FUNCTION knowledge_revision_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF (NEW.id, NEW.knowledge_base_id, NEW.version, NEW.created_by, NEW.created_at,
        NEW.source_version, NEW.change_note)
        IS DISTINCT FROM
       (OLD.id, OLD.knowledge_base_id, OLD.version, OLD.created_by, OLD.created_at,
        OLD.source_version, OLD.change_note) THEN
        RAISE EXCEPTION 'knowledge revision identity is immutable'
            USING ERRCODE = 'check_violation';
    END IF;
    IF OLD.status <> 'draft' AND
       (NEW.manifest_sha256, NEW.base_published_revision_id, NEW.embedding_profile_id,
        NEW.submitted_by, NEW.submitted_at)
        IS DISTINCT FROM
       (OLD.manifest_sha256, OLD.base_published_revision_id, OLD.embedding_profile_id,
        OLD.submitted_by, OLD.submitted_at) THEN
        RAISE EXCEPTION 'a submitted knowledge revision is frozen'
            USING ERRCODE = 'check_violation';
    END IF;
    IF NEW.status <> OLD.status AND NOT (
        (OLD.status = 'draft' AND NEW.status IN ('in_review', 'withdrawn'))
        OR (OLD.status = 'in_review' AND NEW.status IN ('approved', 'rejected', 'withdrawn'))
        OR (OLD.status = 'approved' AND NEW.status IN ('published', 'withdrawn'))
        OR (OLD.status = 'published' AND NEW.status = 'superseded')
        OR (OLD.status = 'superseded' AND NEW.status = 'published')
    ) THEN
        RAISE EXCEPTION 'knowledge revision transition is not allowed'
            USING ERRCODE = 'check_violation';
    END IF;
    IF OLD.status = 'in_review' AND NEW.status IN ('approved', 'rejected') AND NOT EXISTS (
        SELECT 1 FROM knowledge_reviews
        WHERE revision_id = NEW.id AND decision = NEW.status
            AND manifest_sha256 = NEW.manifest_sha256
    ) THEN
        RAISE EXCEPTION 'a recorded review decision is required'
            USING ERRCODE = 'check_violation';
    END IF;
    IF OLD.status = 'approved' AND NEW.status = 'published' THEN
        IF NOT EXISTS (
            SELECT 1 FROM knowledge_reviews
            WHERE revision_id = NEW.id AND decision = 'approved'
                AND manifest_sha256 = NEW.manifest_sha256
        ) THEN
            RAISE EXCEPTION 'publication requires an approval' USING ERRCODE = 'check_violation';
        END IF;
        IF NEW.published_by IS NULL OR EXISTS (
            SELECT 1 FROM knowledge_revision_contributors
            WHERE revision_id = NEW.id AND user_id = NEW.published_by
        ) THEN
            RAISE EXCEPTION 'a contributor cannot publish this knowledge revision'
                USING ERRCODE = 'check_violation';
        END IF;
    END IF;
    IF OLD.status = 'superseded' AND NEW.status = 'published' AND OLD.published_at IS NULL THEN
        RAISE EXCEPTION 'only a previously published revision can be restored'
            USING ERRCODE = 'check_violation';
    END IF;
    IF NEW.status = 'published' AND OLD.status <> 'published' AND EXISTS (
        SELECT 1 FROM knowledge_revision_documents m
        JOIN knowledge_document_versions dv ON dv.id = m.document_version_id
        WHERE m.revision_id = NEW.id AND dv.revoked_at IS NOT NULL
    ) THEN
        RAISE EXCEPTION 'revoked content cannot be published' USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END
$$;
-- statement --
CREATE TRIGGER knowledge_revision_guard
    BEFORE UPDATE ON knowledge_revisions
    FOR EACH ROW EXECUTE FUNCTION knowledge_revision_guard();
-- statement --
CREATE FUNCTION knowledge_document_version_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF (NEW.id, NEW.document_id, NEW.version, NEW.title, NEW.media_type, NEW.classification,
        NEW.source_bytes, NEW.original_sha256, NEW.normalized_text, NEW.normalized_sha256,
        NEW.effective_from, NEW.review_due, NEW.precedence, NEW.findings, NEW.chunker_version,
        NEW.chunk_count, NEW.change_note, NEW.created_by, NEW.created_at)
        IS DISTINCT FROM
       (OLD.id, OLD.document_id, OLD.version, OLD.title, OLD.media_type, OLD.classification,
        OLD.source_bytes, OLD.original_sha256, OLD.normalized_text, OLD.normalized_sha256,
        OLD.effective_from, OLD.review_due, OLD.precedence, OLD.findings, OLD.chunker_version,
        OLD.chunk_count, OLD.change_note, OLD.created_by, OLD.created_at) THEN
        RAISE EXCEPTION 'knowledge document content is immutable'
            USING ERRCODE = 'check_violation';
    END IF;
    IF NEW.state <> OLD.state AND NOT (
        (OLD.state = 'processing' AND NEW.state IN ('ready', 'failed'))
        OR (OLD.state = 'failed' AND NEW.state = 'processing')
    ) THEN
        RAISE EXCEPTION 'knowledge document state transition is not allowed'
            USING ERRCODE = 'check_violation';
    END IF;
    IF OLD.revoked_at IS NOT NULL AND
       (NEW.revoked_at, NEW.revoked_by, NEW.revocation_reason)
        IS DISTINCT FROM (OLD.revoked_at, OLD.revoked_by, OLD.revocation_reason) THEN
        RAISE EXCEPTION 'knowledge revocation is permanent' USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END
$$;
-- statement --
CREATE TRIGGER knowledge_document_version_guard
    BEFORE UPDATE ON knowledge_document_versions
    FOR EACH ROW EXECUTE FUNCTION knowledge_document_version_guard();
"""

GRANTS = (
    "GRANT SELECT, INSERT ON knowledge_bases, knowledge_documents, knowledge_document_versions, "
    "knowledge_chunks, knowledge_chunk_embeddings, knowledge_embedding_profiles, "
    "knowledge_revisions, knowledge_revision_contributors, knowledge_reviews TO aiops_runtime",
    "GRANT UPDATE (updated_at) ON knowledge_bases TO aiops_runtime",
    "GRANT UPDATE (state, failure_code, processed_at, ingest_trace_id, revoked_at, revoked_by, "
    "revocation_reason) ON knowledge_document_versions TO aiops_runtime",
    "GRANT UPDATE (status) ON knowledge_embedding_profiles TO aiops_runtime",
    "GRANT UPDATE (status, manifest_sha256, base_published_revision_id, embedding_profile_id, "
    "submitted_by, submitted_at, published_at, published_by, superseded_at) "
    "ON knowledge_revisions TO aiops_runtime",
    "GRANT SELECT, INSERT, DELETE ON knowledge_revision_documents TO aiops_runtime",
)


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table(
        "knowledge_bases",
        _id(),
        sa.Column("key", sa.String(100), nullable=False, unique=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        _created(),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.CheckConstraint(f"key ~ '{KEY}'", name="key_format"),
        sa.CheckConstraint("length(btrim(name)) > 0", name="name_not_blank"),
    )
    op.create_table(
        "knowledge_documents",
        _id(),
        sa.Column(
            "knowledge_base_id",
            sa.Uuid(),
            sa.ForeignKey("knowledge_bases.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("document_key", sa.String(100), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        _created(),
        sa.UniqueConstraint("knowledge_base_id", "document_key"),
        sa.UniqueConstraint("id", "knowledge_base_id", name="uq_knowledge_documents_id_base"),
        sa.CheckConstraint(f"document_key ~ '{KEY}'", name="document_key_format"),
    )
    op.create_table(
        "knowledge_document_versions",
        _id(),
        sa.Column(
            "document_id",
            sa.Uuid(),
            sa.ForeignKey("knowledge_documents.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("media_type", sa.String(100), nullable=False),
        sa.Column("classification", sa.String(20), nullable=False),
        sa.Column("source_bytes", sa.Integer(), nullable=False),
        sa.Column("original_sha256", sa.String(64), nullable=False),
        sa.Column("normalized_text", sa.Text(), nullable=False),
        sa.Column("normalized_sha256", sa.String(64), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("review_due", sa.Date()),
        sa.Column("precedence", sa.SmallInteger(), nullable=False),
        sa.Column("state", sa.String(20), nullable=False),
        sa.Column("failure_code", sa.String(64)),
        sa.Column("findings", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("chunker_version", sa.String(32), nullable=False),
        sa.Column("chunk_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("change_note", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        _created(),
        sa.Column("processed_at", sa.DateTime(timezone=True)),
        sa.Column("ingest_trace_id", sa.String(32)),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column("revoked_by", sa.Uuid()),
        sa.Column("revocation_reason", sa.String(64)),
        sa.UniqueConstraint("document_id", "version"),
        sa.UniqueConstraint("id", "document_id", name="uq_knowledge_document_versions_id_document"),
        sa.UniqueConstraint("id", "state", name="uq_knowledge_document_versions_id_state"),
        sa.CheckConstraint("version >= 1", name="version_positive"),
        sa.CheckConstraint(f"media_type IN ({MEDIA_TYPES})", name="media_type_valid"),
        sa.CheckConstraint("classification IN ('synthetic')", name="classification_synthetic_only"),
        sa.CheckConstraint(
            "octet_length(normalized_text) BETWEEN 1 AND 393216", name="normalized_text_size"
        ),
        sa.CheckConstraint("source_bytes BETWEEN 1 AND 196608", name="source_bytes_range"),
        sa.CheckConstraint(f"original_sha256 ~ '{SHA}'", name="original_sha256_format"),
        sa.CheckConstraint(f"normalized_sha256 ~ '{SHA}'", name="normalized_sha256_format"),
        sa.CheckConstraint("length(btrim(title)) > 0", name="title_not_blank"),
        sa.CheckConstraint("precedence BETWEEN 1 AND 1000", name="precedence_range"),
        sa.CheckConstraint(
            "review_due IS NULL OR review_due >= effective_from", name="review_after_effective"
        ),
        sa.CheckConstraint("state IN ('processing', 'ready', 'failed')", name="state_valid"),
        sa.CheckConstraint("chunk_count >= 0", name="chunk_count_nonnegative"),
        sa.CheckConstraint("jsonb_typeof(findings) = 'object'", name="findings_object"),
        sa.CheckConstraint(
            "(revoked_at IS NULL) = (revoked_by IS NULL) "
            "AND (revoked_at IS NULL) = (revocation_reason IS NULL)",
            name="revocation_complete",
        ),
    )
    op.create_table(
        "knowledge_chunks",
        _id(),
        sa.Column(
            "document_version_id",
            sa.Uuid(),
            sa.ForeignKey(
                "knowledge_document_versions.id",
                ondelete="RESTRICT",
                name="fk_knowledge_chunks_document_version",
            ),
            nullable=False,
        ),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("section_path", sa.Text(), nullable=False),
        sa.Column("section_ref", sa.String(40)),
        sa.Column("char_start", sa.Integer(), nullable=False),
        sa.Column("char_end", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column(
            "search_vector",
            postgresql.TSVECTOR(),
            sa.Computed("to_tsvector('english', section_path || ' ' || content)", persisted=True),
        ),
        sa.UniqueConstraint("document_version_id", "ordinal"),
        sa.CheckConstraint("ordinal >= 1", name="ordinal_positive"),
        sa.CheckConstraint("char_start >= 0 AND char_end > char_start", name="offsets_valid"),
        sa.CheckConstraint(f"content_sha256 ~ '{SHA}'", name="content_sha256_format"),
    )
    op.create_table(
        "knowledge_embedding_profiles",
        _id(),
        sa.Column("key", sa.String(240), nullable=False, unique=True),
        sa.Column("provider", sa.String(20), nullable=False),
        sa.Column("model", sa.String(200), nullable=False),
        sa.Column("dimensions", sa.SmallInteger(), nullable=False),
        sa.Column("query_prefix", sa.String(64), nullable=False),
        sa.Column("document_prefix", sa.String(64), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        _created(),
        sa.CheckConstraint("provider = 'ollama'", name="provider_local_only"),
        sa.CheckConstraint("dimensions BETWEEN 1 AND 4000", name="dimensions_range"),
        sa.CheckConstraint("status IN ('active', 'retired')", name="status_valid"),
    )
    op.create_index(
        "uq_knowledge_embedding_profiles_one_active",
        "knowledge_embedding_profiles",
        ["status"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )
    op.create_table(
        "knowledge_chunk_embeddings",
        sa.Column(
            "chunk_id",
            sa.Uuid(),
            sa.ForeignKey("knowledge_chunks.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "profile_id",
            sa.Uuid(),
            sa.ForeignKey(
                "knowledge_embedding_profiles.id",
                ondelete="RESTRICT",
                name="fk_knowledge_chunk_embeddings_profile",
            ),
            nullable=False,
        ),
        sa.Column("dimensions", sa.SmallInteger(), nullable=False),
        sa.Column("embedding", Vector(), nullable=False),
        _created(),
        sa.PrimaryKeyConstraint("chunk_id", "profile_id"),
        sa.CheckConstraint("vector_dims(embedding) = dimensions", name="dimensions_match"),
    )
    op.create_table(
        "knowledge_revisions",
        _id(),
        sa.Column(
            "knowledge_base_id",
            sa.Uuid(),
            sa.ForeignKey("knowledge_bases.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("source_version", sa.Integer()),
        sa.Column("change_note", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        _created(),
        sa.Column("submitted_by", sa.Uuid()),
        sa.Column("submitted_at", sa.DateTime(timezone=True)),
        sa.Column("manifest_sha256", sa.String(64)),
        sa.Column(
            "base_published_revision_id",
            sa.Uuid(),
            sa.ForeignKey(
                "knowledge_revisions.id",
                ondelete="RESTRICT",
                name="fk_knowledge_revisions_base_published",
            ),
        ),
        sa.Column(
            "embedding_profile_id",
            sa.Uuid(),
            sa.ForeignKey(
                "knowledge_embedding_profiles.id",
                ondelete="RESTRICT",
                name="fk_knowledge_revisions_embedding_profile",
            ),
        ),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column("published_by", sa.Uuid()),
        sa.Column("superseded_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("knowledge_base_id", "version"),
        sa.UniqueConstraint("id", "knowledge_base_id", name="uq_knowledge_revisions_id_base"),
        sa.CheckConstraint("version >= 1", name="version_positive"),
        sa.CheckConstraint(f"status IN ({STATUSES})", name="status_valid"),
        sa.CheckConstraint(
            "status IN ('draft', 'withdrawn') OR "
            "(manifest_sha256 IS NOT NULL AND embedding_profile_id IS NOT NULL)",
            name="frozen_revision_has_manifest",
        ),
        sa.CheckConstraint(
            f"manifest_sha256 IS NULL OR manifest_sha256 ~ '{SHA}'", name="manifest_format"
        ),
    )
    op.create_index(
        "uq_knowledge_revisions_one_published",
        "knowledge_revisions",
        ["knowledge_base_id"],
        unique=True,
        postgresql_where=sa.text("status = 'published'"),
    )
    op.create_table(
        "knowledge_revision_documents",
        sa.Column("revision_id", sa.Uuid(), nullable=False),
        sa.Column("knowledge_base_id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("document_version_id", sa.Uuid(), nullable=False),
        sa.Column("document_state", sa.String(20), nullable=False, server_default="ready"),
        sa.Column("added_by", sa.Uuid(), nullable=False),
        sa.Column(
            "added_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.PrimaryKeyConstraint("revision_id", "document_id"),
        sa.CheckConstraint("document_state = 'ready'", name="member_ready"),
        sa.ForeignKeyConstraint(
            ["revision_id", "knowledge_base_id"],
            ["knowledge_revisions.id", "knowledge_revisions.knowledge_base_id"],
            name="fk_knowledge_revision_documents_revision_base",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["document_id", "knowledge_base_id"],
            ["knowledge_documents.id", "knowledge_documents.knowledge_base_id"],
            name="fk_knowledge_revision_documents_document_base",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["document_version_id", "document_id"],
            ["knowledge_document_versions.id", "knowledge_document_versions.document_id"],
            name="fk_knowledge_revision_documents_version_document",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["document_version_id", "document_state"],
            ["knowledge_document_versions.id", "knowledge_document_versions.state"],
            name="fk_knowledge_revision_documents_version_ready",
            ondelete="RESTRICT",
        ),
    )
    op.create_table(
        "knowledge_revision_contributors",
        sa.Column(
            "revision_id",
            sa.Uuid(),
            sa.ForeignKey(
                "knowledge_revisions.id",
                ondelete="RESTRICT",
                name="fk_knowledge_revision_contributors_revision",
            ),
            nullable=False,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.String(32), nullable=False),
        sa.Column(
            "contributed_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("revision_id", "user_id"),
        sa.CheckConstraint(
            "reason IN ('created', 'edited_membership', 'authored_document', 'submitted')",
            name="reason_valid",
        ),
    )
    op.create_table(
        "knowledge_reviews",
        _id(),
        sa.Column(
            "revision_id",
            sa.Uuid(),
            sa.ForeignKey("knowledge_revisions.id", ondelete="RESTRICT"),
            nullable=False,
            unique=True,
        ),
        sa.Column("reviewer_id", sa.Uuid(), nullable=False),
        sa.Column("decision", sa.String(20), nullable=False),
        sa.Column("manifest_sha256", sa.String(64), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column(
            "evidence_trace_ids",
            postgresql.ARRAY(sa.String(32)),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        _created(),
        sa.CheckConstraint("decision IN ('approved', 'rejected')", name="decision_valid"),
        sa.CheckConstraint("length(btrim(note)) > 0", name="note_not_blank"),
        sa.CheckConstraint(f"manifest_sha256 ~ '{SHA}'", name="manifest_format"),
        sa.CheckConstraint(
            "cardinality(evidence_trace_ids) <= 10", name="evidence_trace_ids_bounded"
        ),
    )
    # asyncpg runs one command per prepared statement.
    for statement in TRIGGERS.split("-- statement --"):
        if statement.strip():
            op.execute(statement)
    for grant in GRANTS:
        op.execute(grant)


def downgrade() -> None:
    for table in (
        "knowledge_reviews",
        "knowledge_revision_contributors",
        "knowledge_revision_documents",
        "knowledge_revisions",
        "knowledge_chunk_embeddings",
        "knowledge_embedding_profiles",
        "knowledge_chunks",
        "knowledge_document_versions",
        "knowledge_documents",
        "knowledge_bases",
    ):
        op.drop_table(table)
    for function in (
        "knowledge_membership_guard",
        "knowledge_contributor_guard",
        "knowledge_review_guard",
        "knowledge_revision_guard",
        "knowledge_document_version_guard",
    ):
        op.execute(f"DROP FUNCTION IF EXISTS {function}()")
    op.execute("DROP EXTENSION IF EXISTS vector")
