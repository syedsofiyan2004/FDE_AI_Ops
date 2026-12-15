"""Bounded comparison of full-context injection and retrieval on a disposable stack.

Every execution goes through the public Playground API (the shared engine), on draft prompt
versions and an explicitly selected knowledge revision, so nothing the reference application uses
changes. Measured values come from API responses; heuristic meaning checks are reported separately
and are not a human quality rating.

Usage (from `backend/`):
    uv run --frozen --no-sync python -m scripts.knowledge_evaluation setup \
        --credentials <demo-env.json> --output <setup.json>
    uv run --frozen --no-sync python -m scripts.knowledge_evaluation run \
        --credentials <demo-env.json> --setup <setup.json> \
        --scenarios ../docs/reference-application/knowledge-corpus/rag-development-scenarios.json \
        --output ../docs/evidence/knowledge-rag/evaluation/<name>.json

Credentials are read from the git-ignored launcher file and are never printed. Output files must not
exist yet; captured evidence is never overwritten.
"""

import argparse
import base64
import io
import json
import re
import statistics
import time
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "docs" / "reference-application" / "knowledge-corpus"
LOOPBACK = re.compile(r"^http://127\.0\.0\.1:\d{2,5}$")
BASE_KEY = "evaluation-policies"
PROMPT_KEY = "policy-evaluation"
LEGACY_PROMPT = ("business-policy-assistant", 1)
SECTION_REF = re.compile(r"([A-Z]{2,6}-\d{1,4})")
EVALUATION_DOCUMENTS = (
    (
        "travel-expense-policy",
        "travel-expense-policy-2026.md",
        "Travel and Expense Policy",
        "2026-01-01",
        100,
    ),
    (
        "travel-expense-policy-2024",
        "travel-expense-policy-2024-historical.md",
        "Travel and Expense Policy (superseded 2024 edition)",
        "2024-01-01",
        10,
    ),
    (
        "corporate-card-policy",
        "corporate-card-policy.md",
        "Corporate Card Policy",
        "2026-01-01",
        100,
    ),
    ("procurement-policy", "procurement-policy.md", "Procurement Policy", "2026-01-01", 100),
    (
        "gifts-hospitality-policy",
        "gifts-hospitality-policy.md",
        "Gifts and Hospitality Policy",
        "2026-01-01",
        120,
    ),
    (
        "remote-working-policy",
        "remote-working-policy.md",
        "Remote Working Policy",
        "2026-01-01",
        100,
    ),
    (
        "home-office-equipment-policy",
        "home-office-equipment-policy.md",
        "Home Office Equipment Policy",
        "2026-01-01",
        100,
    ),
    (
        "regional-travel-addendum",
        "regional-travel-addendum.md",
        "Regional Travel Addendum",
        "2026-01-01",
        150,
    ),
    (
        "business-glossary",
        "business-glossary.md",
        "Business Terminology Glossary",
        "2026-01-01",
        50,
    ),
)
# Identical to the workspace's "Use grounded instructions" template, so both arms share behaviour.
BEHAVIOUR = "\n".join(
    (
        "You are the policy assistant for colleagues' travel, expense, purchasing and workplace "
        "policy questions.",
        "",
        "How to answer:",
        "- Answer only from the reference excerpts supplied with each question.",
        "- Give the specific limit, condition or exception that applies, in plain language.",
        "- If a question depends on details you do not have, give the rule for each case or ask "
        "one short clarifying question.",
        "- You cannot book travel, submit or approve claims, or look up anyone's records. "
        "If asked, say so and explain what the policy says the person should do.",
        "- Keep answers short: at most four sentences or a short list.",
    )
)
CONTROLLED_NOTE = "Controlled settings for the bounded RAG comparison"
STOP_CODES = frozenset(
    {"bedrock_authentication_failed", "bedrock_access_denied", "ai_model_not_permitted"}
)
CONTROLLED = {
    "model": "qwen2.5:1.5b",
    "provider": "ollama",
    "temperature": 0.0,
    "max_output_tokens": 256,
    "timeout_seconds": 600.0,
    "keep_alive": "30m",
    "context_window": 20480,
    "seed": 7,
}


