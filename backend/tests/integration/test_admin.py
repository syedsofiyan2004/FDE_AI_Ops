import asyncio
import secrets
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import delete, select, text, update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.db.session import create_db_engine
from app.modules.iam.http import CSRF_COOKIE, CSRF_HEADER, SESSION_COOKIE
from app.modules.iam.models import SignInWindow, User, UserRoleBundle, UserSession
from app.modules.iam.schemas import CreateLocalUser
from app.modules.iam.service import ACCOUNT_FAILURE_LIMIT, IdentityService
from app.modules.prompts.models import PromptVersion
from tests.integration.harness import MESSAGES_URL, running_api
from tests.support import PROMPT_KEY, span_text

pytestmark = pytest.mark.integration
AUTH = "/api/v1/auth"
ADMIN = "/api/v1/admin"
PROMPTS = f"{ADMIN}/prompts"
VERSIONS = f"{PROMPTS}/{PROMPT_KEY}/versions"
USERS = f"{ADMIN}/users"
AUDIT = f"{ADMIN}/audit-events"
ORIGIN = "http://testserver"


@pytest.fixture
def admin_settings(settings: Settings) -> Settings:
    return settings.model_copy(update={"auth_allowed_origins": [ORIGIN]})


@pytest.fixture
async def identities(session_factory: async_sessionmaker[AsyncSession]) -> IdentityService:
    async with session_factory.begin() as session:
        for table in (SignInWindow, UserSession, UserRoleBundle, User):
            await session.execute(delete(table))
    return IdentityService(session_factory)


def _account(role_name: str) -> CreateLocalUser:
    return CreateLocalUser(
        username=f"{role_name}-{uuid4().hex[:8]}",
        display_name=f"Synthetic {role_name}",
        password=SecretStr(secrets.token_urlsafe(24)),
    )


async def _login(client: httpx.AsyncClient, account: CreateLocalUser) -> httpx.Response:
    return await client.post(
        f"{AUTH}/login",
        headers={"Origin": ORIGIN},
        json={
            "username": account.username,
            "password": account.password.get_secret_value(),
        },
    )


def _csrf(client: httpx.AsyncClient) -> dict[str, str]:
    return {"Origin": ORIGIN, CSRF_HEADER: client.cookies[CSRF_COOKIE]}


async def test_every_admin_endpoint_requires_authentication(admin_settings: Settings) -> None:
    async with running_api(admin_settings) as api:
        for method, path, body in (
            ("GET", PROMPTS, None),
            ("POST", PROMPTS, {"name": "Synthetic", "key": "synthetic-prompt"}),
            ("GET", VERSIONS, None),
            ("POST", VERSIONS, {"system_prompt": "Synthetic prompt."}),
            ("POST", f"{VERSIONS}/1/publish", {"change_note": "Synthetic note."}),
            ("GET", USERS, None),
            ("PUT", f"{USERS}/{uuid4()}/bundles", {"bundles": []}),
            ("GET", AUDIT, None),
            ("GET", f"{AUTH}/me", None),
            ("POST", f"{AUTH}/logout", None),
        ):
            response = await api.client.request(method, path, json=body)
            assert response.status_code == 401, (method, path, response.status_code)
            assert response.json()["error"]["code"] == "authentication_required"
            assert response.headers["cache-control"] == "no-store"


