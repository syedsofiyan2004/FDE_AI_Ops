import logging
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from opentelemetry import trace
from pydantic import BaseModel
from sqlalchemy import text

from app.core.errors import AppError
from app.core.telemetry import current_trace_id, mark_span_error
from app.dependencies import AppServices, get_services
from app.modules.ai_engine.ollama import OllamaModelEntry
from app.modules.ai_engine.types import KnowledgeSelector, ModelSettings
from app.modules.prompts.resolver import ResolvedPrompt

logger = logging.getLogger("aiops_hub.health")

router = APIRouter(tags=["health"])

CheckStatus = Literal["ok", "failed", "skipped"]


class LiveResponse(BaseModel):
    status: Literal["ok"]


class ReadyResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    checks: dict[str, CheckStatus]


class NotReadyResponse(ReadyResponse):
    status: Literal["not_ready"]
    trace_id: str | None


@router.get("/live")
async def live() -> LiveResponse:
    return LiveResponse(status="ok")


@router.get("/ready", response_model=ReadyResponse, responses={503: {"model": NotReadyResponse}})
async def ready(services: Annotated[AppServices, Depends(get_services)]) -> JSONResponse:
    checks: dict[str, CheckStatus] = {}

    try:
        async with services.session_factory() as session:
            await session.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as exc:
        logger.warning("readiness check failed check=database type=%s", type(exc).__qualname__)
        checks["database"] = "failed"

    settings: ModelSettings | None = None
    if checks["database"] == "ok":
        try:
            settings = await services.runtime_config.resolve_model_settings()
        except Exception as exc:
            code = exc.code if isinstance(exc, AppError) else type(exc).__qualname__
            logger.warning("readiness check failed check=model code=%s", code)

    if settings is not None and settings.provider == "bedrock":
        try:
            services.runtime_config.ensure_bedrock_model(settings.model)
            checks["bedrock"] = "ok"
            checks["model"] = "ok"
        except AppError as exc:
            logger.warning("readiness check failed check=bedrock code=%s", exc.code)
            checks["bedrock"] = "failed"
            checks["model"] = "failed"
    else:
        installed: list[OllamaModelEntry] | None = None
        try:
            installed = await services.ollama.list_models()
            checks["ollama"] = "ok"
        except AppError as exc:
            logger.warning("readiness check failed check=ollama code=%s", exc.code)
            checks["ollama"] = "failed"

        if installed is None or checks["database"] != "ok":
            checks["model"] = "skipped"
        elif settings is None:
            checks["model"] = "failed"
        else:
            try:
                services.ollama.verify_deployment_model(settings.model, installed)
                checks["model"] = "ok"
            except AppError as exc:
                logger.warning("readiness check failed check=model code=%s", exc.code)
                checks["model"] = "failed"

    prompt: ResolvedPrompt | None = None
    if checks["database"] != "ok":
        checks["active_prompt"] = "skipped"
    else:
        try:
            prompt = await services.prompts.resolve_active(services.settings.assistant_prompt_key)
            checks["active_prompt"] = "ok"
        except Exception as exc:
            code = exc.code if isinstance(exc, AppError) else type(exc).__qualname__
            logger.warning("readiness check failed check=active_prompt code=%s", code)
            checks["active_prompt"] = "failed"

    # Only a knowledge-bound assistant depends on these; unbound prompts list no extra checks.
    if prompt is not None and prompt.knowledge_base_id is not None:
        try:
            await services.embeddings.ensure_model()
            checks["embedding_model"] = "ok"
        except AppError as exc:
            logger.warning("readiness check failed check=embedding_model code=%s", exc.code)
            checks["embedding_model"] = "failed"
        try:
            await services.knowledge.resolve(prompt.knowledge_base_id, KnowledgeSelector())
            checks["knowledge"] = "ok"
        except AppError as exc:
            logger.warning("readiness check failed check=knowledge code=%s", exc.code)
            checks["knowledge"] = "failed"

    if all(status == "ok" for status in checks.values()):
        return JSONResponse(content=ReadyResponse(status="ready", checks=checks).model_dump())
    mark_span_error(trace.get_current_span(), "not_ready")
    body = NotReadyResponse(status="not_ready", checks=checks, trace_id=current_trace_id())
    return JSONResponse(status_code=503, content=body.model_dump())
