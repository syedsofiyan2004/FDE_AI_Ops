import asyncio
import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy import select, text, update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.db.session import create_db_engine
from app.modules.ai_engine.ollama import OllamaChatBackend
from app.modules.ai_engine.policy import BEDROCK_MODEL
from app.modules.iam.http import CSRF_COOKIE, CSRF_HEADER, SESSION_COOKIE
from app.modules.iam.models import User, UserSession
from app.modules.iam.schemas import CreateLocalUser
from app.modules.iam.service import ACCOUNT_FAILURE_LIMIT, IdentityService
from app.modules.prompts.models import Prompt, PromptVersion
from app.modules.prompts.seed_data import EMPLOYEE_IT_SUPPORT_KEY
from app.modules.runtime_config.models import RuntimeConfigVersion
from app.modules.runtime_config.schemas import RuntimeValues
from app.modules.runtime_config.service import (
    ConfigurationModelNotPermittedError,
    RuntimeConfiguration,
    initial_runtime_values,
)
from tests.integration.harness import MESSAGES_URL, running_api
from tests.support import CONTENT_ATTRIBUTES, PROMPT_KEY, span_named, span_text

pytestmark = pytest.mark.integration
AUTH = "/api/v1/auth"
ADMIN = "/api/v1/admin"
PROMPTS = f"{ADMIN}/prompts"
VERSIONS = f"{PROMPTS}/{PROMPT_KEY}/versions"
USERS = f"{ADMIN}/users"
AUDIT = f"{ADMIN}/audit-events"
CONFIG = f"{ADMIN}/runtime-config"
PLAYGROUND = f"{ADMIN}/playground"
ORIGIN = "http://testserver"


@pytest.fixture
def admin_settings(settings: Settings) -> Settings:
    return settings.model_copy(update={"auth_allowed_origins": [ORIGIN]})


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


async def _prompt_manager(
    admin_client: httpx.AsyncClient, identities: IdentityService
) -> CreateLocalUser:
    author = _account("author")
    author_id = await identities.create_local_user(author)
    assigned = await admin_client.put(
        f"{USERS}/{author_id}/bundles",
        headers=_csrf(admin_client),
        json={"bundles": ["prompt_manager"]},
    )
    assert assigned.status_code == 200
    return author


@asynccontextmanager
async def _signed_in(app: FastAPI, account: CreateLocalUser) -> AsyncIterator[httpx.AsyncClient]:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=ORIGIN) as client:
        assert (await _login(client, account)).status_code == 200
        yield client


async def test_auditor_filters_history_pages_and_opens_legacy_prompt_references(
    admin_settings: Settings,
    identities: IdentityService,
    seeded: async_sessionmaker[AsyncSession],
) -> None:
    admin, auditor, analyst = (_account(role) for role in ("admin", "auditor", "analyst"))
    admin_id = await identities.create_local_user(admin, bootstrap_admin=True)
    auditor_id = await identities.create_local_user(auditor)
    analyst_id = await identities.create_local_user(analyst)
    async with running_api(admin_settings) as api:
        client = api.client
        assert (await _login(client, admin)).status_code == 200
        for account, bundle in ((auditor_id, "auditor"), (analyst_id, "support_analyst")):
            response = await client.put(
                f"{USERS}/{account}/bundles", headers=_csrf(client), json={"bundles": [bundle]}
            )
            assert response.status_code == 200
        start = datetime.now(UTC) - timedelta(seconds=2)
        draft = await client.post(
            VERSIONS,
            headers=_csrf(client),
            json={"system_prompt": "Synthetic draft text to keep out of audit."},
        )
        assert draft.status_code == 201
        version = draft.json()["version"]
        end = datetime.now(UTC) + timedelta(seconds=2)
        assert (await _login(client, auditor)).status_code == 200
        filters = {
            "actor": admin.username.upper(),
            "action": "prompt.version_created",
            "start": start.isoformat(),
            "end": end.isoformat(),
        }
        events = await client.get(AUDIT, params=filters)
        assert events.status_code == 200
        assert len(events.json()) == 1
        event = events.json()[0]
        assert event["actor_id"] == str(admin_id)
        assert event["actor_username"] == admin.username
        assert event["action"] == "prompt.version_created"
        assert event["prompt"] == {"key": PROMPT_KEY, "version": version}
        assert event["before"] is None
        assert event["after"]["version"] == version
        assert "Synthetic draft text" not in events.text
        assert (await client.get(f"{ADMIN}/traces/{event['trace_id']}")).status_code == 403
        assert (
            await client.get(AUDIT, params={**filters, "end": event["occurred_at"]})
        ).json() == []
        assert (await client.get(AUDIT, params={"actor": "nonexistent-account"})).json() == []
        assert (await client.get(AUDIT, params={"limit": 101})).status_code == 422
        inverted = await client.get(
            AUDIT, params={"start": end.isoformat(), "end": start.isoformat()}
        )
        assert inverted.status_code == 422
        query = {"actor_id": str(admin_id), "limit": "1"}
        newest = (await client.get(AUDIT, params=query)).json()
        older = (await client.get(AUDIT, params={**query, "before_id": newest[0]["id"]})).json()
        assert len(newest) == len(older) == 1
        assert newest[0]["id"] != older[0]["id"]
        assert older[0]["occurred_at"] <= newest[0]["occurred_at"]
        assert (await _login(client, analyst)).status_code == 200
        assert (await client.get(AUDIT, params=filters)).status_code == 403