async def test_admin_session_permissions_audit_and_csrf(
    admin_settings: Settings,
    identities: IdentityService,
    seeded: async_sessionmaker[AsyncSession],
) -> None:
    admin, reader = _account("administrator"), _account("reader")
    admin_id = await identities.create_local_user(admin, bootstrap_admin=True)
    reader_id = await identities.create_local_user(reader)
    async with running_api(admin_settings) as api:
        client = api.client
        denied = await client.post(
            f"{AUTH}/login",
            headers={"Origin": "https://foreign.example"},
            json={"username": admin.username, "password": admin.password.get_secret_value()},
        )
        assert denied.status_code == 403
        response = await _login(client, admin)
        assert response.status_code == 200
        cookies = response.headers.get_list("set-cookie")
        session_cookie = next(header for header in cookies if header.startswith(SESSION_COOKIE))
        assert "HttpOnly" in session_cookie
        assert "SameSite=strict" in session_cookie
        assert "Secure" not in session_cookie
        assert response.json()["id"] == str(admin_id)
        session_token = client.cookies[SESSION_COOKIE]
        async with seeded() as session:
            row = await session.scalar(select(UserSession).where(UserSession.user_id == admin_id))
            stored_hash = await session.scalar(
                select(User.password_hash).where(User.id == admin_id)
            )
            assert row is not None
            assert row.token_hash != session_token
            assert stored_hash is not None
            assert stored_hash.startswith("$argon2id$")

        assert (await client.get(USERS)).status_code == 200
        path = f"{USERS}/{reader_id}/bundles"
        desired = {"bundles": ["support_analyst", "auditor"]}
        for headers in (
            {"Origin": ORIGIN},
            {"Origin": ORIGIN, CSRF_HEADER: "0" * 64},
            {**_csrf(client), "Origin": "http://localhost:9000"},
        ):
            forged = await client.put(path, headers=headers, json=desired)
            assert forged.status_code == 403
            assert forged.json()["error"]["code"] == "csrf_rejected"
        assert (await client.put(path, headers=_csrf(client), json=desired)).status_code == 200
        removing_last_admin = await client.put(
            f"{USERS}/{admin_id}/bundles", headers=_csrf(client), json={"bundles": ["auditor"]}
        )
        assert removing_last_admin.status_code == 409
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=api.app), base_url=ORIGIN
        ) as limited:
            assert (await _login(limited, reader)).status_code == 200
            assert set((await limited.get(f"{AUTH}/me")).json()["permissions"]) == {
                "prompts:read",
                "config:read",
                "traces:read",
                "audit:read",
            }
            assert (await limited.get(PROMPTS)).status_code == 200
            assert (await limited.get(AUDIT)).status_code == 200
            assert (await limited.get(USERS)).status_code == 403
            assert (
                await limited.put(path, json=desired, headers=_csrf(limited))
            ).status_code == 403
            assert (
                await limited.post(
                    VERSIONS, json={"system_prompt": "Synthetic version"}, headers=_csrf(limited)
                )
            ).status_code == 403
            assert (
                await limited.post(
                    f"{VERSIONS}/1/publish",
                    json={"change_note": "Synthetic"},
                    headers=_csrf(limited),
                )
            ).status_code == 403
            assert (
                await client.put(path, headers=_csrf(client), json={"bundles": ["support_analyst"]})
            ).status_code == 200
            assert (await limited.get(AUDIT)).status_code == 403

        assert (await client.post(f"{AUTH}/logout", headers=_csrf(client))).status_code == 204
        assert (
            await client.get(f"{AUTH}/me", headers={"Cookie": f"{SESSION_COOKIE}={session_token}"})
        ).status_code == 401
        assert (await _login(client, admin)).status_code == 200
        events = (await client.get(AUDIT)).json()
        actions = {event["action"] for event in events if event["actor_id"] == str(admin_id)}
        assert {"auth.sign_in", "auth.sign_out", "account.bundles_changed"} <= actions
        assert session_token not in span_text(api.spans())
        assert admin.password.get_secret_value() not in span_text(api.spans())


