import asyncio
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import UUID

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.errors import AppError
from app.modules.audit.service import record_event
from app.modules.iam.models import SignInWindow, User, UserRoleBundle, UserSession
from app.modules.iam.permissions import BUNDLE_PERMISSIONS, Bundle, effective_permissions
from app.modules.iam.schemas import (
    Account,
    AccountsResponse,
    BundleOption,
    CreateLocalUser,
    CurrentUser,
    LoginRequest,
)
from app.modules.iam.security import (
    PASSWORD_HASHER,
    new_session_token,
    session_digest,
    valid_token,
    verify_password,
)

IDLE_TIMEOUT = timedelta(minutes=30)
MAX_SESSION_AGE = timedelta(hours=12)
FAILURE_WINDOW = timedelta(minutes=5)
ACCOUNT_FAILURE_LIMIT = 5
GLOBAL_FAILURE_LIMIT = 40
GLOBAL_BUCKET = "all"
MANAGEMENT_LOCK = 420002


class UnauthenticatedError(AppError):
    status_code = 401
    code = "authentication_required"
    public_message = "Sign in to continue."


class InvalidCredentialsError(AppError):
    status_code = 401
    code = "invalid_credentials"
    public_message = "The username or password is incorrect."


class SignInThrottledError(AppError):
    status_code = 429
    code = "sign_in_throttled"
    public_message = "Too many sign-in attempts. Try again in a few minutes."


class PermissionDeniedError(AppError):
    status_code = 403
    code = "permission_denied"
    public_message = "Your account does not have permission for this action."


class InvalidCsrfError(AppError):
    status_code = 403
    code = "csrf_rejected"
    public_message = "The request origin or security token could not be verified."


class AccountNotFoundError(AppError):
    status_code = 404
    code = "account_not_found"
    public_message = "The account was not found."


class AccountConflictError(AppError):
    status_code = 409
    code = "account_conflict"
    public_message = "The account already exists or this operation would leave no administrator."


async def _bundles(session: AsyncSession, user_id: UUID) -> tuple[Bundle, ...]:
    result = await session.scalars(
        select(UserRoleBundle.bundle)
        .where(UserRoleBundle.user_id == user_id)
        .order_by(UserRoleBundle.bundle)
    )
    return tuple(Bundle(value) for value in result)


def _account(user: User, bundles: tuple[Bundle, ...]) -> Account:
    return Account(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        disabled=user.disabled,
        bundles=bundles,
    )


def _current(user: User, bundles: tuple[Bundle, ...], expires: datetime) -> CurrentUser:
    return CurrentUser(
        **_account(user, bundles).model_dump(),
        permissions=tuple(sorted(effective_permissions(bundles))),
        expires_at=expires,
    )


async def _window(session: AsyncSession, key: str, now: datetime) -> SignInWindow:
    await session.execute(
        insert(SignInWindow).values(bucket=key, started_at=now).on_conflict_do_nothing()
    )
    window = await session.get(SignInWindow, key, with_for_update=True)
    if window is None:
        raise RuntimeError("sign-in window could not be locked")
    return window


def _reset_window(window: SignInWindow, now: datetime) -> None:
    if window.started_at <= now - FAILURE_WINDOW:
        window.started_at, window.failures = now, 0


async def _lock_admin_management(session: AsyncSession) -> None:
    await session.execute(select(func.pg_advisory_xact_lock(MANAGEMENT_LOCK)))


async def _has_active_admin(session: AsyncSession, *, excluding: UUID | None = None) -> bool:
    query = (
        select(User.id)
        .join(UserRoleBundle, UserRoleBundle.user_id == User.id)
        .where(UserRoleBundle.bundle == Bundle.ADMINISTRATOR, User.disabled.is_(False))
    )
    if excluding is not None:
        query = query.where(User.id != excluding)
    return await session.scalar(query.limit(1)) is not None


