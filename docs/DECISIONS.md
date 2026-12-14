# Decisions: AI Operations Hub

| | |
|---|---|
| Status | Reviewed 8 December 2026. ADRs explicitly accepted or directed by the project owner are **Accepted**; the rest are **Proposed (implementation authorised)**: approved to build in Phase 1 but not yet formally accepted (outstanding approval OA5 in [DISCOVERY.md](DISCOVERY.md#8-outstanding-approvals)). |
| Date | Tuesday 8 December 2026 |
| Related | [DISCOVERY.md](DISCOVERY.md), [REQUIREMENTS.md](REQUIREMENTS.md), [ARCHITECTURE.md](ARCHITECTURE.md), [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) |

Tags **[C]**, **[A]**, **[D]** and **[V]** have the meanings defined in [DISCOVERY.md](DISCOVERY.md). To change a decision, add a new ADR that supersedes the old one; do not rewrite accepted ADRs.

## Stakeholder decisions recorded so far

| Date | Decision | Made by |
|---|---|---|
| 8 Dec 2026 | Local-only runtime operations approved for Phase 1: start Docker Desktop, `docker compose up`, Alembic migrations against the local container database, `git init` with no remote. | Project owner |
| 8 Dec 2026 | Default local model: `qwen2.5:1.5b`. | Project owner |
| 8 Dec 2026 | Governance profile chosen as internal Minfy project, Tier 3, synthetic data only. **Outstanding approval:** delivery-lead confirmation of the profile and the missing governance fields (OA1, OA2). | Project owner (choice); delivery lead (approval outstanding) |
| 8 Dec 2026 | Documentation first. Implementation waits for review of these documents. | Project owner |
| 8 Dec 2026 | Keep the partial backend code already written as an unreviewed spike, to be checked against the approved ADRs before use. | Project owner |
| 8 Dec 2026 | Five documents in `docs/`; `AGENTS.md` and `README.md` at the repository root. | Project owner |
| 8 Dec 2026 | Publish the repository publicly at `github.com/syedsofiyan2004/FDE_AI_Ops`; data classification becomes Public (synthetic data only). **Outstanding approval:** Minfy IT Security (OA3). | Project owner |
| 8 Dec 2026 | Review: the local-first modular monolith is accepted for this training MVP; keep the stack; no AWS or other cloud infrastructure. | Project owner |
| 8 Dec 2026 | Review amendments: content capture disabled for the whole MVP; stronger local-model guard with no stale cached verification; Ollama connectivity validated from inside the API container first; errors and exception telemetry must not expose input or raw upstream content; minimal playground stays in scope; granular backend permissions with simple role bundles; cut line reconciled with mandatory security and acceptance criteria; unconfirmed requirements and governance fields treated as assumptions or outstanding approvals. | Project owner |
| 8 Dec 2026 | Phase 1 technical implementation accepted for progression on merged `main`. Tasks 2.1–2.6 authorised with the documented role bundles. Governance approvals remain outstanding; stop at the Phase 2 gate. | Project owner |
| 8 Dec 2026 | Phase 3 technical implementation accepted for progression, subject to the documented governance approvals. Tasks 4.1–4.3 authorised as a customer-facing Trace Explorer on genuine Jaeger API v3 data, with filters for time range, status, latency, execution source, prompt version and configuration version; links to prompt and configuration history; a synthetic demonstration workload; no AWS, RAG or unrelated ITSM features. Stop at the Phase 4 gate; no push without approval. | Project owner |
| 8 Dec 2026 | Phase 4 technical implementation accepted for progression, subject to outstanding governance approvals. Phase 5 authorised for audit history, hardening, trace outcome review, local handover, a connected timeout-recovery demo and technical delivery. No streaming, response-quality evaluation, broad UI redesign or remote push. | Project owner |
| 9 Dec 2026 | A UI/UX refinement (FDE Project 12) is authorised on the existing React, TypeScript, Vite and shadcn application and its real APIs: Linear-like information density, a Langfuse-like prompt and trace workflow, restrained CSS micro-interactions and the existing blue theme. P0 first, then P1 where feasible; no new dependency, no new backend functionality, no push or merge without approval; stop at the UI/UX completion gate. See ADR-026. | Project owner |
| 14 Dec 2026 | Knowledge Base and RAG implementation authorised as a feature request (ADR-032 to ADR-040): pull `nomic-embed-text`, build pgvector 0.8.7 into the pinned PostgreSQL image, parse PDF with `pypdf` in an isolated subprocess and DOCX with the standard library, work on verified disposable stacks only. The full guarded regression on its own stack was **not** authorised. The request does not replace the outstanding organisational approvals. | Project owner |
| 14 Dec 2026 | Bedrock reconciliation (ADR-041): the application may load the existing Bedrock credential from the local `.env` through server-side injection; agents verify its presence without reading it. The owner confirmed that the `BEDROCK_GATE` sign-offs are recorded but **supplied no reference**; the trial stack records exactly that. After read-only discovery the owner approved six more targets (Mistral Large 3, Ministral 3 14B, Qwen3 235B A22B 2507, DeepSeek V3.2, Nova Pro, Nova Micro) and a ceiling of 400 Bedrock requests for the comparison. Models that need an AWS agreement or use-case form are skipped. | Project owner |

## ADR index

| ADR | Title | Status |
|---|---|---|
| [ADR-001](#adr-001-modular-monolith) | Modular monolith | Accepted |
| [ADR-002](#adr-002-ollama-runs-natively-on-the-host) | Ollama runs natively on the host | Proposed (implementation authorised) |
| [ADR-003](#adr-003-default-model-qwen2515b) | Default model `qwen2.5:1.5b` | Accepted (model chosen by project owner) |
| [ADR-004](#adr-004-asyncpg-instead-of-psycopg) | `asyncpg` instead of `psycopg` | Proposed (implementation authorised) |
| [ADR-005](#adr-005-jaeger-2230-all-in-one-with-badger-storage-over-otlphttp) | Jaeger 2.23.0 all-in-one with Badger storage over OTLP/HTTP | Proposed (implementation authorised) |
| [ADR-006](#adr-006-validate-external-api-contracts) | Validate external API contracts | Accepted (required by the brief) |
| [ADR-007](#adr-007-genai-semantic-conventions-without-message-content) | GenAI semantic conventions without message content | Accepted (amended in review) |
| [ADR-008](#adr-008-local-model-guard-on-every-request) | Local-model guard on every request | Accepted (amended in review) |
| [ADR-009](#adr-009-immutable-prompt-versions-with-one-active-version-enforced-by-the-database) | Immutable prompt versions with one active version enforced by the database | Proposed (implementation authorised) |
| [ADR-010](#adr-010-runtime-configuration-owns-model-parameters) | Runtime configuration owns model parameters | Proposed (implementation authorised) |
| [ADR-011](#adr-011-stateless-bounded-conversation-history) | Stateless, bounded conversation history | Proposed (implementation authorised) |
| [ADR-012](#adr-012-non-streaming-responses-in-phase-1) | Non-streaming responses in Phase 1 | Proposed (implementation authorised) |
| [ADR-013](#adr-013-typescript-603-instead-of-70) | TypeScript 6.0.3 instead of 7.0 | Proposed (implementation authorised) |
| [ADR-014](#adr-014-one-origin-through-nginx) | One origin through nginx | Proposed (implementation authorised) |
| [ADR-015](#adr-015-migrations-run-in-a-one-shot-compose-service) | Migrations run in a one-shot Compose service | Proposed (implementation authorised) |
| [ADR-016](#adr-016-localhost-only-ports-api-on-8001) | Localhost-only ports; API on 8001 | Proposed (implementation authorised) |
| [ADR-017](#adr-017-postgresql-187) | PostgreSQL 18.7 | Proposed (implementation authorised) |
| [ADR-018](#adr-018-trace-investigation-through-the-backend-not-an-embedded-jaeger-ui) | Trace investigation through the backend, not an embedded Jaeger UI | Proposed; read auditing superseded by ADR-024 |
| [ADR-019](#adr-019-one-deployment-per-customer) | One deployment per customer | Proposed, assumption |
| [ADR-020](#adr-020-local-admin-accounts-with-argon2id-and-server-side-sessions) | Local admin accounts with Argon2id and server-side sessions | Proposed, assumption |
| [ADR-021](#adr-021-safe-errors-and-exception-telemetry) | Safe errors and exception telemetry | Accepted (directed in review) |
| [ADR-022](#adr-022-granular-permissions-assigned-through-role-bundles) | Granular permissions assigned through role bundles | Accepted; bundle contents confirmed for Phase 2 |
| [ADR-023](#adr-023-phase-2-local-admin-security) | Phase 2 local admin security | Implemented for the local training MVP |
| [ADR-024](#adr-024-bounded-metadata-only-trace-explorer) | Bounded, metadata-only Trace Explorer | Implemented for the local training MVP (Phase 4) |
| [ADR-025](#adr-025-phase-5-local-handover-and-audit) | Local handover, admission control and audit review | Implemented; awaiting gate review (Phase 5) |
| [ADR-026](#adr-026-customer-ui-refinement) | Customer UI refinement | Implemented; awaiting the UI/UX completion gate |
| [ADR-027](#adr-027-application-integrity-boundaries) | Application integrity boundaries | Implemented; retained release hold unchanged |
| [ADR-028](#adr-028-resolveit-employee-experience-and-client-side-guided-support) | ResolveIT employee experience and client-side guided support | Implemented for the FDE demonstration; awaiting the demonstration readiness gate |
| [ADR-029](#adr-029-project-12-scope-correction-ai-operations-hub-and-a-policy-reference-application) | Project 12 scope correction | Implemented; "no RAG" sentence superseded by ADR-032 |
| [ADR-030](#adr-030-proposed-regional-amazon-bedrock-provider-exception) | Regional Amazon Bedrock provider exception | Implemented as a disabled-by-default trial; extended by ADR-041 |
| [ADR-031](#adr-031-two-person-prompt-publication-within-the-existing-roles) | Two-person prompt publication within the existing roles | Implemented (project-owner request, 11 December 2026) |
| [ADR-032](#adr-032-knowledge-base-module-behaviour-separated-from-knowledge) | Knowledge Base module; behaviour separated from knowledge | Implemented on disposable stacks; awaiting the demonstration-readiness gate |
| [ADR-033](#adr-033-pgvector-in-the-existing-postgresql-with-exact-hybrid-search) | pgvector in the existing PostgreSQL with exact hybrid search | Implemented on disposable stacks |
| [ADR-034](#adr-034-local-embeddings-through-ai_engine-with-the-adr-008-guard) | Local embeddings through `ai_engine` with the ADR-008 guard | Implemented on disposable stacks |
| [ADR-035](#adr-035-immutable-knowledge-revisions-and-contributor-independent-approval) | Immutable knowledge revisions and contributor-independent approval | Implemented on disposable stacks |
| [ADR-036](#adr-036-grounded-generation-verified-citations-and-code-owned-abstention) | Grounded generation, verified citations and code-owned abstention | Implemented on disposable stacks |
| [ADR-037](#adr-037-retrieval-telemetry-without-content) | Retrieval telemetry without content | Implemented on disposable stacks |
| [ADR-038](#adr-038-knowledge-egress-policy-for-cloud-generation) | Knowledge egress policy for cloud generation | Implemented; amended by ADR-041 |
| [ADR-039](#adr-039-controlled-generation-settings) | Controlled generation settings | Implemented on disposable stacks |
| [ADR-040](#adr-040-superseded-sections-are-not-evidence) | Superseded sections are not evidence | Implemented on disposable stacks |
| [ADR-041](#adr-041-one-rag-pipeline-for-ollama-and-bedrock) | One RAG pipeline for Ollama and Bedrock | Implemented on a disposable trial stack; organisational sign-off references outstanding |

---

## ADR-001: Modular monolith

- **Status:** Accepted (project-owner review, 8 December 2026)
- **Context:** The brief asks for a modular monolith and minimal infrastructure **[C]**. Both experiences must share one AI execution engine **[C]**. The deadline is four days away.
- **Decision:** One FastAPI service with internal modules (`ai_engine`, `prompts`, `assistant`, `health`; later `iam`, `audit`, `runtime_config`, `trace_query`), one PostgreSQL database and one React app. Module boundaries follow [ARCHITECTURE.md section 4](ARCHITECTURE.md#4-modules-inside-the-api).
- **Alternatives:** Separate services for the assistant, admin and engine were rejected: more deployables, network contracts and failure modes, with no benefit on one machine. A separate admin backend was rejected because it would duplicate or bypass the shared engine.
- **Consequences:** One image to build and run. Boundaries depend on review discipline until an import-linter check is added (P5 candidate). Modules can be extracted later if scale ever requires it.
- **Requirements:** FR-ENG-01, NFR-MNT-01.

## ADR-002: Ollama runs natively on the host

- **Status:** Proposed (implementation authorised). Gate: connectivity from inside the `api` container is validated before any other Phase 1 work (AC-S15).
- **Context:** Ollama 0.40.19 is already installed natively on the Windows workstation **[V]**. The machine has no discrete GPU **[V]**, so a container brings no acceleration and would store a second copy of the model.
- **Decision:** The API calls `OLLAMA_BASE_URL`. Under Compose the default is `http://host.docker.internal:11434`, with `extra_hosts: host.docker.internal:host-gateway` for Linux hosts. An optional `ollama` Compose profile using `ollama/ollama:0.40.19` (tag confirmed on Docker Hub **[V]**) serves hosts without a native install.
- **Alternatives:** Ollama always in Compose was rejected for this workstation for the reasons above; it remains available through the profile.
- **Consequences:** The operator must keep host Ollama running. **To verify in P1:** Ollama listens on `127.0.0.1` by default; Docker Desktop forwards `host.docker.internal` to the host, but this must be confirmed from inside the `api` container. On Linux, `OLLAMA_HOST` may need to listen on the Docker bridge address.
- **Requirements:** FR-ENG-03, NFR-LOC-01.

## ADR-003: Default model `qwen2.5:1.5b`

- **Status:** Accepted (model chosen by the project owner on 8 December 2026)
- **Context:** CPU-only inference on 4 cores and 16 GB RAM **[V]**. Governance requires a known, non-copyleft licence **[C]**.
- **Decision:** Default model `qwen2.5:1.5b`: 986 MB, Q4_K_M, Apache-2.0 licence confirmed through Ollama `/api/show` **[V]**. It answered a live `/api/chat` call correctly **[V]**. The model is configurable (environment variable in P1, runtime configuration in P3).
- **Alternatives (licences from model cards, not re-verified this session):** `qwen3:1.7b` (Apache-2.0; better reasoning but its thinking mode must be turned off to control latency); `llama3.2:3b` (Llama 3.2 Community Licence; about 2 GB and slower on this CPU).
- **Consequences:** Fast enough for interactive use on CPU, but with limited reasoning quality (risk R2). The prompt keeps answers short and grounded in the synthetic policy.
- **Requirements:** FR-ENG-03, NFR-PERF-01.

## ADR-004: `asyncpg` instead of `psycopg`

- **Status:** Proposed (implementation authorised)
- **Context:** `psycopg` 3.3.9 is licensed LGPL-3.0-only **[V]**, which governance rule 8 requires us to flag as copyleft. `asyncpg` 0.32.0 is Apache-2.0 and publishes CPython 3.12 wheels for Linux (x86_64, aarch64, musl) and Windows **[V]**.
- **Decision:** SQLAlchemy's async engine with `asyncpg` for both the application and Alembic (async `env.py` using `run_sync`).
- **Alternatives:** `psycopg` 3 (sync and async in one driver) was rejected because of the licence flag. `pg8000` (BSD-3-Clause, pure Python) was considered but offers no async support.
- **Consequences:** The code is async throughout. SQLAlchemy's `asyncio` extra pulls in `greenlet` (MIT AND PSF-2.0). One-off scripts use `asyncio.run`. If the reviewer clears LGPL dynamic linking, this ADR can be revisited.
- **Requirements:** NFR-SEC-06.

## ADR-005: Jaeger 2.23.0 all-in-one with Badger storage over OTLP/HTTP

- **Status:** Proposed (implementation authorised)
- **Context:** The brief requires Jaeger v2 **[C]**. The default all-in-one configuration keeps traces in memory, so a restart erases investigation history (risk R5). Jaeger 2.23.0 is the latest tag on Docker Hub **[V]**, and its repository ships `cmd/jaeger/config-badger.yaml` **[V]**.
- **Decision:** Run `jaegertracing/jaeger:2.23.0` with a configuration derived from the upstream Badger example: one Badger trace store on a named volume with a 168-hour span TTL, OTLP gRPC and HTTP receivers, `jaeger_query` and `healthcheckv2`. The Python SDK exports over OTLP/HTTP (protobuf) to port 4318.
- **Alternatives:** In-memory storage was rejected because traces are lost on restart. Elasticsearch, OpenSearch or Cassandra were rejected as unnecessary infrastructure. An OpenTelemetry Collector in front of Jaeger adds a hop with no current benefit; reconsider if metrics or logs are added. OTLP/gRPC would add a `grpcio` dependency for no gain.
- **Consequences:** One extra volume. Badger is single-node, which suits a local deployment. The configuration file must be rechecked on Jaeger upgrades.
- **Requirements:** FR-ENG-04, NFR-REL-02.

## ADR-006: Validate external API contracts

- **Status:** Accepted (required by the brief)
- **Context:** The brief requires validating external API contracts **[C]**. The system depends on two external APIs: Ollama and Jaeger's query API.
- **Decision:** Every external response is parsed by a Pydantic model that rejects missing or mistyped required fields and ignores unknown extra fields. A response that fails validation becomes error `ai_backend_invalid_response` (HTTP 502), never a silent misbehaviour. Contract tests run against the live services in the integration and end-to-end suites.
- **Verified contracts [V]:**
  - **Ollama 0.40.19 `POST /api/chat`** (non-streaming) returns `model`, `created_at`, `message.role`, `message.content`, `done`, `done_reason`, `total_duration`, `load_duration`, `prompt_eval_count`, `prompt_eval_cached_count`, `prompt_eval_duration`, `eval_count`, `eval_duration`. Durations are in nanoseconds.
  - **Ollama errors:** an unknown model returns HTTP 404 with body `{"error": "model '<name>' not found"}`.
  - **Ollama `GET /api/tags`** returns `models[]`, each with `name`, `model` and `details`; cloud models also carry `remote_model` and `remote_host`.
  - **Jaeger 2.23.0 API v3** routes `GET /api/v3/traces/{trace_id}`, `GET /api/v3/traces`, `GET /api/v3/services` and `GET /api/v3/operations`, confirmed in `http_gateway.go`. Trace responses are wrapped as `{"result": {"resourceSpans": [...]}}`, confirmed in the `GetTrace.json` snapshot.
  - **Jaeger 2.23.0 search parameters** (verified in Phase 4 against `query_parser.go` and the running container): `query.serviceName` is required (missing: HTTP 501); `query.startTimeMin` and `query.startTimeMax` are required RFC 3339 times (missing: 400); optional `query.operationName`, `query.durationMin` and `query.durationMax` (Go durations such as `1500000us`), `query.searchDepth` (1 to 10,000; 10,001 returns 400) and `query.attributes` (a JSON object of string values). An empty result is HTTP 404 `{"error": {"httpCode": 404, "message": "No traces found"}}`, and so is an unknown trace ID. Integer attributes match their decimal string, `error=true` matches traces with an error span, and array attributes come back as JSON strings (for example `gen_ai.response.finish_reasons` is `'["stop"]'`). The duration filter is satisfied by any span in the trace, so it is a superset filter. Details are in [ARCHITECTURE.md section 7.7](ARCHITECTURE.md#77-jaeger-api-v3-contract-used-by-trace-investigation-p4).
- **Phase 4 implementation:** Jaeger responses that break the contract become `trace_store_invalid_response` (HTTP 502) rather than reusing the model error code; connection failures, timeouts and Jaeger 5xx responses become `trace_store_unavailable` (HTTP 503). Neither carries Jaeger's response body. Live contract tests cover every parameter rule listed above.
- **Consequences:** Upstream changes surface as clear errors and failing contract tests.
- **Requirements:** FR-ENG-07, FR-TRC-04.

## ADR-007: GenAI semantic conventions without message content

- **Status:** Accepted (amended in project-owner review, 8 December 2026)
- **Context:** Traces must be genuine and useful for investigation **[C]**, but employee messages may contain personal data (risk R4). The project owner decided that content capture stays disabled for the whole MVP **[C]**. In `opentelemetry-semantic-conventions` 0.67b1, `gen_ai.provider.name` replaces the deprecated `gen_ai.system`, and `ollama` is not one of the well-known provider values **[V]**.
- **Decision:** The engine creates a CLIENT span named `chat {model}` with `gen_ai.*` attributes (operation, provider `ollama`, request and response model, temperature, max tokens, finish reasons, token usage) plus `server.*`, `aiops.*` and measured `ollama.*` durations. The content attributes `gen_ai.system_instructions`, `gen_ai.input.messages` and `gen_ai.output.messages` are **not implemented** in the MVP: no code path sets them and no setting enables them. All attribute names live in one module.
- **Alternatives:** An opt-in content-capture switch (the original proposal) was removed in review. Third-party LLM auto-instrumentation libraries were rejected: an extra dependency, less control over attributes, and some capture content by default.
- **Phase 4 implementation:** The four measured `ollama.*` duration attribute names moved into the central semantic-conventions module so that the Trace Explorer reads exactly the names the engine writes.
- **Consequences:** Analysts see metadata, timings and token counts, never text. Reintroducing content capture after the MVP needs a new ADR with a privacy review. The GenAI conventions are still incubating, so attribute names may change on upgrade; keeping them in one module limits the impact.
- **Requirements:** FR-ENG-04, NFR-OBS-02, NFR-OBS-03.

## ADR-008: Local-model guard on every request

- **Status:** Accepted (amended in project-owner review, 8 December 2026). The local-only premise has one opt-in exception for the synthetic Bedrock trial (ADR-030, ADR-041); every Ollama check below is unchanged and Ollama stays the default.
- **Context:** `kimi-k2.6:cloud` is installed and `/api/tags` reports it with `remote_host: https://ollama.com:443` **[V]**. Using it would send employee prompts off the machine, breaking local-first **[C]**. The original proposal cached a model's "local" verification per process, which could go stale if the host's model changed; the review asked for a stronger guard **[C]**.
- **Decision:** Four layers, all checked in the Ollama adapter before every chat request, with no caching:
  1. **Local endpoint only.** `OLLAMA_BASE_URL` must use `http` and a host from `OLLAMA_ALLOWED_HOSTS` (default `localhost`, `127.0.0.1`, `::1`, `host.docker.internal`, `ollama`). Anything else fails at start-up.
  2. **No cloud-style names.** Model names ending in `:cloud` or `-cloud` are refused with `ai_model_not_permitted` before any network call.
  3. **Fresh `/api/tags` check on every request.** The model must be listed; an entry with `remote_host` or `remote_model` is refused with `ai_model_not_permitted`; a missing model fails with `ai_backend_unavailable`. No chat request is sent in any of these cases.
  4. **Reply check.** If the chat reply names a different model from the one requested, it is rejected with `ai_backend_invalid_response`.
  
  In P3, runtime configuration validation applies layers 2 and 3 before saving a model choice.
- **Recommendation for the operator (not done by us):** remove cloud models from local Ollama hosts (`ollama rm kimi-k2.6:cloud`).
- **Consequences:** One extra local `/api/tags` call per request. It takes milliseconds next to seconds of CPU inference, and it appears as its own span. A model swapped on the host is caught on the very next request.
- **Requirements:** FR-ENG-06, NFR-LOC-02, AC-S7.

## ADR-009: Immutable prompt versions with one active version enforced by the database

- **Status:** Proposed (implementation authorised)
- **Context:** Admins need prompt lifecycle management **[C]** including publish and rollback **[D]**; auditors need trustworthy history **[C]**.
- **Decision:** A prompt version never changes after it is saved; edits create a new version number. States are `draft`, `active` and `archived`. Publishing runs in one transaction that locks the prompt row, archives the current active version, activates the target and writes the audit event. A partial unique index (`prompt_id` where `status = 'active'`) is the final guard against two active versions.
- **Alternatives:** Mutable prompts with a separate history table were rejected because history can drift from what actually ran. A pointer column on `prompts` was rejected because it needs extra consistency rules for the pointer.
- **Consequences:** Complete, reliable history; rollback is the same operation as publish. Storage growth is negligible.
- **Requirements:** FR-PRM-03, FR-PRM-04, FR-PRM-05.

## ADR-010: Runtime configuration owns model parameters

- **Status:** Proposed (implementation authorised)
- **Context:** IT admins must change runtime behaviour without a redeploy **[C]**. Some settings are needed before the database is reachable **[D]**.
- **Decision:** Two layers. **Bootstrap** settings (database credentials, Ollama base URL and allowed hosts, OTLP endpoint, service name, allowed origins, assistant prompt key) come from environment variables only. **Runtime** settings (model, temperature, output-token limit, timeout, keep-alive) come from environment variables in P1 and from versioned database rows from P3; in P3 the environment values seed version 1. Content capture is not a setting (ADR-007). Prompt versions hold prompt text only.
- **Phase 3 implementation:** Each run reads the active configuration independently of the prompt it selects. A restore copies historical values into a new revision; it does not rewrite or re-activate a historical row. The switch and audit event commit together. The playground can select a draft prompt, but cannot override or change the active configuration.
- **Alternatives:** Model parameters stored on each prompt version were rejected for now: switching model would then need a new prompt release. Revisit if different prompts need different models.
- **Consequences:** Admins can switch model independently of prompt releases. A prompt tuned for one model can perform worse on another; the playground (FR-ENG-09) lets admins test before switching.
- **Requirements:** FR-ENG-08, FR-CFG-01 to FR-CFG-07.

## ADR-011: Stateless, bounded conversation history

- **Status:** Proposed (implementation authorised)
- **Context:** A chat that forgets the previous message is frustrating, but storing conversations means storing employees' personal data and knowing who they are.
- **Decision:** The browser keeps the conversation and sends at most 10 previous messages (each up to 4,000 characters, role `user` or `assistant`) with every request. The server validates and uses them, then stores nothing.
- **Alternatives:** A server-side conversation store was rejected: personal data at rest, a need for employee identity, and no requirement for it.
- **Consequences:** Reloading the page starts a new conversation. A client can fabricate earlier "assistant" turns; the impact is limited because the model has no tools and replies are shown as plain text.
- **Requirements:** FR-AST-02, FR-AST-08.

## ADR-012: Non-streaming responses in Phase 1

- **Status:** Proposed (implementation authorised)
- **Context:** CPU inference takes seconds (risk R1). Streaming improves perceived speed but complicates error handling and span lifetimes.
- **Decision:** Phase 1 calls Ollama with `stream: false`; the UI shows a loading state; output is capped at 512 tokens by default.
- **Alternatives:** Server-sent events streaming is a P5 candidate if time allows.
- **Consequences:** Employees wait for the whole answer. Spans and token counts are complete and simple to verify.
- **Requirements:** FR-AST-04, NFR-PERF-01.

## ADR-013: TypeScript 6.0.3 instead of 7.0

- **Status:** Proposed (implementation authorised)
- **Context:** The newest TypeScript release is 7.0.2 (the native compiler) **[V]**, but `typescript-eslint` 8.75.0 declares the peer range `typescript >=4.8.4 <6.1.0` **[V]**.
- **Decision:** Pin `typescript@6.0.3`, the newest release inside the supported range.
- **Consequences:** Revisit when `typescript-eslint` supports TypeScript 7.
- **Requirements:** NFR-MNT-02.

## ADR-014: One origin through nginx

- **Status:** Proposed (implementation authorised)
- **Context:** Cross-origin requests add CORS configuration and complicate cookie sessions in P2.
- **Decision:** The `web` container serves the built SPA and proxies `/api/` to `api:8000`. In development, the Vite dev server proxies `/api` to port 8001. CORS on the API allows only the development origin.
- **Consequences:** `SameSite=Strict` session cookies work without exceptions; security headers are set in one place (NFR-SEC-07).
- **Requirements:** NFR-SEC-07, FR-IAM-02.

## ADR-015: Migrations run in a one-shot Compose service

- **Status:** Proposed (implementation authorised)
- **Context:** Migrations at API start-up race with multiple workers and hide failures. Governance treats migrations as approval-gated operations **[C]**.
- **Decision:** A `migrate` service (same image as `api`) runs `alembic upgrade head` and then the idempotent seed, then exits. `api` waits for it with `condition: service_completed_successfully`. The API never migrates itself.
- **Consequences:** Migration is a visible, separate step that is easy to gate. Every migration needs a tested downgrade (NFR-REL-03).
- **Requirements:** NFR-REL-03.

## ADR-016: Localhost-only ports; API on 8001

- **Status:** Proposed (implementation authorised)
- **Context:** Phase 1 has no authentication (risk R6). Host port 8000 is held by an unrelated Python process **[V]**, which we leave alone.
- **Decision:** Every published port is written as `127.0.0.1:<host>:<container>`. The API is published on 8001. Host ports can be overridden through `.env`.
- **Consequences:** Nothing is reachable from the network, by design. Remote access in a customer handover would need a reverse proxy with TLS and authentication (out of scope).
- **Requirements:** NFR-SEC-01.

## ADR-017: PostgreSQL 18.7

- **Status:** Proposed (implementation authorised)
- **Context:** Docker Hub offers `19.0-alpine` (a new major release) and `18.7-alpine` (a mature patch release) **[V]**.
- **Decision:** `postgres:18.7-alpine`.
- **Consequences:** A later move to 19 needs `pg_upgrade` or dump and restore.
- **Requirements:** NFR-MNT-02.

## ADR-018: Trace investigation through the backend, not an embedded Jaeger UI

- **Status:** Proposed
- **Context:** Analysts must investigate genuine traces **[C]**. Jaeger has no authentication of its own; its documentation recommends an identity-aware proxy **[V]**.
- **Decision:** In P4 the `trace_query` module calls Jaeger API v3, validates responses (ADR-006) and returns trimmed models. The admin UI renders search results and the span tree with shadcn/ui components. Every call goes through the API's authentication, permission checks and audit.
- **Alternatives:** Embedding the Jaeger UI in an iframe was rejected: no roles or audit, an inconsistent experience, and the Jaeger port would have to be exposed to admins. Reading Badger files directly was rejected as unsupported.
- **Consequences:** More UI work in P4. Only genuine Jaeger data appears; when Jaeger is down the UI says so (FR-TRC-04).
- **Superseded in part:** ADR-024 replaces "and audit" for read-only trace queries, and cuts the optional "open in Jaeger" link.
- **Requirements:** FR-TRC-01 to FR-TRC-06.

## ADR-019: One deployment per customer

- **Status:** Proposed. **Assumption [A]** pending open question Q2.
- **Context:** The brief describes "a customer's IT team" and a local-first deployment **[C]**; it does not mention serving several customers from one installation.
- **Decision:** One deployment serves exactly one customer. Tables carry no tenant ID.
- **Consequences:** If multi-tenancy is needed later, every table needs a tenant ID plus row-level security, which is a significant change.
- **Requirements:** Out-of-scope list in [REQUIREMENTS.md](REQUIREMENTS.md).

## ADR-020: Local admin accounts with Argon2id and server-side sessions

- **Status:** Proposed. **Assumption [A]** pending open question Q1.
- **Context:** Audit history needs an authenticated actor **[D]**. There is no identity provider in a local-first deployment, and adding Keycloak would be extra infrastructure.
- **Decision:** A `users` table with Argon2id password hashes (via `argon2-cffi`; version and licence to be verified and registered in P2). Sessions use a random 256-bit token stored hashed in PostgreSQL and sent as an `HttpOnly`, `SameSite=Strict` cookie, with a 30-minute idle timeout. CSRF protection uses a double-submit token header. The first admin is created with a CLI command; there are no default passwords.
- **Alternatives:** Keycloak or another OIDC provider in Compose was rejected for now as heavy; revisit with Q1. JWTs in browser storage were rejected because of XSS exposure and difficult revocation.
- **Consequences:** We own password handling. OIDC can be added later behind the same session layer.
- **Requirements:** FR-IAM-01 to FR-IAM-06.

## ADR-021: Safe errors and exception telemetry

- **Status:** Accepted (directed in project-owner review, 8 December 2026)
- **Context:** The review requires that application errors and OpenTelemetry exception events cannot expose sensitive input or raw upstream error content **[C]**. By default, `start_as_current_span` records exceptions as span events with message and stack trace. The FastAPI instrumentation 0.67b1 wraps user middlewares in a handler that records any escaping exception and sets the server span's status description to `"{type}: {message}"` **[V]** (source inspected). Pydantic validation errors echo the rejected input, and SQLAlchemy errors include bound parameters by default.
- **Decision:**
  1. Application spans use `record_exception=False` and `set_status_on_exception=False`. On failure they set status ERROR with the stable error code as the description, plus `error.type`. No exception events are added.
  2. Application exception messages are written by us and never include user input or upstream response content; upstream failures are reduced to the HTTP status code or exception type.
  3. A pure ASGI catch-all middleware inside the instrumentation's exception layer turns any unexpected exception into the 500 envelope, so nothing reaches the instrumentation's recorder.
  4. Validation error details keep only location, type and a generic message, with unknown field names replaced; the rejected input and context are dropped.
  5. The SQLAlchemy engine uses `hide_parameters=True`.
  6. Logs carry the error code, exception type, stack frames without exception messages, and the trace ID. Uvicorn access logs are off; nginx logs the path without the query string.
  7. Library instrumentations are not trusted to follow rules 1 to 6. The span exporter is wrapped by a sanitizer, added in P1 after the SQLAlchemy and HTTPX instrumentations were seen recording raw error text. Before export it:
     - drops `exception` events;
     - drops any status description that is not a stable error code;
     - on HTTP server spans, removes client-controlled attributes (full URL, query string, user agent, host, client IP);
     - replaces the raw request path with the matched route template, or drops it when no route matched.
  8. Settings validation errors hide their input (`hide_input_in_errors`), so a failed start-up never prints the database password.
- **Consequences:** Debugging relies on error codes, exception types and trace context rather than raw messages. Automated tests inject marker strings into user input and upstream error bodies and assert they appear nowhere in responses, logs or spans (AC-S14).
- **Requirements:** FR-ENG-10, NFR-SEC-04, AC-S14.

## ADR-022: Granular permissions assigned through role bundles

- **Status:** Accepted (directed in project-owner review, 8 December 2026). The project owner confirmed the documented bundle contents for Phase 2.
- **Context:** The backend needs fine-grained authorisation for least privilege **[C]**, but customer IT teams need a simple way to grant access **[C]**.
- **Decision:** Endpoints check granular permissions only (`prompts:read`, `prompts:write`, `prompts:publish`, `playground:run`, `config:read`, `config:write`, `traces:read`, `audit:read`, `users:manage`). Users are assigned one or more of four bundles defined in code: Support analyst, Prompt manager, Auditor and Administrator (contents in FR-IAM-08). Effective permissions are the union of the assigned bundles. Assignments are stored in `user_role_bundles` and audited.
- **Alternatives:** Role checks in endpoints were rejected because changing a role's meaning would require code changes across endpoints. Fully custom per-user permission editing was rejected for the MVP as too complex for customer admins.
- **Consequences:** Bundles can change without touching endpoint code. A unit test pins each bundle's exact permission set.
- **Requirements:** FR-IAM-03, FR-IAM-08, AC-IAM.

## ADR-023: Phase 2 local admin security

- **Context:** The admin API needs a local security boundary while preserving Phase 1's
  shared execution engine and database. Log paths can hold sensitive values even without queries.
- **Decision:** Preserve the existing PostgreSQL owner for migration and seeding. The API uses a
  separate SCRAM credential and the `aiops_runtime` role; it does not receive the owner password.
  Runtime grants allow only `SELECT` and `INSERT` on `audit_events`. Prompt revision text and
  metadata are insert-only; runtime updates to revisions are restricted to lifecycle fields.
- **Sessions and CSRF:** Server-side sessions store only a digest of a random 256-bit token.
  Sessions idle out at 30 minutes and expire after 12 hours even with activity. Sign-in requires
  an allowed Origin; authenticated writes also require a CSRF cookie/header pair bound to the
  session. The session cookie is HTTP-only, SameSite Strict and Secure over TLS.
- **Throttling and audit:** PostgreSQL serializes sign-in failure counters across workers. Five
  failures for a username or 40 across the installation trigger throttling within a five-minute
  window. The proxy IP is not used. Changes and their audit records commit together. Audit
  metadata records versions and status changes, without passwords, tokens or prompt text.
- **Logging:** This supersedes ADR-021 point 6 for nginx. Access logs omit the method, path,
  query and all headers; nginx request diagnostic logs are discarded because those logs may
  include the original request URI. API error codes and trace IDs remain available.
- **Consequences:** Operators supply an independent runtime database password and create the
  first local administrator through the CLI. This remains a loopback-only single-machine system.

## ADR-024: Bounded, metadata-only Trace Explorer

- **Status:** Implemented for the local training MVP (Phase 4). Supersedes ADR-018 in part.
- **Context:** Phase 4 asks for a customer-facing Trace Explorer built on genuine Jaeger API v3
  data, with backend authorization, bounded queries and metadata-only output **[C]**. Jaeger has
  no authentication, and its UI shows every attribute that any instrumentation library records.
  ADR-018 said every trace call would be audited, but FR-AUD-01 covers changes and sign-ins only.
- **Decision:**
  1. **Authorization:** both endpoints require `traces:read` (Support analyst, Prompt manager and
     Administrator). The UI links to prompt or configuration history only when the user also holds
     `prompts:read` or `config:read`.
  2. **Reads are not audited.** Trace queries change nothing, so they do not write
     `audit_events`. Each query still produces the API's own server span (route template only,
     without the query string). This supersedes "and audit" in ADR-018 for read-only calls.
  3. **Bounded queries:** the time window is at most 7 days (the Badger retention) and defaults
     to the last hour; at most 50 results are returned. Jaeger examines `limit` traces, or at most
     200 when the backend must filter further (successful outcome or a latency bound). A trace
     detail shows at most 1,000 spans. A Jaeger response is capped at 32 MiB. The query client uses
     its own timeout, ignores proxy variables, is not instrumented, and accepts only a
     `JAEGER_QUERY_URL` on an allow-listed local host.
  4. **Search semantics:** searches use operation `ai_engine.execute`, so only executions match.
     Source, prompt key, prompt version, configuration version and failed outcome are passed to
     Jaeger as attribute filters. Every filter is checked again on the analysed trace, because
     Jaeger's duration filter matches any span and it has no "not error" filter. Latency is the
     engine span's duration.
  5. **Metadata only:** the API returns analysed models, never Jaeger's raw format. Attributes pass
     through an allowlist (`aiops.*` execution metadata, `gen_ai.*` request, response and usage
     fields, measured `ollama.*` timings, `server.*`, `error.type`, HTTP method, route and status,
     and `db.system`). Outgoing URLs are reduced to their path. Span names and values must match
     safe patterns. Message content, prompt text, SQL statements, full URLs and query strings are
     never returned, even if a library records them.
  6. **Explanations:** the API derives findings from genuine spans: the deepest failed operation,
     the largest self time, measured generation statistics, cold model loads, and partial or
     recently arrived traces. Any value Jaeger lacks is shown as "not reported", never estimated.
  7. **States:** an unknown or expired trace returns 404 `trace_not_found`, with a message saying it
     may still be arriving or be older than the 7-day retention. A trace with missing parents or
     truncated spans is marked partial, and one less than two minutes old is marked "still
     arriving". When Jaeger is unreachable the API returns 503 `trace_store_unavailable`, and the
     UI shows that state with no data.
  8. **No "open in Jaeger" link (FR-TRC-06, Could, cut):** the Jaeger UI has no authentication
     and shows unfiltered attributes, so a link would bypass both the permission check and the
     allowlist. This follows cut-line item 2 in the implementation plan.
- **Alternatives:** Proxying Jaeger's JSON straight to the browser was rejected because it would
  expose unfiltered attributes and Jaeger's internal format. Auditing every read was rejected for
  now as noise in an append-only table; it can be added if a customer requires access logging.
- **Consequences:** Analysts get plain-language explanations without needing Jaeger knowledge.
  Searches that need backend filtering can miss matches beyond the 200 traces examined, and the
  UI says so when this may have happened. New attributes stay hidden until they are added to
  the allowlist.
- **Requirements:** FR-TRC-01 to FR-TRC-05 and FR-TRC-07 to FR-TRC-10; AC-TRC.

---

## ADR-025: Phase 5 local handover and audit

- **Audit:** retain the existing array endpoint for callers. Filter on account UUID, or map an
  exact username to that UUID using IAM; apply a timezone-aware half-open interval. Use a
  timestamp/ID cursor and bounded pages, with public service lookups for names and prompt
  revision links. No schema or historical events are changed. Return known before/after fields,
  not arbitrary JSONB or prompt text. A stored administrative note is intentional; operators
  must not add confidential text. Keep read permissions separate and audit inserts in each
  administrative mutation’s transaction. A DB owner can still edit the underlying data.
- **Admission control:** a rolling window (default 20 starts per minute) and 2 in-flight slots
  protect anonymous assistant inference. The guard runs after validation and before the
  execution engine; reject with a stable 429 and `Retry-After`. No identity or proxy header is
  collected. An in-memory implementation is sufficient for the packaged single API worker;
  it resets on restart and is not a distributed limiter. The authenticated playground keeps
  its separate permission, not a bypass for anonymous callers.
- **Boundaries:** check static imports in the unit gate using Python’s AST, avoiding another
  package. The check distinguishes platform, module-private and public paths; type narrow
  model discovery to a catalog interface. Keep the existing composition root and shared engine.
- **Handover:** use a Compose override because a profile alone cannot remove `ports` from
  required services. `!reset []` removes API, PostgreSQL and Jaeger host bindings while
  keeping service names, volumes and the loopback web entry point. Pin third-party Compose
  and Dockerfile images (including the Dockerfile syntax frontend) to verified digests.
  Digest pins freeze the content; they are not a vulnerability scan or a patching policy.
- **Trace outcome:** amend ADR-024’s outcome filter. Jaeger `error=true` does not express a
  final request result. Base outcomes on final HTTP status and terminal engine failures,
  preserve `unknown` when evidence is insufficient, and surface child errors separately
  on successful requests. All outcome filters are post-classified within the existing
  200-candidate ceiling. Keep `ai_engine.execute` as the search operation. A pre-engine HTTP
  error can be diagnosed by reference ID, but does not appear in execution searches.
- **Alternatives:** per-IP throttling is unreliable behind loopback nginx; a new infrastructure
  service, new audit schema and Jaeger exposure are unnecessary for the single-workstation MVP.
- **Requirements:** FR-AUD-04/05, FR-TRC-02/07/08/09, NFR-SEC-08/09, NFR-MNT-01,
  AC-AUD and AC-HND.

---

## ADR-026: Customer UI refinement

Context: the owner authorised a UI/UX refinement on 9 December 2026. The customer's outcome is
operating and recovering their own AI application; the employee IT Help Desk is the supporting
use case. The work changes presentation and client-side behaviour only.

- **Scope and limits.** The existing React, TypeScript, Vite and shadcn application and its
  existing APIs. No backend endpoint, schema, permission or telemetry change; no new package
  (the dependency register is unchanged); no remote font, image, script or telemetry; the strict
  Content Security Policy is unchanged. Every control calls a supported API or navigates to an
  existing route; there are no placeholder controls and no sample data in application code.
- **One theme.** The employee assistant adopts the admin workspace's blue tokens, with semantic
  success, warning, danger and info tokens defined once in `index.css`. System fonts only. Status is
  always text plus an icon or label, never colour alone. Transitions are CSS, 150 ms, and
  `prefers-reduced-motion` removes them.
- **Navigation and access.** Sections are grouped Manage, Investigate and Govern and shown only
  when the account holds the permission; the server remains the authority. A direct link to a
  section the account cannot use shows "Access not available" and loads nothing. A 401 on a
  signed-in request raises a `window` event that returns the user to sign-in with an explanation.
  The first visible section is still the landing page.
- **Mobile navigation is a modal drawer built from `inert` and a Tab wrap, not Radix Dialog.**
  Radix's scroll lock injects an inline `<style>` element that `style-src 'self'` blocks. The
  existing confirmation dialogs still use Radix and still log that one CSP violation when they open
  (a pre-existing defect that does not stop them working); replacing the dialog primitive is a
  separate decision.
- **No Overview route.** The brief makes it optional; the acceptance tests fix the first visible
  section as the landing page, and there is no genuine aggregate data source. Direct reference-ID
  lookup stays at the top of Traces.
- **Trace inspector without tabs.** Summary and recorded metadata are shown together, because the
  acceptance tests require a selected operation's recorded metadata to be visible by default.
- **Back to results.** The last applied trace search (filter settings only, never content) is kept
  in `sessionStorage` and sanitised when read. A referrer cannot be used: nginx sends
  `Referrer-Policy: no-referrer`.
- **Employee starter questions** are static text for the seeded policy topics (VPN, password reset,
  laptop faults, software requests). Choosing one only fills the question box. They are not read
  from the active prompt, so a customer who replaces the policy should review them. No limitation of
  the assistant is hidden: the page says it gives guidance only and cannot act.
- **Evaluation findings are not concealed.** Prompt screens state that no prompt and model
  combination has been approved for unrestricted employee use. The statement is project policy, not
  a computed status.
- **Verification.** Browser journeys J1 to J4 and the cross-cutting UI checks
  (`frontend/e2e/journeys.spec.ts`, `ui-quality.spec.ts`) run against real services. Screenshot and
  capture tooling is in `frontend/e2e/tools/`. Evidence: `docs/evidence/ui-refresh/`.
- **Requirements:** FR-AST-04 to FR-AST-09, FR-PRM, FR-CFG, FR-TRC, FR-AUD, FR-IAM, NFR-ACC-01/02,
  NFR-SEC-07 and AC-UX.

---

## ADR-027: Application integrity boundaries

The independent release review accepted targeted remediation for findings 1, 2, 3, 6, 7 and 8.
This decision supersedes only the affected details of ADR-007/008/009/010/021/023 and the
handover composition; the release hold and outstanding approvals are unchanged.

- Use one database setting for ordinary Compose. Retain the research registry `aiops_hub_test`
  and its trace history in place; Alembic refuses it. An isolated verifier checks a fresh
  project and volume labels, loopback bindings, and a database run marker on Alembic's actual
  connection and fixture transactions. Do not mount retained volumes or use shared image tags
  in tests. Backup, recovery and handover use an operator-only effective database preflight.
- Use stored revision IDs as well as numbers when linking traces and audit to history.
  Configuration already has an immutable UUID; no schema rewrite or legacy trace backfill
  is needed. Traces without an identity remain readable but cannot link to an unverified revision.
- Handover uses a separate PostgreSQL and Jaeger project and explicit customer mode. The local
  operator supplies exact model tag/digest pairs, none by default. Locality and eligibility are
  independently verified on every catalog/save/restore and inference call; the known
  research-only 3B tag family and tested digest are denied even if entered into the policy.
  The local Ollama operator controls model inventory writes. No test fixture or installed model
  constitutes deployment or employee advice approval.
- Originate a 100%-sampled HTTP server span in an empty OpenTelemetry context, ignoring all
  inbound tracing state. Library and application children keep their natural parentage. Treat
  `stop` and `length` as the only recognized Ollama finish reasons; omit all other provider
  reasons and unexpected metadata from export and Explorer. Use stable error codes, exception
  class and genuine reference only in unexpected-error logs.
- Publish and rollback require the reviewed active version UUID, or explicit null for first
  publication. Check it under the existing prompt lock before any mutation or audit write.
- Cap request bodies at 512 KiB at both nginx and the API; compact JSON at the supported
  message and history sizes fits even with escaped surrogate pairs. Proxy-generated errors
  have no trace ID. Readiness failures retain check names and the actual application reference.

---

## ADR-028: ResolveIT employee experience and client-side guided support

**Status: superseded by [ADR-029](#adr-029-project-12-scope-correction-ai-operations-hub-and-a-policy-reference-application) (10 December 2026).** Kept for provenance; the guided support it describes is no longer in the active product.

Context: the engagement is demonstrated to a forward-deployed-engineering audience tomorrow. A
bare chat box asks employees to know what to type, and a 1.5B research model must not be the
only thing standing between an employee and a safe answer. The reviewed IT policy already
exists as the seeded prompt (`seed_data.py`). The product needed a recognisable help-desk
experience without a new integration, a new dependency or a second path to a model.

- **Branding only.** The product is shown as **ResolveIT**: employees see "ResolveIT Assistant"
  and administrators "ResolveIT Admin Centre". Internal registry keys (`employee_assistant`),
  database names, Compose project names, prompt keys, API paths and all retained evidence keep
  their existing identities. The FastAPI title is "ResolveIT API"; package metadata is unchanged
  to avoid lockfile churn.
- **Guided help is deterministic and client-side.** Six common issues (sign-in, VPN, software,
  laptop, suspicious email, service desk hours) open short choice-led conversations held in
  `frontend/src/features/assistant/guided-support.ts`. Each node cites the policy item it
  paraphrases, and a unit test compares the content with `seed_data.py` so the two cannot
  drift. Where the policy is silent a node says so and hands over; it never fills the gap.
  Guided turns make no request, create no trace and carry no reference ID. They are labelled
  "Guided help · reviewed demo policy · no AI", and AI replies "AI-generated answer · may be
  inaccurate". The two are never styled alike.
- **One path to the model is unchanged.** Typed questions still go through
  `/api/v1/assistant/messages` and the shared `ExecutionEngine` (ADR-001, ADR-008). The
  prompt lifecycle, runtime configuration, local-model guard, telemetry and audit are untouched.
  Quick replies after an AI answer ("That solved it", "I still need help", "Guided help: …")
  are client-side navigation and never send text to the model.
- **Fictional references are labelled, not hidden.** The policy names a service desk
  extension, an on-call extension and a helpdesk address under the reserved `.example` domain.
  Guided nodes list these under "Fictional in this demonstration". AI replies are scanned for
  `.example` addresses, which are marked as fictional and never rendered as links. Model output
  is still plain text (no `dangerouslySetInnerHTML`). A notice appears when a reply names a
  demonstration service or may claim an action.
- **No pretence of action.** There is no ticketing, identity or directory integration. The
  assistant says it cannot reset a password, raise a ticket or change anything, and offers a
  **copyable support summary** built only from the employee's fixed choices, the policy items
  shown and genuine AI reference IDs. It contains no typed text.
- **Credential and action interception (best effort).** Before a message is sent, a heuristic
  detects an apparent credential or one-time code and a request that the assistant perform an
  action. A detected credential is not sent, stored or echoed; the transcript shows
  "Message withheld" and a guided safety node. This is a convenience and a demonstration of
  intent, not a security boundary; a determined user can still type a secret, which is why the
  warning stays visible at every width.
- **No new dependency, schema, API field or telemetry attribute.** Icons come from the pinned
  `lucide-react`. Conversations remain unsaved (ADR-011).
- **Disposable demonstration environment.** `backend/scripts/demo_environment.py` reuses the
  verifier's run ownership (unique Compose project, own volumes, ephemeral loopback ports,
  generated synthetic accounts, a verified database marker) to start a stack that is left
  running for rehearsal. It deletes nothing; credentials are written to a git-ignored file
  and are never printed. The retained installation and the `aiops_hub*` databases are never
  selected.

Consequences: employees get a credible first-line experience independent of model quality.
Guided content is maintained in the frontend and must be reviewed whenever the policy changes
(the drift test fails first). The demonstration does not make the active prompt, the
`qwen2.5:1.5b` model or any AI answer approved for customer use; ADR-027's release hold and the
outstanding approvals are unchanged.

## ADR-029: Project 12 scope correction: AI Operations Hub and a policy reference application

Context: the authoritative Project 12 statement is "a UI where the customer's IT team manages
prompts, views OpenTelemetry traces and updates configs without filing a ticket", with the
outcome "deployments that scale, not permanent consulting dependencies". ADR-028 and the
interrupted follow-up work moved the product towards an employee IT help desk (decision trees,
fictional support channels, ticket-style summaries). That is outside the assigned scope.

- **The administration workspace is the product.** It is branded **AI Operations Hub**, subtitle
  **Self-Serve Customer Admin Portal**. `/` redirects to `/admin`; an authenticated **Overview**
  (`/admin/overview`, the default landing for every account) shows only genuine, permitted state:
  live readiness checks, the reference application's prompt (active and latest version), the
  active runtime configuration, recent prompt/runtime/access changes from the audit API (scope
  stated), role-filtered task shortcuts and the preview limitations once. It shows no aggregate
  metrics. Sections keep their routes and APIs and are relabelled in customer language: Prompt
  Management, Playground, Runtime Configuration, Observability, Change History, Access
  Management, plus a Reference Application link. One discreet **Preview** indicator replaces the
  repeated synthetic-data banners; the approval restriction stays at the point of publication.
- **A minimal reference application** at `/reference` ("Policy Assistant") generates genuine
  executions through the unchanged `/api/v1/assistant/messages` and the shared `ExecutionEngine`.
  Every answer and error shows its reference ID with a direct "Investigate in Observability"
  link. The best-effort credential withholding is kept; guided help, action interception,
  fictional-address labelling and support summaries are removed.
- **New reference prompt, evaluated prompt preserved.** A new seed prompt
  `business-policy-assistant` holds an organisation-neutral travel and expense policy (knowledge
  set TE 1.0, `docs/reference-application/knowledge-set.json`): 14 rules with exceptions, four
  terms, out-of-scope guidance and two planned demonstration changes. A unit test fails if the
  knowledge set and the seed drift apart. `ASSISTANT_PROMPT_KEY` now defaults to this key and is
  passed through Compose. `employee-it-support` is still seeded unchanged (seeding only inserts
  missing keys), so every evaluated prompt, its revisions and the evaluation evidence keep their
  identities. Re-running `evaluations/verify_active_prompt.py` requires
  `ASSISTANT_PROMPT_KEY=employee-it-support`. No RAG, vector store or training is introduced.
- **One additive endpoint.** `GET /api/v1/admin/workspace` (any signed-in account) returns the
  reference prompt key and the deployment mode from bootstrap settings, so the UI never
  hard-codes a deployment value. No schema change, migration, dependency or telemetry attribute
  was added.
- **Separate development and unseen validation scenarios** for the reference application, and a
  runner (`backend/scripts/reference_validation.py`) that records transport success, execution
  metadata and bounded meaning checks separately. Validation scenarios are run once per frozen
  prompt revision.
- **Removed from the active product, preserved in history:** IT guided decision trees
  (`guided-support.ts`), support summaries, IT action interception, fictional-channel labelling,
  their unit tests and the R1 to R6 browser journeys (replaced by P1 to P3), and the interrupted
  "ResolveIT conversation" work (engine reply validation with retry and fallback, a guided
  knowledge base and conversation probes). That work is kept unmerged in local commit
  `5c5a4e1` on `feature/resolveit-conversation`; it changed shared engine behaviour for an
  out-of-scope employee experience and was not reviewed.

Consequences: the customer IT team's tasks are the first thing a user sees, and the demonstration
exercises prompt change, draft testing, publication, trace investigation, runtime change, failure
recovery and audit on a coherent reference application. The 1.5B model with prompt v1 is still a
research control: validation found wrong answers (see the Project 12 evidence report), so nothing
is approved for unrestricted use, and ADR-027's release hold and outstanding approvals OA1 to OA3
are unchanged.

---

## ADR-030: Proposed regional Amazon Bedrock provider exception

**Status: Implemented as a disabled-by-default trial; extended by ADR-041** (knowledge-bound
prompts on Bedrock, six more owner-approved targets). The project owner reopened the
feature and authorized a synthetic-data trial in `ap-south-1`. The selected target is
Ministral 3 8B, `mistral.ministral-3-8b-instruct`, with in-region Converse support.
The normal application, presentation baseline and customer handover stay Ollama-only.
See the [trial](project12/BEDROCK_TRIAL.md) and [approval gate](project12/BEDROCK_GATE.md)
for the scope of the owner decision and the outstanding sign-offs.

- **Scope of supersession, only after approval:** allow one narrowly defined exception to
  ADR-008's local-only premise and NFR-LOC-02: the server may use the approved regional
  Bedrock endpoints for the approved installation, operations, data and exact inference
  targets. The applicable governance text must reflect the written decision before enabling
  any AWS access. The Ollama URL, name, live catalog, reply identity and customer digest
  checks from ADR-008/027 are unchanged. Ollama remains the default and works offline.
  No new cloud infrastructure, automatic fallback, general internet access,
  prompt-content telemetry or customer release is authorized by this decision.
  Cross-region inference is off by default and requires separate routing approval.
- **One engine and one active snapshot:** reuse `ai_engine.ChatBackend`, with provider selection
  inside the existing `ExecutionEngine` and provider-specific eligibility shared by catalog,
  save, restore and execution. Both `/reference` and Playground keep their existing engine,
  prompt resolution, revision binding, permission and admission behavior. Add explicit
  provider/model identities to new immutable runtime settings and audit only safe fields.
  Old JSONB values without a provider decode as Ollama without a rewrite. Evaluate whether
  JSONB is sufficient; do not alter existing migrations or apply a new one without approval.
- **Converse and credentials:** use the existing pinned HTTPX async client with the official
  [`Converse` REST API](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_Converse.html)
  and [Bedrock bearer authentication](https://docs.aws.amazon.com/bedrock/latest/userguide/api-keys-use.html).
  The trial launcher injects the key into the API container only using
  `AWS_BEARER_TOKEN_BEDROCK`. The local settings loader accepts the operator's existing
  `BEDROCK_MODEL_API_KEY` name as well. Derive the endpoint
  from the approved region; do not accept endpoint, region overrides or credentials from the
  browser. Validate typed request/response data. Send system instructions, conversation and
  supported `inferenceConfig` fields only; no Ollama keep-alive or arbitrary SDK parameters.
  Bound the async request by the active timeout and the trial limit. One request per execution,
  no redirects or retries.
- **Eligibility and availability:** the operator policy defaults to denying Bedrock. Require
  exact approved region and model ID or inference profile ID/ARN, deployment/channel and IAM
  permission (including `bedrock:InvokeModel` on applicable resources). The regional endpoint
  alone does not establish residency. The initial scope is single-region. The owner later
  approved the India Claude Sonnet 5, Global Claude Sonnet 4.6 and Asia-Pacific Amazon Nova Lite
  profiles for the separate synthetic application. These exact profiles require explicit
  per-installation opt-in through `BEDROCK_APPROVED_PROFILES` and the separate sign-offs
  in the approval gate. All other profile IDs are rejected. Only consult authorized,
  bounded discovery; distinguish discovered, approved and demonstrably
  accessible. A listed model, configured credential or metadata response does not prove
  invocation rights. Do not generate content or incur inference charges to check readiness
  or populate the selector. A revoked option remains readable in history but cannot be
  selected, restored to active use or invoked.
- **Trace and error contracts:** keep the existing manual GenAI span and exporter/Explorer
  allowlists. Record the approved provider and requested ID, a reported model ID only if
  actually supplied by a validated response, real latency, token usage, recognized stop
  reasons and exact prompt/configuration numbers and UUIDs. Converse's standard response
  does not name the model, so do not copy the requested ID into the reported field. Keep
  Ollama-only fields off Bedrock spans. Map SDK authentication, permission, unsupported
  target, throttling, timeout, malformed response and service failures to safe application
  codes. An upstream auth failure is not an expired portal session. Never export authorization
  headers, conversation or system text, raw SDK error bodies or exception events.

**Alternatives:** a second engine or a browser-to-AWS client would bypass existing controls.
Allowing every discovered model or sending Ollama requests through a cloud proxy would bypass
eligibility and residency checks. A regional server-only adapter preserves those boundaries.

## ADR-031: Two-person prompt publication within the existing roles

- **Status:** Implemented (project-owner request, 11 December 2026). Supersedes the
  "four-eyes approval not requested" assumption (Q4) in REQUIREMENTS.md section 4.
- **Context:** the Support analyst and Prompt manager bundles overlapped heavily, and one
  Prompt manager could write a draft and publish it alone. The owner asked for an approval step
  without adding roles.
- **Decision:** keep the four role bundles and their permissions unchanged. Publishing a **draft**
  requires a `prompts:publish` holder who is not the draft's author: the prompt service compares the
  version's `created_by` with the acting account inside the publication transaction and refuses
  with HTTP 403 `prompt_self_publish_forbidden`, writing no audit event. Administrators follow the
  same rule; there is no bypass. Re-activating an **archived** version (rollback) stays a single
  action, because that version was already approved when it was first published and recovery must
  not wait for a second person. Seeded versions (`system:seed`) can be published by any publisher.
  The workspace hides **Publish version** from a draft's author and explains that another prompt
  manager or an administrator must review it.
- **Alternatives:** a new Prompt approver role was rejected by the owner (too many roles). A
  visible "Submitted for review" state with approve/reject would need a status migration and was not
  chosen. Runtime configuration changes are unchanged: only Administrators hold `config:write`.
- **Consequences:** an installation needs at least two accounts with `prompts:publish` to release a
  new prompt text. No schema migration, dependency or telemetry change. The audit trail already
  records the draft's author (`prompt.version_created`) and the publisher (`prompt.published`)
  as separate events.
- **Requirements:** FR-PRM-10.

## ADR-032: Knowledge Base module; behaviour separated from knowledge

- **Status:** Implemented on verified disposable stacks (owner feature request, 14 December 2026);
  awaiting the demonstration-readiness gate. Supersedes the RAG row of REQUIREMENTS section 4 and the
  "no RAG" sentence of ADR-029. Design review: [knowledge base proposal](proposals/2026-12-14-knowledge-base-rag-architecture.md).
- **Context:** policy text written into a prompt couples behaviour to content: a meal-cap change needs
  a prompt release, and the whole policy is sent with every question.
- **Decision:** a `knowledge` module owns knowledge bases, documents, immutable document versions,
  sections (chunks), embeddings and revisions. A prompt version optionally binds one knowledge base
  and a strategy, `retrieval` or `full_context` (migration `0005`); unbound versions behave exactly
  as before. Ingestion accepts Markdown and plain text, PDF through `pypdf` in a separate,
  time-limited subprocess (60 pages, no encryption) and DOCX through the standard library with
  DOCTYPE and entity declarations rejected. Inputs are size-limited, UTF-8, checked for hidden
  characters, normalised and split at headings into sections with exact character offsets.
  Reviewer findings (instruction-like text, possible personal data, web addresses, repeated section
  references) are shown before submission. The schema accepts `classification = 'synthetic'` only.
- **Consequences:** two migrations (`0004`, `0005`), both with working downgrades; `0005` refuses to
  downgrade while a binding exists. Database backups now contain document text.
- **Requirements:** FR-KB-01 to FR-KB-08.

## ADR-033: pgvector in the existing PostgreSQL with exact hybrid search

- **Status:** Implemented on verified disposable stacks. Amends ADR-017 (image).
- **Decision:** build pgvector **0.8.7** from its checksum-verified source release into the pinned
  `postgres:18.7-alpine` digest (`infra/postgres/Dockerfile`); only the extension files reach the
  final image. 1.0.0 (8 December 2026) was not chosen because its musl/aarch64 fix was unreleased at
  the time. Search is exact cosine distance over the revision's members, fused with PostgreSQL
  full-text search (`websearch_to_tsquery`, `ts_rank_cd`) by reciprocal rank fusion (k = 60). No ANN
  index: the corpus is hundreds of sections and exact search keeps results reproducible. Revisit at
  roughly 50,000 sections or a 200 ms retrieval median. All SQL is static text with bound
  parameters; revoked document versions are excluded in every query.
- **Alternatives:** a separate vector store adds a service, backups and a consistency problem.

## ADR-034: Local embeddings through `ai_engine` with the ADR-008 guard

- **Status:** Implemented on verified disposable stacks. Amends ARCHITECTURE boundary rule 4: only
  `ai_engine` adapters perform model I/O, for chat and embeddings.
- **Decision:** embeddings always come from local Ollama `/api/embed` with `truncate: false`, through
  the same per-request guard (no cloud names, fresh `/api/tags`, customer digest in customer mode).
  The profile is `nomic-embed-text:latest`, 768 dimensions, digest `0a109f42…e59f`, Apache-2.0,
  verified through `/api/show` with capability `embedding` only. Models whose capabilities exclude
  completion are removed from the chat catalog and refused for chat. A database-backed worker in the
  API process embeds new sections in batches of 16 and is restart-safe. Embeddings never go to a
  cloud provider, including when Bedrock generates the answer (ADR-041).

## ADR-035: Immutable knowledge revisions and contributor-independent approval

- **Status:** Implemented on verified disposable stacks. Extends ADR-009 and ADR-031.
- **Decision:** a revision is a set of document versions: draft, in review, approved, published,
  superseded, withdrawn or rejected. Everyone who creates the revision, edits its membership,
  authored a changed document version or submits it is recorded as a contributor. A contributor
  cannot approve or publish that revision; administrators follow the same rule
  (`knowledge_self_approval_forbidden`, `knowledge_self_publish_forbidden`). Approval is bound to the
  manifest fingerprint; publication checks the expected published baseline. Restoring a superseded
  revision is one action, because it was independently approved when first published, and is refused
  if it contains revoked content. Revocation is permanent and takes effect on the next query.
  Database triggers enforce membership edits only in drafts, frozen contributors, reviewer
  independence, legal transitions and immutable content; one published revision per base is a
  partial unique index. New permissions: `knowledge:read` (Support analyst, Auditor, Prompt manager,
  Administrator), `knowledge:write`, `knowledge:approve` and `knowledge:publish` (Prompt manager,
  Administrator). Draft revisions are reachable only from Playground.

## ADR-036: Grounded generation, verified citations and code-owned abstention

- **Status:** Implemented on verified disposable stacks. Changes the assistant response contract
  (`grounding`, nullable `model`).
- **Decision:** code-owned grounding guidance is added to knowledge-bound prompts and is not editable
  in the portal. Excerpts are labelled `[S1]…` inside nonce-delimited blocks and treated as data.
  A *valid* label names a supplied excerpt; a *supported* statement is semantically close to an
  excerpt (cosine of local embeddings at or above `min_support`, default 0.6) and every figure in it
  appears in that evidence. Labels never imply support. Replies are suppressed, not merely flagged,
  for an unsupported figure, fewer than half of statements supported, an action claim or a credential
  request; the withheld text is shown only in Playground. When retrieval finds nothing above
  `min_similarity` (default 0.55, with no keyword match in hybrid mode) the code abstains without a
  model call. Budgeting is conservative: about three characters per token plus headroom; whole
  passages are dropped for retrieval, full context is refused (`knowledge_context_too_large`) rather
  than truncated, and a reply whose measured input fills the window fails closed. Knowledge requests
  to Ollama use an 8,192-token window unless the configuration sets one.
- **Known limit, measured on 14 December 2026:** support is similarity, not entailment. A wrong
  answer that reuses figures from a retrieved passage (for example a general limit where a regional
  override applies) can pass. Status names describe support, not correctness.

## ADR-037: Retrieval telemetry without content

- **Status:** Implemented on verified disposable stacks. Extends ADR-007 and ADR-024.
- **Decision:** spans `knowledge.resolve_revision`, `knowledge.retrieve`, `knowledge.load_context`,
  `grounding.verify`, `knowledge.ingest`, `ai_engine.preview_retrieval` and local `embeddings` client
  spans. Attributes are identifiers, numbers and enumerations only: revision number and ID, profile,
  strategy, mode, top-k, candidates, returned and superseded counts, chunk IDs, similarities, context
  window and estimate, grounding status and reasons, citation counts and cited chunk IDs. Titles,
  headings, keys, queries, excerpts and replies are never recorded. Observability and Change History
  show these fields.

## ADR-038: Knowledge egress policy for cloud generation

- **Status:** Implemented; amended by ADR-041 to add the routing scope.
- **Decision:** a knowledge-bound prompt on a cloud provider is refused before retrieval
  (`knowledge_egress_not_permitted`) unless the operator allow-lists the knowledge base and records
  the reference of the separate approvals. All settings default to empty.

## ADR-039: Controlled generation settings

- **Status:** Implemented on verified disposable stacks.
- **Decision:** runtime configuration gains an Ollama `context_window` (2,048 to 32,768) and `seed`,
  sent only when set so earlier revisions keep their exact request, plus retrieval settings (mode,
  top-k, candidates, thresholds, context limit). Bedrock rejects the Ollama-only fields.

## ADR-040: Superseded sections are not evidence

- **Status:** Implemented on verified disposable stacks (14 December 2026).
- **Context:** the first live probe retrieved the superseded 2024 travel edition before the 2026
  edition and answered with its figures (55 and 0.28), which the support check accepted because the
  figures were in the retrieved passage.
- **Decision:** a section reference such as `TE-06` identifies one rule. Within a revision, when two
  member documents carry the same reference, only the section from the document with the higher
  precedence (then the later effective date) is evidence, for retrieval and full context alike. The
  number excluded is recorded (`aiops.retrieval.superseded`). Submitting a revision with repeated
  references already requires the reviewer to acknowledge them; the dialog now states which text
  will be used.
- **Consequences:** a deliberately historical question about a superseded edition cannot be answered
  from that revision. None of the frozen scenarios asks one.

## ADR-041: One RAG pipeline for Ollama and Bedrock

- **Status:** Implemented on a verified disposable trial stack (14 December 2026). The owner
  confirmed the `BEDROCK_GATE` sign-offs are recorded but supplied no reference; obtaining and filing
  those references remains outstanding. Customer handover and production remain on hold.
- **Reconciliation:** AGENTS.md and ADR-008 said the application never calls a cloud model, while
  ADR-030 implemented an opt-in Bedrock trial. The governance text now states the actual rule: Ollama
  is the default and works offline; the trial is opt-in per installation, server-side only, for
  synthetic data, on exactly approved targets. No organisational approval is implied.
- **Decision:**
  - The same `ExecutionEngine` runs knowledge-bound prompts on either provider; there is no second
    path. Embeddings stay local (ADR-034).
  - Knowledge excerpts reach Bedrock only when the knowledge base, the **exact target** (which fixes
    the routing scope) and the approval reference are all configured
    (`BEDROCK_KNOWLEDGE_EGRESS`, `BEDROCK_KNOWLEDGE_TARGETS`, `BEDROCK_KNOWLEDGE_APPROVAL_REFERENCE`),
    checked before retrieval. The API refuses to start if a knowledge target is not an enabled target.
    These variables exist only in the trial Compose override; the launcher sets them per run.
  - Bedrock knowledge requests are budgeted against 32,768 tokens, below every approved target's
    window.
  - Six targets were added to the code-owned catalog after read-only discovery (catalog, inference
    profiles and per-model availability; no inference): Mistral Large 3, Ministral 3 14B and Qwen3 235B
    A22B 2507 and DeepSeek V3.2 (in-region, Mumbai), Nova Pro and Nova Micro (Asia-Pacific profile, the
    scope already approved for Nova Lite). Each is still enabled per installation. Discovered models
    are never approved automatically; Anthropic and proprietary OpenAI models were skipped because the
    AWS agreement is not accepted for this account, including the previously listed Claude profiles.
  - The Converse contract discards reasoning blocks unread; an answer needs a text block.
  - Runtime Configuration shows, per Bedrock model, which knowledge bases it may receive.
  - Credentials stay in the API container: never in the browser, APIs, telemetry, logs, audit or
    screenshots.
- **Requirements:** FR-RAG-09, FR-RAG-10, NFR-LOC-02 (amended).

---

## Dependency and licence register

All versions were checked against the public registries on 8 December 2026 **[V]**. Copyleft or unknown licences are flagged. In P1 the full transitive dependency trees of `uv.lock` and `package-lock.json` must be scanned and any flagged licence added below before merge (NFR-SEC-06).

**P1 transitive scan (8 December 2026).** Python runtime: 51 distributions read from package metadata inside the `api` image. npm: 356 packages read from `package-lock.json`. Both were produced by `backend/scripts/licence_report.py`; the output is in `docs/evidence/phase1/`. No GPL, AGPL, LGPL, SSPL or unknown licences. Items flagged for review are listed under "Rejected or flagged".

**Phase 4 (8 December 2026).** No dependency was added or upgraded. The Trace Explorer uses the existing `httpx`, Pydantic and React components. The licence scan was repeated in `docs/evidence/phase4/`.

**Phase 5.** No Python or npm dependency version was added or changed. The import gate uses
the Python standard library. The existing external images now have manifest pins.

**UI refinement (9 December 2026, ADR-026).** No dependency was added, removed or upgraded; neither
`package.json` nor `package-lock.json` changed. React Bits, MotionSites and other reference products
were used as visual inspiration only; no third-party source code or asset was copied.

**Bedrock trial (ADR-030).** The implementation reuses pinned HTTPX.
Dependency, lockfile and image pins are unchanged.

**Knowledge Base (ADR-032 to ADR-041, 14 December 2026).** One Python runtime dependency was added:
`pypdf` 7.3.1 (BSD-3-Clause, verified on PyPI), which has no transitive dependencies; `uv.lock`
changed for it only. The PostgreSQL image is now built locally from the pinned digest with pgvector
0.8.7 (PostgreSQL Licence) compiled from its checksum-verified source. The embedding model
`nomic-embed-text` is Apache-2.0. No npm dependency changed. The Bedrock reconciliation (ADR-041)
added no dependency.

### Backend runtime (Python 3.12)

| Package | Version | Licence | Notes |
|---|---|---|---|
| fastapi | 0.165.2 | MIT | |
| uvicorn[standard] | 0.56.0 | BSD-3-Clause | |
| pydantic | 2.14.4 | MIT | |
| pydantic-settings | 2.16.4 | MIT | |
| sqlalchemy[asyncio] | 2.1.10 | MIT | OTel SQLAlchemy instrumentation supports `>=1.4.3,<2.2.0` **[V]** |
| greenlet | 3.5.6 | MIT AND PSF-2.0 | Transitive, through `sqlalchemy[asyncio]` |
| asyncpg | 0.32.0 | Apache-2.0 | ADR-004 |
| alembic | 1.20.1 | MIT | |
| argon2-cffi | 25.1.0 | MIT | Argon2id local password hashing; verified on PyPI |
| argon2-cffi-bindings | 26.2.0 | MIT | Transitive, through `argon2-cffi` |
| cffi | 2.1.1 | MIT-0 | Transitive, through `argon2-cffi-bindings` |
| pycparser | 3.12 | BSD-3-Clause | Transitive, through `cffi` |
| httpx | 0.29.0 | BSD-3-Clause | |
| opentelemetry-api | 1.46.1 | Apache-2.0 | |
| opentelemetry-sdk | 1.46.1 | Apache-2.0 | |
| opentelemetry-exporter-otlp-proto-http | 1.46.1 | Apache-2.0 | |
| opentelemetry-instrumentation-fastapi | 0.67b1 | Apache-2.0 | Supports `fastapi ~= 0.92` **[V]** |
| opentelemetry-instrumentation-httpx | 0.67b1 | Apache-2.0 | Supports `httpx >= 0.18.0` **[V]** |
| opentelemetry-instrumentation-sqlalchemy | 0.67b1 | Apache-2.0 | |
| opentelemetry-semantic-conventions | 0.67b1 | Apache-2.0 | Transitive |
| pypdf | 7.3.1 | BSD-3-Clause | PDF text extraction in an isolated subprocess (ADR-032) |

### Backend development

| Package | Version | Licence |
|---|---|---|
| pytest | 9.2.0 | MIT |
| pytest-asyncio | 1.5.0 | Apache-2.0 |
| ruff | 0.17.6 | MIT |
| mypy | 2.4.1 | MIT |

### Rejected or flagged

| Package | Version | Licence | Outcome |
|---|---|---|---|
| psycopg | 3.3.9 | LGPL-3.0-only (**copyleft, flagged**) | Not used (ADR-004) |
| typescript | 7.0.2 | Apache-2.0 | Not used: outside the `typescript-eslint` peer range (ADR-013) |
| certifi | 2026.11.20 | MPL-2.0 (weak, file-level copyleft; **flagged for review**) | Transitive runtime dependency of `httpx`; used unmodified. MPL obligations apply only to modified MPL files. |
| pathspec | 1.1.1 | MPL-2.0 (weak copyleft; **flagged for review**) | Transitive development-only dependency of `mypy`; not in the API image. |
| lightningcss (+ platform binaries) | 1.33.0 | MPL-2.0 (weak copyleft; **flagged for review**) | Transitive build-time dependency of Tailwind CSS 4; not shipped in the built bundle. |
| caniuse-lite | 1.0.30001832 | CC-BY-4.0 (**flagged for review**) | Transitive build-time browser data; not shipped in the built bundle. |

### Frontend (Node 26)

Peer ranges checked **[V]**: `typescript-eslint` accepts `eslint ^10` and `typescript <6.1.0`; `vitest` accepts `vite ^8`, any `jsdom` and `@types/node >=24`; `@vitejs/plugin-react` needs `vite ^8`; `@tailwindcss/vite` accepts `vite ^8`; `eslint-plugin-react-hooks` accepts `eslint ^10`.

| Package | Version | Licence | Use |
|---|---|---|---|
| react, react-dom | 19.3.1 | MIT | Runtime |
| radix-ui | 1.8.4 | MIT | Runtime (shadcn/ui primitives) |
| class-variance-authority | 0.7.1 | Apache-2.0 | Runtime (shadcn/ui) |
| clsx | 2.1.1 | MIT | Runtime (shadcn/ui) |
| tailwind-merge | 3.7.3 | MIT | Runtime (shadcn/ui) |
| lucide-react | 1.88.0 | ISC | Runtime (icons) |
| vite | 8.4.1 | MIT | Build |
| @vitejs/plugin-react | 6.3.1 | MIT | Build |
| typescript | 6.0.3 | Apache-2.0 | Build (ADR-013) |
| tailwindcss, @tailwindcss/vite | 4.3.5 | MIT | Build |
| tw-animate-css | 1.4.0 | MIT | Build (shadcn/ui) |
| shadcn | 4.24.1 | MIT | Development CLI; copies component source into the repository |
| @types/react | 19.3.3 | MIT | Types |
| @types/react-dom | 19.3.0 | MIT | Types |
| @types/node | 26.6.11 | MIT | Types |
| eslint | 10.16.0 | MIT | Lint |
| @eslint/js | 10.0.1 | MIT | Lint |
| typescript-eslint | 8.75.0 | MIT | Lint |
| eslint-plugin-react-hooks | 7.1.1 | MIT | Lint |
| eslint-plugin-react-refresh | 0.5.8 | MIT | Lint |
| globals | 17.15.0 | MIT | Lint |
| vitest | 5.1.2 | MIT | Test |
| jsdom | 31.0.1 | MIT | Test |
| @testing-library/react | 16.3.3 | MIT | Test |
| @testing-library/jest-dom | 8.0.0 | MIT | Test |
| @testing-library/user-event | 14.6.14 | MIT | Test |
| @testing-library/dom | 10.4.2 | MIT | Test (peer dependency of `@testing-library/react`) |
| @playwright/test | 1.65.2 | Apache-2.0 | Browser end-to-end tests, using the installed Microsoft Edge channel so no browser download is needed |

### Pinned container images

| Image | Tag | Verified on Docker Hub | Use |
|---|---|---|---|
| postgres | `18.7-alpine` | Yes, updated 2026-12-08 | Database (ADR-017); since ADR-033 the base of the locally built `aiops-hub-postgres:18.7-pgvector-0.8.7` image |
| pgvector (source) | `v0.8.7` (`sha256:cac0b10c360f05b2d521200105ba3697e773d4cd3731f5a915a7e37ebe0bea85`) | Release tarball checked by `ADD --checksum` | Compiled into the database image (ADR-033); PostgreSQL Licence |
| jaegertracing/jaeger | `2.23.0` | Yes, latest 2.x tag | Traces (ADR-005) |
| python | `3.12.16-slim-trixie` | Yes, updated 2026-11-28 | API and migrate images |
| node | `26.14.0-alpine` | Yes, updated 2026-12-04 | Frontend build stage |
| nginx | `1.30.8-alpine` | Yes, updated 2026-11-25 (stable line) | Web server. The official image runs as its built-in `nginx` user (uid 101) on port 8080; `nginxinc/nginx-unprivileged` has no 1.30.8 tag. |
| ollama/ollama | `0.40.19` | Yes; matches the host version | Optional `ollama` profile (ADR-002) |
| ghcr.io/astral-sh/uv | `0.11.8` | Yes, pulled and used for the P1 build (8 December 2026) | Copies the `uv` binary into the API image |
| ghcr.io/gitleaks/gitleaks | `v8.30.1` (`sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f`) | Yes, latest release (21 March 2026); pulled 8 December 2026 | Secret scan of git history before a push. Not part of the running stack. |

Pinning by image digest is a P5 hardening item.

### Tools, runtimes and model

| Item | Version | Licence | Notes |
|---|---|---|---|
| Python (local, via uv) | 3.12.13 | PSF-2.0 | Image uses 3.12.16 |
| uv | 0.11.8 | MIT OR Apache-2.0 | |
| gitleaks | 8.30.1 | MIT | Run from its container image; not installed on the host |
| Node.js (local) | 26.5.0 | MIT | Build image uses 26.14.0 |
| Ollama (host) | 0.40.19 | MIT | |
| qwen2.5:1.5b | Q4_K_M | Apache-2.0 **[V]** | ADR-003 |
| nomic-embed-text:latest | digest `0a109f422b47e3a30ba2b10eca18548e944e8a23073ee3f3e947efcf3c45e59f` | Apache-2.0 **[V]** | Local embeddings, 768 dimensions, capability `embedding` only (ADR-034) |
| Jaeger | 2.23.0 | Apache-2.0 | |
| PostgreSQL | 18.7 | PostgreSQL Licence (permissive) | |
| nginx | 1.30.8 | BSD-2-Clause | |
| Docker Desktop (host) | 29.1.3 | Docker Subscription Service Agreement | **Flagged for review:** commercial use in larger organisations requires a paid Docker subscription. Confirm Minfy's licence, or use Docker Engine on Linux, Rancher Desktop or Podman. |
