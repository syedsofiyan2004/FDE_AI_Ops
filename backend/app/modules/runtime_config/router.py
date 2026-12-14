from typing import Annotated

from fastapi import APIRouter, Depends, Path

from app.core.errors import LLMContractError, LLMUnavailableError
from app.modules.iam.http import Services, require_permission
from app.modules.iam.permissions import Permission
from app.modules.iam.schemas import CurrentUser
from app.modules.runtime_config.schemas import (
    LocalModels,
    RestoreRuntimeConfig,
    RuntimeVersion,
    UpdateRuntimeConfig,
)

router = APIRouter(tags=["runtime configuration"])
Reader = Annotated[CurrentUser, Depends(require_permission(Permission.CONFIG_READ))]
Writer = Annotated[CurrentUser, Depends(require_permission(Permission.CONFIG_WRITE))]
VersionNumber = Annotated[int, Path(ge=1, le=2_147_483_647)]


@router.get("/runtime-config")
async def current(services: Services, _: Reader) -> RuntimeVersion:
    return await services.runtime_config.current()


@router.get("/runtime-config/versions")
async def history(services: Services, _: Reader) -> list[RuntimeVersion]:
    return await services.runtime_config.history()


@router.get("/models", response_model_exclude_defaults=True)
async def models(services: Services, _: Reader) -> LocalModels:
    bedrock = services.runtime_config.bedrock_option()
    try:
        return LocalModels(models=await services.ollama.local_model_names(), bedrock=bedrock)
    except (LLMContractError, LLMUnavailableError):
        if bedrock is None:
            raise
        return LocalModels(models=[], bedrock=bedrock, ollama_available=False)


@router.post("/runtime-config", status_code=201)
async def save(body: UpdateRuntimeConfig, services: Services, actor: Writer) -> RuntimeVersion:
    return await services.runtime_config.save(
        body.settings, body.change_note, body.expected_version, actor.id
    )


@router.post("/runtime-config/versions/{version}/restore", status_code=201)
async def restore(
    version: VersionNumber, body: RestoreRuntimeConfig, services: Services, actor: Writer
) -> RuntimeVersion:
    return await services.runtime_config.restore(
        version, body.change_note, body.expected_version, actor.id
    )
