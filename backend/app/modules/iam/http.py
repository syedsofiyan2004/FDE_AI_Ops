from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request, Response
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import Settings
from app.dependencies import AppServices, get_services
from app.modules.iam.permissions import Permission
from app.modules.iam.schemas import CurrentUser
from app.modules.iam.security import csrf_matches, csrf_token, valid_token
from app.modules.iam.service import InvalidCsrfError, PermissionDeniedError, UnauthenticatedError

SESSION_COOKIE = "aiops_session"
SESSION_COOKIE_PATH = "/api/v1"
CSRF_COOKIE = "aiops_csrf"
CSRF_HEADER = "X-CSRF-Token"
Services = Annotated[AppServices, Depends(get_services)]


@dataclass(frozen=True)
class Authenticated:
    user: CurrentUser
    token: str


def verify_origin(request: Request, settings: Settings) -> None:
    origins = request.headers.getlist("origin")
    if len(origins) != 1 or origins[0] not in settings.auth_allowed_origins:
        raise InvalidCsrfError()


async def authenticated(request: Request, services: Services) -> Authenticated:
    token = valid_token(request.cookies.get(SESSION_COOKIE))
    if token is None:
        raise UnauthenticatedError()
    user = await services.identity.authenticate(token)
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        verify_origin(request, services.settings)
        if not csrf_matches(
            token, request.cookies.get(CSRF_COOKIE), request.headers.get(CSRF_HEADER)
        ):
            raise InvalidCsrfError()
    return Authenticated(user, token)


Principal = Annotated[Authenticated, Depends(authenticated)]


def require_permission(permission: Permission) -> Callable[..., Awaitable[CurrentUser]]:
    async def check(principal: Principal) -> CurrentUser:
        ensure_permission(principal.user, permission)
        return principal.user

    return check


def ensure_permission(user: CurrentUser, permission: Permission) -> None:
    """For permissions that apply only to some request bodies (for example draft knowledge)."""
    if permission not in user.permissions:
        raise PermissionDeniedError()


def secure_cookies(request: Request, settings: Settings) -> bool:
    return settings.auth_secure_cookies or request.url.scheme == "https"


def set_csrf_cookie(response: Response, token: str, *, secure: bool) -> None:
    response.set_cookie(CSRF_COOKIE, csrf_token(token), samesite="strict", secure=secure)


class PrivateApiResponses:
    """Prevent admin payloads and auth responses from being cached by browsers or proxies."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # Assistant replies can quote published policy excerpts, so they are not cached either.
        if scope["type"] != "http" or not scope["path"].startswith(
            ("/api/v1/admin/", "/api/v1/auth/", "/api/v1/assistant/")
        ):
            await self.app(scope, receive, send)
            return

        async def send_private(message: Message) -> None:
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message)["Cache-Control"] = "no-store"
            await send(message)

        await self.app(scope, receive, send_private)
