# AGENTS.md: Minfy Technologies (internal) / AI Operations Hub

> Based on the Minfy Cursor governance template. Agents and engineers: read this file before doing anything else. Fields marked **TODO (delivery lead)** were not provided and must be completed before the first pull request.

## Current status

**Project 12 feature scope is frozen at the FDE submission gate (11 December 2026).** The owner reported a successful live presentation on 10 December; see the [submission index](docs/project12/README.md) and [engineering handover](docs/project12/ENGINEERING_HANDOVER.md) for observed evidence and open checks. This is a local synthetic POC; the customer handover and production hold, model/prompt restrictions and outstanding approvals remain in force.

**Knowledge Base and RAG (14 December 2026)** were implemented as an owner feature request on verified disposable stacks only (ADR-032 to ADR-041); see the [implementation report](docs/evidence/knowledge-rag/IMPLEMENTATION_REPORT.md). The opt-in Bedrock trial can now run knowledge-bound prompts under the knowledge egress policy. The feature is at the demonstration-readiness gate; it is not released.

Phase 0 passed with amendments (8 December 2026). Phases 1–4 were technically accepted for progression subject to outstanding governance approvals. The [Phase 5 report](docs/evidence/phase5/REPORT.md) records its technical checks, not a new governance sign-off. The gates in [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md) still apply to future implementation.

## Engagement profile