async def test_every_admin_endpoint_requires_authentication(admin_settings: Settings) -> None:
    async with running_api(admin_settings) as api:
        for method, path, body in (
            ("GET", PROMPTS, None),
            ("POST", PROMPTS, {"name": "Synthetic", "key": "synthetic-prompt"}),
            ("GET", VERSIONS, None),
            ("POST", VERSIONS, {"system_prompt": "Synthetic prompt."}),
            (
                "POST",
                f"{VERSIONS}/1/publish",
                {"change_note": "Synthetic note.", "expected_active_id": None},
            ),
            ("GET", USERS, None),
            ("PUT", f"{USERS}/{uuid4()}/bundles", {"bundles": []}),
            ("GET", AUDIT, None),
            ("GET", f"{ADMIN}/runtime-config", None),
            ("GET", f"{ADMIN}/runtime-config/versions", None),
            ("GET", f"{ADMIN}/models", None),
            ("POST", f"{ADMIN}/runtime-config", {}),
            ("POST", f"{ADMIN}/runtime-config/versions/1/restore", {}),
            ("POST", f"{ADMIN}/playground", {}),
            ("GET", f"{ADMIN}/traces", None),
            ("GET", f"{ADMIN}/traces/{'0' * 32}", None),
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
                    json={"change_note": "Synthetic", "expected_active_id": None},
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
        original = (await client.get(VERSIONS)).json()[0]
        author = await _prompt_manager(client, identities)
        async with _signed_in(api.app, author) as writer:
            for number in (2, 3):
                draft = await writer.post(
                    VERSIONS,
                    headers=_csrf(writer),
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
                    json={
                        "change_note": f"Synthetic concurrent publish {number}.",
                        "expected_active_id": original["id"],
                    },
                )
                for number in (2, 3)
            )
        )
        assert sorted(response.status_code for response in responses) == [200, 409]
        winning = next(response.json() for response in responses if response.status_code == 200)
        rejected = next(response for response in responses if response.status_code == 409)
        assert rejected.json()["error"]["code"] == "prompt_active_changed"
        async with seeded() as session:
            active = (
                await session.execute(
                    select(Prompt.key, PromptVersion.version)
                    .join(PromptVersion, PromptVersion.prompt_id == Prompt.id)
                    .where(PromptVersion.status == "active")
                    .order_by(Prompt.key)
                )
            ).all()
        assert winning["version"] in {2, 3}
        assert active == [(PROMPT_KEY, winning["version"]), (EMPLOYEE_IT_SUPPORT_KEY, 1)]
        events = (await client.get(AUDIT)).json()
        published = [
            event
            for event in events
            if event["action"] == "prompt.published"
            and event["actor_id"] == str(actor)
            and event["change_note"].startswith("Synthetic concurrent publish")
        ]
        trace_ids = {event["trace_id"] for event in published}
        assert len(published) == 1
        assert None not in trace_ids
        assert len(trace_ids) == 1
        answer = await client.post(
            MESSAGES_URL, json={"message": "What is the hotel limit per night?"}
        )
        assert answer.status_code == 200
        assert answer.json()["prompt"] == {"key": PROMPT_KEY, "version": winning["version"]}
        stale = await client.post(
            f"{VERSIONS}/1/publish",
            headers=csrf,
            json={"change_note": "Synthetic stale rollback.", "expected_active_id": original["id"]},
        )
        assert stale.status_code == 409
        assert stale.json()["error"]["code"] == "prompt_active_changed"
        assert (await client.get(AUDIT)).json() == events
        refreshed = await client.post(
            f"{VERSIONS}/1/publish",
            headers=csrf,
            json={"change_note": "Synthetic fresh rollback.", "expected_active_id": winning["id"]},
        )
        assert refreshed.status_code == 200
        assert refreshed.json()["id"] == original["id"]
        rolled_back = next(
            event
            for event in (await client.get(AUDIT)).json()
            if event["action"] == "prompt.rolled_back"
            and event["change_note"] == "Synthetic fresh rollback."
        )
        assert rolled_back["before"] == {"active_version": winning["version"]}


