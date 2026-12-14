import base64
import binascii
from datetime import date, datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.core.config import KNOWLEDGE_KEY_PATTERN
from app.modules.knowledge.models import MAX_SOURCE_BYTES

KnowledgeKey = Annotated[str, StringConstraints(pattern=KNOWLEDGE_KEY_PATTERN, max_length=100)]
Note = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=1000, pattern=r"^[^\x00]*$")
]
RequiredNote = Annotated[Note, StringConstraints(min_length=1)]
Title = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200, pattern=r"^[^\x00]*$"),
]
TraceId = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32}$")]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
VersionNumber = Annotated[int, Field(strict=True, ge=1, le=2_147_483_647)]
MediaType = Literal[
    "text/markdown",
    "text/plain",
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
]
TEXT_TYPES = frozenset({"text/markdown", "text/plain"})
AcknowledgedFinding = Literal["duplicate_section_refs", "instruction_like"]
RevocationReason = Literal["incorrect_content", "superseded_content", "data_handling", "other"]
RevisionStatusName = Literal[
    "draft", "in_review", "approved", "published", "superseded", "rejected", "withdrawn"
]


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CreateKnowledgeBase(_Request):
    key: KnowledgeKey
    name: Title
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=1000, pattern=r"^[^\x00]*$")
    ] = ""


class UploadDocument(_Request):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    document_key: KnowledgeKey
    title: Title
    media_type: MediaType
    classification: Literal["synthetic"]
    effective_from: date
    review_due: date | None = None
    precedence: int = Field(default=100, strict=True, ge=1, le=1000)
    content: str | None = Field(default=None, max_length=MAX_SOURCE_BYTES, repr=False)
    content_base64: str | None = Field(
        default=None, max_length=(MAX_SOURCE_BYTES * 4) // 3 + 4, repr=False
    )
    change_note: Note = ""

    @model_validator(mode="after")
    def _one_content_field(self) -> Self:
        text = self.media_type in TEXT_TYPES
        if text != (self.content is not None) or text == (self.content_base64 is not None):
            raise ValueError("Send text as content and PDF or DOCX files as content_base64.")
        if self.review_due is not None and self.review_due < self.effective_from:
            raise ValueError("The review date must not be before the effective date.")
        return self

    def source_bytes(self) -> bytes:
        if self.content is not None:
            return self.content.encode("utf-8")
        try:
            return base64.b64decode(self.content_base64 or "", validate=True)
        except (binascii.Error, ValueError):
            return b""


class CreateRevision(_Request):
    source_version: VersionNumber | None = None
    change_note: Note = ""


class SetMember(_Request):
    document_version: VersionNumber


class SubmitRevision(_Request):
    change_note: Note = ""
    acknowledged_findings: list[AcknowledgedFinding] = Field(default_factory=list, max_length=4)


class ReviewDecision(_Request):
    manifest_sha256: Sha256
    note: RequiredNote
    evidence_trace_ids: list[TraceId] = Field(default_factory=list, max_length=10)


class PublishRevision(_Request):
    expected_published_id: UUID | None
    change_note: RequiredNote


class ChangeNoteOnly(_Request):
    change_note: RequiredNote


class RevokeDocumentVersion(_Request):
    reason: RevocationReason
    change_note: RequiredNote


class RetrievalPreviewRequest(_Request):
    revision: VersionNumber | None = None
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class KnowledgeBaseSummary(BaseModel):
    id: UUID
    key: str
    name: str
    description: str
    published_revision: int | None
    published_revision_id: UUID | None
    latest_revision: int | None
    documents: int
    awaiting_review: int
    revoked_in_published: int
    created_at: datetime
    updated_at: datetime


class DocumentVersionSummary(BaseModel):
    id: UUID
    document_key: str
    version: int
    title: str
    media_type: str
    classification: str
    state: str
    failure_code: str | None
    source_bytes: int
    original_sha256: str
    normalized_sha256: str
    effective_from: date
    review_due: date | None
    precedence: int
    chunk_count: int
    findings: dict[str, object]
    change_note: str
    created_by: UUID
    created_at: datetime
    processed_at: datetime | None
    ingest_trace_id: str | None
    revoked: bool
    revoked_at: datetime | None
    revocation_reason: str | None


class DocumentVersionDetail(DocumentVersionSummary):
    text: str


class DocumentSummary(BaseModel):
    id: UUID
    document_key: str
    latest: DocumentVersionSummary
    versions: int


class ChunkView(BaseModel):
    id: UUID
    ordinal: int
    section_path: str
    section_ref: str | None
    char_start: int
    char_end: int
    content: str
    content_sha256: str
    embedded: bool


class ChunkDetail(ChunkView):
    document_key: str
    document_title: str
    document_version: int
    document_version_id: UUID
    knowledge_base_key: str
    revoked: bool
    revisions: list[int]


class RevisionMember(BaseModel):
    document_id: UUID
    document_key: str
    document_version_id: UUID
    document_version: int
    title: str
    effective_from: date
    precedence: int
    chunk_count: int
    revoked: bool
    findings: dict[str, object]


class ContributorView(BaseModel):
    user_id: UUID
    username: str | None
    reason: str


class ReviewView(BaseModel):
    reviewer_id: UUID
    reviewer_username: str | None
    decision: Literal["approved", "rejected"]
    note: str
    manifest_sha256: str
    evidence_trace_ids: list[str]
    created_at: datetime


class RevisionSummary(BaseModel):
    id: UUID
    version: int
    status: RevisionStatusName
    source_version: int | None
    change_note: str
    created_by: UUID
    created_at: datetime
    submitted_at: datetime | None
    published_at: datetime | None
    manifest_sha256: str | None
    document_count: int


class RevisionDetail(RevisionSummary):
    members: list[RevisionMember]
    contributors: list[ContributorView]
    review: ReviewView | None
    base_published_revision_id: UUID | None
    base_published_version: int | None
    published_by: UUID | None
    embedding_complete: bool
    duplicate_section_refs: list[str]
    revoked_members: int


class PassageView(BaseModel):
    chunk_id: UUID
    document_key: str
    document_title: str
    document_version: int
    section: str
    similarity: float | None
    dense_rank: int | None
    lexical_rank: int | None
    excerpt: str


class RetrievalPreviewResponse(BaseModel):
    knowledge_base_key: str
    revision: int
    revision_id: UUID
    revision_status: str
    mode: Literal["dense", "hybrid"]
    passages: list[PassageView]
    abstained: bool
    best_similarity: float | None
    min_similarity: float
    trace_id: str