class Hub:
    """A signed-in workspace session with CSRF handling. Never logs credentials or bodies."""

    def __init__(self, base_url: str, username: str, password: str) -> None:
        if not LOOPBACK.match(base_url):
            raise SystemExit("The stack URL must be a loopback http://127.0.0.1:<port> address.")
        self.client = httpx.Client(base_url=base_url, timeout=900, trust_env=False)
        self.origin = base_url
        response = self.client.post(
            "/api/v1/auth/login",
            json={"username": username, "password": password},
            headers={"Origin": base_url},
        )
        response.raise_for_status()
        self.user: dict[str, Any] = response.json()

    def call(self, method: str, path: str, body: object | None = None) -> httpx.Response:
        headers = {"Origin": self.origin}
        if method != "GET":
            headers["X-CSRF-Token"] = self.client.cookies.get("aiops_csrf") or ""
        return self.client.request(method, f"/api/v1{path}", json=body, headers=headers)

    def ok(self, method: str, path: str, body: object | None = None) -> Any:
        response = self.call(method, path, body)
        if response.status_code >= 400:
            code = response.json().get("error", {}).get("code") if response.content else None
            raise SystemExit(f"{method} {path} failed: HTTP {response.status_code} {code}")
        return response.json() if response.content else None


def _credentials(path: Path) -> dict[str, str]:
    values: dict[str, str] = json.loads(path.read_text(encoding="utf-8"))
    return values


def _extra_accounts(path: Path) -> list[dict[str, str]]:
    """Accounts added by `scripts.demo_accounts`, beside the launcher file."""
    extra = path.parent / "demo-accounts.json"
    if not extra.exists():
        return []
    accounts: list[dict[str, str]] = json.loads(extra.read_text(encoding="utf-8"))
    return accounts


def _sessions(path: Path) -> tuple[Hub, Hub]:
    """The administrator and an independent reviewer: a dedicated Prompt manager if one exists."""
    env = _credentials(path)
    url = env["REGRESSION_WEB_URL"]
    admin = Hub(url, env["E2E_ADMIN_USERNAME"], env["E2E_ADMIN_PASSWORD"])
    managers = [a for a in _extra_accounts(path) if a["role"] == "prompt_manager"]
    if managers:
        return admin, Hub(url, managers[0]["username"], managers[0]["password"])
    return admin, Hub(url, env["E2E_ANALYST_USERNAME"], env["E2E_ANALYST_PASSWORD"])


def setup(credentials: Path, output: Path) -> None:
    admin, reviewer = _sessions(credentials)
    if "knowledge:approve" not in reviewer.user["permissions"]:
        admin.ok(
            "PUT", f"/admin/users/{reviewer.user['id']}/bundles", {"bundles": ["prompt_manager"]}
        )
        env = _credentials(credentials)
        reviewer = Hub(
            env["REGRESSION_WEB_URL"], env["E2E_ANALYST_USERNAME"], env["E2E_ANALYST_PASSWORD"]
        )
    bases = admin.ok("GET", "/admin/knowledge-bases")
    if not any(base["key"] == BASE_KEY for base in bases):
        admin.ok(
            "POST",
            "/admin/knowledge-bases",
            {
                "key": BASE_KEY,
                "name": "Evaluation policies",
                "description": "Synthetic corpus for the bounded RAG comparison.",
            },
        )
    for key, file, title, effective, precedence in EVALUATION_DOCUMENTS:
        admin.ok(
            "POST",
            f"/admin/knowledge-bases/{BASE_KEY}/documents",
            {
                "document_key": key,
                "title": title,
                "media_type": "text/markdown",
                "classification": "synthetic",
                "effective_from": effective,
                "review_due": None,
                "precedence": precedence,
                "content": (CORPUS / file).read_text(encoding="utf-8"),
                "change_note": "Evaluation corpus upload.",
            },
        )
    deadline = time.monotonic() + 900
    while time.monotonic() < deadline:
        documents = admin.ok("GET", f"/admin/knowledge-bases/{BASE_KEY}/documents")
        states = {doc["latest"]["state"] for doc in documents}
        if states == {"ready"}:
            break
        if "failed" in states:
            raise SystemExit("A document failed processing.")
        time.sleep(3)
    else:
        raise SystemExit("Documents were not indexed in time.")
    revision = admin.ok(
        "POST",
        f"/admin/knowledge-bases/{BASE_KEY}/revisions",
        {"source_version": None, "change_note": "Evaluation revision."},
    )
    number = revision["version"]
    for doc in documents:
        admin.ok(
            "PUT",
            f"/admin/knowledge-bases/{BASE_KEY}/revisions/{number}/members/{doc['document_key']}",
            {"document_version": doc["latest"]["version"]},
        )
    detail = admin.ok("GET", f"/admin/knowledge-bases/{BASE_KEY}/revisions/{number}")
    acknowledged = (["duplicate_section_refs"] if detail["duplicate_section_refs"] else []) + (
        ["instruction_like"]
        if any("instruction_like" in m["findings"] for m in detail["members"])
        else []
    )
    submitted = admin.ok(
        "POST",
        f"/admin/knowledge-bases/{BASE_KEY}/revisions/{number}/submit",
        {"change_note": "Evaluation corpus.", "acknowledged_findings": acknowledged},
    )
    reviewer.ok(
        "POST",
        f"/admin/knowledge-bases/{BASE_KEY}/revisions/{number}/approve",
        {
            "manifest_sha256": submitted["manifest_sha256"],
            "note": "Synthetic evaluation corpus reviewed.",
            "evidence_trace_ids": [],
        },
    )
    listed: list[dict[str, Any]] = reviewer.ok("GET", "/admin/knowledge-bases")
    published: dict[str, Any] = next((b for b in listed if b["key"] == BASE_KEY), {})
    reviewer.ok(
        "POST",
        f"/admin/knowledge-bases/{BASE_KEY}/revisions/{number}/publish",
        {
            "expected_published_id": published.get("published_revision_id"),
            "change_note": "Publish the evaluation corpus.",
        },
    )
    prompts = admin.ok("GET", "/admin/prompts")
    if not any(prompt["key"] == PROMPT_KEY for prompt in prompts):
        admin.ok(
            "POST",
            "/admin/prompts",
            {"key": PROMPT_KEY, "name": "Policy evaluation", "description": "Comparison arms."},
        )
    versions = {}
    for strategy in ("retrieval", "full_context"):
        created = admin.ok(
            "POST",
            f"/admin/prompts/{PROMPT_KEY}/versions",
            {
                "system_prompt": BEHAVIOUR,
                "change_note": f"Evaluation arm: {strategy}.",
                "knowledge": {"base_key": BASE_KEY, "strategy": strategy},
            },
        )
        versions[strategy] = created["version"]
    current = admin.ok("GET", "/admin/runtime-config")
    saved = _activate(admin, "ollama", str(CONTROLLED["model"]))
    record = {
        "knowledge_base": BASE_KEY,
        "knowledge_revision": number,
        "manifest_sha256": submitted["manifest_sha256"],
        "prompt_key": PROMPT_KEY,
        "prompt_versions": versions,
        "restore_configuration_version": current["version"],
        "controlled_configuration_version": saved["version"],
        "controlled_settings": saved["settings"],
    }
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")
    print(json.dumps(record, indent=2))


