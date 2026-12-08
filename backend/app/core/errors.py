import logging
import traceback
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from opentelemetry import trace
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.telemetry import current_trace_id, mark_span_error

logger = logging.getLogger("aiops_hub.errors")


class AppError(Exception):
    """Base class for errors that map to a stable, user-safe API error code.

    Constructor messages are developer notes. They must never contain user input or upstream
    response content, and they are never returned, logged or recorded on spans (ADR-021).
    """

    status_code: int = 500
    code: str = "internal_error"
    public_message: str = "An unexpected error occurred."
    field_path: tuple[str, ...] | None = None
    retry_after_seconds: int | None = None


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


_HTTP_ERRORS: dict[int, tuple[str, str]] = {
    404: ("not_found", "The requested resource does not exist."),
    405: ("method_not_allowed", "The method is not allowed for this resource."),
}


def error_body(
    code: str, message: str, details: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    error: dict[str, Any] = {"code": code, "message": message, "trace_id": current_trace_id()}
    if details is not None:
        error["details"] = details
    return {"error": error}


def log_unexpected_error(exc: BaseException) -> None:
    """Log the exception type and stack frames only; exception messages may carry user data."""
    frames = "".join(traceback.format_tb(exc.__traceback__))
    logger.error(
        "unhandled error type=%s trace_id=%s\n%s",
        type(exc).__qualname__,
        current_trace_id(),
        frames,
    )


def _internal_error_response() -> JSONResponse:
    return JSONResponse(status_code=500, content=error_body(AppError.code, AppError.public_message))


async def _handle_app_error(_: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, AppError):
        log_unexpected_error(exc)
        return _internal_error_response()
    logger.warning("request failed code=%s trace_id=%s", exc.code, current_trace_id())
    details = (
        [{"loc": list(exc.field_path), "type": exc.code, "msg": exc.public_message}]
        if exc.field_path is not None
        else None
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=error_body(exc.code, exc.public_message, details),
        headers=(
            {"Retry-After": str(exc.retry_after_seconds)}
            if exc.retry_after_seconds is not None
            else None
        ),
    )


def _safe_validation_detail(err: dict[str, Any]) -> dict[str, Any]:
    loc = list(err.get("loc", ()))
    if err.get("type") == "extra_forbidden" and loc:
        loc[-1] = "<unknown>"  # the key itself was chosen by the client
    return {"loc": loc, "type": err.get("type"), "msg": err.get("msg")}


async def _handle_validation_error(_: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, RequestValidationError):
        log_unexpected_error(exc)
        return _internal_error_response()
    # Pydantic includes the rejected input and context in each error; keep neither.
    details = [_safe_validation_detail(err) for err in exc.errors()]
    return JSONResponse(
        status_code=422, content=error_body("validation_error", "The request is invalid.", details)
    )


async def _handle_http_error(_: Request, exc: Exception) -> JSONResponse:
    status_code = exc.status_code if isinstance(exc, StarletteHTTPException) else 500
    code, message = _HTTP_ERRORS.get(status_code, ("http_error", "The request failed."))
    return JSONResponse(status_code=status_code, content=error_body(code, message))


class CatchAllErrorsMiddleware:
    """Converts any exception that escapes the application into the 500 error envelope.

    Must be the outermost user middleware: the FastAPI OpenTelemetry instrumentation wraps user
    middlewares in a handler that records escaping exceptions, with message and stack trace, on
    the server span.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        response_started = False

        async def tracking_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, tracking_send)
        except Exception as exc:
            log_unexpected_error(exc)
            mark_span_error(trace.get_current_span(), AppError.code)
            if not response_started:
                await _internal_error_response()(scope, receive, send)


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _handle_app_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(StarletteHTTPException, _handle_http_error)
