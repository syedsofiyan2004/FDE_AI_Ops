# AI Operations Hub: Self-Serve Customer Admin Portal

AI Operations Hub lets a customer's IT team manage AI prompts, investigate genuine OpenTelemetry traces and update runtime configuration without raising support tickets or depending on the original implementation team. It has two experiences that share one AI execution engine:

1. A lightweight AI support assistant for employees.
2. An admin portal for prompt lifecycle, runtime configuration, trace investigation and audit history.

It runs entirely on one machine (local-first) with React, FastAPI, PostgreSQL, Ollama, OpenTelemetry and Jaeger v2 under Docker Compose. All data is synthetic; the customer in the data, Halcyon Freight Ltd, is fictional.

## Status

Phases 1 to 4 were accepted for progression, subject to outstanding governance approvals.
Phase 5 passed the technical checks and is awaiting gate review.
The admin workspace includes prompt lifecycle, versioned runtime configuration, a draft
playground, role-based user access, a Trace Explorer for genuine Jaeger traces and read-only
audit history. Start with the [customer runbook](docs/RUNBOOK.md) and try the
[connected recovery demonstration](docs/DEMO.md) on a disposable local stack.
A customer-facing UI/UX refinement (9 December 2026) reworked the employee assistant and every
admin screen without changing any API; see ADR-026 and its
[evidence and report](docs/evidence/ui-refresh/REPORT.md). It awaits the UI/UX completion gate.
For the FDE demonstration the product is shown as **ResolveIT** (ResolveIT Assistant and
ResolveIT Admin Centre), with deterministic guided help beside the AI assistant (ADR-028).
Rehearse it with the [demonstration runbook](docs/FDE_DEMO_RUNBOOK.md); the
[readiness report](docs/evidence/resolveit-demo/REPORT.md) lists its limits. It awaits the
demonstration readiness gate.
The latest evidence is in the [Phase 5 delivery report](docs/evidence/phase5/REPORT.md);
previous results are in the [Phase 4](docs/evidence/phase4/REPORT.md),
[Phase 1](docs/evidence/phase1/REPORT.md), [Phase 2](docs/evidence/phase2/REPORT.md) and
[Phase 3](docs/evidence/phase3/REPORT.md) reports.

## Run it locally (development)

For **customer handover** use both Compose files; only `127.0.0.1:8080` is exposed:

```sh
docker compose -f docker-compose.yml -f compose.handover.yml up -d --build --wait
```

Follow the [runbook](docs/RUNBOOK.md) for first-time setup, account provisioning, backup,
recovery and upgrades. The development steps below expose additional loopback ports for tests.

Prerequisites:

- Docker Desktop.
- [Ollama](https://ollama.com) running on the host with `qwen2.5:1.5b` pulled (`ollama pull qwen2.5:1.5b`).

Steps:

1. For a fresh install, copy `.env.example` to `.env` and set independent, locally generated
   `POSTGRES_PASSWORD` and `POSTGRES_APP_PASSWORD` values. On upgrade from Phase 1, keep the
   existing owner credentials and add `POSTGRES_APP_PASSWORD` (24–128 characters). Do not
   overwrite the existing `.env` or recreate the database volume.
2. Run `docker compose up --build -d`.
3. Use a terminal to create the first administrator. The CLI asks for a password with hidden
   input; no default account or password is supplied.
   ```sh
   docker compose exec api python -m app.admin bootstrap-admin local-admin
   ```
4. Open the [assistant](http://127.0.0.1:8080), [admin workspace](http://127.0.0.1:8080/admin)
   or [Jaeger](http://127.0.0.1:16686). The API is at <http://127.0.0.1:8001>.

Provision other local accounts with `docker compose exec api python -m app.admin create-user <username>`.
They start with no bundles; an administrator grants access from **User access**. If the browser
uses a custom port or TLS origin, set `AUTH_ALLOWED_ORIGINS` to the exact origin(s) and set
`AUTH_SECURE_COOKIES=true` when terminating TLS in a reverse proxy.

On upgrade, Compose seeds configuration v1 from `OLLAMA_MODEL`, `OLLAMA_KEEP_ALIVE` and
the `LLM_*` model defaults. Once seeded, these variables no longer change the active settings.
Use **Configuration** to save or restore a revision; the next execution uses it without a restart.
Use **Playground** to try a saved version, including a draft, without publishing it.

Use **Traces** (bundles with `traces:read`: Support analyst, Prompt manager, Administrator) to
paste the reference ID an employee reports, or to filter executions by time range, outcome,
latency, source, prompt version and configuration version. A trace page explains what failed or
was slow, shows the operation waterfall and safe metadata, and links to the prompt and
configuration history that served it. Message content is never recorded or shown.

Use **Audit history** with `audit:read` to filter administrative activity by actor and local
dates, expand a change to compare recorded before/after values, and open the relevant version
or request trace if you have read access to that destination.

To fill the explorer with a synthetic demonstration workload (six employee support scenarios and
two playground runs, each confirmed in the explorer), run this from `backend/` with an
administrator account. It asks for the password with hidden input:

```sh
uv run --frozen python -m scripts.demo_workload --username local-admin
```

Every published port binds to `127.0.0.1` only. The validation gates (lint, type checks, and unit, integration and end-to-end tests) are listed in [AGENTS.md](AGENTS.md#validation-gates-before-a-pull-request).

On the reference workstation, run local regression and acceptance from `backend/`:

```sh
uv sync --frozen
uv run --frozen python -m scripts.verify_phase2 --run-disposable --evidence-dir ../docs/evidence/example-new-run
```

Obtain approval for destructive fixture and migration tests before running the verifier. Each
invocation creates a uniquely named local Compose project, named DB, PostgreSQL and Jaeger
volumes, ephemeral loopback ports and distinct credentials without loading the workstation `.env`.
The verifier checks ownership before migrations, fixture resets and browser requests. It never
switches the existing stack or touches the ordinary `aiops_hub` and retained `aiops_hub_test`
databases. An interrupted run leaves only its own resources; remove those only with separately
scoped approval. Use a new capture destination. Handover ports and customer-mode denial are
checked separately from the synthetic browser journeys; no model is approved by those journeys.

## Documents

| Document | Purpose |
|---|---|
| [AGENTS.md](AGENTS.md) | Governance profile, engineering standards and validation gates. Read first. |
| [docs/DISCOVERY.md](docs/DISCOVERY.md) | Problem, personas, capabilities, constraints, environment findings, risks and open questions |
| [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) | Functional and non-functional requirements, tagged confirmed, assumed or derived, plus acceptance criteria |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Containers, modules, request flow, data model, telemetry design and security boundaries |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Architecture decision records and the dependency and licence register |
| [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md) | Phases to the Friday 11 December 2026 deadline, exit gates, cut line, risks and blockers |
| [docs/RUNBOOK.md](docs/RUNBOOK.md) | Customer installation, operation, backup, recovery and upgrades |
| [docs/DEMO.md](docs/DEMO.md) | Connected timeout investigation, recovery and audit walkthrough |