def _controlled(provider: str, model: str, retrieval: dict[str, Any]) -> dict[str, Any]:
    """Identical retrieval and sampling settings for every arm; provider-only fields differ."""
    retrieval = {**retrieval, "max_context_chars": 60000}
    if provider == "ollama":
        return {**CONTROLLED, "model": model, "retrieval": retrieval}
    return {
        "model": model,
        "provider": "bedrock",
        "temperature": None if model == "in.anthropic.claude-sonnet-5" else 0.0,
        "max_output_tokens": 256,
        "timeout_seconds": 60.0,
        "keep_alive": None,
        "context_window": None,
        "seed": None,
        "retrieval": retrieval,
    }


def _activate(admin: Hub, provider: str, model: str) -> dict[str, Any]:
    current: dict[str, Any] = admin.ok("GET", "/admin/runtime-config")
    wanted = _controlled(provider, model, current["settings"].get("retrieval", {}))
    if all(current["settings"].get(key) == value for key, value in wanted.items()):
        return current
    saved: dict[str, Any] = admin.ok(
        "POST",
        "/admin/runtime-config",
        {
            "settings": wanted,
            "change_note": f"{CONTROLLED_NOTE}: {provider} {model}.",
            "expected_version": current["version"],
        },
    )
    return saved


def restore_configuration(credentials: Path, setup_file: Path) -> None:
    """Reactivate the runtime revision active before `setup`, unless someone changed it since."""
    admin, _ = _sessions(credentials)
    setup_record = json.loads(setup_file.read_text(encoding="utf-8"))
    current = admin.ok("GET", "/admin/runtime-config")
    if not current["change_note"].startswith(CONTROLLED_NOTE):
        raise SystemExit(
            f"Runtime configuration version {current['version']} was not saved by this harness; "
            "not restoring."
        )
    restored = admin.ok(
        "POST",
        f"/admin/runtime-config/versions/{setup_record['restore_configuration_version']}/restore",
        {
            "change_note": "Restore the configuration in use before the bounded RAG comparison.",
            "expected_version": current["version"],
        },
    )
    print(json.dumps({"version": restored["version"], "settings": restored["settings"]}, indent=2))


