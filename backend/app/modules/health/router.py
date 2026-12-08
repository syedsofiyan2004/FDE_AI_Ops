import logging
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text

from app.core.errors import AppError
from app.dependencies import AppServices, get_services
from app.modules.ai_engine.ollama import OllamaModelEntry, verify_local_model

logger = logging.getLogger("aiops_hub.health")

router = APIRouter(tags=["health"])

CheckStatus = Literal["ok", "failed", "skipped"]


class LiveResponse(BaseModel):
    status: Literal["ok"]


class ReadyResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    checks: dict[str, CheckStatus]


@router.get("/live")
async def live() -> LiveResponse:
    return LiveResponse(status="ok")


@router.get("/ready", responses={503: {"model": ReadyResponse}})
async def ready(services: Annotated[AppServices, Depends(get_services)]) -> JSONResponse:
    checks: dict[str, CheckStatus] = {}

    try:
        async with services.session_factory() as session:
            await session.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as exc:
        logger.warning("readiness check failed check=database type=%s", type(exc).__qualname__)
        checks["database"] = "failed"

    installed: list[OllamaModelEntry] | None = None
    try:
        installed = await services.ollama.list_models()
        checks["ollama"] = "ok"
    except AppError as exc:
        logger.warning("readiness check failed check=ollama code=%s", exc.code)
        checks["ollama"] = "failed"

    if installed is None or checks["database"] != "ok":
        checks["model"] = "skipped"
    else:
        try:
            settings = await services.runtime_config.resolve_model_settings()
            verify_local_model(settings.model, installed)
            checks["model"] = "ok"
        except Exception as exc:
            code = exc.code if isinstance(exc, AppError) else type(exc).__qualname__
            logger.warning("readiness check failed check=model code=%s", code)
            checks["model"] = "failed"

    if checks["database"] != "ok":
        checks["active_prompt"] = "skipped"
    else:
        try:
            await services.prompts.resolve_active(services.settings.assistant_prompt_key)
            checks["active_prompt"] = "ok"
        except Exception as exc:
            code = exc.code if isinstance(exc, AppError) else type(exc).__qualname__
            logger.warning("readiness check failed check=active_prompt code=%s", code)
            checks["active_prompt"] = "failed"

    is_ready = all(status == "ok" for status in checks.values())
    body = ReadyResponse(status="ready" if is_ready else "not_ready", checks=checks)
    return JSONResponse(status_code=200 if is_ready else 503, content=body.model_dump())
