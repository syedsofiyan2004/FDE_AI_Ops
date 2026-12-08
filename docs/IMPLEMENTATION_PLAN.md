# Implementation plan: AI Operations Hub

| | |
|---|---|
| Status | Phase 0 gate passed with amendments (8 December 2026). Phase 1 ([report](evidence/phase1/REPORT.md)) and Phase 2 ([report](evidence/phase2/REPORT.md)) were technically accepted for progression, subject to outstanding governance approvals. Phase 3 ([report](evidence/phase3/REPORT.md)) was technically accepted for progression, subject to the same approvals. Phase 4 passed its technical exit criterion (AC-TRC) and awaits gate review ([report](evidence/phase4/REPORT.md)). Phase 5 has not started. |
| Date | Tuesday 8 December 2026 |
| Submission deadline | Friday 11 December 2026 |
| Related | [DISCOVERY.md](DISCOVERY.md), [REQUIREMENTS.md](REQUIREMENTS.md), [ARCHITECTURE.md](ARCHITECTURE.md), [DECISIONS.md](DECISIONS.md), [AGENTS.md](../AGENTS.md) |

## 1. Approach

- **Vertical slice first.** Prove the whole path (browser, API, PostgreSQL, Ollama, Jaeger) with genuine telemetry before building admin features **[C]**.
- **Phase gates.** A phase starts only when the previous phase's exit criteria pass against the running stack and the evidence is committed. The prompt and configuration UIs do not start until the Phase 1 slice is accepted **[C]**.
- **Authentication before admin writes.** No endpoint that changes prompts or configuration exists without authentication, roles and audit (risk R6).
- **Every phase ends with** the validation gates in [AGENTS.md](../AGENTS.md), updated documents, and evidence in `docs/evidence/<phase>/`.

## 2. Schedule

| Phase | Name | Planned window | Exit gate |
|---|---|---|---|
| 0 | Discovery and documents | Tue 8 Dec, morning | Reviewer approves the documents, ADRs and assumptions |
| 1 | Foundations and vertical slice | Tue 8 Dec afternoon to Wed 9 Dec midday | AC-S1 to AC-S15 pass with captured evidence |
| 2 | Identity, audit foundation, prompt lifecycle | Wed 9 Dec | AC-IAM and AC-PRM pass |
| 3 | Runtime configuration and playground | Thu 10 Dec, morning | AC-CFG and AC-PLY pass |
| 4 | Trace investigation | Thu 10 Dec, afternoon | AC-TRC passes |
| 5 | Audit history UI, hardening, submission | Fri 11 Dec | AC-AUD passes; submission package complete |

```mermaid
flowchart LR
  p0["P0 Docs"] --> p1["P1 Slice"]
  p1 --> p2["P2 IAM, audit, prompts"]
  p2 --> p3["P3 Runtime config, playground"]
  p2 --> p4["P4 Trace investigation"]
  p3 --> p5["P5 Audit UI, hardening, submit"]
  p4 --> p5
```

P3 and P4 both depend on P2 (authentication and audit) but not on each other, so they can swap order if one is blocked.

## 3. Phases

### Phase 0: Discovery and documents

- **Deliverables:** [DISCOVERY.md](DISCOVERY.md), [REQUIREMENTS.md](REQUIREMENTS.md), [ARCHITECTURE.md](ARCHITECTURE.md), [DECISIONS.md](DECISIONS.md), this plan, [AGENTS.md](../AGENTS.md) and [README.md](../README.md).
- **Exit criteria:** the reviewer accepts or amends each ADR and each assumption ([A]); accepted ADRs change status to **Accepted**.
- **Status:** passed with amendments on 8 December 2026. The architecture is accepted and Phase 1 is authorised. ADRs not explicitly accepted are "Proposed (implementation authorised)" (outstanding approval OA5).

### Phase 1: Foundations and vertical slice