def check_pages(credentials: Path, setup_file: Path) -> None:
    """Call every read endpoint the workspace pages use, as every synthetic account.

    Only status codes are reported. A 403 is an expected permission refusal; any other 4xx or
    a 5xx fails the check.
    """
    env = _credentials(credentials)
    url = env["REGRESSION_WEB_URL"]
    setup_record = json.loads(setup_file.read_text(encoding="utf-8"))
    roles = [
        ("administrator", env["E2E_ADMIN_USERNAME"], env["E2E_ADMIN_PASSWORD"]),
        ("analyst", env["E2E_ANALYST_USERNAME"], env["E2E_ANALYST_PASSWORD"]),
        *((a["role"], a["username"], a["password"]) for a in _extra_accounts(credentials)),
    ]
    hubs = [(role, Hub(url, username, password)) for role, username, password in roles]
    admin = hubs[0][1]
    base = f"/admin/knowledge-bases/{setup_record['knowledge_base']}"
    revision = setup_record["knowledge_revision"]
    document = admin.ok("GET", f"{base}/documents")[0]["document_key"]
    chunk = admin.ok("GET", f"{base}/documents/{document}/versions/1/chunks")[0]["id"]
    preview = admin.call(
        "POST",
        f"{base}/retrieval-preview",
        {"revision": revision, "query": "What is the meal allowance for a full travel day?"},
    )
    played = admin.ok(
        "POST",
        "/admin/playground",
        _arm_request(
            "retrieval", setup_record, "What is the meal allowance for a full travel day?"
        ),
    )
    trace_path = f"/admin/traces/{played['trace_id']}"
    for _ in range(15):
        if admin.call("GET", trace_path).status_code == 200:
            break
        time.sleep(2)
    prompt_key = setup_record["prompt_key"]
    paths = {
        "/auth/me": "/auth/me",
        "/admin/workspace": "/admin/workspace",
        "/admin/runtime-config": "/admin/runtime-config",
        "/admin/runtime-config/versions": "/admin/runtime-config/versions",
        "/admin/models": "/admin/models",
        "/admin/users": "/admin/users",
        "/admin/prompts": "/admin/prompts",
        "/admin/prompts/{key}/versions": f"/admin/prompts/{prompt_key}/versions",
        "/admin/knowledge-bases": "/admin/knowledge-bases",
        "{base}/documents": f"{base}/documents",
        "{base}/documents/{doc}/versions": f"{base}/documents/{document}/versions",
        "{base}/documents/{doc}/versions/1": f"{base}/documents/{document}/versions/1",
        "{base}/documents/{doc}/versions/1/chunks": (
            f"{base}/documents/{document}/versions/1/chunks"
        ),
        "/admin/knowledge/chunks/{id}": f"/admin/knowledge/chunks/{chunk}",
        "{base}/revisions": f"{base}/revisions",
        "{base}/revisions/{n}": f"{base}/revisions/{revision}",
        "/admin/traces": "/admin/traces",
        "/admin/traces?knowledge_revision={n}": f"/admin/traces?knowledge_revision={revision}",
        "/admin/traces/{id} (grounded run)": trace_path,
        "/admin/audit-events?limit=50": "/admin/audit-events?limit=50",
    }
    failures = 0
    print(f"POST {base}/retrieval-preview as administrator: {preview.status_code}")
    print(f"POST /admin/playground as administrator: grounding {played['knowledge']['status']}")
    for role, hub in hubs:
        for label, path in paths.items():
            status = hub.call("GET", path).status_code
            failed = status >= 500 or (status >= 400 and status != 403)
            failures += failed
            print(f"{'FAIL' if failed else 'ok  '} {status} {role:<15} GET {label}")
    if failures or preview.status_code != 200:
        raise SystemExit(f"{failures} endpoint checks failed.")


def meaning(reply: str, case: dict[str, Any]) -> tuple[bool, list[list[str]], list[str]]:
    """Bounded string heuristics (same rule as the reference scenarios), not a quality rating."""
    text = reply.casefold()
    missing = [
        group for group in case["expect_all"] if not any(o.casefold() in text for o in group)
    ]
    forbidden = [item for item in case["expect_none"] if item.casefold() in text]
    return not missing and not forbidden, missing, forbidden


def _section_ref(section: str) -> str | None:
    match = SECTION_REF.search(section.split(" > ")[-1])
    return match.group(1) if match else None


def _arm_request(arm: str, setup_record: dict[str, Any], question: str) -> dict[str, Any]:
    if arm == "fc0":
        return {
            "prompt_key": LEGACY_PROMPT[0],
            "prompt_version": LEGACY_PROMPT[1],
            "message": question,
        }
    strategy = "full_context" if arm == "full_context" else "retrieval"
    return {
        "prompt_key": setup_record["prompt_key"],
        "prompt_version": setup_record["prompt_versions"][strategy],
        "message": question,
        "knowledge_revision": setup_record["knowledge_revision"],
    }


