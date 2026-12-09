"""Trace Explorer against real Jaeger, PostgreSQL and Ollama.

The in-process API keeps its production OTLP exporter, so every trace read back here is genuine
telemetry of real requests. A dedicated service name keeps these traces apart from the stack's.
"""

import asyncio
import json
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.modules.iam.http import CSRF_COOKIE, CSRF_HEADER
from app.modules.iam.permissions import Bundle
from app.modules.iam.schemas import CreateLocalUser
from app.modules.iam.service import IdentityService
from app.modules.trace_query.client import (
    JaegerQueryClient,
    TraceSearch,
    TraceStoreContractError,
)
from tests.integration.harness import (
    MESSAGES_URL,
    archive_active_version,
    exporting_api,
    running_api,
)
from tests.support import CONTENT_ATTRIBUTES, PROMPT_KEY

pytestmark = pytest.mark.integration
SERVICE = "aiops-hub-api-integration"
ORIGIN = "http://testserver"
TRACES = "/api/v1/admin/traces"
PLAYGROUND = "/api/v1/admin/playground"
MARKER = "trace-explorer-marker-51c9"


@pytest.fixture
def exported_settings(settings: Settings) -> Settings:
    return settings.model_copy(
        update={"auth_allowed_origins": [ORIGIN], "otel_service_name": SERVICE}
    )


def _account(role: str) -> CreateLocalUser:
    return CreateLocalUser(
        username=f"{role}-{uuid4().hex[:8]}",
        display_name=f"Synthetic {role}",
        password=SecretStr(secrets.token_urlsafe(24)),
    )


async def _login(client: httpx.AsyncClient, account: CreateLocalUser) -> None:
    response = await client.post(
        "/api/v1/auth/login",
        headers={"Origin": ORIGIN},
        json={"username": account.username, "password": account.password.get_secret_value()},
    )
    assert response.status_code == 200


def _csrf(client: httpx.AsyncClient) -> dict[str, str]:
    return {"Origin": ORIGIN, CSRF_HEADER: client.cookies[CSRF_COOKIE]}


async def _complete_trace(client: httpx.AsyncClient, trace_id: str) -> dict[str, Any]:
    """Poll until Jaeger has indexed every span of the trace; export is asynchronous."""
    deadline = asyncio.get_running_loop().time() + 30
    while True:
        response = await client.get(f"{TRACES}/{trace_id}")
        if response.status_code == 200 and response.json()["summary"]["complete"]:
            body: dict[str, Any] = response.json()
            return body
        assert response.status_code in {200, 404}, response.text
        if asyncio.get_running_loop().time() > deadline:
            raise AssertionError(f"trace {trace_id} incomplete: HTTP {response.status_code}")
        await asyncio.sleep(0.5)


async def _search(client: httpx.AsyncClient, **params: Any) -> set[str]:
    response = await client.get(TRACES, params=params)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["limited"] is False
    return {item["trace_id"] for item in body["items"]}


async def test_jaeger_query_contract_matches_the_client(settings: Settings) -> None:
    now = datetime.now(UTC)
    window = {
        "query.startTimeMin": (now - timedelta(minutes=5)).isoformat().replace("+00:00", "Z"),
        "query.startTimeMax": now.isoformat().replace("+00:00", "Z"),
    }
    async with httpx.AsyncClient(
        base_url=settings.jaeger_query_url_str, trust_env=False, timeout=10
    ) as http:
        client = JaegerQueryClient(http)
        empty = await client.find_traces(
            TraceSearch(
                service=f"aiops-hub-unused-{uuid4().hex[:8]}",
                operation="ai_engine.execute",
                start=now - timedelta(minutes=5),
                end=now,
                depth=5,
            )
        )
        unknown = await client.get_trace(uuid4().hex)
        without_service = await http.get("/api/v3/traces", params=window)
        without_window = await http.get("/api/v3/traces", params={"query.serviceName": SERVICE})
        with pytest.raises(TraceStoreContractError):
            await client.find_traces(
                TraceSearch(SERVICE, "ai_engine.execute", now - timedelta(minutes=5), now, 10_001)
            )

    assert empty.resource_spans == []
    assert unknown is None
    assert without_service.status_code == 501
    assert without_window.status_code == 400


