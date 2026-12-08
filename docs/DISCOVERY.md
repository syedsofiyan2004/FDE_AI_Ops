# Discovery: AI Operations Hub (Self-Serve Customer Admin Portal)

| | |
|---|---|
| Status | Draft for review |
| Date | Tuesday 8 December 2026 |
| Submission deadline | Friday 11 December 2026 |
| Related | [REQUIREMENTS.md](REQUIREMENTS.md), [ARCHITECTURE.md](ARCHITECTURE.md), [DECISIONS.md](DECISIONS.md), [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) |

Every statement is tagged with its source. The same tags are used in all project documents:

- **[C] Confirmed**: stated in the project brief, the workspace governance rules, or a recorded project-owner decision (see the log in [DECISIONS.md](DECISIONS.md)).
- **[A] Assumption**: our working assumption. It needs stakeholder sign-off and may change.
- **[D] Derived**: follows necessarily from one or more confirmed items.
- **[V] Verified**: observed directly on the development machine or a live external API on 8 December 2026. Only technical observations carry this tag; stakeholder requirements and governance fields are never "verified" by us.

**Review status (8 December 2026):** the project owner accepted the local-first modular monolith for this training MVP and directed the amendments recorded in [DECISIONS.md](DECISIONS.md). Everything else still tagged [A] remains an assumption.

## 1. Problem statement

A customer has an AI capability (an employee support assistant) that was built and configured by an implementation team. Today, the customer's IT team cannot safely change the assistant's behaviour or diagnose its problems on their own:

