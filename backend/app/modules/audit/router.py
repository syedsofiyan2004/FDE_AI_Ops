from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.modules.audit.schemas import EventQuery, EventResponse
from app.modules.audit.service import history
from app.modules.iam.http import Services, require_permission
from app.modules.iam.permissions import Permission
from app.modules.iam.schemas import CurrentUser

router = APIRouter()
AuditReader = Annotated[CurrentUser, Depends(require_permission(Permission.AUDIT_READ))]


@router.get("")
async def list_events(
    services: Services, reader: AuditReader, filters: Annotated[EventQuery, Query()]
) -> list[EventResponse]:
    return await history(
        services.session_factory,
        services.identity,
        services.prompt_admin if Permission.PROMPTS_READ in reader.permissions else None,
        filters,
    )
