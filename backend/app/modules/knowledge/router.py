from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path

from app.modules.ai_engine.types import KnowledgeSelector
from app.modules.iam.http import Services, require_permission
from app.modules.iam.permissions import Permission
from app.modules.iam.schemas import CurrentUser
from app.modules.knowledge.schemas import (
    ChangeNoteOnly,
    ChunkDetail,
    ChunkView,
    CreateKnowledgeBase,
    CreateRevision,
    DocumentSummary,
    DocumentVersionDetail,
    DocumentVersionSummary,
    KnowledgeBaseSummary,
    KnowledgeKey,
    PassageView,
    PublishRevision,
    RetrievalPreviewRequest,
    RetrievalPreviewResponse,
    ReviewDecision,
    RevisionDetail,
    RevisionSummary,
    RevokeDocumentVersion,
    SetMember,
    SubmitRevision,
    UploadDocument,
)
from app.modules.knowledge.service import KnowledgeResourceNotFoundError

router = APIRouter(tags=["knowledge"])
Reader = Annotated[CurrentUser, Depends(require_permission(Permission.KNOWLEDGE_READ))]
Writer = Annotated[CurrentUser, Depends(require_permission(Permission.KNOWLEDGE_WRITE))]
Approver = Annotated[CurrentUser, Depends(require_permission(Permission.KNOWLEDGE_APPROVE))]
Publisher = Annotated[CurrentUser, Depends(require_permission(Permission.KNOWLEDGE_PUBLISH))]
Number = Annotated[int, Path(ge=1, le=2_147_483_647)]
BaseKey = Annotated[str, Path(pattern=r"^[a-z0-9][a-z0-9-]*[a-z0-9]$", max_length=100)]
DocumentKey = Annotated[str, Path(pattern=r"^[a-z0-9][a-z0-9-]*[a-z0-9]$", max_length=100)]
EXCERPT_CHARS = 600


@router.get("/knowledge-bases")
async def list_bases(services: Services, _: Reader) -> list[KnowledgeBaseSummary]:
    return await services.knowledge_admin.list_bases()


@router.post("/knowledge-bases", status_code=201)
async def create_base(
    body: CreateKnowledgeBase, services: Services, actor: Writer
) -> KnowledgeBaseSummary:
    return await services.knowledge_admin.create_base(body, actor.id)


@router.get("/knowledge-bases/{key}/documents")
async def documents(key: BaseKey, services: Services, _: Reader) -> list[DocumentSummary]:
    return await services.knowledge_admin.documents(key)


@router.post("/knowledge-bases/{key}/documents", status_code=202)
async def upload(
    key: BaseKey, body: UploadDocument, services: Services, actor: Writer
) -> DocumentVersionSummary:
    return await services.knowledge_admin.upload(key, body, actor.id)


@router.get("/knowledge-bases/{key}/documents/{document}/versions")
async def versions(
    key: BaseKey, document: DocumentKey, services: Services, _: Reader
) -> list[DocumentVersionSummary]:
    return await services.knowledge_admin.versions(key, document)


@router.get("/knowledge-bases/{key}/documents/{document}/versions/{number}")
async def version_detail(
    key: BaseKey, document: DocumentKey, number: Number, services: Services, _: Reader
) -> DocumentVersionDetail:
    return await services.knowledge_admin.version_detail(key, document, number)


@router.get("/knowledge-bases/{key}/documents/{document}/versions/{number}/chunks")
async def chunks(
    key: BaseKey, document: DocumentKey, number: Number, services: Services, _: Reader
) -> list[ChunkView]:
    return await services.knowledge_admin.chunks(key, document, number)


@router.post(
    "/knowledge-bases/{key}/documents/{document}/versions/{number}/reprocess", status_code=202
)
async def reprocess(
    key: BaseKey,
    document: DocumentKey,
    number: Number,
    body: ChangeNoteOnly,
    services: Services,
    actor: Writer,
) -> DocumentVersionSummary:
    return await services.knowledge_admin.reprocess(
        key, document, number, body.change_note, actor.id
    )


@router.post("/knowledge-bases/{key}/documents/{document}/versions/{number}/revoke")
async def revoke(
    key: BaseKey,
    document: DocumentKey,
    number: Number,
    body: RevokeDocumentVersion,
    services: Services,
    actor: Publisher,
) -> DocumentVersionSummary:
    return await services.knowledge_admin.revoke(key, document, number, body, actor.id)


@router.get("/knowledge-bases/{key}/revisions")
async def revisions(key: BaseKey, services: Services, _: Reader) -> list[RevisionSummary]:
    return await services.knowledge_admin.revisions(key)


