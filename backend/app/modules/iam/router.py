from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response

from app.modules.iam.http import (
    CSRF_COOKIE,
    SESSION_COOKIE,
    SESSION_COOKIE_PATH,
    Principal,
    Services,
    require_permission,
    secure_cookies,
    set_csrf_cookie,
    verify_origin,
)
from app.modules.iam.permissions import Permission
from app.modules.iam.schemas import (
    Account,
    AccountsResponse,
    BundleUpdate,
    CurrentUser,
    LoginRequest,
)

auth_router = APIRouter()
users_router = APIRouter()
UserManager = Annotated[CurrentUser, Depends(require_permission(Permission.USERS_MANAGE))]


@auth_router.post("/login")
async def login(
    data: LoginRequest, request: Request, response: Response, services: Services
) -> CurrentUser:
    verify_origin(request, services.settings)
    token, user = await services.identity.login(data, request.cookies.get(SESSION_COOKIE))
    secure = secure_cookies(request, services.settings)
    response.set_cookie(
        SESSION_COOKIE,
        token,
        httponly=True,
        samesite="strict",
        secure=secure,
        path=SESSION_COOKIE_PATH,
    )
    set_csrf_cookie(response, token, secure=secure)
    return user


@auth_router.get("/me")
async def me(
    request: Request,
    response: Response,
    principal: Principal,
    services: Services,
) -> CurrentUser:
    set_csrf_cookie(response, principal.token, secure=secure_cookies(request, services.settings))
    return principal.user


@auth_router.post("/logout", status_code=204)
async def logout(request: Request, principal: Principal, services: Services) -> Response:
    await services.identity.logout(principal.token, principal.user.id)
    response = Response(status_code=204)
    secure = secure_cookies(request, services.settings)
    response.delete_cookie(
        SESSION_COOKIE,
        path=SESSION_COOKIE_PATH,
        httponly=True,
        samesite="strict",
        secure=secure,
    )
    response.delete_cookie(CSRF_COOKIE, samesite="strict", secure=secure)
    return response


@users_router.get("")
async def list_users(services: Services, _: UserManager) -> AccountsResponse:
    return await services.identity.accounts()


@users_router.put("/{user_id}/bundles")
async def assign_bundles(
    user_id: UUID,
    data: BundleUpdate,
    services: Services,
    actor: UserManager,
) -> Account:
    return await services.identity.assign_bundles(user_id, data.bundles, actor.id)