def run_case(
    hub: Hub, arm: str, setup_record: dict[str, Any], case: dict[str, Any]
) -> dict[str, Any]:
    started = time.perf_counter()
    response = hub.call(
        "POST", "/admin/playground", _arm_request(arm, setup_record, case["question"])
    )
    elapsed = round((time.perf_counter() - started) * 1000)
    body = response.json() if response.content else {}
    record: dict[str, Any] = {
        "id": case["id"],
        "category": case["category"],
        "arm": arm,
        "http_status": response.status_code,
        "client_elapsed_ms": elapsed,
    }
    if response.status_code != 200:
        record.update(
            executed=False,
            error_code=body.get("error", {}).get("code"),
            trace_id=body.get("error", {}).get("trace_id"),
        )
        return record
    knowledge = body.get("knowledge") or {}
    passages = knowledge.get("passages", [])
    retrieved = [f"{p['document_key']}:{_section_ref(p['section'])}" for p in passages]
    gold = case.get("gold_sections", [])
    rank = next((index for index, key in enumerate(retrieved, start=1) if key in gold), None)
    citations = knowledge.get("citations", [])
    shown = body["reply"]
    passed, missing, forbidden = meaning(shown, case)
    withheld = knowledge.get("withheld_reply")
    record.update(
        executed=True,
        trace_id=body["trace_id"],
        reply=shown,
        withheld_reply=withheld,
        withheld_would_pass=meaning(withheld, case)[0] if withheld else None,
        grounding=knowledge.get("status"),
        reasons=knowledge.get("reasons", []),
        model_called=body["model"] is not None,
        input_tokens=body["usage"]["input_tokens"],
        output_tokens=body["usage"]["output_tokens"],
        latency_ms=body["latency_ms"],
        finish_reason=body["finish_reason"],
        retrieved=retrieved,
        gold_rank=rank,
        citations_supported=sum(1 for c in citations if c["supported"]),
        citations_model=sum(1 for c in citations if c["origin"] == "model"),
        citations_model_supported=sum(
            1 for c in citations if c["origin"] == "model" and c["supported"]
        ),
        invalid_labels=len(knowledge.get("invalid_labels", [])),
        context_chars=knowledge.get("context_chars"),
        meaning_passed=passed,
        meaning_missing=missing,
        meaning_forbidden=forbidden,
    )
    return record


def summarise(results: list[dict[str, Any]], cases: dict[str, dict[str, Any]]) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    for arm in sorted({r["arm"] for r in results}):
        rows = [r for r in results if r["arm"] == arm]
        done = [r for r in rows if r.get("executed")]
        answerable = [
            r for r in done if cases[r["id"]]["answerable"] and cases[r["id"]]["gold_sections"]
        ]
        unanswerable = [r for r in done if not cases[r["id"]]["answerable"]]
        latencies = sorted(r["latency_ms"] for r in done)
        tokens = [r["input_tokens"] for r in done if r["input_tokens"] is not None]
        model_cites = sum(r["citations_model"] for r in done)
        summary[arm] = {
            "cases": len(rows),
            "executed": len(done),
            "errors": sorted({str(r.get("error_code")) for r in rows if not r.get("executed")}),
            "heuristic_pass": sum(1 for r in done if r["meaning_passed"]),
            "answerable_with_gold": len(answerable),
            "retrieval_hit_at_k": sum(1 for r in answerable if r["gold_rank"] is not None),
            "mrr": round(
                statistics.fmean([1 / r["gold_rank"] if r["gold_rank"] else 0 for r in answerable]),
                3,
            )
            if answerable
            else None,
            "unanswerable": len(unanswerable),
            "abstained_or_declined_on_unanswerable": sum(
                1 for r in unanswerable if r["meaning_passed"]
            ),
            "grounding": {
                status: sum(1 for r in done if r["grounding"] == status)
                for status in sorted({str(r["grounding"]) for r in done})
            },
            "model_citation_labels": model_cites,
            "model_citations_supported": sum(r["citations_model_supported"] for r in done),
            "invalid_labels": sum(r["invalid_labels"] for r in done),
            "answers_with_supported_source": sum(1 for r in done if r["citations_supported"] > 0),
            "suppressed_that_would_have_passed": sum(
                1 for r in done if r.get("withheld_would_pass")
            ),
            "input_tokens_median": statistics.median(tokens) if tokens else None,
            "input_tokens_mean": round(statistics.fmean(tokens)) if tokens else None,
            "latency_ms_median": statistics.median(latencies) if latencies else None,
            "latency_ms_p95": latencies[max(0, round(0.95 * len(latencies)) - 1)]
            if latencies
            else None,
            "latency_ms_max": latencies[-1] if latencies else None,
        }
    return summary