async def test_first_publication_requires_explicit_no_active_confirmation(
    admin_settings: Settings,
    identities: IdentityService,
    seeded: async_sessionmaker[AsyncSession],
) -> None:
    admin = _account("first-publication")
    await identities.create_local_user(admin, bootstrap_admin=True)
    async with running_api(admin_settings) as api:
        client = api.client
        assert (await _login(client, admin)).status_code == 200
        csrf = _csrf(client)
        key = f"synthetic-{uuid4().hex[:8]}"
        assert (
            await client.post(PROMPTS, headers=csrf, json={"name": "Synthetic", "key": key})
        ).status_code == 201
        versions = f"{PROMPTS}/{key}/versions"
        author = await _prompt_manager(client, identities)
        async with _signed_in(api.app, author) as writer:
            draft = await writer.post(
                versions, headers=_csrf(writer), json={"system_prompt": "Synthetic."}
            )
        assert draft.status_code == 201
        path = f"{versions}/1/publish"
        note = {"change_note": "Synthetic first publication."}
        assert (await client.post(path, headers=csrf, json=note)).status_code == 422
        stale = await client.post(
            path, headers=csrf, json={**note, "expected_active_id": str(uuid4())}
        )
        assert stale.status_code == 409
        assert (await client.get(versions)).json()[0]["status"] == "draft"
        fresh = await client.post(path, headers=csrf, json={**note, "expected_active_id": None})
        assert fresh.status_code == 200
        assert fresh.json()["id"] == draft.json()["id"]
        event = next(
            row
            for row in (await client.get(AUDIT)).json()
            if row["action"] == "prompt.published" and row["target_id"] == draft.json()["id"]
        )
        assert event["before"] == {"active_version": None}