**Goal:** an employee question travels from the browser to the local model and back, and the same request is visible as a genuine trace in Jaeger.

| # | Task | Output |
|---|---|---|
| 1.0 | **Review the existing spike** against the accepted ADRs (see section 4). Keep, change or discard each file and record the outcome in the Phase 1 report. | Reviewed backend baseline |
| 1.1 | Repository hygiene: `.gitignore`, `.cursorignore` (`.env`, keys, volumes), `.env.example` with placeholders only. | No secrets can be committed by accident |
| 1.2 | **Gate first (AC-S15):** build the `api` image and, from inside the `api` container, reach host Ollama's `/api/version` and `/api/tags`. Stop and report if this fails. Then Docker Compose: `postgres`, `jaeger` (config from ADR-005), `migrate`, `api`, `web`; health checks, named volumes, `127.0.0.1` port bindings, `host.docker.internal` mapping, optional `ollama` profile. | `docker-compose.yml`, `infra/jaeger/config.yaml` |
| 1.3 | Backend platform: settings (including the Ollama host allow-list), telemetry setup, safe error envelope and catch-all middleware (ADR-021), async database session with hidden parameters, Alembic async environment, migration `0001` (prompt registry) with downgrade, idempotent synthetic seed. | `backend/app/core`, `backend/app/db`, `backend/alembic` |
| 1.4 | Prompt resolver, Ollama adapter with contract models and the four-layer local-model guard (ADR-008), ExecutionEngine with GenAI spans and no message content (ADR-007). | `backend/app/modules/prompts`, `backend/app/modules/ai_engine` |
| 1.5 | Assistant endpoint and health endpoints (live and ready). | `backend/app/modules/assistant`, `backend/app/modules/health` |
| 1.6 | Frontend: Vite, React, TypeScript, Tailwind CSS and shadcn/ui set up; assistant page (conversation, composer, loading and error states, reference IDs, AI notice, new conversation); Vite proxy; nginx configuration with security headers; multi-stage Dockerfile. No other pages, no navigation to unbuilt features. | `frontend/` |
| 1.7 | Tests at every level (see "Tests" below). | `backend/tests`, `frontend/src/**/*.test.tsx`, `frontend/e2e` |
| 1.8 | Transitive licence scan of `uv.lock` and `package-lock.json`; update the register in [DECISIONS.md](DECISIONS.md). | Licence register complete |
| 1.9 | Collect evidence and write the Phase 1 implementation report. | `docs/evidence/phase1/` |

**Tests**

| Suite | What it proves | Runs against |
|---|---|---|
| Backend unit | Ollama contract parsing (accepts the verified shape, rejects malformed bodies); every local-model guard layer, including a model that turns remote between two requests; engine span tree and attributes using an in-memory span exporter; absence of content attributes; error mapping; request validation and the non-echoing error envelope; marker strings in user input and upstream error bodies never reach responses, logs or spans (AC-S14) | Test doubles only |
| Backend integration | Migration upgrade and downgrade; `alembic check` reports no drift; seed is idempotent; the partial unique index rejects a second active version; resolver returns the active version and switches without restart (AC-S4); no active prompt through the API (AC-S5); live Ollama chat and tags contracts; unreachable Ollama and missing model (AC-S6); cloud model refused with no chat call (AC-S7, using the installed `kimi-k2.6:cloud` entry); readiness failures (AC-S10) | Real PostgreSQL and real Ollama |
| Backend end-to-end | Request through the Compose stack, then fetch the trace from Jaeger API v3 and assert span names, parent-child links and attribute equality with the response (AC-S2, AC-S3); content absent from the stored trace (AC-S9); readiness (AC-S10); port bindings and container users (AC-S13) | Full Compose stack and host Ollama |
| Frontend unit | Rendering, submit, loading state, reply with metadata, error with reference ID, validation of empty input | jsdom with mocked fetch |
| Browser end-to-end | A real question typed in the UI produces a real answer; the reference ID shown in the UI resolves to a trace in Jaeger; screenshots of the UI and of the Jaeger trace view (AC-S1, AC-S12) | Full stack in Microsoft Edge through Playwright |