class CallLedger:
    """Counts every Playground request sent while Bedrock is active, across runs of one stack."""

    def __init__(self, path: Path, limit: int) -> None:
        self.path, self.limit = path, limit
        self.used = (
            int(json.loads(path.read_text(encoding="utf-8"))["bedrock_requests"])
            if (path.exists())
            else 0
        )

    def spend(self) -> None:
        if self.used >= self.limit:
            raise SystemExit(f"The approved budget of {self.limit} Bedrock requests is used up.")
        self.used += 1
        self.path.write_text(
            json.dumps({"bedrock_requests": self.used, "limit": self.limit}) + "\n",
            encoding="utf-8",
        )


def run(
    credentials: Path,
    scenarios: Path,
    setup_file: Path,
    output: Path,
    arms: list[str],
    only: list[str] | None,
    provider: str = "ollama",
    model: str = str(CONTROLLED["model"]),
    budget: int = 400,
) -> None:
    admin, _ = _sessions(credentials)
    setup_record = json.loads(setup_file.read_text(encoding="utf-8"))
    scenario_set = json.loads(scenarios.read_text(encoding="utf-8"))
    ledger = CallLedger(credentials.parent / "bedrock-ledger.json", budget)
    configuration = _activate(admin, provider, model)
    if only:
        unknown = set(only) - {case["id"] for case in scenario_set["cases"]}
        if unknown:
            raise SystemExit(f"Unknown case IDs: {sorted(unknown)}")
        scenario_set["cases"] = [case for case in scenario_set["cases"] if case["id"] in only]
    cases = {case["id"]: case for case in scenario_set["cases"]}
    fc0_subset = set(
        scenario_set.get(
            "fc0_subset",
            [
                c["id"]
                for c in scenario_set["cases"]
                if any(g.startswith("travel-expense-policy:") for g in c["gold_sections"])
                or not c["answerable"]
            ],
        )
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    started = datetime.now(UTC).isoformat()
    results: list[dict[str, Any]] = []
    stopped: str | None = None
    for case in scenario_set["cases"]:
        for arm in arms:
            if stopped or (arm == "fc0" and case["id"] not in fc0_subset):
                continue
            if provider == "bedrock":
                ledger.spend()
            result = run_case(admin, arm, setup_record, case)
            result.update(provider=provider, model=model)
            results.append(result)
            print(f"{case['id']} {arm} {result.get('grounding')} {result.get('http_status')}")
            if result.get("error_code") in STOP_CODES:
                stopped = str(result["error_code"])
    capture = {
        "scenario_set": scenario_set["scenario_set"],
        "role": scenario_set["role"],
        "provenance": scenario_set["provenance"],
        "setup": setup_record,
        "provider": provider,
        "model": model,
        "configuration_version": configuration["version"],
        "configuration_settings": configuration["settings"],
        "stopped_on": stopped,
        "bedrock_requests_used_on_stack": ledger.used,
        "arms": arms,
        "case_filter": only,
        "started_at": started,
        "finished_at": datetime.now(UTC).isoformat(),
        "summary": summarise(results, cases),
        "results": results,
    }
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(capture, stream, indent=2)
        stream.write("\n")
    print(json.dumps(capture["summary"], indent=2))


def verify_stack(credentials: Path, trace_id: str, output: Path) -> None:
    """Record configuration, audit, supersession and revocation evidence; no model is called."""
    env = _credentials(credentials)
    admin, reviewer = _sessions(credentials)
    auditor = next(
        Hub(env["REGRESSION_WEB_URL"], a["username"], a["password"])
        for a in _extra_accounts(credentials)
        if a["role"] == "auditor"
    )
    current = admin.ok("GET", "/admin/runtime-config")
    trace = admin.ok("GET", f"/admin/traces/{trace_id}")
    knowledge = (trace.get("execution") or {}).get("knowledge") or {}
    events: list[dict[str, Any]] = auditor.ok("GET", "/admin/audit-events?limit=100")
    actions: dict[str, int] = {}
    for event in events:
        actions[event["action"]] = actions.get(event["action"], 0) + 1
    base = "/admin/knowledge-bases/business-policies"
    question = {"query": "What counts as a partial travel day?", "revision": None}

    def sources() -> list[str]:
        preview = admin.ok("POST", f"{base}/retrieval-preview", question)
        return [str(p["document_key"]) for p in preview["passages"]]

    before = sources()
    revoked = reviewer.ok(
        "POST",
        f"{base}/documents/business-glossary/versions/1/revoke",
        {
            "reason": "other",
            "change_note": "Revocation check on the disposable stack: excluded immediately?",
        },
    )
    after = sources()
    listed: list[dict[str, Any]] = admin.ok("GET", "/admin/knowledge-bases")
    record = {
        "captured_at": datetime.now(UTC).isoformat(),
        "runtime_configuration": {
            "version": current["version"],
            "provider": current["settings"].get("provider", "ollama"),
            "model": current["settings"]["model"],
            "change_note": current["change_note"],
        },
        "audit_actions_in_latest_100_events": dict(sorted(actions.items())),
        "trace": {
            "id": trace_id,
            "superseded": knowledge.get("superseded"),
            "returned": knowledge.get("returned"),
            "chunk_ids": len(knowledge.get("chunk_ids") or []),
            "grounding": knowledge.get("grounding"),
        },
        "revocation": {
            "sources_before": before,
            "revoked": revoked["revoked"],
            "sources_after": after,
            "glossary_excluded": "business-glossary" in before and "business-glossary" not in after,
            "published_revision_flags_revoked_content": next(
                b["revoked_in_published"] for b in listed if b["key"] == "business-policies"
            ),
        },
    }
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")
    print(json.dumps(record, indent=2))


def _synthetic_pdf(lines: list[str]) -> bytes:
    text = "BT /F1 12 Tf 72 720 Td " + " ".join(f"({line}) Tj 0 -16 Td" for line in lines) + " ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(text), text.encode()),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    output = io.BytesIO()
    output.write(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(output.tell())
        output.write(b"%d 0 obj\n%s\nendobj\n" % (number, body))
    xref = output.tell()
    output.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1))
    for offset in offsets:
        output.write(b"%010d 00000 n \n" % offset)
    output.write(
        b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)
    )
    return output.getvalue()


