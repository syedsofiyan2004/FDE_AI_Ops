import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.telemetry import current_trace_id

logger = logging.getLogger("aiops_hub.errors")


class AppError(Exception):
    """Base class for errors that map to a stable, user-safe API error code."""

    status_code: int = 500
    code: str = "internal_error"
    public_message: str = "An unexpected error occurred."


class PromptNotConfiguredError(AppError):
    status_code = 503
    code = "prompt_not_configured"
    public_message = "The assistant is not configured yet. Contact your IT administrator."


class LLMUnavailableError(AppError):
    status_code = 503
    code = "ai_backend_unavailable"
    public_message = "The AI service is unavailable. Try again shortly."


class ModelNotPermittedError(AppError):
    status_code = 503
    code = "ai_model_not_permitted"
    public_message = "The configured AI model is not permitted. Contact your IT administrator."


class LLMTimeoutError(AppError):
    status_code = 504
    code = "ai_backend_timeout"
    public_message = "The AI service took too long to respond. Try again."


class LLMContractError(AppError):
    status_code = 502
    code = "ai_backend_invalid_response"
    public_message = "The AI service returned an unexpected response."


def _error_body(code: str, message: str, details: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    error: dict[str, Any] = {"code": code, "message": message, "trace_id": current_trace_id()}
    if details is not None:
        error["details"] = details
    return {"error": error}


async def _handle_unexpected_error(_: Request, exc: Exception) -> JSONResponse:
    logger.error("unhandled error trace_id=%s", current_trace_id(), exc_info=exc)
    return JSONResponse(status_code=500, content=_error_body(AppError.code, AppError.public_message))


async def _handle_app_error(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, AppError):
        return await _handle_unexpected_error(request, exc)
    logger.warning("request failed: code=%s trace_id=%s cause=%r", exc.code, current_trace_id(), exc)
    return JSONResponse(status_code=exc.status_code, content=_error_body(exc.code, exc.public_message))


async def _handle_validation_error(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, RequestValidationError):
        return await _handle_unexpected_error(request, exc)
    # Pydantic echoes the rejected input; drop it so user text never lands in responses or logs.
    details = [
        {"loc": list(err.get("loc", ())), "type": err.get("type"), "msg": err.get("msg")}
        for err in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content=_error_body("validation_error", "The request is invalid.", details),
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _handle_app_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(Exception, _handle_unexpected_error)