**Exit criteria:** AC-S1 to AC-S15 in [REQUIREMENTS.md](REQUIREMENTS.md#31-vertical-slice-phase-1) pass.

**Evidence** (`docs/evidence/phase1/`): output of every test suite, the Jaeger API v3 JSON for one assistant trace, a screenshot of the assistant UI showing that trace's reference ID, a screenshot of the same trace in the Jaeger UI, `docker compose ps` output showing port bindings, and the licence scan output.

### Phase 2: Identity, audit foundation and prompt lifecycle

**Goal:** an authenticated IT admin can create, publish and roll back prompt versions, and every action is audited.

| # | Task |
|---|---|
| 2.1 | Migrations for `users`, `user_role_bundles`, `sessions`, `audit_events`. Separate database roles: the migration owner, and an application role with only `INSERT` and `SELECT` on `audit_events` (Phase 1 runs the API as the database owner; see the Phase 1 report). |
| 2.2 | CLI command to create the first admin (no default passwords). Verify and register `argon2-cffi` (version and licence). |
| 2.3 | Sign-in, sign-out and current-user endpoints; session handling; CSRF protection; granular permission checks as FastAPI dependencies; the four role bundles mapped to permissions in code (ADR-022); sign-in rate limiting. |
| 2.4 | Audit service that writes events in the same transaction as the change. |
| 2.5 | Prompt admin API: list, versions, create version, publish and rollback with row locking (ADR-009). |
| 2.6 | Admin UI: sign-in page, an app shell whose navigation lists only built sections and only those the user's permissions allow, prompt list, prompt detail with version history, version editor, compare view, publish dialog with required change note, and bundle assignment for administrators. |

- **Exit criteria:** AC-IAM and AC-PRM.
- **Tests:** unit tests pinning each bundle's permission set, permission checks and the lifecycle state machine; an integration test that runs two concurrent publishes and asserts exactly one active version; a database test proving the application role cannot update or delete audit rows; a Playwright admin flow (sign in, create version 2, publish, confirm the assistant uses version 2, roll back).
- **Evidence:** test output; audit rows for the flow; a trace showing the new prompt version after publishing.
- **Regression:** preserve the shared employee execution path, verify nginx omits sensitive URI values, and exercise the assistant checks against whichever prompt version is active. The browser acceptance run uses a dedicated test database, so customer prompt history is not changed.

### Phase 3: Runtime configuration and playground

**Goal:** an IT admin changes model settings safely, and can try a draft prompt through the same engine before publishing.

| # | Task |
|---|---|
| 3.1 | Migration for `runtime_config_versions`; version 1 seeded from the environment values (ADR-010). |
| 3.2 | Pydantic validation schema; model list endpoint showing only installed, local models (ADR-008). |
| 3.3 | Engine reads the active runtime configuration on every execution. |
| 3.4 | Admin API and UI: current settings, edit with change note, version history, restore. |
| 3.5 | Minimal playground (mandatory): run a selected prompt version (including drafts) with one message through the ExecutionEngine with channel `admin_playground`, guarded by `playground:run`; show the reply, metadata and reference ID; store nothing. |

- **Exit criteria:** AC-CFG and AC-PLY.
- **Tests:** validation unit tests; an integration test that a configuration change appears in the next chat span's attributes; rejection of a remote model; a Playwright configuration flow.
- **Evidence:** full regression plus browser save/restore and draft-testing flows against the isolated local stack; capture the Jaeger traces for updated, draft and restored executions and the corresponding configuration audit rows. Show that a playground run leaves the active prompt and configuration unchanged.

### Phase 4: Trace investigation

**Goal:** an analyst turns an employee's reference ID into a clear explanation of what happened.

| # | Task |
|---|---|
| 4.1 | `trace_query` module: Jaeger API v3 client with Pydantic contract models (ADR-006, ADR-018). **First step:** verify the search query parameter names against the Jaeger 2.23.0 source and a live call. |
| 4.2 | Endpoints: trace by ID, and search by time range, outcome, minimum duration, prompt key and version. |
| 4.3 | UI: reference ID lookup, search with filters, results list, trace detail with span tree and timings, attribute panel, link to the prompt version, optional "open in Jaeger" link, and an explicit "Jaeger unavailable" state. |

- **Exit criteria:** AC-TRC.
- **Tests:** contract tests against live Jaeger; an integration test with Jaeger stopped; a Playwright flow from the assistant's reference ID to the trace detail.
- **Delivered (amended by the Phase 4 brief, ADR-024):**
  - The search filters also cover maximum latency, execution source and configuration version.
  - Trace detail adds a plain-language "what happened" summary, a timing waterfall, and links to prompt and configuration history.
  - The optional "open in Jaeger" link was cut (cut-line item 2), because the Jaeger UI has no authentication and shows unfiltered attributes.
  - A synthetic demonstration workload (`backend/scripts/demo_workload.py`) covers portal access, application issues, laptop troubleshooting, network connectivity, authentication and software requests, plus a successful and a failing playground run. Every execution is confirmed through the Trace Explorer.
  - "Jaeger stopped" is exercised by pointing the API's query address at a closed local port, in the integration suite and in the browser. This is the same connection failure a stopped container causes. Stopping the shared Jaeger container is outside the standing approval and would also interrupt span export.

### Phase 5: Audit history UI, hardening and submission

| # | Task |
|---|---|
| 5.1 | Audit history UI with filters for the `auditor` role (FR-AUD-04). |
| 5.2 | Hardening: request rate limiting on the assistant, an import-linter check for module boundaries, image digest pinning, a Compose profile for handover that does not publish the Jaeger UI, and a review of the complete change set against the security boundaries in [ARCHITECTURE.md](ARCHITECTURE.md#8-security-architecture). |
| 5.3 | Could have, if time allows: streaming responses (ADR-012). |
| 5.4 | Runbook in README (start, stop, back up, upgrade), a demo script, the final implementation report and the submission package. |

- **Exit criteria:** AC-AUD; all gates green; every ADR status current; the final report lists known limitations honestly.

## 4. The existing spike in `backend/`

During discovery, part of the backend was written before the documentation-first decision. It has **never been run or tested** and is treated as an unreviewed spike. Task 1.0 reviews each file against the accepted ADRs before anything builds on it.

| Path | Contents | Check against |
|---|---|---|
| `backend/pyproject.toml`, `backend/uv.lock` | Exact pins for the backend dependencies in the register | ADR-004, dependency register |
| `backend/app/core/config.py` | Bootstrap and runtime settings from the environment | ADR-010 |
| `backend/app/core/telemetry.py` | Tracer provider, OTLP/HTTP exporter, trace ID formatting | ADR-005, ADR-007 |
| `backend/app/core/errors.py` | Error types, stable codes, non-echoing validation envelope | FR-ENG-07, FR-ENG-10, NFR-SEC-04, ADR-021 |
| `backend/app/db/base.py`, `backend/app/db/session.py` | Declarative base with naming conventions; async engine and sessions | ADR-004, ADR-021 |
| `backend/app/modules/prompts/models.py` | `prompts` and `prompt_versions` with the constraints in [ARCHITECTURE.md](ARCHITECTURE.md#61-phase-1-tables) | ADR-009 |
| `backend/app/modules/prompts/resolver.py` | Active-prompt lookup with a `prompt.resolve_active` span | FR-ENG-02, ADR-021 |
| `backend/app/modules/prompts/seed_data.py`, `backend/app/seed.py` | Synthetic Halcyon Freight Ltd prompt and idempotent seed | NFR-DATA-01 |
| `backend/app/modules/ai_engine/types.py`, `semconv.py`, `ollama.py`, `engine.py` | Engine protocols, attribute names, Ollama adapter with contract models and remote-model guard, ExecutionEngine | ADR-006, ADR-007, ADR-008, ADR-021 |

Missing from the spike: the assistant and health routers, the application factory, Alembic configuration and migration, all tests, Compose, Jaeger configuration and the whole frontend.

## 5. Cut line

**Rule.** Every requirement with priority **M**, every security requirement (NFR-SEC, NFR-LOC, NFR-OBS-03, FR-ENG-06, FR-ENG-10) and every acceptance criterion in [REQUIREMENTS.md](REQUIREMENTS.md#3-acceptance-criteria) is mandatory. Only **S** and **C** items that no acceptance criterion depends on may be cut.

If the schedule slips, cut in this order:

1. Streaming (5.3, ADR-012; no requirement).
2. "Open in Jaeger" link (FR-TRC-06, C).
3. Version compare view (FR-PRM-07, S).
4. Audit filters by action and target (FR-AUD-05, S); filters by actor and date (FR-AUD-04) stay.

**Never cut:** the vertical slice; the minimal playground (FR-ENG-09); authentication, granular permissions and role bundles before any admin write; sign-in rate limiting (FR-IAM-06); audit events; contract validation; the local-model guard; safe errors; genuine telemetry without content; and the localhost-only port bindings.

## 6. Risks and blockers

| ID | Item | Type | Blocks | Owner | Next step |
|---|---|---|---|---|---|
| B1 | Formal acceptance of ADRs still marked "Proposed (implementation authorised)" (OA5) | Outstanding approval | Nothing now; final submission | Project owner | Accept or amend at the Phase 1 gate |
| B2 | Open questions Q1, Q2, Q4, Q5, Q7, Q8, Q9 ([DISCOVERY.md](DISCOVERY.md#7-open-questions-for-stakeholders)); Q1 (identity) has the most impact. Q3 and Q6 are decided. | Outstanding approval (OA6) | P2 design if answers differ from assumptions | Project owner and stakeholders | Confirm or correct the working assumptions |
| B3 | Reaching host Ollama from inside a container is not yet verified (ADR-002) | Risk | Compose-based slice | Engineering | Gate at the start of 1.2 (AC-S15); fallback is the `ollama` Compose profile |
| B4 | Docker Desktop licence for Minfy's commercial use is unconfirmed | Compliance | Handover, not development | Minfy IT | Confirm subscription or choose an alternative runtime |
| B5 | Governance profile fields in [AGENTS.md](../AGENTS.md) (engagement ID, Cursor team, delivery lead) and confirmation of the profile itself (OA1, OA2); IT Security approval of the public repository (OA3) | Outstanding approval | First pull request | Delivery lead; Minfy IT Security | Fill in the marked fields; confirm the profile and repository visibility |
| B6 | `ghcr.io/astral-sh/uv:0.11.8` image tag not yet verified | Risk | API image build | Engineering | Verify in 1.2; fallback is installing uv with pip in the build stage |
| B7 | No admin authentication in Phase 1 | Accepted risk | None (no admin endpoints until P2) | Engineering | Delivered in P2 |
| B8 | Jaeger API v3 search parameter names not yet verified | Resolved (Phase 4) | None | Engineering | Verified against `query_parser.go` and live Jaeger 2.23.0; pinned by live contract tests (ADR-006) |
| B9 | `kimi-k2.6:cloud` remains installed on the host | Risk, mitigated by ADR-008 | None | Workstation owner | Consider `ollama rm kimi-k2.6:cloud` |
| B10 | The repository is public on GitHub, so every commit is published | Process | None | Everyone committing | Keep secrets and real data out; run a secret scan before every push |