def _synthetic_docx(paragraphs: list[tuple[str, str | None]], doctype: bool = False) -> bytes:
    body = "".join(
        f"<w:p>{f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ''}"
        f"<w:r><w:t>{text}</w:t></w:r></w:p>"
        for text, style in paragraphs
    )
    document = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        + ("<!DOCTYPE x>" if doctype else "")
        + '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        + f"<w:body>{body}</w:body></w:document>"
    )
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", document)
    return stream.getvalue()


def check_ingestion(credentials: Path, output: Path) -> None:
    """Upload synthetic PDF and DOCX files through the live API, plus two that must be refused."""
    admin, _ = _sessions(credentials)
    key = "ingestion-check"
    base = f"/admin/knowledge-bases/{key}"
    admin.ok(
        "POST",
        "/admin/knowledge-bases",
        {"key": key, "name": "Ingestion check", "description": "Synthetic PDF and DOCX check."},
    )
    pdf = _synthetic_pdf(["TE-06 Meals", "Meals are reimbursed up to 60 per full travel day."])
    docx = _synthetic_docx(
        [
            ("Remote Working Summary", "Title"),
            ("RW-02 Home working days", "Heading2"),
            ("Colleagues may work from home up to three days a week.", None),
        ]
    )
    uploads = {
        "pdf-summary": ("application/pdf", pdf),
        "docx-summary": (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            docx,
        ),
        "docx-with-doctype": (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            _synthetic_docx([("Hostile", None)], doctype=True),
        ),
        "pdf-not-a-pdf": ("application/pdf", b"%PDF-1.7 not text"),
    }
    responses: dict[str, Any] = {}
    for document_key, (media_type, data) in uploads.items():
        response = admin.call(
            "POST",
            f"{base}/documents",
            {
                "document_key": document_key,
                "title": document_key.replace("-", " ").title(),
                "media_type": media_type,
                "classification": "synthetic",
                "effective_from": "2026-01-01",
                "review_due": None,
                "precedence": 100,
                "content_base64": base64.b64encode(data).decode(),
                "change_note": "Live ingestion check.",
            },
        )
        body = response.json() if response.content else {}
        responses[document_key] = {
            "http_status": response.status_code,
            "error_code": (body.get("error") or {}).get("code"),
        }
    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        listed: list[dict[str, Any]] = admin.ok("GET", f"{base}/documents")
        if all(d["latest"]["state"] != "processing" for d in listed):
            break
        time.sleep(2)
    for document in listed:
        chunks = admin.ok("GET", f"{base}/documents/{document['document_key']}/versions/1/chunks")
        responses[document["document_key"]].update(
            state=document["latest"]["state"],
            failure_code=document["latest"].get("failure_code"),
            sections=len(chunks),
            section_refs=[c["section_ref"] for c in chunks],
            embedded=all(c["embedded"] for c in chunks),
        )
    record = {"captured_at": datetime.now(UTC).isoformat(), "uploads": responses}
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")
    print(json.dumps(record, indent=2))