async def test_trace_explorer_finds_and_explains_genuine_executions(
    exported_settings: Settings,
    identities: IdentityService,
    seeded: async_sessionmaker[AsyncSession],
) -> None:
    admin, analyst, auditor = _account("admin"), _account("analyst"), _account("auditor")
    admin_id = await identities.create_local_user(admin, bootstrap_admin=True)
    analyst_id = await identities.create_local_user(analyst)
    auditor_id = await identities.create_local_user(auditor)
    await identities.assign_bundles(analyst_id, {Bundle.SUPPORT_ANALYST}, admin_id)
    await identities.assign_bundles(auditor_id, {Bundle.AUDITOR}, admin_id)
    started = datetime.now(UTC) - timedelta(seconds=1)
    question = f"My laptop will not join the office Wi-Fi. {MARKER}"

    async with exporting_api(exported_settings) as api:
        client = api.client
        employee = await client.post(MESSAGES_URL, json={"message": question})
        assert employee.status_code == 200
        await _login(client, admin)
        current = await client.get("/api/v1/admin/runtime-config")
        current.raise_for_status()
        revision_id = current.json()["id"]
        run = {"prompt_key": PROMPT_KEY, "prompt_version": 1, "message": f"Say OK. {MARKER}"}
        playground = await client.post(PLAYGROUND, headers=_csrf(client), json=run)
        assert playground.status_code == 200
        missing = await client.post(
            PLAYGROUND, headers=_csrf(client), json={**run, "prompt_version": 100}
        )
        assert missing.json()["error"]["code"] == "prompt_version_not_found"
        await archive_active_version(seeded)
        unconfigured = await client.post(MESSAGES_URL, json={"message": f"Portal sign-in {MARKER}"})
        assert unconfigured.json()["error"]["code"] == "prompt_not_configured"
        ended = datetime.now(UTC) + timedelta(seconds=1)
        api.flush()
        ids = {
            "employee": employee.json()["trace_id"],
            "playground": playground.json()["trace_id"],
            "missing": missing.json()["error"]["trace_id"],
            "unconfigured": unconfigured.json()["error"]["trace_id"],
        }

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=api.app), base_url=ORIGIN
        ) as other:
            await _login(other, auditor)
            assert (await other.get(TRACES)).status_code == 403
            assert (await other.get(f"{TRACES}/{ids['employee']}")).status_code == 403

        await _login(client, analyst)
        detail = await _complete_trace(client, ids["employee"])
        failed_playground = await _complete_trace(client, ids["missing"])
        not_configured = await _complete_trace(client, ids["unconfigured"])
        playground_detail = await _complete_trace(client, ids["playground"])

        window = {
            "start": started.isoformat(),
            "end": ended.isoformat(),
            "limit": 50,
        }
        everything = await _search(client, **window)
        failed = await _search(client, **window, outcome="failed")
        succeeded = await _search(client, **window, outcome="succeeded")
        from_playground = await _search(client, **window, source="admin_playground")
        from_employees = await _search(client, **window, source="employee_assistant")
        by_prompt = await _search(client, **window, prompt_key=PROMPT_KEY, prompt_version=1)
        by_config = await _search(client, **window, config_version=1)
        threshold = int(detail["summary"]["duration_ms"])
        at_least = await _search(client, **window, min_duration_ms=threshold)
        below = await _search(client, **window, max_duration_ms=max(threshold - 1, 0))
        unknown = await client.get(f"{TRACES}/{uuid4().hex}")
        too_wide = await client.get(
            TRACES,
            params={"start": (ended - timedelta(days=8)).isoformat(), "end": ended.isoformat()},
        )

    summary = detail["summary"]
    assert summary["source"] == "employee_assistant"
    assert summary["outcome"] == "succeeded"
    assert summary["http_status"] == 200
    assert summary["prompt"]["key"] == PROMPT_KEY
    assert summary["prompt"]["version"] == 1
    assert summary["configuration_version"] == 1
    assert summary["model"] == employee.json()["model"]
    execution = detail["execution"]
    assert execution["configuration"] == {
        **playground.json()["configuration"]["settings"],
        "version": playground.json()["configuration"]["version"],
        "version_id": revision_id,
    }
    assert execution["response"]["input_tokens"] == employee.json()["usage"]["input_tokens"]
    assert execution["response"]["output_tokens"] == employee.json()["usage"]["output_tokens"]
    assert execution["response"]["finish_reason"] == employee.json()["finish_reason"]
    assert execution["timings"]["model_call_ms"] <= execution["timings"]["total_ms"]
    categories = {span["category"] for span in detail["spans"]}
    assert {"http_request", "execution", "prompt_lookup", "model_call"} <= categories
    assert {"model_check", "model_generation", "database"} <= categories
    assert "bottleneck" in {finding["kind"] for finding in detail["findings"]}
    assert detail["service"]["name"] == SERVICE

    assert playground_detail["summary"]["source"] == "admin_playground"
    assert failed_playground["summary"]["source"] == "admin_playground"
    assert failed_playground["summary"]["error_code"] == "prompt_version_not_found"
    assert failed_playground["summary"]["http_status"] == 404
    assert failed_playground["findings"][0]["kind"] == "failure"
    assert not_configured["summary"]["error_code"] == "prompt_not_configured"
    assert not_configured["summary"]["source"] == "employee_assistant"

    exported = json.dumps([detail, playground_detail, failed_playground, not_configured])
    for forbidden in (MARKER, employee.json()["reply"], *CONTENT_ATTRIBUTES, "db.statement"):
        assert forbidden not in exported

    assert everything == set(ids.values())
    assert failed == {ids["missing"], ids["unconfigured"]}
    assert succeeded == {ids["employee"], ids["playground"]}
    assert from_playground == {ids["playground"], ids["missing"]}
    assert from_employees == {ids["employee"], ids["unconfigured"]}
    assert by_prompt == {ids["employee"], ids["playground"]}
    assert by_config == {ids["employee"], ids["playground"]}
    assert ids["employee"] in at_least
    assert ids["employee"] not in below
    assert unknown.status_code == 404
    assert unknown.json()["error"]["code"] == "trace_not_found"
    assert too_wide.status_code == 422


