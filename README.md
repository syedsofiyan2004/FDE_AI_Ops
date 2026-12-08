# AI Operations Hub: Self-Serve Customer Admin Portal

AI Operations Hub lets a customer's IT team manage AI prompts, investigate genuine OpenTelemetry traces and update runtime configuration without raising support tickets or depending on the original implementation team. It has two experiences that share one AI execution engine:

1. A lightweight AI support assistant for employees.
2. An admin portal for prompt lifecycle, runtime configuration, trace investigation and audit history.

It runs entirely on one machine (local-first) with React, FastAPI, PostgreSQL, Ollama, OpenTelemetry and Jaeger v2 under Docker Compose. All data is synthetic; the customer in the data, Halcyon Freight Ltd, is fictional.

## Status

**Phase 0: documentation, awaiting review. The application is not runnable yet.** Implementation starts once the documents below are approved. `backend/` holds an unreviewed spike that has never been run.

## Documents

| Document | Purpose |
|---|---|
| [AGENTS.md](AGENTS.md) | Governance profile, engineering standards and validation gates. Read first. |
| [docs/DISCOVERY.md](docs/DISCOVERY.md) | Problem, personas, capabilities, constraints, environment findings, risks and open questions |
| [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) | Functional and non-functional requirements, tagged confirmed, assumed or derived, plus acceptance criteria |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Containers, modules, request flow, data model, telemetry design and security boundaries |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Architecture decision records and the dependency and licence register |
| [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md) | Phases to the Friday 11 December 2026 deadline, exit gates, cut line, risks and blockers |
