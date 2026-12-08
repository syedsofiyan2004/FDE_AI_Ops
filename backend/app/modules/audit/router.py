from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict

from app.modules.audit.service import recent_events
from app.modules.iam.http import Services, require_permission
from app.modules.iam.permissions import Permission
from app.modules.iam.schemas import CurrentUser

router = APIRouter()
AuditReader = Annotated[CurrentUser, Depends(require_permission(Permission.AUDIT_READ))]


class EventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    occurred_at: datetime
    actor_id: UUID | None
    action: str
    target_type: str
    target_id: UUID | None
    before: dict[str, object] | None
    after: dict[str, object] | None
    change_note: str | None
    trace_id: str | None


@router.get("")
async def list_events(services: Services, _: AuditReader) -> list[EventResponse]:
    async with services.session_factory() as session:
        return [EventResponse.model_validate(event) for event in await recent_events(session)]