async def test_unreachable_trace_store_shows_no_trace_data(
    exported_settings: Settings,
    identities: IdentityService,
    seeded: async_sessionmaker[AsyncSession],
) -> None:
    unreachable = exported_settings.model_copy(update={"jaeger_query_url": "http://127.0.0.1:9"})
    admin = _account("admin")
    await identities.create_local_user(admin, bootstrap_admin=True)

    async with running_api(unreachable) as api:
        await _login(api.client, admin)
        search = await api.client.get(TRACES)
        detail = await api.client.get(f"{TRACES}/{uuid4().hex}")

    for response in (search, detail):
        assert response.status_code == 503
        error = response.json()["error"]
        assert error["code"] == "trace_store_unavailable"
        assert len(error["trace_id"]) == 32
        assert set(response.json()) == {"error"}


async def test_live_assistant_rate_limit_is_a_genuine_http_only_failure(
    exported_settings: Settings,
    identities: IdentityService,
    seeded: async_sessionmaker[AsyncSession],
) -> None:
    settings = exported_settings.model_copy(update={"assistant_starts_per_minute": 1})
    admin = _account("admin")
    await identities.create_local_user(admin, bootstrap_admin=True)
    async with exporting_api(settings) as api:
        client = api.client
        await _login(client, admin)
        assert (await client.post(MESSAGES_URL, json={"message": ""})).status_code == 422
        sent = await client.post(MESSAGES_URL, json={"message": "Where can I ask IT for help?"})
        assert sent.status_code == 200
        denied = await client.post(MESSAGES_URL, json={"message": MARKER})
        assert denied.status_code == 429
        assert 1 <= int(denied.headers["retry-after"]) <= 60
        error = denied.json()["error"]
        assert error["code"] == "assistant_rate_limited"
        api.flush()
        stored = await _complete_trace(client, error["trace_id"])
    assert stored["summary"]["outcome"] == "failed"
    assert stored["summary"]["http_status"] == 429
    assert stored["execution"] is None
    assert not any(span["category"] == "model_call" for span in stored["spans"])
    assert MARKER not in json.dumps(stored)