class IdentityService:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self.sessions = sessions

    async def find_account_id(self, username: str) -> UUID | None:
        async with self.sessions() as session:
            return await session.scalar(select(User.id).where(User.username == username.lower()))

    async def account_usernames(self, ids: set[UUID]) -> dict[UUID, str]:
        if not ids:
            return {}
        async with self.sessions() as session:
            rows = await session.execute(select(User.id, User.username).where(User.id.in_(ids)))
            return {account_id: username for account_id, username in rows}

    async def create_local_user(
        self, data: CreateLocalUser, *, bootstrap_admin: bool = False
    ) -> UUID:
        encoded = await asyncio.to_thread(PASSWORD_HASHER.hash, data.password.get_secret_value())
        async with self.sessions.begin() as session:
            await _lock_admin_management(session)
            if bootstrap_admin and await _has_active_admin(session):
                raise AccountConflictError()
            result = await session.scalar(
                insert(User)
                .values(
                    username=data.username, display_name=data.display_name, password_hash=encoded
                )
                .on_conflict_do_nothing(index_elements=[User.username])
                .returning(User.id)
            )
            if not isinstance(result, UUID):
                raise AccountConflictError()
            if bootstrap_admin:
                session.add(UserRoleBundle(user_id=result, bundle=Bundle.ADMINISTRATOR))
            record_event(
                session,
                actor_id=None,
                action="account.created",
                target_type="user",
                target_id=result,
                after={"bundles": [Bundle.ADMINISTRATOR] if bootstrap_admin else []},
            )
        return result

    async def login(
        self,
        data: LoginRequest,
        previous_token: str | None,
    ) -> tuple[str, CurrentUser]:
        # Serialize the installation-wide failure counter and Argon2 work across workers.
        # No proxy-supplied IP or client header affects throttling.
        error: AppError = InvalidCredentialsError()
        async with self.sessions.begin() as session:
            global_window = await _window(session, GLOBAL_BUCKET, datetime.now(UTC))
            now = datetime.now(UTC)
            _reset_window(global_window, now)
            if global_window.failures >= GLOBAL_FAILURE_LIMIT:
                error = SignInThrottledError()
                record_event(session, actor_id=None, action="auth.throttled", target_type="user")
            else:
                await session.execute(
                    delete(SignInWindow).where(
                        SignInWindow.bucket != GLOBAL_BUCKET,
                        SignInWindow.started_at <= now - FAILURE_WINDOW,
                    )
                )
                account_window = await _window(
                    session,
                    sha256(data.username.encode("ascii")).hexdigest(),
                    now,
                )
                if account_window.failures >= ACCOUNT_FAILURE_LIMIT:
                    error = SignInThrottledError()
                    record_event(
                        session, actor_id=None, action="auth.throttled", target_type="user"
                    )
                else:
                    user = await session.scalar(select(User).where(User.username == data.username))
                    verified = await asyncio.to_thread(
                        verify_password,
                        data.password.get_secret_value(),
                        user.password_hash if user is not None and not user.disabled else None,
                    )
                    if user is not None and verified:
                        return await self._start_session(
                            session, user, account_window, previous_token
                        )
                    account_window.failures += 1
                    global_window.failures += 1
                    record_event(
                        session,
                        actor_id=None,
                        action="auth.sign_in_failed",
                        target_type="user",
                        target_id=user.id if user is not None else None,
                    )
        # Failed attempts are committed before surfacing the error.
        raise error

    async def _start_session(
        self,
        session: AsyncSession,
        user: User,
        window: SignInWindow,
        previous_token: str | None,
    ) -> tuple[str, CurrentUser]:
        now = datetime.now(UTC)
        token = new_session_token()
        previous = valid_token(previous_token)
        expired = [UserSession.expires_at <= now, UserSession.last_seen_at <= now - IDLE_TIMEOUT]
        if previous is not None:
            expired.append(UserSession.token_hash == session_digest(previous))
        await session.execute(delete(UserSession).where(or_(*expired)))
        await session.delete(window)
        entry = UserSession(
            user_id=user.id,
            token_hash=session_digest(token),
            created_at=now,
            last_seen_at=now,
            expires_at=now + MAX_SESSION_AGE,
        )
        session.add(entry)
        await session.flush()
        record_event(
            session,
            actor_id=user.id,
            action="auth.sign_in",
            target_type="session",
            target_id=entry.id,
        )
        return token, _current(user, await _bundles(session, user.id), now + IDLE_TIMEOUT)

    async def authenticate(self, token: str) -> CurrentUser:
        now = datetime.now(UTC)
        async with self.sessions.begin() as session:
            row = (
                await session.execute(
                    update(UserSession)
                    .where(
                        UserSession.token_hash == session_digest(token),
                        UserSession.expires_at > now,
                        UserSession.last_seen_at > now - IDLE_TIMEOUT,
                        UserSession.user_id.in_(select(User.id).where(User.disabled.is_(False))),
                    )
                    .values(last_seen_at=func.greatest(UserSession.last_seen_at, now))
                    .returning(
                        UserSession.user_id, UserSession.expires_at, UserSession.last_seen_at
                    )
                )
            ).one_or_none()
            if row is None:
                raise UnauthenticatedError()
            user = await session.get(User, row.user_id)
            if user is None or user.disabled:
                raise UnauthenticatedError()
            return _current(
                user,
                await _bundles(session, user.id),
                min(row.expires_at, row.last_seen_at + IDLE_TIMEOUT),
            )

    async def logout(self, token: str, actor: UUID) -> None:
        async with self.sessions.begin() as session:
            session_id = await session.scalar(
                delete(UserSession)
                .where(
                    UserSession.token_hash == session_digest(token), UserSession.user_id == actor
                )
                .returning(UserSession.id)
            )
            if session_id is not None:
                record_event(
                    session,
                    actor_id=actor,
                    action="auth.sign_out",
                    target_type="session",
                    target_id=session_id,
                )

    async def accounts(self) -> AccountsResponse:
        async with self.sessions() as session:
            rows = await session.execute(
                select(User, UserRoleBundle.bundle)
                .outerjoin(UserRoleBundle, UserRoleBundle.user_id == User.id)
                .order_by(User.username, UserRoleBundle.bundle)
            )
            grouped: dict[User, list[Bundle]] = {}
            for user, bundle in rows:
                bundles = grouped.setdefault(user, [])
                if bundle is not None:
                    bundles.append(Bundle(bundle))
            return AccountsResponse(
                users=[_account(user, tuple(bundles)) for user, bundles in grouped.items()],
                bundles=[
                    BundleOption(
                        id=b,
                        label=b.value.replace("_", " ").capitalize(),
                        permissions=tuple(sorted(permissions)),
                    )
                    for b, permissions in BUNDLE_PERMISSIONS.items()
                ],
            )

    async def assign_bundles(self, user_id: UUID, desired: set[Bundle], actor: UUID) -> Account:
        async with self.sessions.begin() as session:
            await _lock_admin_management(session)
            user = await session.get(User, user_id)
            if user is None:
                raise AccountNotFoundError()
            current = await _bundles(session, user_id)
            if (
                Bundle.ADMINISTRATOR in current
                and Bundle.ADMINISTRATOR not in desired
                and not await _has_active_admin(session, excluding=user_id)
            ):
                raise AccountConflictError()
            removed = set(current) - desired
            added = desired - set(current)
            if removed:
                await session.execute(
                    delete(UserRoleBundle).where(
                        UserRoleBundle.user_id == user_id,
                        UserRoleBundle.bundle.in_(removed),
                    )
                )
            for bundle in added:
                session.add(UserRoleBundle(user_id=user_id, bundle=bundle))
            result = tuple(sorted(desired))
            if removed or added:
                record_event(
                    session,
                    actor_id=actor,
                    action="account.bundles_changed",
                    target_type="user",
                    target_id=user_id,
                    before={"bundles": list(current)},
                    after={"bundles": list(result)},
                )
            return _account(user, result)
