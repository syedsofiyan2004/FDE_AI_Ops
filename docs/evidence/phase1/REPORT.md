# Phase 1 implementation report: foundations and vertical slice

| Field | Value |
|---|---|
| Date | 8 December 2026 |
| Scope | Tasks 1.0 to 1.9 in [IMPLEMENTATION_PLAN.md](../../IMPLEMENTATION_PLAN.md) |
| Outcome | **All exit criteria (AC-S1 to AC-S15) pass against the running stack. The phase is ready for the gate review.** |
| Phase 2 | Not started |
| AI disclosure | `ai_disclosure: required`. The implementation and this report were produced with an AI coding agent. |

Every result below comes from a real run on the local workstation against real services: PostgreSQL 18.7, Jaeger 2.23.0 and host Ollama 0.40.19 with `qwen2.5:1.5b`. The files in this folder are captured command output. Each one starts with the command, its working directory and the UTC start time, and ends with the exit code. No result, trace or screenshot was fabricated or edited.

## 1. Acceptance criteria

| AC | Result | How it was verified | Evidence |
|---|---|---|---|
| AC-S1 | Pass | Playwright in Microsoft Edge typed a question into the real UI and received a real model answer. The page shows the prompt key and version, model, latency, token counts and reference ID. The backend end-to-end test repeated this through nginx. | `14-frontend-e2e.txt`, `ac-s1-assistant-ui.png`, `08-backend-pytest-e2e.txt`, `ac-s1-api-response.json` |
| AC-S2 | Pass | The trace was fetched from Jaeger API v3 and its structure checked: one service, `aiops-hub-api`. `POST /api/v1/assistant/messages` (SERVER) is the parent of `ai_engine.execute`. That span is the parent of `prompt.resolve_active`, which has Postgres `connect` and `SELECT` children, and of `chat qwen2.5:1.5b` (CLIENT), which has an HTTP client child calling Ollama `/api/chat`. | `08-backend-pytest-e2e.txt`, `ac-s2-jaeger-trace.json`, `ac-s12-jaeger-trace.json` |
| AC-S3 | Pass | On the stored chat span, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `aiops.prompt.version` and `gen_ai.response.model` equal the API response. | `08-backend-pytest-e2e.txt` |
| AC-S4 | Pass | An integration test activated version 2 directly in the database between two requests to the same running application. The second response and its engine and chat spans report version 2. | `07-backend-pytest-integration.txt` |
| AC-S5 | Pass | With no active version, the API returned 503 `prompt_not_configured` with a trace ID. The engine span has status ERROR with `error.type = prompt_not_configured`, and there is no chat span. | `07-backend-pytest-integration.txt`, `06-backend-pytest-unit.txt` |
| AC-S6 | Pass | Two cases: Ollama unreachable (`127.0.0.1:9`) and a model that is not installed. Both returned 503 `ai_backend_unavailable` with a trace ID; the chat span has status ERROR; only `/api/tags` was called. | `07-backend-pytest-integration.txt` |
| AC-S7 | Pass | Each guard layer was checked:<ul><li>The installed `kimi-k2.6:cloud` returned 503 `ai_model_not_permitted` with no HTTP request to Ollama.</li><li>Live `/api/tags` reports that model as remote, and the guard refuses it.</li><li>Unit tests cover a model reported as remote, a model that becomes remote after a successful request (the tags check runs again), and a reply naming a different model (`ai_backend_invalid_response`).</li><li>A non-local Ollama URL is rejected when settings load.</li></ul> | `07-…`, `06-…` |
| AC-S8 | Pass | These requests all returned 422 `validation_error` without echoing the input: empty message, whitespace-only message, message over 2000 characters, unknown field, `system` role in history, more than 10 history items, unknown field inside history, wrong type, missing message and malformed JSON. Details contain only location, type and a generic message. The UI disables Send for a blank question. | `06-…`, `08-…`, `14-…` |
| AC-S9 | Pass | No content attributes, submitted text, system prompt or reply appears in any span. This was checked at three levels: in memory (unit), on real-service spans (integration) and in the trace stored by Jaeger (end-to-end). | `06-…`, `07-…`, `08-…`, `20-exported-span-attributes.txt` |
| AC-S10 | Pass | Readiness returns 200 when everything is healthy. It returns 503 naming the failed check for each failure tested: database down, Ollama down, model missing, cloud model and no active prompt. Readiness through nginx also returns 200. | `07-…`, `08-…` |
| AC-S11 | Pass | Every gate in AGENTS.md exited 0; see section 2. | `02-` to `14-` |
| AC-S12 | Pass | This folder contains the test logs, the Jaeger trace JSON, a screenshot of the assistant UI showing reference ID `e80f482d3f4317a34fbc128f64d80d0c`, and a screenshot of the same trace in the Jaeger UI. All three come from the same Playwright run. | `ac-s1-assistant-ui.png`, `ac-s12-jaeger-trace.png`, `ac-s12-jaeger-trace.json` |
| AC-S13 | Pass | Every published port binds to `127.0.0.1`. The API runs as uid 10001 (`app`) and the web container as uid 101 (`nginx`). The end-to-end test asserts both. | `15-docker-compose-ps.txt`, `16-container-users.txt`, `08-…` |
| AC-S14 | Pass | See section 4. Marker strings in user input, unknown field names, query strings, the user agent, the URL path, upstream error bodies and unexpected exceptions did not appear in responses, captured logs (`docker compose logs api web`) or spans (attributes, status descriptions, events), whether in memory or stored in Jaeger. | `06-…`, `08-…` |
| AC-S15 | Pass | From inside the `api` container, host Ollama's `/api/version` and `/api/tags` were reached before any other slice work. | `01-ac-s15-ollama-from-api-container.txt` |