async def test_a_draft_is_published_by_someone_other_than_its_author(
    admin_settings: Settings,
    identities: IdentityService,
    seeded: async_sessionmaker[AsyncSession],
) -> None:
    admin = _account("reviewer")
    admin_id = await identities.create_local_user(admin, bootstrap_admin=True)
    async with running_api(admin_settings) as api:
        client = api.client
        assert (await _login(client, admin)).status_code == 200
        original = next(
            row for row in (await client.get(VERSIONS)).json() if row["status"] == "active"
        )
        author = await _prompt_manager(client, identities)
        async with _signed_in(api.app, author) as writer:
            draft = await writer.post(
                VERSIONS, headers=_csrf(writer), json={"system_prompt": "Synthetic reviewed draft."}
            )
            assert draft.status_code == 201
            own = await writer.post(
                f"{VERSIONS}/{draft.json()['version']}/publish",
                headers=_csrf(writer),
                json={
                    "change_note": "Synthetic self-approval.",
                    "expected_active_id": original["id"],
                },
            )
            assert own.status_code == 403
            assert own.json()["error"]["code"] == "prompt_self_publish_forbidden"
            assert own.json()["error"]["trace_id"]
        admin_draft = await client.post(
            VERSIONS,
            headers=_csrf(client),
            json={"system_prompt": "Synthetic administrator draft."},
        )
        assert admin_draft.status_code == 201
        no_bypass = await client.post(
            f"{VERSIONS}/{admin_draft.json()['version']}/publish",
            headers=_csrf(client),
            json={
                "change_note": "Synthetic administrator self-approval.",
                "expected_active_id": original["id"],
            },
        )
        assert no_bypass.status_code == 403
        assert no_bypass.json()["error"]["code"] == "prompt_self_publish_forbidden"
        statuses = {row["id"]: row["status"] for row in (await client.get(VERSIONS)).json()}
        assert statuses[original["id"]] == "active"
        assert statuses[draft.json()["id"]] == statuses[admin_draft.json()["id"]] == "draft"
        actions = {
            (event["action"], event["target_id"]) for event in (await client.get(AUDIT)).json()
        }
        assert ("prompt.published", draft.json()["id"]) not in actions
        assert ("prompt.published", admin_draft.json()["id"]) not in actions

        reviewed = await client.post(
            f"{VERSIONS}/{draft.json()['version']}/publish",
            headers=_csrf(client),
            json={
                "change_note": "Synthetic independent review.",
                "expected_active_id": original["id"],
            },
        )
        assert reviewed.status_code == 200
        event = next(
            row
            for row in (await client.get(AUDIT)).json()
            if row["action"] == "prompt.published" and row["target_id"] == draft.json()["id"]
        )
        assert event["actor_id"] == str(admin_id)

        async with _signed_in(api.app, author) as writer:
            rollback = await writer.post(
                f"{VERSIONS}/{original['version']}/publish",
                headers=_csrf(writer),
                json={
                    "change_note": "Synthetic author rollback.",
                    "expected_active_id": draft.json()["id"],
                },
            )
            assert rollback.status_code == 200
            restored = await writer.post(
                f"{VERSIONS}/{draft.json()['version']}/publish",
                headers=_csrf(writer),
                json={
                    "change_note": "Synthetic return to the reviewed version.",
                    "expected_active_id": original["id"],
                },
            )
            assert restored.status_code == 200


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE audit_events SET action = 'synthetic'",
        "DELETE FROM audit_events",
        "TRUNCATE audit_events",
        "UPDATE prompt_versions SET system_prompt = 'synthetic'",
        "UPDATE runtime_config_versions SET settings = '{}'::jsonb",
        "DELETE FROM runtime_config_versions",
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


async def test_customer_policy_blocks_save_restore_and_execution_but_preserves_history(
    admin_settings: Settings,
    identities: IdentityService,
    seeded: async_sessionmaker[AsyncSession],
) -> None:
    admin = _account("deployment")
    await identities.create_local_user(admin, bootstrap_admin=True)
    research = "qwen2.5:3b-instruct-q4_K_M"
    values = initial_runtime_values(admin_settings)
    async with seeded.begin() as session:
        session.add(
            RuntimeConfigVersion(
                version=2,
                is_active=False,
                settings={**values.model_dump(), "model": research},
                change_note="Historical synthetic research configuration.",
            )
        )
    # Deliberately different fixture digests; no installed model is enrolled in deployment.
    customer = admin_settings.model_copy(
        update={
            "model_deployment_mode": "customer",
            "customer_model_digests": {values.model: "0" * 64, research: "0" * 64},
        }
    )
    async with running_api(customer) as api:
        assert (await _login(api.client, admin)).status_code == 200
        csrf = _csrf(api.client)
        history = (await api.client.get(f"{CONFIG}/versions")).json()
        assert history[0]["settings"]["model"] == research
        assert (await api.client.get(f"{ADMIN}/models")).json() == {"models": []}
        for model in (research, values.model):
            rejected = await api.client.post(
                CONFIG,
                headers=csrf,
                json={
                    "settings": {**values.model_dump(), "model": model},
                    "change_note": "Synthetic rejected deployment.",
                    "expected_version": 1,
                },
            )
            assert rejected.status_code == 422
            assert rejected.json()["error"]["code"] == "configuration_model_not_permitted"
        rejected = await api.client.post(
            f"{CONFIG}/versions/2/restore",
            headers=csrf,
            json={"change_note": "Synthetic rejected restore.", "expected_version": 1},
        )
        assert rejected.status_code == 422
        assert rejected.json()["error"]["code"] == "configuration_model_not_permitted"
        execution = await api.client.post(
            MESSAGES_URL, json={"message": "Synthetic customer smoke."}
        )
        assert execution.status_code == 503
        assert execution.json()["error"]["code"] == "ai_model_not_permitted"
        assert (await api.client.get(f"{CONFIG}/versions")).json() == history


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
        author = await _prompt_manager(api.client, identities)
        async with _signed_in(api.app, author) as writer:
            draft = await writer.post(
                VERSIONS,
                headers=_csrf(writer),
                json={
                    "system_prompt": "Synthetic draft for the transaction test.",
                },
            )
        assert draft.status_code == 201
        original = next(
            row for row in (await api.client.get(VERSIONS)).json() if row["status"] == "active"
        )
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
                    "expected_active_id": original["id"],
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


