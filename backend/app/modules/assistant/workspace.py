from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.modules.iam.http import Principal, Services

router = APIRouter(tags=["workspace"])


class WorkspaceInfo(BaseModel):
    """Deployment facts the workspace shows; read from bootstrap settings, never from the client."""

    reference_prompt_key: str
    deployment_mode: Literal["research", "customer"]


@router.get("/workspace")
async def workspace(services: Services, _: Principal) -> WorkspaceInfo:
    return WorkspaceInfo(
        reference_prompt_key=services.settings.assistant_prompt_key,
        deployment_mode=services.settings.model_deployment_mode,
    )