The AC-S14 case "Ollama fails with an error body containing a marker" uses an in-process Ollama test double. The real Ollama server cannot be made to return a chosen error body. The implementation plan assigns this case to the unit suite.

## 2. Validation gates (final capture run)

The stack was rebuilt from the final code (`docker compose up -d --build`) before this run.

| Gate | Result | Evidence |
|---|---|---|
| `uv sync --frozen` | Pass | `02-backend-uv-sync.txt` |
| `uv run ruff check .` | Pass | `03-backend-ruff-check.txt` |
| `uv run ruff format --check .` | Pass | `04-backend-ruff-format.txt` |
| `uv run mypy` (strict) | Pass, 47 files | `05-backend-mypy.txt` |
| `uv run pytest tests/unit` | 61 passed | `06-backend-pytest-unit.txt` |
| `uv run pytest tests/integration` (real PostgreSQL and Ollama) | 21 passed, 0 skipped | `07-backend-pytest-integration.txt` |
| `uv run pytest tests/e2e` (Compose stack and Jaeger) | 5 passed | `08-backend-pytest-e2e.txt` |
| `npm ci` | Pass | `09-frontend-npm-ci.txt` |
| `npm run lint` | Pass, 0 warnings | `10-frontend-lint.txt` |
| `npm run typecheck` | Pass | `11-frontend-typecheck.txt` |
| `npm run test` | 10 passed | `12-frontend-test.txt` |
| `npm run build` | Pass | `13-frontend-build.txt` |
| `npm run e2e` (Playwright, Edge) | 2 passed | `14-frontend-e2e.txt` |
| Secret scan: gitleaks 8.30.1 over git history (run after the capture above) | No leaks in 4 commits | `21-gitleaks-git-history.txt` |

Integration tests use a dedicated `aiops_hub_test` database inside the local container. It is created if missing, migrated with Alembic and never dropped; the application database is not touched. A test whose service is down fails rather than skips.

## 3. Trace evidence

- **UI run, trace `e80f482d3f4317a34fbc128f64d80d0c`:** `ac-s1-assistant-ui.png`, `ac-s12-jaeger-trace.png` and `ac-s12-jaeger-trace.json`. It has 8 spans at depth 4, with a model call of about 5.5 seconds and 421 input / 82 output tokens.
- **API run, trace `8b9f5a10d79d033bb1ade6777d961713`:** `ac-s1-api-response.json` and `ac-s2-jaeger-trace.json`, used for the AC-S2, AC-S3 and AC-S9 assertions.
- **`20-exported-span-attributes.txt`:** every attribute, status and event of the UI trace exactly as Jaeger stored it. The file is derived from `ac-s12-jaeger-trace.json`. It was regenerated once, before this report was written, because the first version miscounted absent events as 1 (a PowerShell quirk). The captured JSON itself is unchanged.

All spans are genuine, produced by the running application. Nothing is synthetic or sampled.

## 4. Telemetry leak review