@router.post("/knowledge-bases/{key}/revisions", status_code=201)
async def create_revision(
    key: BaseKey, body: CreateRevision, services: Services, actor: Writer
) -> RevisionSummary:
    return await services.knowledge_admin.create_revision(key, body, actor.id)


@router.get("/knowledge-bases/{key}/revisions/{number}")
async def revision_detail(
    key: BaseKey, number: Number, services: Services, _: Reader
) -> RevisionDetail:
    return await services.knowledge_admin.revision_detail(key, number)


@router.put("/knowledge-bases/{key}/revisions/{number}/members/{document}")
async def set_member(
    key: BaseKey,
    number: Number,
    document: DocumentKey,
    body: SetMember,
    services: Services,
    actor: Writer,
) -> RevisionSummary:
    return await services.knowledge_admin.set_member(
        key, number, document, body.document_version, actor.id
    )


@router.delete("/knowledge-bases/{key}/revisions/{number}/members/{document}")
async def remove_member(
    key: BaseKey, number: Number, document: DocumentKey, services: Services, actor: Writer
) -> RevisionSummary:
    return await services.knowledge_admin.remove_member(key, number, document, actor.id)


@router.post("/knowledge-bases/{key}/revisions/{number}/submit")
async def submit(
    key: BaseKey, number: Number, body: SubmitRevision, services: Services, actor: Writer
) -> RevisionSummary:
    return await services.knowledge_admin.submit(key, number, body, actor.id)


@router.post("/knowledge-bases/{key}/revisions/{number}/withdraw")
async def withdraw(
    key: BaseKey, number: Number, body: ChangeNoteOnly, services: Services, actor: Writer
) -> RevisionSummary:
    return await services.knowledge_admin.withdraw(key, number, body.change_note, actor.id)


@router.post("/knowledge-bases/{key}/revisions/{number}/approve")
async def approve(
    key: BaseKey, number: Number, body: ReviewDecision, services: Services, actor: Approver
) -> RevisionSummary:
    return await services.knowledge_admin.review(key, number, body, actor.id, approve=True)


@router.post("/knowledge-bases/{key}/revisions/{number}/reject")
async def reject(
    key: BaseKey, number: Number, body: ReviewDecision, services: Services, actor: Approver
) -> RevisionSummary:
    return await services.knowledge_admin.review(key, number, body, actor.id, approve=False)


@router.post("/knowledge-bases/{key}/revisions/{number}/publish")
async def publish(
    key: BaseKey, number: Number, body: PublishRevision, services: Services, actor: Publisher
) -> RevisionSummary:
    return await services.knowledge_admin.publish(key, number, body, actor.id)


@router.post("/knowledge-bases/{key}/revisions/{number}/restore")
async def restore(
    key: BaseKey, number: Number, body: PublishRevision, services: Services, actor: Publisher
) -> RevisionSummary:
    return await services.knowledge_admin.restore(key, number, body, actor.id)


@router.get("/knowledge/chunks/{chunk_id}")
async def chunk_detail(chunk_id: UUID, services: Services, _: Reader) -> ChunkDetail:
    return await services.knowledge_admin.chunk_detail(chunk_id)


@router.post("/knowledge-bases/{key}/retrieval-preview")
async def retrieval_preview(
    key: KnowledgeKey,
    body: RetrievalPreviewRequest,
    services: Services,
    _: Reader,
    __: Annotated[CurrentUser, Depends(require_permission(Permission.PLAYGROUND_RUN))],
) -> RetrievalPreviewResponse:
    base_id = await services.knowledge_admin.base_id_for_key(key)
    if base_id is None:
        raise KnowledgeResourceNotFoundError()
    preview = await services.engine.preview_retrieval(
        base_id, KnowledgeSelector(revision=body.revision), body.query
    )
    return RetrievalPreviewResponse(
        knowledge_base_key=preview.knowledge.base_key,
        revision=preview.knowledge.revision,
        revision_id=preview.knowledge.revision_id,
        revision_status=preview.knowledge.status,
        mode=preview.settings.mode,
        passages=[
            PassageView(
                chunk_id=passage.chunk_id,
                document_key=passage.document_key,
                document_title=passage.document_title,
                document_version=passage.document_version,
                section=passage.section,
                similarity=None if passage.similarity is None else round(passage.similarity, 4),
                dense_rank=passage.dense_rank,
                lexical_rank=passage.lexical_rank,
                excerpt=passage.content[:EXCERPT_CHARS],
            )
            for passage in preview.passages
        ],
        abstained=preview.abstained,
        best_similarity=(
            None if preview.best_similarity is None else round(preview.best_similarity, 4)
        ),
        min_similarity=preview.settings.min_similarity,
        trace_id=preview.trace_id,
    )