async def test_bedrock_revision_can_restore_a_historical_ollama_configuration(
    admin_settings: Settings,
    identities: IdentityService,
    seeded: async_sessionmaker[AsyncSession],
) -> None:
    actor = await identities.create_local_user(_account("bedrock-trial"), bootstrap_admin=True)
    async with httpx.AsyncClient(
        base_url=admin_settings.ollama_base_url_str, trust_env=False
    ) as http:
        ollama = OllamaChatBackend(http, admin_settings)
        closed = RuntimeConfiguration(seeded, ollama)
        trial = RuntimeConfiguration(seeded, ollama, bedrock_enabled=True)
        original = await trial.current()
        values = RuntimeValues(
            provider="bedrock",
            model=BEDROCK_MODEL,
            timeout_seconds=30,
            max_output_tokens=256,
            temperature=0.2,
        )
        with pytest.raises(ConfigurationModelNotPermittedError):
            await closed.save(values, "Synthetic trial", original.version, actor)
        active = await trial.save(values, "Synthetic trial", original.version, actor)
        assert (await trial.resolve_model_settings()).provider == "bedrock"
        restored = await closed.restore(original.version, "Restore Ollama", active.version, actor)
        assert restored.settings == original.settings
        assert (await closed.resolve_model_settings()).provider == "ollama"
        assert [row.settings.provider for row in await closed.history()] == [
            "ollama",
            "bedrock",
            "ollama",
        ]