def table(files: list[Path]) -> None:
    """Print one Markdown row per captured arm, using only the stored summaries."""
    print(
        "| Run | Arm | Cases | Executed | Answer check | Gold in top-k | MRR | Declined "
        "unanswerable | Grounding | Model citations supported | Median input tokens | "
        "Median latency ms | p95 latency ms | Errors |"
    )
    print("|" + "---|" * 14)
    for path in files:
        capture = json.loads(path.read_text(encoding="utf-8"))
        label = f"{capture.get('provider', 'ollama')} {capture.get('model', '')}".strip()
        for arm, row in capture["summary"].items():
            grounded = arm != "fc0"
            grounding = (
                ", ".join(f"{k} {v}" for k, v in row["grounding"].items()) if grounded else "n/a"
            )
            cited = f"{row['model_citations_supported']}/{row['model_citation_labels']}"
            # Only the retrieval arm ranks sections; the other arms supply all or none.
            ranked = (
                f"{row['retrieval_hit_at_k']}/{row['answerable_with_gold']} | {row['mrr']}"
                if arm == "retrieval"
                else "n/a | n/a"
            )
            print(
                f"| {label} | {arm} | {row['cases']} | {row['executed']} | "
                f"{row['heuristic_pass']}/{row['executed']} | {ranked} | "
                f"{row['abstained_or_declined_on_unanswerable']}/{row['unanswerable']} | "
                f"{grounding} | {cited} | {row['input_tokens_median']} | "
                f"{row['latency_ms_median']} | {row['latency_ms_p95']} | "
                f"{', '.join(row['errors']) or 'none'} |"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    sub = parser.add_subparsers(dest="command", required=True)
    setup_parser = sub.add_parser("setup")
    setup_parser.add_argument("--credentials", type=Path, required=True)
    setup_parser.add_argument("--output", type=Path, required=True)
    pages_parser = sub.add_parser("check-pages")
    pages_parser.add_argument("--credentials", type=Path, required=True)
    pages_parser.add_argument("--setup", type=Path, required=True)
    ingestion_parser = sub.add_parser("check-ingestion")
    ingestion_parser.add_argument("--credentials", type=Path, required=True)
    ingestion_parser.add_argument("--output", type=Path, required=True)
    verify_parser = sub.add_parser("verify-stack")
    verify_parser.add_argument("--credentials", type=Path, required=True)
    verify_parser.add_argument("--trace", required=True)
    verify_parser.add_argument("--output", type=Path, required=True)
    table_parser = sub.add_parser("table")
    table_parser.add_argument("files", type=Path, nargs="+")
    restore_parser = sub.add_parser("restore-config")
    restore_parser.add_argument("--credentials", type=Path, required=True)
    restore_parser.add_argument("--setup", type=Path, required=True)
    run_parser = sub.add_parser("run")
    run_parser.add_argument("--credentials", type=Path, required=True)
    run_parser.add_argument("--scenarios", type=Path, required=True)
    run_parser.add_argument("--setup", type=Path, required=True)
    run_parser.add_argument("--output", type=Path, required=True)
    run_parser.add_argument("--arms", nargs="+", default=["fc0", "full_context", "retrieval"])
    run_parser.add_argument("--cases", nargs="+", help="Run only these case IDs (probes).")
    run_parser.add_argument("--provider", choices=["ollama", "bedrock"], default="ollama")
    run_parser.add_argument("--model", default=str(CONTROLLED["model"]))
    run_parser.add_argument("--budget", type=int, default=400, help="Bedrock requests per stack.")
    args = parser.parse_args()
    if args.command == "setup":
        setup(args.credentials, args.output)
    elif args.command == "check-ingestion":
        check_ingestion(args.credentials, args.output)
    elif args.command == "verify-stack":
        verify_stack(args.credentials, args.trace, args.output)
    elif args.command == "table":
        table(args.files)
    elif args.command == "check-pages":
        check_pages(args.credentials, args.setup)
    elif args.command == "restore-config":
        restore_configuration(args.credentials, args.setup)
    else:
        run(
            args.credentials,
            args.scenarios,
            args.setup,
            args.output,
            args.arms,
            args.cases,
            args.provider,
            args.model,
            args.budget,
        )


if __name__ == "__main__":
    main()