The user asked for verification that sensitive information cannot leak through exported telemetry attributes. These controls are in place and tested (ADR-007, ADR-021):

1. **Application spans:**
   - No content attributes; the semantic-conventions module does not define them.
   - Exceptions are not recorded.
   - Failures carry only the stable code, both as `error.type` and as the status description.
2. **Exporter sanitizer:** a wrapper around the OTLP exporter that does not depend on library behaviour. It:
   - drops `exception` events;
   - drops any status description that is not a stable code;
   - on HTTP server spans, removes the full URL, query string, user agent, host and client IP;
   - replaces the raw path with the route template, or drops it when no route matched.

   It was added because the SQLAlchemy instrumentation copies database error text into status descriptions, and the HTTPX instrumentation records exception events.
3. **Request handling:**
   - A catch-all middleware stops escaping exceptions from reaching the FastAPI instrumentation's exception recorder.
   - Validation errors drop the rejected input and replace unknown field names.
   - SQLAlchemy uses `hide_parameters=True`.
   - Uvicorn access logs are off; nginx logs the path without the query string.
4. **Configuration:** settings validation errors hide their input, so a failed start-up cannot print the database password (unit test).

Review of what is actually exported (`20-exported-span-attributes.txt`):

- `db.statement` contains only the SQL text with `$1` and `$2` placeholders, never the values.
- `db.user` is the non-secret role name.
- `http.url` on client spans is the local Ollama endpoint.
- `net.peer.ip` on the server span is the nginx container's address on the Compose network (`172.19.0.5`). In this single-machine topology it is not personal data, but see recommendation R3.

## 5. Spike review (task 1.0)

| File | Outcome | Change |
|---|---|---|
| `app/core/config.py` | Changed | Ollama host allow-list validated at start-up (http only). The message-content switch was removed. Validation errors hide input. |
| `app/core/errors.py` | Changed | Pure ASGI catch-all middleware; validation details stripped of input and unknown field names; HTTP errors use the envelope; logs carry type and frames only. |
| `app/core/telemetry.py` | Changed | `mark_span_error` and the sanitizing exporter. |
| `app/core/semconv.py` | Changed | Moved from `ai_engine` to `core`; content attributes removed. |
| `app/db/base.py` | Kept | Naming conventions unchanged. |
| `app/db/session.py` | Changed | `hide_parameters=True`; bounded pool. |
| `app/modules/ai_engine/types.py` | Kept | |
| `app/modules/ai_engine/ollama.py` | Changed | Model guard runs on every request without caching. Rejects replies naming a different model. Upstream bodies are never put in exception messages. |
| `app/modules/ai_engine/engine.py` | Changed | No exception recording; stable error codes; tracer provider injected. |
| `app/modules/prompts/models.py` | Kept | Formatting only. |
| `app/modules/prompts/resolver.py` | Changed | Database failures are recorded as the `database_error` code. |
| `app/modules/prompts/seed_data.py` | Kept | Line wrapping only; the strings are identical. |
| `app/seed.py` | Kept | Idempotency verified by an integration test. |
| `pyproject.toml` | Changed | isort configuration; mypy covers `tests`, `alembic` and `scripts`. |

New in Phase 1:

- **Backend:**
  - Alembic environment and migration `0001`;
  - application factory;
  - dependency container;
  - assistant and health routers;
  - Dockerfile;
  - all backend tests;
  - `scripts/licence_report.py`.
- **Frontend:** the whole of `frontend/`.
- **Infrastructure:** `docker-compose.yml` and `infra/jaeger/config.yaml`.

## 6. Defects found and fixed during Phase 1

| Defect | Fix |
|---|---|
| The SQLAlchemy instrumentation put database error text in span status descriptions, and the HTTPX instrumentation recorded exception events with messages. | Sanitizing exporter, with unit tests and the end-to-end stored-trace check. |
| Client-controlled request parts (query string, user agent, host, raw path) were copied into server span attributes. | Server-span attribute scrubbing, tested with markers. |
| Escaping exceptions would have been recorded with their message by the FastAPI instrumentation. | Catch-all middleware as the outermost user middleware, tested with a marker. |
| A failed settings validation could print the database password. | `hide_input_in_errors=True`, plus a unit test. |
| The first browser test opened the Jaeger page before the second span batch was exported, so the trace showed as "Incomplete" with 4 of 8 spans. | The test now polls Jaeger API v3 until every expected span is stored. |

