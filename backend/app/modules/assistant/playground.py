from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from app.modules.ai_engine.types import ExecutionRequest, KnowledgeSelector
from app.modules.assistant.grounding_views import (
    PlaygroundGrounding,
    playground_grounding,
    public_grounding,
)
from app.modules.assistant.schemas import (
    AssistantMessageResponse,
    MessageText,
    PromptReference,
    TokenUsage,
)
from app.modules.iam.http import Services, ensure_permission, require_permission
from app.modules.iam.permissions import Permission
from app.modules.iam.schemas import CurrentUser
from app.modules.prompts.admin_schemas import PromptKey
from app.modules.runtime_config.schemas import RuntimeValues

router = APIRouter(tags=["playground"])
Runner = Annotated[CurrentUser, Depends(require_permission(Permission.PLAYGROUND_RUN))]


class PlaygroundRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prompt_key: PromptKey
    prompt_version: int = Field(strict=True, ge=1, le=2_147_483_647)
    message: MessageText
    # Unpublished knowledge is reachable only here, and only with knowledge:read (ADR-035).
    knowledge_revision: int | None = Field(default=None, strict=True, ge=1, le=2_147_483_647)


class ExecutionConfiguration(BaseModel):
    version: int
    settings: RuntimeValues


class PlaygroundResponse(AssistantMessageResponse):
    channel: Literal["admin_playground"]
    configuration: ExecutionConfiguration
    knowledge: PlaygroundGrounding | None = None


@router.post("/playground")
async def run(body: PlaygroundRequest, services: Services, actor: Runner) -> PlaygroundResponse:
    if body.knowledge_revision is not None:
        ensure_permission(actor, Permission.KNOWLEDGE_READ)
    result = await services.engine.execute(
        ExecutionRequest(
            prompt_key=body.prompt_key,
            prompt_version=body.prompt_version,
            user_message=body.message,
            channel="admin_playground",
            knowledge=(
                KnowledgeSelector(revision=body.knowledge_revision)
                if body.knowledge_revision is not None
                else None
            ),
        )
    )
    config = result.configuration
    return PlaygroundResponse(
        reply=result.output_text,
        prompt=PromptReference(key=result.prompt_key, version=result.prompt_version),
        model=result.model,
        finish_reason=result.finish_reason,
        usage=TokenUsage(input_tokens=result.input_tokens, output_tokens=result.output_tokens),
        latency_ms=result.latency_ms,
        trace_id=result.trace_id,
        grounding=public_grounding(result.grounding),
        channel="admin_playground",
        configuration=ExecutionConfiguration(
            version=config.version,
            settings=RuntimeValues.from_model_settings(config),
        ),
        knowledge=playground_grounding(result.grounding),
    )