async def test_throttling_and_session_expiry(
    admin_settings: Settings,
    identities: IdentityService,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    observer, victim = _account("administrator"), _account("limited")
    observer_id = await identities.create_local_user(observer, bootstrap_admin=True)
    victim_id = await identities.create_local_user(victim)
    async with running_api(admin_settings) as api:
        assert (await _login(api.client, observer)).status_code == 200
        wrong = victim.model_copy(update={"password": SecretStr(secrets.token_urlsafe(24))})
        results = []
        for index in range(ACCOUNT_FAILURE_LIMIT):
            response = await api.client.post(
                f"{AUTH}/login",
                headers={
                    "Origin": ORIGIN,
                    "X-Forwarded-For": f"192.0.2.{index + 1}",
                },
                json={"username": victim.username, "password": wrong.password.get_secret_value()},
            )
            results.append(response.status_code)
        assert results == [401] * ACCOUNT_FAILURE_LIMIT
        assert (await _login(api.client, victim)).status_code == 429
        events = (await api.client.get(AUDIT)).json()
        failures = [event for event in events if event["target_id"] == str(victim_id)]
        assert (
            sum(event["action"] == "auth.sign_in_failed" for event in failures)
            == ACCOUNT_FAILURE_LIMIT
        )
        assert "auth.throttled" in {event["action"] for event in events}
        old = datetime.now(UTC) - timedelta(minutes=31)
        async with session_factory.begin() as session:
            await session.execute(
                update(UserSession)
                .where(UserSession.user_id == observer_id)
                .values(created_at=old, last_seen_at=old)
            )
        assert (await api.client.get(f"{AUTH}/me")).status_code == 401


async def test_concurrent_publishes_preserve_single_active_version_and_audit(
    admin_settings: Settings,
    identities: IdentityService,
    seeded: async_sessionmaker[AsyncSession],
) -> None:
    admin = _account("publisher")
    actor = await identities.create_local_user(admin, bootstrap_admin=True)
    async with running_api(admin_settings) as api:
        client = api.client
        assert (await _login(client, admin)).status_code == 200
        csrf = _csrf(client)
        for number in (2, 3):
            draft = await client.post(
                VERSIONS,
                headers=csrf,
                json={
                    "system_prompt": f"Synthetic draft {number}.",
                    "source_version": 1,
                },
            )
            assert draft.status_code == 201
            assert draft.json()["version"] == number
        responses = await asyncio.gather(
            *(
                client.post(
                    f"{VERSIONS}/{number}/publish",
                    headers=csrf,
                    json={"change_note": f"Synthetic concurrent publish {number}."},
                )
                for number in (2, 3)
            )
        )
        assert [response.status_code for response in responses] == [200, 200]
        async with seeded() as session:
            active = list(
                await session.scalars(
                    select(PromptVersion.version).where(PromptVersion.status == "active")
                )
            )
        assert len(active) == 1
        assert active[0] in {2, 3}
        events = (await client.get(AUDIT)).json()
        published = [
            event
            for event in events
            if event["action"] == "prompt.published"
            and event["actor_id"] == str(actor)
            and event["change_note"].startswith("Synthetic concurrent publish")
        ]
        trace_ids = {event["trace_id"] for event in published}
        assert len(published) == 2
        assert None not in trace_ids
        assert len(trace_ids) == 2
        answer = await client.post(MESSAGES_URL, json={"message": "Where can I get IT help?"})
        assert answer.status_code == 200
        assert answer.json()["prompt"]["version"] == active[0]


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE audit_events SET action = 'synthetic'",
        "DELETE FROM audit_events",
        "TRUNCATE audit_events",
        "UPDATE prompt_versions SET system_prompt = 'synthetic'",
    ],
)
async def test_runtime_role_cannot_modify_audit_or_version_content(
    admin_settings: Settings,
    test_database_url: object,
    statement: str,
) -> None:
    # Depend on test_database_url so the database has migrated even when this test runs alone.
    engine = create_db_engine(admin_settings.application_database_url)
    try:
        async with engine.begin() as connection:
            assert await connection.scalar(text("SELECT current_user")) == "aiops_runtime"
            with pytest.raises(DBAPIError, match="permission denied"):
                await connection.execute(text(statement))
    finally:
        await engine.dispose()


async def test_failed_audit_insert_rolls_back_publication(
    admin_settings: Settings,
    identities: IdentityService,
    seeded: async_sessionmaker[AsyncSession],
) -> None:
    admin = _account("publisher")
    await identities.create_local_user(admin, bootstrap_admin=True)
    async with running_api(admin_settings) as api:
        assert (await _login(api.client, admin)).status_code == 200
        csrf = _csrf(api.client)
        draft = await api.client.post(
            VERSIONS,
            headers=csrf,
            json={
                "system_prompt": "Synthetic draft for the transaction test.",
            },
        )
        assert draft.status_code == 201
        async with seeded.begin() as session:
            await session.execute(
                text("""
                ALTER TABLE audit_events ADD CONSTRAINT test_reject_publish_audit
                CHECK (action <> 'prompt.published') NOT VALID
            """)
            )
        try:
            failed = await api.client.post(
                f"{VERSIONS}/2/publish",
                headers=csrf,
                json={
                    "change_note": "Synthetic rejected audit write.",
                },
            )
            assert failed.status_code == 500
            assert "test_reject_publish_audit" not in failed.text
            versions = (await api.client.get(VERSIONS)).json()
            assert [(version["version"], version["status"]) for version in versions] == [
                (2, "draft"),
                (1, "active"),
            ]
        finally:
            async with seeded.begin() as session:
                await session.execute(
                    text("ALTER TABLE audit_events DROP CONSTRAINT test_reject_publish_audit")
                )
