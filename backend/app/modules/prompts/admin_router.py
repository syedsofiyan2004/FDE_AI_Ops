from typing import Annotated

from fastapi import APIRouter, Depends, Path

from app.modules.iam.http import Services, require_permission
from app.modules.iam.permissions import Permission
from app.modules.iam.schemas import CurrentUser
from app.modules.prompts.admin_schemas import (
    CreatePrompt,
    CreateVersion,
    PromptKey,
    PromptSummary,
    PublishVersion,
    VersionDetail,
)

router = APIRouter()
Reader = Annotated[CurrentUser, Depends(require_permission(Permission.PROMPTS_READ))]
Writer = Annotated[CurrentUser, Depends(require_permission(Permission.PROMPTS_WRITE))]
Publisher = Annotated[CurrentUser, Depends(require_permission(Permission.PROMPTS_PUBLISH))]
VersionNumber = Annotated[int, Path(ge=1, le=2_147_483_647)]


@router.get("")
async def list_prompts(services: Services, _: Reader) -> list[PromptSummary]:
    return await services.prompt_admin.list_prompts()


@router.post("", status_code=201)
async def create_prompt(body: CreatePrompt, services: Services, actor: Writer) -> PromptSummary:
    return await services.prompt_admin.create_prompt(body, actor.id)


@router.get("/{key}/versions")
async def list_versions(key: PromptKey, services: Services, _: Reader) -> list[VersionDetail]:
    return await services.prompt_admin.versions(key)


@router.post("/{key}/versions", status_code=201)
async def create_version(
    key: PromptKey,
    body: CreateVersion,
    services: Services,
    actor: Writer,
) -> VersionDetail:
    return await services.prompt_admin.create_version(key, body, actor.id)


@router.post("/{key}/versions/{number}/publish")
async def publish(
    key: PromptKey,
    number: VersionNumber,
    body: PublishVersion,
    services: Services,
    actor: Publisher,
) -> VersionDetail:
    return await services.prompt_admin.publish(
        key, number, body.change_note, actor.id, body.expected_active_id
    )
