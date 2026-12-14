from typing import Annotated

from fastapi import APIRouter, Depends

from app.dependencies import AppServices, get_services
from app.modules.ai_engine.types import ChatMessage, ExecutionRequest
from app.modules.assistant.grounding_views import public_grounding
from app.modules.assistant.schemas import (
    AssistantMessageRequest,
    AssistantMessageResponse,
    PromptReference,
    TokenUsage,
)

router = APIRouter(tags=["assistant"])


@router.post("/messages")
async def post_message(
    body: AssistantMessageRequest, services: Annotated[AppServices, Depends(get_services)]
) -> AssistantMessageResponse:
    async with services.assistant_limit.admit():
        result = await services.engine.execute(
            ExecutionRequest(
                prompt_key=services.settings.assistant_prompt_key,
                user_message=body.message,
                channel="employee_assistant",
                history=[
                    ChatMessage(role=item.role, content=item.content) for item in body.history
                ],
            )
        )
    return AssistantMessageResponse(
        reply=result.output_text,
        prompt=PromptReference(key=result.prompt_key, version=result.prompt_version),
        model=result.model,
        finish_reason=result.finish_reason,
        usage=TokenUsage(input_tokens=result.input_tokens, output_tokens=result.output_tokens),
        latency_ms=result.latency_ms,
        trace_id=result.trace_id,
        grounding=public_grounding(result.grounding),
    )
