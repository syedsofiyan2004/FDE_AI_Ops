# AI Operations Hub: Self-Serve Customer Admin Portal

AI Operations Hub lets a customer's IT team manage AI prompts, investigate genuine OpenTelemetry traces and update runtime configuration without raising support tickets or depending on the original implementation team. It has two experiences that share one AI execution engine:

1. A lightweight AI support assistant for employees.
2. An admin portal for prompt lifecycle, runtime configuration, trace investigation and audit history.

It runs entirely on one machine (local-first) with React, FastAPI, PostgreSQL, Ollama, OpenTelemetry and Jaeger v2 under Docker Compose. All data is synthetic; the customer in the data, Halcyon Freight Ltd, is fictional.

## Status

**Phase 1 (foundations and vertical slice) is implemented and verified locally, and is awaiting the Phase 1 gate review. Phase 2 has not started.** An employee question goes from the assistant UI through the shared ExecutionEngine to the local Ollama model and back. The same request appears as a genuine trace in Jaeger. The admin portal is not built yet (Phases 2 to 4). The results, evidence and open blockers are in the [Phase 1 report](docs/evidence/phase1/REPORT.md).

## Run it locally

Prerequisites:

- Docker Desktop.
- [Ollama](https://ollama.com) running on the host with `qwen2.5:1.5b` pulled (`ollama pull qwen2.5:1.5b`).

Steps:

1. Copy `.env.example` to `.env` and replace `<SECRET>` with a locally generated password. `.env` is git-ignored.
2. Run `docker compose up --build -d`.
3. Open the assistant at <http://127.0.0.1:8080> and the Jaeger UI at <http://127.0.0.1:16686>. The API is at <http://127.0.0.1:8001>.

Every published port binds to `127.0.0.1` only. The validation gates (lint, type checks, and unit, integration and end-to-end tests) are listed in [AGENTS.md](AGENTS.md#validation-gates-before-a-pull-request).

## Documents

| Document | Purpose |
|---|---|
| [AGENTS.md](AGENTS.md) | Governance profile, engineering standards and validation gates. Read first. |
| [docs/DISCOVERY.md](docs/DISCOVERY.md) | Problem, personas, capabilities, constraints, environment findings, risks and open questions |
| [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) | Functional and non-functional requirements, tagged confirmed, assumed or derived, plus acceptance criteria |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Containers, modules, request flow, data model, telemetry design and security boundaries |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Architecture decision records and the dependency and licence register |
| [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md) | Phases to the Friday 11 December 2026 deadline, exit gates, cut line, risks and blockers |
