# AI Operations Hub: Self-Serve Customer Admin Portal

AI Operations Hub lets a customer's IT team manage AI prompts, investigate genuine OpenTelemetry traces and update runtime configuration without raising support tickets or depending on the original implementation team. It has two experiences that share one AI execution engine:

1. A lightweight AI support assistant for employees.
2. An admin portal for prompt lifecycle, runtime configuration, trace investigation and audit history.

It runs entirely on one machine (local-first) with React, FastAPI, PostgreSQL, Ollama, OpenTelemetry and Jaeger v2 under Docker Compose. All data is synthetic; the customer in the data, Halcyon Freight Ltd, is fictional.

## Status

**Phase 2 technical checks passed. Gate review is pending.** Phase 1 was accepted for
progression, subject to outstanding governance approvals. Phase 2 adds local admin sign-in,
permission bundles, audit events and prompt lifecycle management. The assistant still uses the
same execution pipeline with genuine traces in Jaeger. Runtime configuration, playground and
trace investigation are not yet available in the admin workspace. See the
[Phase 1 report](docs/evidence/phase1/REPORT.md) and [Phase 2 report](docs/evidence/phase2/REPORT.md)
for verification and outstanding governance items.

## Run it locally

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

Every published port binds to `127.0.0.1` only. The validation gates (lint, type checks, and unit, integration and end-to-end tests) are listed in [AGENTS.md](AGENTS.md#validation-gates-before-a-pull-request).

On the reference workstation, run the full Phase 2 verification from `backend/`:

```sh
uv sync --frozen
uv run --frozen python -m scripts.verify_phase2 --evidence-dir ../docs/evidence/phase2-run
```

The verifier temporarily points Compose at the disposable `aiops_hub_test` database, rebuilds
that test schema, creates fresh synthetic accounts, and restores the application stack afterward.
Run it only with the local project stack available for testing. Omit `--evidence-dir` to run
without publishing repository evidence. The verifier never overwrites an existing capture.

## Documents

| Document | Purpose |
|---|---|
| [AGENTS.md](AGENTS.md) | Governance profile, engineering standards and validation gates. Read first. |
| [docs/DISCOVERY.md](docs/DISCOVERY.md) | Problem, personas, capabilities, constraints, environment findings, risks and open questions |
| [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) | Functional and non-functional requirements, tagged confirmed, assumed or derived, plus acceptance criteria |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Containers, modules, request flow, data model, telemetry design and security boundaries |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Architecture decision records and the dependency and licence register |
| [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md) | Phases to the Friday 11 December 2026 deadline, exit gates, cut line, risks and blockers |
