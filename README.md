# AI Operations Hub: Self-Serve Customer Admin Portal

AI Operations Hub lets a customer's IT team manage AI prompts, investigate genuine OpenTelemetry traces and update runtime configuration without raising support tickets or depending on the original implementation team. The administration workspace is the product; a minimal **reference application** (a travel and expense Policy Assistant) produces genuine executions to change, trace and recover. Both use one shared AI execution engine.

It runs entirely on one machine (local-first) with React, FastAPI, PostgreSQL, Ollama, OpenTelemetry and Jaeger v2 under Docker Compose. All data is synthetic.

## Status

**Project 12: local synthetic POC demonstrated on 10 December 2026 (owner-reported).**
The FDE submission is due 11 December 2026. Feature scope is frozen. Start with the
[final submission index](docs/project12/README.md) and
[engineering handover](docs/project12/ENGINEERING_HANDOVER.md) for the build identity, measured
results and open checks. This is not customer acceptance or production approval. No prompt or
model is approved for unrestricted use; the release hold and outstanding approvals are unchanged.

Earlier phases (prompt lifecycle, versioned runtime configuration, playground, role-based access,
Trace Explorer, audit history, local handover) are retained; see the
[Phase 5](docs/evidence/phase5/REPORT.md), [Phase 4](docs/evidence/phase4/REPORT.md),
[Phase 3](docs/evidence/phase3/REPORT.md), [Phase 2](docs/evidence/phase2/REPORT.md) and
[Phase 1](docs/evidence/phase1/REPORT.md) reports. The ResolveIT demonstration (ADR-028) is
superseded; its [report](docs/evidence/resolveit-demo/REPORT.md) is kept as history.

## Run it locally (development)

For the **synthetic POC**, follow the [disposable demonstration startup](docs/project12/DEMO_SCRIPT.md#before-you-present-10-minutes).
Do not rebuild the retained stack to reproduce the submission. The separate **customer-mode
profile** is for verification and future authorized handover, not release approval. With both
Compose files only `127.0.0.1:8080` is exposed, and inference is denied with the default empty
model allowlist:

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
4. Open the [admin workspace](http://127.0.0.1:8080/admin), the [reference application](http://127.0.0.1:8080/reference)
   or [Jaeger](http://127.0.0.1:16686). The API is at <http://127.0.0.1:8001>.

Provision other local accounts with `docker compose exec api python -m app.admin create-user <username>`.
They start with no bundles; an administrator grants access from **Access Management**. If the browser
uses a custom port or TLS origin, set `AUTH_ALLOWED_ORIGINS` to the exact origin(s) and set
`AUTH_SECURE_COOKIES=true` when terminating TLS in a reverse proxy.

On upgrade, Compose seeds configuration v1 from `OLLAMA_MODEL`, `OLLAMA_KEEP_ALIVE` and
the `LLM_*` model defaults. Once seeded, these variables no longer change the active settings.
Use **Runtime Configuration** to save or restore a revision; the next execution uses it without a restart.
Use **Playground** to try a saved version, including a draft, without publishing it.

Use **Observability** (bundles with `traces:read`: Support analyst, Prompt manager, Administrator) to
paste the reference ID an employee reports, or to filter executions by time range, outcome,
latency, source, prompt version and configuration version. A trace page explains what failed or
was slow, shows the operation waterfall and safe metadata, and links to the prompt and
configuration history that served it. Message content is never recorded or shown.

Use **Change History** with `audit:read` to filter administrative activity by actor and local
dates, expand a change to compare recorded before/after values, and open the relevant version
or request trace if you have read access to that destination.

To fill the explorer with a synthetic demonstration workload (six reference application questions and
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