- Changing what the assistant says requires someone who knows where the prompts live and how to deploy them. **[A]**
- Changing runtime behaviour (model, generation limits, timeouts) requires a code or environment change. **[A]**
- When an employee reports a wrong or slow answer, nobody on the customer side can see what actually happened during that request. **[A]**
- Each of these becomes a support ticket for the original implementation team, which adds delay, cost and a single point of knowledge. **[D]** (inferred from the brief's objective of removing this dependency; the current ticket volume is unknown)

**Business objective [C]:** let the customer's IT team manage AI prompts, investigate genuine OpenTelemetry traces and update runtime configuration without raising support tickets or depending on the original implementation team.

## 2. Personas and the job each needs done

| Persona | Job to be done | Source |
|---|---|---|
| Employee | Get a quick, correct answer to a workplace IT question without waiting for the service desk. | [C] (employee-facing assistant) |
| Customer IT admin | Draft, review, publish and roll back the assistant's prompts; change runtime settings safely. | [C] (prompt lifecycle and configuration management) |
| IT support analyst | Take an employee's complaint ("the answer was wrong or slow"), find the exact request and see which prompt version, model, latency and errors were involved. | [C] (trace investigation) |
| Security or compliance auditor | See who changed which prompt or setting, when, and what the previous value was. | [C] (audit history) |
| Minfy implementation team | Hand over a system the customer can run without them; be consulted only for genuine defects. | [D] from the business objective |
| Local platform operator | Start, stop, upgrade and back up the stack on a single machine with Docker Compose. | [D] from the local-first constraint |

The IT admin, support analyst and auditor may be the same person in a small IT team. Separate roles still matter so that the auditor can be read-only and publishing can be restricted. **[A]**

## 3. Capability breakdown

The brief describes two experiences that share one AI execution engine. **[C]** Broken down into capabilities:

| # | Capability | What it covers | Source |
|---|---|---|---|
| 1 | Shared AI execution engine | Resolve the active prompt version, call the local model, return the result, and emit OpenTelemetry spans. It is the only path to the model for both experiences. | [C] |
| 2 | Employee assistant | A lightweight chat UI for employees, backed by the engine. | [C] |
| 3 | Prompt lifecycle | Versioned prompts with draft, active and archived states, publish and rollback. | [C] (lifecycle management); states are [A] |
| 4 | Runtime configuration | Validated, versioned settings such as the model name, temperature, output limit and timeout, editable by admins and applied without a redeploy. | [C] (configuration management); setting list is [A] |
| 5 | Trace investigation | Search and inspect genuine traces from Jaeger, filtered by time, prompt version, outcome and latency. | [C] |
| 6 | Audit history | An append-only record of every administrative change, with the actor, time and before and after values. | [C] |
| 7 | Identity and access | Authentication and roles for the admin portal. This cross-cuts capabilities 3 to 6. | [D] because audit history needs an actor, and prompt changes must not be open to anyone on the network |
| 8 | Observability foundation | The OpenTelemetry SDK, instrumentation, OTLP export and Jaeger v2 storage. | [C] |

## 4. Constraints

| Constraint | Source |
|---|---|
| Local-first. Do not provision AWS or any other cloud infrastructure. | [C] |
| Stack: React, TypeScript, Vite, Tailwind CSS, shadcn/ui, Python 3.12, FastAPI, PostgreSQL, SQLAlchemy, Alembic, Ollama, OpenTelemetry, Jaeger v2, Docker Compose. | [C] |
| Prefer a modular monolith and avoid unnecessary infrastructure. | [C] |
| Synthetic customer data only. | [C] |
| No fake telemetry, placeholder operational statistics, unnecessary features or non-functional UI controls. | [C] |
| Do not start the full prompt-management or configuration-management UI until the first vertical slice works. | [C] |
| Pin compatible dependency versions, validate external API contracts and document architectural decisions. | [C] |
| Submission deadline Friday 11 December 2026: today plus three working days. | [C] |
| Minfy governance: no secrets or personal data in code, prompts or logs; flag copyleft licences; ask for approval before destructive, deployment, migration or infrastructure commands. | [C] (workspace rules) |
| Model inference must stay on the local machine. A cloud-routed model breaks the local-first constraint. | [D] from local-first |

## 5. Environment findings

These were observed on the development workstation on 8 December 2026. **[V]**

| Area | Finding | Consequence |
|---|---|---|
| Hardware | 11th Gen Intel Core i5-1135G7 (4 cores, 8 threads), 15.7 GB RAM, Intel Iris Xe integrated graphics, no NVIDIA GPU. | Inference runs on the CPU. Only small models (1.5B to 4B parameters) are practical. Expect answers to take seconds, not milliseconds. |
| Model | `qwen2.5:1.5b` (986 MB, Q4_K_M quantisation, Apache-2.0 licence) was pulled and answered a live `/api/chat` request correctly. Cold load took about 4 s; a two-token reply took about 0.05 s of generation once loaded. | A viable default. A cold start adds several seconds to the first request. |
| Ollama | Ollama 0.40.19 runs natively on the Windows host at `localhost:11434`. | The API container must reach the host (`host.docker.internal`). |
| Cloud model risk | The pre-installed `kimi-k2.6:cloud` model is listed by `/api/tags` with `remote_host: https://ollama.com:443`. | Selecting it would send employee prompts off the machine. The engine must refuse remote models. |
| Docker | Docker Desktop server 29.1.3, Compose v2.40.3. | Compose is available for Postgres, Jaeger, API and web. |
| Ports | Port 8000 is held by an unrelated Python process. Ports 5432, 5173, 8001, 8080, 16686, 4317, 4318 and 13133 are free. | The API is published on 8001. Nothing unrelated gets stopped. |
| Runtimes | Python 3.12.13 installed through uv 0.11.8; system Python is 3.14. Node 26.5.0, npm 11.17.0. | The backend pins Python 3.12 explicitly. |
| Registries | npm, PyPI, Docker Hub, the Ollama registry and GitHub raw content are reachable. | Versions and contracts can be verified (see [DECISIONS.md](DECISIONS.md)). |
| Previous containers | Three stopped containers from an unrelated project. | Leave untouched. Use a distinct Compose project name. |

## 6. Risks

| ID | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| R1 | CPU-only inference is slow, especially on cold start. | High | Medium | Small default model, `keep_alive` to keep the model loaded, an output-token cap, a clear loading state in the UI, and real latency recorded in traces. |
| R2 | A small model gives wrong or invented answers. | High | Medium | Narrow system prompt grounded in a synthetic policy, an instruction to say "not sure" and escalate, an "AI may be inaccurate" notice, and prompt versioning so admins can improve it quickly. |
| R3 | Prompt injection by an employee. | Medium | Medium | Keep the system prompt in the system role, never concatenate user text into it, give the assistant no tools or actions in this release, and cap input length. |
| R4 | Personal data in traces, logs or error responses. Employees may type names or other personal details, and upstream errors may echo them. | Medium | High | Message content is never recorded on spans in the MVP (no switch exists). Errors, logs and span events carry stable codes only, never user input or raw upstream error text. |
| R5 | Traces lost when Jaeger restarts (the default all-in-one storage is in memory). | High | Medium | Jaeger v2 with Badger local storage on a Docker volume. |
| R6 | Admin portal reachable without authentication. | Medium | High | Bind every port to 127.0.0.1. Ship authentication and roles before any admin write endpoint exists. |
| R7 | A cloud-routed Ollama model is configured by mistake, or a local model is later replaced by a cloud one. | Low | High | The engine re-checks the model against `/api/tags` on every request (no cached verification), refuses cloud-style names and remote entries, only talks to allow-listed local Ollama hosts, and rejects replies from a different model. |
| R8 | Schedule: four days for eight capabilities. | High | High | Vertical-slice-first plan, strict phase gates, and a documented cut line (see [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md)). |
| R9 | Version drift in fast-moving dependencies (for example, TypeScript 7.0 is not yet supported by `typescript-eslint`). | Medium | Medium | Exact pins, a lockfile per language, and compatibility checks recorded in [DECISIONS.md](DECISIONS.md). |

## 7. Open questions for stakeholders

Each open question has a working assumption so delivery can continue. The assumption is recorded in [REQUIREMENTS.md](REQUIREMENTS.md) or [DECISIONS.md](DECISIONS.md).

| ID | Question | Working assumption |
|---|---|---|
| Q1 | Which identity provider should the admin portal use (corporate SSO through OIDC, or local accounts)? | Local accounts with Argon2id password hashes and server-side sessions; OIDC later (ADR-020). |
| Q2 | One deployment per customer, or one deployment serving many customers? | One deployment per customer (ADR-019). |
| Q3 | Which admin roles are needed? | Granular permissions in the backend, assigned through four simple role bundles: Support analyst, Prompt manager, Auditor and Administrator (project-owner direction; bundle contents are an assumption, see ADR-022). |
| Q4 | Does publishing a prompt need a second person to approve it (four-eyes)? | Not in this release. The audit trail records who published. |
| Q5 | How long must traces and audit records be kept? | Traces 7 days (Badger TTL); audit records indefinitely. |
| Q6 | May prompt and response text be captured in traces for investigation? | **Decided for the MVP:** no. Content capture stays disabled throughout the MVP and no switch is provided (project-owner decision, 8 December 2026). |
| Q7 | Do employees need to sign in to use the assistant? | Not in this release; the assistant is reachable only from the local machine. |
| Q8 | Which languages must the assistant support? | English only. |
| Q9 | What answer latency is acceptable to employees on CPU-only hardware? | p95 of 30 s or less for a typical question on the reference workstation, to be measured rather than promised. |

## 8. Outstanding approvals

These are not findings. They are approvals that nobody has given yet, and the project proceeds on the stated assumption until they arrive.

| ID | Approval needed | From | Current assumption |
|---|---|---|---|
| OA1 | Engagement ID, Cursor team and delivery lead for the governance profile | Delivery lead | Fields left blank and marked outstanding in [AGENTS.md](../AGENTS.md) |
| OA2 | Confirmation of the governance profile chosen by the project owner (internal project, Tier 3, AI use permitted, AI disclosure required) | Delivery lead | Profile applies as chosen |
| OA3 | Publishing the repository publicly with Public data classification | Minfy IT Security | Project-owner decision applies; only synthetic, non-confidential content is committed |
| OA4 | Docker Desktop commercial licence for Minfy | Minfy IT | Used for local development only |
| OA5 | Acceptance of each ADR still marked Proposed in [DECISIONS.md](DECISIONS.md) | Project owner | Implementation authorised for Phase 1 |
| OA6 | Answers to open questions Q1, Q2, Q4, Q5, Q7, Q8 and Q9 | Stakeholders | Working assumptions in section 7 |

## 9. Success measures

These measures show whether the business objective is being met. They are definitions only. No baseline exists yet, and none is invented here.

| Measure | Definition | Data source once built |
|---|---|---|
| Self-served changes | Share of prompt and configuration changes made by customer IT without a ticket to the implementation team. | Audit history, compared with the ticket log (external). |
| Change lead time | Time from creating a prompt draft to that version going active. | Audit history (draft-created and published events). |
| Time to diagnose | Time from an employee's reference ID to the analyst finding the matching trace and its cause. | Measured in user testing. |
| Assistant reliability | Share of assistant requests that end without an error. | Genuine spans in Jaeger (span status and `error.type`). |
| Assistant latency | p50 and p95 duration of `ai_engine.execute`. | Genuine spans in Jaeger. |
