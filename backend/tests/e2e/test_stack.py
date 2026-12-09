"""Requests through nginx to the API in Compose, verified against traces stored in Jaeger."""

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest

from app.core.http_boundary import MAX_REQUEST_BYTES
from tests.e2e.conftest import docker_compose, flatten_spans, wait_for_trace, write_evidence
from tests.support import CONTENT_ATTRIBUTES, MODEL

pytestmark = pytest.mark.e2e

MARKER = "e2e-marker-2b7f61"
MESSAGES_URL = "/api/v1/assistant/messages"
SERVER_SPAN = f"POST {MESSAGES_URL}"
CHAT_SPAN = f"chat {MODEL}"


def _one(spans: list[dict[str, Any]], name: str) -> dict[str, Any]:
    matches = [span for span in spans if span["name"] == name]
    assert len(matches) == 1, f"expected one {name!r} span, got {len(matches)}"
    return matches[0]


def _children(spans: list[dict[str, Any]], parent: dict[str, Any]) -> list[dict[str, Any]]:
    return [span for span in spans if span["parentSpanId"] == parent["spanId"]]


def test_assistant_request_produces_a_complete_genuine_trace(
    web: httpx.Client, jaeger: httpx.Client, evidence_dir: Path | None
) -> None:
    response = web.post(
        MESSAGES_URL,
        json={"message": f"What is the hotel limit per night? Reference {MARKER}."},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    trace = wait_for_trace(
        jaeger,
        body["trace_id"],
        {SERVER_SPAN, "ai_engine.execute", "prompt.resolve_active", CHAT_SPAN},
    )
    write_evidence(evidence_dir, "ac-s1-api-response.json", body)
    write_evidence(evidence_dir, "ac-s2-jaeger-trace.json", trace)
    spans = flatten_spans(trace)

    # AC-S1 (API level)
    assert body["prompt"]["key"] == "business-policy-assistant"
    assert isinstance(body["prompt"]["version"], int)
    assert body["prompt"]["version"] >= 1
    assert body["model"] == MODEL
    assert body["reply"].strip() != ""
    assert body["latency_ms"] > 0

    # AC-S2: one trace from aiops-hub-api with the expected parent-child structure
    assert {span["service"] for span in spans} == {"aiops-hub-api"}
    server = _one(spans, SERVER_SPAN)
    engine = _one(spans, "ai_engine.execute")
    resolve = _one(spans, "prompt.resolve_active")
    chat = _one(spans, CHAT_SPAN)
    assert server["kind"] == 2
    assert server["parentSpanId"] == ""
    assert engine["parentSpanId"] == server["spanId"]
    assert resolve["parentSpanId"] == engine["spanId"]
    assert any(c["attrs"].get("db.system") == "postgresql" for c in _children(spans, resolve))
    assert chat["kind"] == 3
    assert chat["parentSpanId"] == engine["spanId"]
    ollama_calls = [
        str(c["attrs"].get("http.url") or c["attrs"].get("url.full"))
        for c in _children(spans, chat)
        if c["kind"] == 3
    ]
    assert any(url.endswith(":11434/api/chat") for url in ollama_calls), ollama_calls

    # AC-S3: chat span attributes equal the API response
    assert chat["attrs"]["gen_ai.usage.input_tokens"] == body["usage"]["input_tokens"]
    assert chat["attrs"]["gen_ai.usage.output_tokens"] == body["usage"]["output_tokens"]
    assert chat["attrs"]["aiops.prompt.version"] == body["prompt"]["version"]
    assert chat["attrs"]["gen_ai.response.model"] == body["model"]

    # AC-S9: no message content anywhere in the stored trace
    stored = json.dumps(trace)
    for span in spans:
        assert not set(CONTENT_ATTRIBUTES) & set(span["attrs"])
        assert all(event["name"] != "exception" for event in span.get("events", []))
    assert MARKER not in stored
    assert body["reply"] not in stored


def test_readiness_through_nginx_reports_every_check_ok(web: httpx.Client) -> None:
    response = web.get("/api/v1/health/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"database": "ok", "ollama": "ok", "model": "ok", "active_prompt": "ok"},
    }


def test_untrusted_trace_parent_never_controls_the_application_reference(
    direct_api: httpx.Client, jaeger: httpx.Client, evidence_dir: Path | None
) -> None:
    foreign_id = "1" * 32
    observed: dict[str, str] = {}
    for flags in ("00", "01"):
        response = direct_api.post(
            MESSAGES_URL,
            headers={"traceparent": f"00-{foreign_id}-{'2' * 16}-{flags}"},
            json={"message": "Who handles IT support?"},
        )
        response.raise_for_status()
        reference = response.json()["trace_id"]
        assert reference != foreign_id
        assert reference not in observed.values()
        trace = wait_for_trace(jaeger, reference, {SERVER_SPAN, "ai_engine.execute", CHAT_SPAN})
        spans = flatten_spans(trace)
        server = _one(spans, SERVER_SPAN)
        assert server["parentSpanId"] == ""
        assert _one(spans, "ai_engine.execute")["parentSpanId"] == server["spanId"]
        observed[flags] = reference
    write_evidence(evidence_dir, "trusted-trace-references.json", observed)


def test_legal_multibyte_history_and_size_rejections(
    web: httpx.Client, direct_api: httpx.Client, jaeger: httpx.Client, evidence_dir: Path | None
) -> None:
    history_text = "\U0001f6a2" * 4000
    payload = {
        "message": "Who handles IT support?",
        "history": [
            {"role": "user" if i % 2 == 0 else "assistant", "content": history_text}
            for i in range(10)
        ],
    }
    data = json.dumps(payload, ensure_ascii=True).encode()
    assert 320 * 1024 < len(data) < MAX_REQUEST_BYTES
    headers = {"Content-Type": "application/json"}
    accepted = web.post(MESSAGES_URL, content=data, headers=headers)
    accepted.raise_for_status()
    reference = accepted.json()["trace_id"]
    trace = wait_for_trace(jaeger, reference, {"ai_engine.execute"})
    attributes = _one(flatten_spans(trace), "ai_engine.execute")["attrs"]
    assert attributes["aiops.request.history_messages"] == 10
    padding = f" {MARKER}".encode() + b" " * MAX_REQUEST_BYTES
    oversized = (data + padding)[: MAX_REQUEST_BYTES + 1]
    edge = web.post(MESSAGES_URL, content=oversized, headers=headers)
    application = direct_api.post(MESSAGES_URL, content=oversized, headers=headers)
    assert edge.status_code == application.status_code == 413
    assert edge.json()["error"]["code"] == "proxy_request_too_large"
    assert edge.json()["error"]["trace_id"] is None
    assert application.json()["error"]["code"] == "request_too_large"
    wait_for_trace(jaeger, application.json()["error"]["trace_id"], {SERVER_SPAN})
    assert MARKER not in edge.text
    assert MARKER not in application.text
    write_evidence(
        evidence_dir,
        "request-size-boundary.json",
        {
            "accepted_bytes": len(data),
            "accepted_reference": reference,
            "rejected_bytes": len(oversized),
            "proxy": edge.json(),
            "api": application.json(),
        },
    )


def test_markers_never_reach_responses_logs_or_stored_traces(
    web: httpx.Client, jaeger: httpx.Client
) -> None:
    started = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    rejected = [
        web.post(MESSAGES_URL, json={"message": "hi", f"field_{MARKER}": MARKER}),
        web.post(f"{MESSAGES_URL}?q={MARKER}", json={"message": "   "}),
        web.post(MESSAGES_URL, json={"message": f"{MARKER} " + "x" * 2000}),
        web.post(
            MESSAGES_URL, json={"message": "hi", "history": [{"role": "system", "content": MARKER}]}
        ),
    ]

    for response in rejected:
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "validation_error"
        assert MARKER not in response.text
        trace = wait_for_trace(jaeger, response.json()["error"]["trace_id"], {SERVER_SPAN})
        assert MARKER not in json.dumps(trace)

    missing = web.get(f"/api/v1/missing/{MARKER}?q={MARKER}")
    assert missing.status_code == 404
    trace = wait_for_trace(jaeger, missing.json()["error"]["trace_id"], {"GET"})
    assert MARKER not in json.dumps(trace)
    # A URI rejected by nginx itself must not leak via nginx's diagnostic log either.
    oversized = web.get(f"/{MARKER}/" + "x" * 9000)
    assert oversized.status_code == 414
    access = docker_compose("logs", "--no-color", "--since", started, "web")
    for status in (422, 404, 414):
        assert re.search(rf"T\S+ {status} \d+ \d+\.\d+$", access, flags=re.MULTILINE)
    logs = docker_compose("logs", "--no-color", "--since", started, "api", "web")
    assert MARKER not in logs


def test_published_ports_bind_to_loopback_and_containers_run_as_non_root() -> None:
    raw = docker_compose("ps", "--format", "json").strip()
    containers = (
        json.loads(raw) if raw.startswith("[") else [json.loads(line) for line in raw.splitlines()]
    )
    running = {c["Service"]: c for c in containers if c["State"] == "running"}
    assert {"postgres", "jaeger", "api", "web"} <= set(running)

    published = [
        (c["Service"], p["URL"], p["TargetPort"], p["PublishedPort"])
        for c in containers
        for p in c.get("Publishers") or []
        if p.get("PublishedPort")
    ]
    assert published, "no published ports found"
    assert all(url == "127.0.0.1" for _, url, _, _ in published), published
    assert {(service, target) for service, _, target, _ in published} == {
        ("postgres", 5432),
        ("jaeger", 4318),
        ("jaeger", 16686),
        ("api", 8000),
        ("web", 8080),
    }
    assert len({port for _, _, _, port in published}) == 5

    for service in ("api", "web"):
        uid = docker_compose("exec", "-T", service, "id", "-u").strip()
        assert uid.isdigit()
        assert uid != "0", f"{service} runs as root"


def test_nginx_serves_the_ui_with_security_headers(web: httpx.Client) -> None:
    response = web.get("/")

    assert response.status_code == 200
    assert '<div id="root">' in response.text
    csp = response.headers["content-security-policy"]
    assert "default-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert "nginx/" not in response.headers.get("server", "")