## 7. Environment incidents

- **Host memory exhaustion.** Free commit memory fell to about 570 MB because desktop applications held roughly 30 GB. As a result:
  - ESLint crashed twice with "Zone Allocation failed".
  - One Docker image build crashed the Docker VM, and Compose restarted the containers.
  - PostgreSQL ran automatic WAL crash recovery successfully ("redo done", then "ready to accept connections").
  - The host port forward for 5432 was left stale. I recreated only the `postgres` container with `docker compose up -d --force-recreate --no-deps postgres`, which is covered by the standing approval. The `pgdata` volume was preserved.

  Every gate was rerun afterwards and passed. **Risk for the demo:** run the stack with fewer desktop applications open.
- **The first frontend lint attempt** failed only because of the memory problem above. After memory was freed it found one genuine issue in a test helper, which was fixed without adding an ignore.

## 8. Outstanding blockers and risks

| # | Item | Type | Owner | Action |
|---|---|---|---|---|
| 1 | `.cursorignore` could not be created: the agent's write was "Blocked by permissions configuration". | Blocker for task 1.1 | Repository owner | Create it by hand. Intended content: `.env`, `.env.*`, `!.env.example`, `*.pem`, `*.key`, `node_modules/`, `.venv/`, `dist/`, `__pycache__/`, `playwright-report/`, `test-results/`. `.gitignore` already covers these paths. |
| 2 | Resolved for the local check. With the owner's approval, gitleaks 8.30.1 (MIT, pinned image digest) scanned the committed history on all branches and found no leaks. Only `.git` was mounted read-only, with no network, so the working tree and `.env` were not read. GitHub secret scanning and push protection are still not verified. | Partly resolved | Repository owner | Enable secret scanning and push protection on the GitHub repository. Evidence: `21-gitleaks-git-history.txt`. |
| 3 | OA1 to OA6 in [DISCOVERY.md section 8](../../DISCOVERY.md#8-outstanding-approvals): engagement ID and delivery lead, profile confirmation, public classification, Docker Desktop licence, ADR acceptance and open questions. | Outstanding approvals | As listed | Unchanged by Phase 1. |
| 4 | Licences flagged for review: `certifi` (MPL-2.0, runtime, unmodified); `pathspec` (MPL-2.0, dev only); `lightningcss` (MPL-2.0, build only); `caniuse-lite` (CC-BY-4.0, build only). No GPL, AGPL, LGPL, SSPL or unknown licences. | Review | Minfy IT Security | See the register in [DECISIONS.md](../../DECISIONS.md#dependency-and-licence-register). |
| 5 | The API connects as the database owner. | Accepted for Phase 1 | Engineering | Separate roles in task 2.1. |
| 6 | `kimi-k2.6:cloud` is still installed in host Ollama. The guard refuses it on every request (tested), but it remains available to anything else on the host. | Risk | Workstation owner | Consider `ollama rm kimi-k2.6:cloud`. The remote-model integration test then skips with a stated reason, and unit tests keep covering the case. |
| 7 | No admin authentication; no admin endpoints exist yet. | Accepted (B7) | Engineering | Phase 2. |
| 8 | The repository owner approved pushing `feature/phase-1-vertical-slice` to `origin` on 8 December 2026. The pull request into `main` is opened and reviewed by the owner. | Owner action | Repository owner | Open the pull request; the delivery lead reviews it. |

Recommendations:

- **R1:** Answers from `qwen2.5:1.5b` are generic and take 5 to 15 seconds on CPU. This is acceptable for the training MVP.
- **R2:** Pin images by digest in Phase 5, as already planned.
- **R3:** Before any multi-machine deployment, drop `net.peer.ip` on server spans in the sanitizer.

## 9. Phase 2 readiness

Phase 2 (identity, audit foundation and prompt lifecycle) can start once this gate is accepted. What it builds on:

- the shared ExecutionEngine;
- the prompt registry schema with its database-enforced single active version;
- the safe error envelope and telemetry sanitizer;
- the test harnesses (in-process API with test doubles, real-service integration and Compose end-to-end);
- the evidence workflow.

Before or during Phase 2:

- resolve blocker 1 (`.cursorignore`) and enable GitHub secret scanning and push protection (blocker 2);
- accept or amend the ADRs still marked Proposed (OA5);
- verify and register `argon2-cffi` (task 2.2);
- introduce the separate database roles (task 2.1).