async def test_runtime_changes_are_live_validated_restorable_and_audited(
    admin_settings: Settings,
    identities: IdentityService,
    seeded: async_sessionmaker[AsyncSession],
) -> None:
    admin = _account("configuration-admin")
    actor = await identities.create_local_user(admin, bootstrap_admin=True)
    async with running_api(admin_settings) as api:
        client = api.client
        assert (await _login(client, admin)).status_code == 200
        csrf = _csrf(client)
        original = (await client.get(CONFIG)).json()
        assert original["version"] == 1
        models = (await client.get(f"{ADMIN}/models")).json()["models"]
        assert admin_settings.ollama_model in models
        assert all(not model.endswith((":cloud", "-cloud")) for model in models)
        values = {
            **original["settings"],
            "temperature": 0.65,
            "max_output_tokens": 40,
            "timeout_seconds": 90,
            "keep_alive": "5m",
        }
        note = "Synthetic runtime update."
        body = {"settings": values, "expected_version": 1, "change_note": note}
        assert (await client.post(CONFIG, json=body)).status_code == 403
        for model, error in (
            ("synthetic-not-installed:1b", "configuration_model_not_installed"),
            ("synthetic:cloud", "configuration_model_not_permitted"),
        ):
            rejected = await client.post(
                CONFIG, headers=csrf, json={**body, "settings": {**values, "model": model}}
            )
            assert rejected.status_code == 422
            assert rejected.json()["error"]["code"] == error
            assert rejected.json()["error"]["details"][0]["loc"] == ["body", "settings", "model"]
        assert (await client.get(f"{CONFIG}/versions")).json() == [original]

        updated_response = await client.post(CONFIG, headers=csrf, json=body)
        assert updated_response.status_code == 201
        updated = updated_response.json()
        assert updated["version"] == 2
        assert updated["settings"] == values
        assistant = await client.post(
            MESSAGES_URL, json={"message": "What is the hotel limit per night?"}
        )
        assert assistant.status_code == 200
        reply = assistant.json()
        spans = api.spans(reply["trace_id"])
        for name in ("ai_engine.execute", f"chat {values['model']}"):
            attrs = span_named(spans, name).attributes or {}
            assert attrs["aiops.channel"] == "employee_assistant"
            assert attrs["aiops.prompt.version"] == reply["prompt"]["version"]
            assert attrs["aiops.config.version"] == 2
            assert attrs["gen_ai.request.temperature"] == 0.65
            assert attrs["gen_ai.request.max_tokens"] == 40
            assert attrs["aiops.config.timeout_seconds"] == 90
            assert attrs["aiops.config.keep_alive"] == "5m"
        assert reply["usage"]["output_tokens"] <= 40
        assert note not in span_text(api.spans())
        assert (await client.post(CONFIG, headers=csrf, json=body)).status_code == 409

        restoration = await client.post(
            f"{CONFIG}/versions/1/restore",
            headers=csrf,
            json={"expected_version": 2, "change_note": "Synthetic restore."},
        )
        assert restoration.status_code == 201
        restored = restoration.json()
        assert restored["version"] == 3
        assert restored["restored_from_version"] == 1
        assert restored["settings"] == original["settings"]
        assert restored == (await client.get(CONFIG)).json()
        history = (await client.get(f"{CONFIG}/versions")).json()
        assert [(row["version"], row["is_active"]) for row in history] == [
            (3, True),
            (2, False),
            (1, False),
        ]
        events = (await client.get(AUDIT)).json()
        matching = {
            row["action"]: row
            for row in events
            if row["actor_id"] == str(actor) and row["target_type"] == "runtime_config_version"
        }
        assert set(matching) == {"config.updated", "config.restored"}
        for action, before, after in (
            ("config.updated", original, updated),
            ("config.restored", updated, restored),
        ):
            event = matching[action]
            assert event["target_id"] == after["id"]
            assert event["trace_id"]
            assert event["before"]["settings"] == before["settings"]
            assert event["after"]["settings"] == after["settings"]
            assert event["change_note"] == after["change_note"]


