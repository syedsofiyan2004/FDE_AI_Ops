"""Own tracing and bound request bodies at the application's untrusted HTTP boundary."""

from collections.abc import Iterable

from opentelemetry import context, trace
from opentelemetry.context import Context
from opentelemetry.trace import SpanKind, TracerProvider
from starlette.responses import JSONResponse
from starlette.routing import compile_path
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import error_body
from app.core.telemetry import mark_span_error

# nginx uses the same wire cap. 42,000 code points at up to 12 JSON bytes each
# (an escaped surrogate pair), plus the compact history envelope, fit this cap.
MAX_REQUEST_BYTES = 512 * 1024
KNOWN_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "POST", "PUT", "PATCH", "DELETE"})


class TrustedHttpTrace:
    def __init__(self, app: ASGIApp, provider: TracerProvider, paths: Iterable[str]) -> None:
        self.app = app
        self.tracer = trace.get_tracer("aiops_hub.http", tracer_provider=provider)
        self.routes = tuple((path, compile_path(path)[0]) for path in paths)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        is_probe = scope["path"] == "/api/v1/health/live" and scope["method"] == "GET"
        declares_body = any(
            key.lower() == b"transfer-encoding"
            or (key.lower() == b"content-length" and value != b"0")
            for key, value in scope["headers"]
        )
        if is_probe and not declares_body:
            await self.app(scope, receive, send)
            return

        method = scope["method"] if scope["method"] in KNOWN_METHODS else "_OTHER"
        route = next((path for path, match in self.routes if match.fullmatch(scope["path"])), None)
        attributes = {"http.request.method": method}
        if route is not None:
            attributes["http.route"] = route
        token = context.attach(Context())
        try:
            with self.tracer.start_as_current_span(
                f"{method} {route}" if route is not None else method,
                kind=SpanKind.SERVER,
                attributes=attributes,
                record_exception=False,
                set_status_on_exception=False,
            ) as span:

                async def traced_send(message: Message) -> None:
                    if message["type"] == "http.response.start":
                        status = message["status"]
                        span.set_attribute("http.response.status_code", status)
                    await send(message)

                await self.app(scope, receive, traced_send)
        finally:
            context.detach(token)


class BoundedRequestBody:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Reject advertised oversize bodies before allocating or waiting for their content.
        for key, value in scope["headers"]:
            if (
                key.lower() == b"content-length"
                and value.isdigit()
                and (len(value) > 10 or int(value) > MAX_REQUEST_BYTES)
            ):
                await self._reject(scope, receive, send)
                return

        if scope["method"] not in {"POST", "PUT", "PATCH", "DELETE"}:
            await self.app(scope, receive, send)
            return

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > MAX_REQUEST_BYTES:
                await self._reject(scope, receive, send)
                return
            body.extend(chunk)
            if not message.get("more_body", False):
                break

        delivered = False

        async def replay() -> Message:
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay, send)

    @staticmethod
    async def _reject(scope: Scope, receive: Receive, send: Send) -> None:
        mark_span_error(trace.get_current_span(), "request_too_large")
        response = JSONResponse(
            status_code=413,
            content=error_body(
                "request_too_large", "The request exceeds the application size limit."
            ),
        )
        await response(scope, receive, send)