Status values: **Owner decision** (stated by the project owner and recorded in [docs/DECISIONS.md](docs/DECISIONS.md)), **Assumption** (working value, not confirmed), **Outstanding approval** (needs sign-off from the named party; see [docs/DISCOVERY.md section 8](docs/DISCOVERY.md#8-outstanding-approvals)).

| Field | Value | Status |
|---|---|---|
| Client | Minfy Technologies (internal project). The customer in all data is the fictional Halcyon Freight Ltd. | Owner decision |
| Project | AI Operations Hub: Self-Serve Customer Admin Portal | Owner decision (brief) |
| Minfy engagement ID | **TODO (delivery lead)** | Outstanding approval (OA1) |
| Industry | Internal | Owner decision; confirmation outstanding (OA2) |
| Tier | 3 Internal | Owner decision; confirmation outstanding (OA2) |
| Cursor team | **TODO (delivery lead)** | Outstanding approval (OA1) |
| Approved data region(s) | Local developer workstation. Exception for the opt-in synthetic Bedrock trial only: the `ap-south-1` endpoint and the exact targets and routing scopes listed in [BEDROCK_TRIAL.md](docs/project12/BEDROCK_TRIAL.md) (ADR-030, ADR-041). Embeddings and stored data never leave the workstation. | Owner decision; the owner confirmed the gate sign-offs on 14 December 2026 without supplying references, so delivery lead, IT Security, data-residency and AWS account sign-off references remain outstanding |
| AI use status | Permitted | Owner decision; confirmation outstanding (OA2) |
| AI disclosure in PRs | `ai_disclosure: required` | Assumption; confirm with the delivery lead (OA1) |
| Data classification | Public; synthetic data only. The repository is public on GitHub, so nothing confidential may ever be committed. | Owner decision; IT Security approval outstanding (OA3) |
| Regulatory regimes | None, because only synthetic data is used. Introducing any real employee or customer data requires a privacy review (for example DPDPA or GDPR) first. | Assumption (follows from synthetic data only) |
| Minfy delivery lead | **TODO (delivery lead)** | Outstanding approval (OA1) |
| Client security contact | Minfy IT Security (internal project) | Assumption |

## Hard rules for agents

- AI use is permitted for this repository. If that ever changes to PROHIBITED, stop and tell the user.
- This repository belongs only to this project. Never bring in code, data or prompts from client repositories, and never copy anything from here into one.
- Never put secrets, personal data, health data, cardholder data or production data in prompts, code, tests, fixtures, logs, commit messages or evidence. Use placeholders such as `<SECRET>`.
- If you find a secret or personal data in the workspace, stop, do not repeat it, and tell the user to rotate it and raise a security incident.
- Run everything on the local machine. Never provision cloud infrastructure. The application calls local Ollama models by default (ADR-008). Only an installation started with the opt-in Bedrock trial may call Amazon Bedrock, and only the exactly enabled, owner-approved targets, for synthetic data (ADR-030, ADR-041). Knowledge excerpts reach Bedrock only when the knowledge base, the exact target and an approval reference are configured; embeddings are always local. Never enable a model because the catalog lists it, and never record an approval that was not given.
- `.env` and other files holding credentials: the application may load them at runtime only through `app.core.config` and the guarded launchers. Agents never open, print, paste, copy, summarise or commit their values, and verify presence only with non-disclosing checks (for example the launcher's "credential configured" line).
- Ask for explicit human approval before any command that deletes, overwrites, deploys, migrates, changes infrastructure, changes permissions, pushes to a remote or touches production. Standing approval (8 December 2026) covers only: starting Docker Desktop, `docker compose up` for this project's local services, Alembic migrations against the local container database, and `git init` with no remote. Each push to the remote needs its own approval. Anything else, including `docker compose down -v` or deleting volumes, needs a fresh approval.
- Follow `.cursor/rules/` when present. No tier rule applies (Tier 3).
- Never disable, bypass or weaken tests, linters, type checks, security controls, `.cursorignore` or these rules.

## Client-specific restrictions

- **Models for coding agents:** models approved by Minfy IT Security.
- **Models used by the application:** local Ollama models by default, on an allow-listed local host. Cloud-style names and models that `/api/tags` reports as remote are refused, checked on every request (ADR-008); embedding-only models are never offered for chat (ADR-034). On a Bedrock trial installation, only the code-owned approved targets enabled for that installation (ADR-041).
- **Cloud or background agents:** not allowed without approval (assumption, consistent with local-first).
- **MCP servers:** none are required. Do not use an MCP server with this repository unless Minfy IT Security has approved it.
- **Web search:** allowed for public documentation and package registries. Never paste repository content into a search.

## Engineering standards

### Architecture

- Modular monolith (ADR-001). Follow the module boundary rules in [docs/ARCHITECTURE.md section 4](docs/ARCHITECTURE.md#4-modules-inside-the-api):
  - routers hold HTTP concerns only;
  - modules talk through public services, never through another module's ORM models;
  - `ai_engine` has no FastAPI imports;
  - only `ai_engine` adapters perform model I/O (chat and embeddings), and only `trace_query` calls Jaeger.
- The employee assistant and the admin portal must use the same `ExecutionEngine`. Never add a second path to the model.
- Any architectural change needs a new or superseding ADR in [docs/DECISIONS.md](docs/DECISIONS.md) in the same pull request.

### Python (backend)

- Python 3.12 only. Use exact pins in `pyproject.toml`, keep `uv.lock` committed, and install with `uv sync --frozen`.
- Add type hints everywhere. `mypy --strict` and `ruff` must pass with no new ignores; any ignore must state the reason on the same line.
- Use Pydantic models for every request, response and external API payload (ADR-006). Unknown request fields are rejected.
- Read settings only through `app.core.config`. Never read `os.environ` elsewhere.
- Go through SQLAlchemy with bound parameters. Never build SQL from strings.
- Never log or return user message text, secrets or stack traces. Use the shared error envelope with stable codes.
- Exception messages never include user input or upstream response bodies. Reduce upstream failures to status codes or exception types (ADR-021).

### TypeScript and React (frontend)

- Use TypeScript strict mode with no `any`, and ESLint must be clean. TypeScript stays at 6.0.x until `typescript-eslint` supports 7 (ADR-013).
- Use shadcn/ui components from `src/components/ui` and Tailwind CSS for styling.
- Render model output as plain text. Never use `dangerouslySetInnerHTML`.
- **Every visible control must work.** Don't add placeholder buttons, links or navigation items for unbuilt features, and don't put mock data in application code.

### Database

- Every schema change is an Alembic migration with a working downgrade.
- **Never edit a migration that has been applied anywhere.** Add a new one.
- Enforce invariants in the database (constraints, partial unique indexes), not only in code.
- Use UUID primary keys (`gen_random_uuid()`), `timestamptz` timestamps and the naming conventions in `app/db/base.py`.

### Telemetry

- **Only genuine telemetry.** Never create synthetic spans, sample traces or placeholder statistics, and never show them in the UI.
- Take span and attribute names from the central semantic-conventions module (ADR-007).
- **Never record message content** (`gen_ai.system_instructions`, `gen_ai.input.messages`, `gen_ai.output.messages`) or any user text in spans, events or logs. There is no switch to enable it in the MVP (ADR-007). Never put secrets or personal data in attributes.
- Start application spans with `record_exception=False` and `set_status_on_exception=False`. On failure set status ERROR with the error code as the description and record `error.type`; never attach exception events or messages (ADR-021). Every error response carries the trace ID.

### Dependencies

- Pin exact versions. Commit lockfiles. Check peer-dependency ranges before upgrading.
- Every new or upgraded dependency is added to the register in [docs/DECISIONS.md](docs/DECISIONS.md) with package, version and licence in the same pull request.
- Flag copyleft licences (GPL, AGPL, LGPL, SSPL) and unknown licences for review before use.

### Testing

- **Unit tests** use test doubles. **Acceptance needs real services:** integration tests run against real PostgreSQL and Ollama, and end-to-end tests against the full Compose stack and Jaeger.
- A test whose service is unavailable must fail, not skip silently.
- Tests never call internet services and use synthetic data only.
- Never weaken or delete a test to make a change pass.

### Documentation and evidence

- Keep [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) acceptance criteria and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) in step with the code.
- Store phase evidence in `docs/evidence/<phase>/`. Evidence is captured output; never edit it after capture.
- Pull requests that include AI-generated changes state this (`ai_disclosure: required`).

## Validation gates before a pull request

The commands below are introduced in Phase 1, task 1.7. All must pass, with the output captured for phase evidence.

**Backend (from `backend/`):**

```bash
uv sync --frozen
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest tests/unit
```

For live integration and E2E, use the [guarded verifier](README.md#run-it-locally-development)
with host Ollama and separately approved run-owned storage. Ordinary Compose startup is not a
test target; never point fixtures or Alembic downgrade tests at retained or demo data.

**Frontend (from `frontend/`):**

```bash
npm ci
npm run lint
npm run typecheck
npm run test
npm run build
npm run e2e                       # needs the full stack running
```

**Repository checks:**

- No secrets or real personal data in the diff. Run a secret scanner such as gitleaks before committing.
- Dependency register updated; licence scan clean or flagged items listed.
- ADRs added or updated for architectural changes.
- Every published port in `docker-compose.yml` binds to `127.0.0.1`.

## Project conventions

- **Project 12 POC:** use the [disposable launcher](docs/project12/DEMO_SCRIPT.md#before-you-present-10-minutes). The workspace is `/admin` and Policy Assistant is `/reference`; the launcher prints run-specific loopback ports.
- **Full development stack:** `docker compose up --build -d`. Default ports: workspace and reference app `127.0.0.1:8080`, API `127.0.0.1:8001`, Jaeger `127.0.0.1:16686`. Do not rebuild the retained stack for Project 12 verification.
- **Knowledge Base demonstration:** a fresh disposable stack from `scripts.demo_environment`, role accounts from `scripts.demo_accounts`, and the walkthrough in [DEMO_SCRIPT.md](docs/project12/DEMO_SCRIPT.md#knowledge-base-demonstration). Bedrock runs add `--bedrock-trial` with explicit `--approve-target`, `--knowledge-base`, `--knowledge-target` and `--approval-reference` values.
- **Customer-mode profile (release still on hold):** use both Compose files for loopback web only; see the [operating runbook](docs/RUNBOOK.md).
- **Branching:** `feature/<short-name>` into `main` through a pull request reviewed by the delivery lead. When a remote exists, protect `.cursor/**`, `AGENTS.md` and `.cursorignore` with CODEOWNERS (`@minfy/security`).
- **Architecture notes:** [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Decisions: [docs/DECISIONS.md](docs/DECISIONS.md).

## Do not touch

- Alembic migrations that have already been applied (`backend/alembic/versions/`).
- Docker volumes `pgdata` and `jaeger_badger`. Never delete them without approval.
- Anything outside this project on the host, such as the unrelated process on port 8000 and other projects' containers.
- Captured evidence under `docs/evidence/`.