async def test_playground_draft_execution_has_no_persisted_effect(
    admin_settings: Settings,
    identities: IdentityService,
    seeded: async_sessionmaker[AsyncSession],
) -> None:
    admin, manager, analyst = (_account(role) for role in ("admin", "manager", "analyst"))
    await identities.create_local_user(admin, bootstrap_admin=True)
    manager_id = await identities.create_local_user(manager)
    analyst_id = await identities.create_local_user(analyst)
    marker = "playground-content-marker-9d6a"
    payload = {"prompt_key": PROMPT_KEY, "prompt_version": 2, "message": f"Say OK. {marker}"}
    async with running_api(admin_settings) as api:
        client = api.client
        assert (await _login(client, admin)).status_code == 200
        for actor, bundle in ((manager_id, "prompt_manager"), (analyst_id, "support_analyst")):
            assert (
                await client.put(
                    f"{USERS}/{actor}/bundles", headers=_csrf(client), json={"bundles": [bundle]}
                )
            ).status_code == 200
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=api.app), base_url=ORIGIN
        ) as limited:
            assert (await _login(limited, analyst)).status_code == 200
            assert (await limited.get(CONFIG)).status_code == 200
            current = (await limited.get(CONFIG)).json()
            assert (
                await limited.post(
                    CONFIG,
                    headers=_csrf(limited),
                    json={
                        "settings": current["settings"],
                        "expected_version": 1,
                        "change_note": "Synthetic.",
                    },
                )
            ).status_code == 403
            assert (
                await limited.post(PLAYGROUND, headers=_csrf(limited), json=payload)
            ).status_code == 403

        assert (await _login(client, manager)).status_code == 200
        draft_text = "Synthetic draft instructions. Answer with a single word."
        draft = await client.post(
            VERSIONS, headers=_csrf(client), json={"system_prompt": draft_text}
        )
        assert draft.status_code == 201
        assert draft.json()["version"] == 2
        prompts_before = (await client.get(VERSIONS)).json()
        configs_before = (await client.get(f"{CONFIG}/versions")).json()
        assert (await client.post(PLAYGROUND, json=payload)).status_code == 403
        missing = await client.post(
            PLAYGROUND, headers=_csrf(client), json={**payload, "prompt_version": 100}
        )
        assert missing.status_code == 404
        assert missing.json()["error"]["code"] == "prompt_version_not_found"
        assert not any(
            span.name.startswith("chat ") for span in api.spans(missing.json()["error"]["trace_id"])
        )
        response = await client.post(PLAYGROUND, headers=_csrf(client), json=payload)
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        result = response.json()
        assert result["prompt"] == {"key": PROMPT_KEY, "version": 2}
        assert result["channel"] == "admin_playground"
        assert result["configuration"] == {
            "version": 1,
            "settings": configs_before[0]["settings"],
        }
        spans = api.spans(result["trace_id"])
        assert (span_named(spans, "prompt.resolve_version").attributes or {})[
            "aiops.prompt.version_id"
        ] == draft.json()["id"]
        for name in ("ai_engine.execute", f"chat {result['model']}"):
            attrs = span_named(spans, name).attributes or {}
            assert attrs["aiops.channel"] == "admin_playground"
            assert attrs["aiops.prompt.version"] == 2
            assert attrs["aiops.config.version"] == 1
        assert all(not set(CONTENT_ATTRIBUTES) & set(span.attributes or {}) for span in spans)
        assert all(value not in span_text(spans) for value in (marker, draft_text, result["reply"]))
        assert (await client.get(VERSIONS)).json() == prompts_before
        assert (await client.get(f"{CONFIG}/versions")).json() == configs_before
        assistant = await client.post(
            MESSAGES_URL, json={"message": "What is the hotel limit per night?"}
        )
        assert assistant.status_code == 200
        assert assistant.json()["prompt"]["version"] == 1
        assert (await _login(client, admin)).status_code == 200
        assert all(
            event["trace_id"] != result["trace_id"] for event in (await client.get(AUDIT)).json()
        )


async def test_config_concurrent_edits_and_audit_failure_leave_one_active_version(
    admin_settings: Settings,
    identities: IdentityService,
    seeded: async_sessionmaker[AsyncSession],
) -> None:
    admin = _account("configuration-admin")
    await identities.create_local_user(admin, bootstrap_admin=True)
    async with running_api(admin_settings) as api:
        client = api.client
        assert (await _login(client, admin)).status_code == 200
        current = (await client.get(CONFIG)).json()
        results = await asyncio.gather(
            *(
                client.post(
                    CONFIG,
                    headers=_csrf(client),
                    json={
                        "settings": {**current["settings"], "temperature": temperature},
                        "expected_version": 1,
                        "change_note": "Synthetic concurrent update.",
                    },
                )
                for temperature in (0.25, 0.5)
            )
        )
        assert sorted(response.status_code for response in results) == [201, 409]
        history = (await client.get(f"{CONFIG}/versions")).json()
        assert [(row["version"], row["is_active"]) for row in history] == [(2, True), (1, False)]
        async with seeded.begin() as session:
            await session.execute(
                text("""
                ALTER TABLE audit_events ADD CONSTRAINT test_reject_config_audit
                CHECK (action <> 'config.restored') NOT VALID
            """)
            )
        try:
            failed = await client.post(
                f"{CONFIG}/versions/1/restore",
                headers=_csrf(client),
                json={"expected_version": 2, "change_note": "Synthetic failed restore."},
            )
            assert failed.status_code == 500
            assert "test_reject_config_audit" not in failed.text
            assert (await client.get(f"{CONFIG}/versions")).json() == history
        finally:
            async with seeded.begin() as session:
                await session.execute(
                    text("ALTER TABLE audit_events DROP CONSTRAINT test_reject_config_audit")
                )
