# Architecture: AI Operations Hub

| | |
|---|---|
| Status | Local-first modular monolith accepted for the training MVP at the 8 December review. Updated for the Project 12 synthetic POC; no production architecture approval. See [DECISIONS.md](DECISIONS.md) for ADR status. |
| Date | Originally 8 December 2026; closeout 10 December 2026 |
| Related | [DISCOVERY.md](DISCOVERY.md), [REQUIREMENTS.md](REQUIREMENTS.md), [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) |

## 1. Overview

AI Operations Hub is a **modular monolith** (ADR-001): one FastAPI service, one React single-page app, one PostgreSQL database, Jaeger v2 for traces, and Ollama for local inference. Everything runs on one machine with Docker Compose, except Ollama, which runs natively on the host (ADR-002).

Both user experiences, the reference application and the admin workspace, call the same **ExecutionEngine** inside the API (FR-ENG-01). The admin portal never talks to the model or to Jaeger directly from the browser; it goes through the API so that authentication and permission checks apply, and every change is audited (ADR-018, ADR-024).

**Product and reference application (ADR-029, superseding ADR-028).** The product is the
administration workspace, **AI Operations Hub** (Self-Serve Customer Admin Portal). `/` redirects
to `/admin`; each signed-in account lands on an Overview built only from permitted live state.
Policy Assistant at `/reference` calls `POST /api/v1/assistant/messages` with a question and up
to 10 earlier turns. It renders replies as plain text without internal policy citations, while
Playground keeps the citations for review. Formatting is display-only; replies in conversation
history are unchanged. The reference ID and link to its trace are available under **Technical details**.
`safety.ts` withholds an apparent credential before sending (best effort, not a security boundary).
The engine resolves the published version of `ASSISTANT_PROMPT_KEY` (default
`business-policy-assistant`) separately from the active model configuration. Restoring runtime
settings does not restore policy text. The prompt is
seeded from `backend/app/modules/prompts/seed_data.py`; a drift test checks its rules against the
synthetic travel and expense [knowledge set](reference-application/knowledge-set.json).
Internal identities (`employee_assistant`, `employee-it-support`, DB names and API paths) remain
unchanged. ADR-029 added `GET /api/v1/admin/workspace` for authenticated workspace facts.

**Knowledge Base and grounded answers (ADR-032 to ADR-041).** A prompt version can bind one
knowledge base with a `retrieval` or `full_context` strategy. Knowledge lives in versioned
documents and independently approved revisions in PostgreSQL with pgvector; embeddings come only
from local Ollama. The same `ExecutionEngine` resolves the published revision (or, in Playground
only, a selected unpublished one), retrieves or loads current sections, budgets the context,
calls the active provider and verifies the reply against the supplied excerpts before returning
it. Policy Assistant then shows readable sources for supported citations. Behaviour (prompt
versions), knowledge (revisions) and model settings (runtime revisions) change independently. See
[section 5.1](#51-knowledge-ingestion-and-grounded-execution).

## 2. System context

```mermaid
flowchart LR
  Employee["Employee"]
  ItAdmin["Customer IT admin"]
  Analyst["IT support analyst"]
  Auditor["Auditor"]
  Hub["AI Operations Hub"]
  Ollama["Ollama on host, local model"]
  Jaeger["Jaeger v2"]

  Employee -->|"asks IT questions"| Hub
  ItAdmin -->|"manages prompts and runtime config"| Hub
  Analyst -->|"investigates traces"| Hub
  Auditor -->|"reviews audit history"| Hub
  Hub -->|"chat inference over HTTP"| Ollama
  Hub -->|"exports spans over OTLP/HTTP"| Jaeger
  Hub -->|"queries traces over API v3"| Jaeger
```

No component calls an internet service at runtime (NFR-LOC-02).

## 3. Containers and deployment

```mermaid
flowchart TB
  subgraph workstation [Developer or customer workstation]
    browser["Browser"]
    ollama["Host Ollama, localhost:11434"]
    subgraph compose [Docker Compose project aiops-hub]
      web["web: nginx 1.30.8 + built React SPA, 127.0.0.1:8080"]
      api["api: FastAPI on Python 3.12, 127.0.0.1:8001"]
      migrate["migrate: one-shot Alembic upgrade and seed"]
      postgres[("postgres: PostgreSQL 18.7, 127.0.0.1:5432, volume pgdata")]
      jaeger["jaeger: Jaeger 2.23.0 with Badger, internal UI and OTLP, volume jaeger_badger"]
    end
  end

  browser -->|"HTTP"| web
  web -->|"/api proxied"| api
  migrate -->|"schema and seed"| postgres
  api -->|"asyncpg"| postgres
  api -->|"host.docker.internal:11434"| ollama
  api -->|"OTLP/HTTP :4318"| jaeger
```

| Service | Image (pinned) | Development host ports | Notes |
|---|---|---|---|
| `web` | `nginx:1.30.8-alpine` (build stage `node:26.14.0-alpine`) | `127.0.0.1:8080` | Serves the SPA and proxies `/api/` to `api:8000`, so the browser sees one origin (ADR-014). Adds security headers (NFR-SEC-07). |
| `api` | `python:3.12.16-slim-trixie` | `127.0.0.1:8001` | Port 8000 on the host is taken by an unrelated process, so 8001 is used (ADR-016). Runs as a non-root user. |
| `migrate` | same image as `api` | none | Uses the database owner to upgrade, configure the separate runtime role and seed; `api` starts only after it succeeds (ADR-015, ADR-023). |
| `postgres` | `postgres:18.7-alpine` | `127.0.0.1:5432` | Named volume `pgdata` (ADR-017). |
| `jaeger` | `jaegertracing/jaeger:2.23.0` | `127.0.0.1:16686`, `127.0.0.1:4318` | Badger storage on the named volume `jaeger_badger`, 7-day span TTL (ADR-005). The OTLP HTTP port is published for a native development API; the gRPC receiver is internal. |
| Ollama | host install | `localhost:11434` (host) | Reached from containers through `host.docker.internal`; Compose adds `host-gateway` mapping for Linux. An optional `ollama` Compose profile exists for hosts without a native install (ADR-002). |

**Run modes**

- **Disposable POC and regression:** the [presenter launcher](project12/DEMO_SCRIPT.md#before-you-present-10-minutes) and guarded verifier create a unique project, database name, PostgreSQL and Jaeger volumes, run marker, image tags and loopback ports. Neither selects retained storage. The [engineering handover](project12/ENGINEERING_HANDOVER.md) records the exact demo build and observed versions.
- **Customer-mode profile (release hold):** `docker compose -f docker-compose.yml -f compose.handover.yml up -d --build --wait`. Only nginx is published on loopback; API, PostgreSQL and Jaeger stay on the internal network. The profile defaults to a separate project (`aiops-handover`) and its own volumes. Customer inference refuses unapproved model digests.
- **Full development stack:** `docker compose up --build`. The workspace is `/admin` and Policy Assistant is `/reference` on `http://127.0.0.1:8080`; API and Jaeger UI are at `http://127.0.0.1:8001` and `http://127.0.0.1:16686`. Jaeger's HTTP receiver is also published for integration tests; its gRPC receiver is internal.
- **Development:** start `postgres` and `jaeger` with Compose; run the API natively with uvicorn on port 8001; run the Vite dev server on port 5173, which proxies `/api` to port 8001.

Third-party runtime images, build images and the Dockerfile frontend are pinned by tag and
manifest digest (ADR-025). The first build can still require registry and package acquisition.
Image updates require intentionally refreshing the pins and rerunning verification.

## 4. Modules inside the API

```mermaid
flowchart TB
  subgraph http [HTTP layer, FastAPI routers]
    assistantRouter["assistant"]
    playgroundRouter["admin playground, P3"]
    healthRouter["health"]
    adminPromptsRouter["admin prompts, P2"]
    adminConfigRouter["admin runtime config, P3"]
    tracesRouter["traces, P4"]
    auditRouter["audit, P2 and P5"]
    iamRouter["iam, P2"]
    knowledgeRouter["admin knowledge, KB"]
  end
  subgraph domain [Domain modules]
    aiEngine["ai_engine"]
    prompts["prompts"]
    runtimeConfig["runtime_config, P3"]
    audit["audit, P2"]
    iam["iam, P2"]
    traceQuery["trace_query, P4"]
    knowledge["knowledge, KB"]
  end
  subgraph platform [Platform]
    core["core: config, telemetry, errors"]
    db["db: SQLAlchemy base and sessions"]
  end

  assistantRouter --> aiEngine
  playgroundRouter --> aiEngine
  healthRouter --> db
  healthRouter --> aiEngine
  adminPromptsRouter --> prompts
  adminConfigRouter --> runtimeConfig
  tracesRouter --> traceQuery
  auditRouter --> audit
  iamRouter --> iam
  knowledgeRouter --> knowledge
  knowledgeRouter --> aiEngine
  aiEngine --> prompts
  aiEngine --> runtimeConfig
  aiEngine --> knowledge
  knowledge --> audit
  knowledge --> db
  prompts --> audit
  runtimeConfig --> audit
  iam --> audit
  prompts --> db
  runtimeConfig --> db
  audit --> db
  iam --> db
  domain --> core
  http --> core
```

**Boundary rules** (checked by review and the AST import gate in `backend/tests/unit/test_module_boundaries.py`):

1. Routers contain HTTP concerns only: validation schemas, dependency wiring, status codes. Business rules live in domain modules.
2. A module uses another module only through that module's public service functions and data classes, never through its ORM models or tables.
3. `ai_engine` has no FastAPI imports. It uses a prompt source, a model-settings source, and a chat backend, so it can be tested without a database or Ollama.
4. Only `ai_engine` adapters perform model I/O, for chat and for embeddings (FR-ENG-01, amended by ADR-034). The knowledge worker and retriever receive the embedding backend and knowledge source as ports. Only `trace_query` calls Jaeger's query API.
5. Every state-changing domain operation writes its audit event in the same database transaction as the change (P2 onward).
6. `core` and `db` depend on no domain module.

The static gate understands absolute and relative imports, rejects cross-module imports of
private code (including other modules' ORM models), enforces the platform/engine direction,
and restricts outbound HTTP client imports to the adapters within domain modules. Model catalog
ports expose discovery, not inference. The composition root still wires adapters and services.

## 5. Vertical slice: request flow

```mermaid
sequenceDiagram
  autonumber
  participant B as Browser
  participant N as nginx
  participant A as FastAPI router
  participant E as ExecutionEngine
  participant R as PromptResolver
  participant C as RuntimeConfiguration
  participant P as PostgreSQL
  participant O as Ollama
  participant J as Jaeger

  B->>N: POST /api/v1/assistant/messages
  N->>A: proxy request
  A->>A: validate body, start server span
  A->>E: execute(prompt_key, message, history, channel)
  E->>R: resolve_active(prompt_key)
  R->>P: SELECT active prompt version
  P-->>R: key, version, system prompt
  R-->>E: ResolvedPrompt
  E->>C: resolve_model_settings()
  C->>P: SELECT active configuration version
  C-->>E: ModelSettings snapshot
  E->>O: GET /api/tags (every request, never cached)
  O-->>E: model is installed and local
  E->>O: POST /api/chat (system, history, user)
  O-->>E: reply, token counts, durations
  E-->>A: ExecutionResult with trace_id
  A-->>N: 200 JSON
  N-->>B: reply, prompt version, model, latency, reference ID
  A--)J: batched spans over OTLP/HTTP
```

The anonymous assistant admits validated requests through an installation-wide rolling
start-rate and in-flight limit before calling the shared engine. A rejection returns `429` with
`Retry-After`, a stable code and a reference ID; no inference is started. The packaged API runs
one worker. The counters live in that worker, reset on restart and do not depend on client IP
or proxy headers. The authenticated playground keeps its original permission-gated path.

Spans are exported asynchronously by a batch processor, so Jaeger availability never blocks or fails a user request.
The playground calls this same engine with a selected prompt version and one message, so its
lookup is `resolve_version` instead of `resolve_active`. It reads the same active configuration
and does not write either registry or store messages and replies.

### 5.1 Knowledge ingestion and grounded execution

Diagrams: [knowledge publication](architecture/images/diagram-knowledge.png),
[grounded answer](architecture/images/diagram-grounded.png),
[grounded answer on Bedrock](architecture/images/diagram-grounded-bedrock.png) and the interactive
[architecture page](architecture/ai-operations-hub-architecture.html).

**Ingestion (ADR-032 to ADR-035).** An upload is checked and parsed (PDF in a separate,
time-limited process), normalised and split at headings into sections with exact offsets, all in
one transaction that also writes the audit event. The in-process worker then embeds pending
sections through the local embedding adapter (`truncate: false`, guarded like chat) and marks the
version `ready` or `failed` with a processing trace. A revision freezes a set of ready versions on
submission; a different account approves the manifest and publishes it. Database triggers and a
partial unique index enforce the lifecycle.

**Grounded execution (ADR-036 to ADR-041).** For a knowledge-bound prompt the engine:

1. resolves the published revision, or the selected one in Playground only, and refuses if the
   index is incomplete;
2. on Bedrock, refuses before reading any excerpt unless the base, the exact target and an
   approval reference are configured;
3. embeds the question locally and runs exact dense search fused with full-text search over the
   revision's current sections (superseded and revoked sections excluded), or loads every current
   section for `full_context`; abstains without a model call when nothing is relevant;
4. budgets the context (8,192 tokens for Ollama unless configured, 32,768 for Bedrock), dropping
   whole sections or refusing full context, never truncating;
5. sends the code-owned grounding guidance, business instructions and nonce-delimited labelled
   excerpts to the active provider;
6. embeds the reply's statements locally, checks labels, support and figures, and suppresses an
   unsupported or unsafe reply before it reaches the user.

Every step is a span with identifiers and numbers only (ADR-037).

## 6. Data model

### 6.1 Phase 1 tables

```mermaid
erDiagram
  PROMPTS ||--o{ PROMPT_VERSIONS : has
  PROMPTS {
    uuid id PK
    varchar key UK
    varchar name
    text description
    timestamptz created_at
    timestamptz updated_at
  }
  PROMPT_VERSIONS {
    uuid id PK
    uuid prompt_id FK
    int version
    varchar status
    text system_prompt
    text change_note
    varchar created_by
    timestamptz created_at
    timestamptz activated_at
  }
```

Constraints enforced in the database (ADR-009):

| Table | Constraint | Purpose |
|---|---|---|
| `prompts` | `key` unique; check `key ~ '^[a-z0-9][a-z0-9-]*[a-z0-9]$'` | Stable, URL-safe identifiers |
| `prompt_versions` | unique `(prompt_id, version)`; check `version >= 1` | Monotonic version numbers |
| `prompt_versions` | check `status IN ('draft', 'active', 'archived')` | Valid lifecycle states |
| `prompt_versions` | check `length(btrim(system_prompt)) > 0` | No empty prompts |
| `prompt_versions` | partial unique index on `prompt_id` where `status = 'active'` | At most one active version per prompt, even under concurrent publishes |
| `prompt_versions` | foreign key to `prompts` with `ON DELETE RESTRICT` | History is never silently lost |

Primary keys use `gen_random_uuid()`, built into PostgreSQL 13 and later. All timestamps are `timestamptz`.

### 6.2 Identity, audit and planned configuration tables

| Table | Phase | Purpose |
|---|---|---|
| `users` | P2 | Local admin accounts: username, Argon2id hash, display name, disabled flag. |
| `user_role_bundles` | P2 | Bundle assignments per user (`support_analyst`, `prompt_manager`, `auditor`, `administrator`). Bundles map to granular permissions in code; endpoints check permissions only (ADR-022). |
| `sessions` | P2 | Server-side sessions: hashed token, user, created, last seen, expiry. |
| `sign_in_windows` | P2 | Persistent per-username and installation-wide failure counters and window start times. |
| `audit_events` | P2 | Append-only: time, actor, action, target type and ID, before and after (JSONB), change note, trace ID. The application role is granted `INSERT` and `SELECT` only. |
| `runtime_config_versions` | P3 | Versioned runtime settings (JSONB validated by Pydantic), unique version number, partial unique index for the active row, change note, author and optional restore lineage. The application role has `SELECT`, `INSERT` and `UPDATE` on `is_active` only; no delete or history edits. |

Conversations are not stored (ADR-011, FR-AST-08).

## 7. Telemetry design

### 7.1 Pipeline

- OpenTelemetry Python SDK 1.46.1 with a `BatchSpanProcessor` and the OTLP/HTTP exporter, sending to `http://jaeger:4318/v1/traces` (ADR-005).
- Automatic instrumentation (0.67b1): FastAPI (server spans; health endpoints excluded), SQLAlchemy (database client spans) and HTTPX (HTTP client spans for Ollama calls).
- Manual spans for the engine and prompt lookup, and for the model call following the GenAI semantic conventions (ADR-007).
- Resource attributes: `service.name = aiops-hub-api`, `service.version`, `deployment.environment.name`.
- Sampling: always on (NFR-OBS-05).

### 7.2 Span tree for one assistant request

```text
POST /api/v1/assistant/messages        SERVER    FastAPI instrumentation
└── ai_engine.execute                  INTERNAL  manual
    ├── prompt.resolve_active          INTERNAL  manual
    │   └── SELECT <database>          CLIENT    SQLAlchemy instrumentation
    ├── SELECT <database>              CLIENT    active configuration lookup
    └── chat qwen2.5:1.5b              CLIENT    manual, GenAI conventions
        ├── GET                        CLIENT    HTTPX instrumentation (/api/tags, local-model check on every request)
        └── POST                       CLIENT    HTTPX instrumentation (/api/chat)
```

### 7.3 Attributes

| Span | Attributes |
|---|---|
| `ai_engine.execute` | On resolution: `aiops.channel` (`employee_assistant` or `admin_playground`), `aiops.prompt.key`, `aiops.prompt.version`, `aiops.prompt.version_id`, `aiops.config.version`, `aiops.config.version_id`, `aiops.config.timeout_seconds`, `aiops.config.keep_alive`, `gen_ai.request.model`, `gen_ai.request.temperature`, `gen_ai.request.max_tokens`. Also records history count and `error.type` on failure. |
| `prompt.resolve_active`, `prompt.resolve_version` | `aiops.prompt.key`, `aiops.prompt.version`, `aiops.prompt.version_id`, and `error.type` on failure. |
| `chat {model}` | Same resolved execution attributes, plus GenAI operation/provider, response model, finish reason, token usage, server address/port, Ollama duration attributes, and `error.type` on failure. |
The content attributes `gen_ai.system_instructions`, `gen_ai.input.messages` and `gen_ai.output.messages` are **not implemented** in the MVP and there is no setting to enable them (NFR-OBS-03, ADR-007).

The `ollama.*` durations come from Ollama's own response fields (`total_duration` and the others, reported in nanoseconds and converted to milliseconds). Every number on a span is measured, never estimated. Provider finish reasons are exposed only as `stop` or `length`; unrecognized values are omitted.

### 7.4 Errors on spans (ADR-021)

- Application spans are started with automatic exception recording turned off. On failure they set status ERROR with the stable error code as the description and set `error.type`. No exception events, messages or stack traces are attached.
- Exception messages raised inside the application are written by us and never include user input or upstream response content. Upstream bodies (for example Ollama's `{"error": "..."}`) are reduced to the HTTP status code.
- A pure ASGI catch-all middleware sits inside the application-owned HTTP server span. That span
  samples at 100%, starts with an empty propagation context and uses only static route templates.
  Incoming tracing headers cannot set its reference, baggage or sampling decision (ADR-027).
- The SQLAlchemy engine is created with `hide_parameters=True`, so bound values never appear in database error messages.
- A sanitizing wrapper around the OTLP exporter applies to every span, including library spans:
  - drops `exception` events;
  - drops status descriptions that are not stable error codes;
  - on HTTP server spans, removes client-controlled attributes (full URL, query string, user agent, host, client IP) and replaces the raw path with the route template.
- API errors use stable codes and trace IDs; nginx access logs contain only time, status, response size and duration. nginx diagnostic logs that can include raw URIs are disabled (ADR-023).

### 7.5 Reference IDs

The trace ID is the native OpenTelemetry trace identifier shared by all spans in one execution.
Assistant and playground responses, including API errors, expose the 32-character ID as the
**reference ID**. An analyst pastes it into the Trace Explorer (`/admin/traces`), which fetches the
trace from Jaeger through the API (FR-TRC-01). Playground results link straight to their trace.
Readiness failures include the actual request reference alongside check names. Failures generated
by nginx before it can return an API response do not carry a reference. Both boundaries cap
the wire body at 512 KiB. Historical trace links bind version numbers to revision UUIDs; older
traces without an ID remain readable but cannot prove revision identity.

### 7.6 Jaeger configuration

Based on the upstream `cmd/jaeger/config-badger.yaml` for v2.23.0:

- OTLP receivers on gRPC and HTTP listen inside the container. Only the HTTP receiver is published on loopback for development; neither is published for handover.
- A single Badger trace store on the `jaeger_badger` volume with a 168-hour span TTL (Q5). The upstream archive store is omitted.
- `jaeger_query` serves the UI and API v3 on port 16686; `healthcheckv2` on port 13133 for the Compose health check.

### 7.7 Jaeger API v3 contract used by trace investigation (P4)

Verified against the v2.23.0 source (`http_gateway.go`, `query_parser.go`), its response snapshot
and the running container. Live contract tests pin these rules
(`backend/tests/integration/test_traces_live.py`).

| Route | Use |
|---|---|
| `GET /api/v3/traces/{trace_id}` | Trace detail. The response is OTLP JSON wrapped as `{"result": {"resourceSpans": [...]}}`; trace and span IDs are hex strings. An unknown ID returns 404. |
| `GET /api/v3/traces` | Search. Each result includes the stored spans for that trace; export and retention can make it incomplete. |

| Search parameter | Rule |
|---|---|
| `query.serviceName` | Required; missing returns 501 |
| `query.startTimeMin`, `query.startTimeMax` | Required RFC 3339 times; missing returns 400 |
| `query.operationName` | Optional; the explorer always sends `ai_engine.execute` |
| `query.searchDepth` | Maximum number of traces, 1 to 10,000; 10,001 returns 400 |
| `query.durationMin`, `query.durationMax` | Go durations such as `1500000us`; matched by any span in the trace |
| `query.attributes` | JSON object of string values; integers match their decimal string; `error=true` matches traces with an error span |

An empty search returns 404 `{"error": {"httpCode": 404, "message": "No traces found"}}`; the client
treats that as no results. Array attributes come back as JSON strings, for example
`gen_ai.response.finish_reasons` is `'["stop"]'`.

**How the Trace Explorer uses it (ADR-024).**

- `client.py` is the only code that calls Jaeger. It validates responses with Pydantic (ADR-006),
  caps a response at 32 MiB, and turns failures into `trace_store_unavailable` (503) or
  `trace_store_invalid_response` (502), without Jaeger's response body.
- `analysis.py` groups spans by trace and builds the tree. It truncates at 1,000 spans and treats
  orphans and cycles as partial. It derives a summary (source, outcome, error code, prompt and
  configuration versions, model, engine latency) and the findings: the failure root cause, the
  largest self time, generation statistics and cold starts. Only allow-listed attributes leave
  this module.
- A server HTTP 4xx/5xx, an OpenTelemetry server error or a terminal engine error means failure.
  A recorded 2xx indicates success unless the engine failed or a successful assistant/playground
  trace is missing its expected engine span. A failed child operation alone is not a failed
  request; it appears separately when the request succeeded. Without sufficient terminal
  evidence, the outcome is `unknown`. A terminal failure can still be established on a
  partial trace. Direct ID lookup can also describe administrative requests.
- `service.py` applies the bounds (7-day window, 1-hour default, 50 results, 200 traces examined)
  and pushes the filters Jaeger supports. It classifies outcomes on the API side rather than
  relying on Jaeger's `error=true`, which would match recovered errors and miss some HTTP-only
  failures. Latency is checked on the execution span. Only executions with an engine span are
  searchable; pre-engine failures and other requests require direct ID lookup. The UI warns
  when the search may be incomplete.

## 8. Security architecture

### 8.1 Trust boundaries

```mermaid
flowchart LR
  subgraph untrusted [Untrusted: browser]
    empUi["Employee UI"]
    adminUi["Admin UI"]
  end
  subgraph composeNet [Trusted: Compose network]
    nginxSvc["nginx"]
    apiSvc["FastAPI"]
    pgSvc[("PostgreSQL")]
    jaegerSvc["Jaeger"]
  end
  subgraph hostProc [Host process]
    ollamaSvc["Ollama"]
  end

  empUi -->|"B1: HTTP on 127.0.0.1:8080"| nginxSvc
  adminUi -->|"B1: HTTP, session cookie from P2"| nginxSvc
  nginxSvc --> apiSvc
  apiSvc -->|"B2: credentials from .env"| pgSvc
  apiSvc -->|"B3: HTTP, local models only"| ollamaSvc
  apiSvc -->|"B4: OTLP and API v3, no auth"| jaegerSvc
```

| Boundary | What crosses it | Controls |
|---|---|---|
| B1 browser to API | Employee questions, admin actions | Ports bound to `127.0.0.1`; strict input validation; size limits; safe error envelope; security headers; sessions, roles and CSRF protection from P2 |
| B2 API to PostgreSQL | Prompts, config, audit, sessions | API gets only the `aiops_runtime` credential; bound parameters and explicit grants; `audit_events` allows `SELECT` and `INSERT` only (ADR-023) |
| B3 API to Ollama | System prompt, conversation, replies | Local-model guard on every request (ADR-008): allow-listed local host, no cloud-style names, `/api/tags` check without caching, reply model must match; bounded timeout; response contract validation; no tools or actions given to the model |
| B4 API to Jaeger | Span metadata; trace queries | No message content and no exception messages on spans (ADR-007, ADR-021); Jaeger ports bound to `127.0.0.1`. Trace queries go only through the API, with `traces:read`, a query URL restricted to allow-listed local hosts, bounded windows and result counts, a response size cap, contract validation, and an attribute allowlist on everything returned (ADR-024) |

### 8.2 Threats (STRIDE summary)

| Threat | Example | Mitigation | Phase |
|---|---|---|---|
| Spoofing | Someone uses the admin portal as another person | No admin endpoints exist in P1. From P2: authentication, Argon2id hashes, server-side sessions, sign-in rate limiting | P2 |
| Tampering | Unauthorised prompt or configuration change | Role checks on every write; immutable versions; database constraints; audit events; a draft is published only by someone other than its author (ADR-031) | P2, P3, P12 |
| Repudiation | An admin denies making a change | Append-only audit events with actor and trace ID | P2 |
| Information disclosure | Personal data in traces, logs or errors; employee prompts sent to a cloud model; Jaeger readable on the network; the Trace Explorer revealing raw library attributes | Content never captured; errors, logs and spans carry codes only (ADR-021); local-model guard on every request; localhost-only ports; the Trace Explorer returns allow-listed metadata only and offers no link to the unauthenticated Jaeger UI (ADR-024) | P1, P4 |
| Denial of service (trace queries) | Very wide or deep searches overload Jaeger or the API | 7-day window, 50 results, 200 traces examined, 1,000 spans, 32 MiB response cap and a query timeout | P4 |
| Denial of service | Very long inputs or many requests exhaust the CPU | Input length caps; output-token cap; Ollama timeout; request rate limiting in P5 | P1, P5 |
| Elevation of privilege | Prompt injection tries to make the assistant act on systems; container escape | The model receives no tools, application credentials or privileged APIs; non-root containers; plain-text replies. The code-owned guidance is not an authorization boundary. | P1, P3 |

### 8.3 Known local deployment limits

- The reference application has no sign-in (FR-IAM-07); only processes on the local machine can reach it.
- Jaeger's UI and API have no authentication. The handover configuration does not publish them.
  Development publishes additional loopback-only ports; anyone with local access can use them.
- Audit reads require `audit:read`; writes remain transaction-bound and append-only to the
  application role. A database owner, filesystem operator or local Docker administrator is
  outside this trust boundary. Audit rows are not tamper-evident across privileged backups.
- Traffic is plain HTTP on the loopback interface; TLS is out of scope for a local-only deployment.

### 8.4 Opt-in Bedrock trial boundary

[ADR-030](DECISIONS.md#adr-030-proposed-regional-amazon-bedrock-provider-exception) defines
one optional inference boundary, B5, for the separate [synthetic trial](project12/BEDROCK_TRIAL.md).
Ollama is the default in both the normal installation and a fresh trial.

```mermaid
flowchart LR
  Browser["Policy Assistant and Admin Playground"]
  subgraph Local [Local workstation]
    Engine["API: shared ExecutionEngine"]
    Config[("Immutable runtime and prompt revisions")]
    Ollama["Ollama adapter and local host"]
    Bedrock["Bedrock Converse adapter"]
    Operator["Operator: approved runtime credential injection"]
    Jaeger["Jaeger: sanitized metadata only"]
  end
  AWS["Bedrock runtime in ap-south-1"]
  Browser --> Engine
  Engine --> Config
  Engine -->|"default; ADR-008/027 checks"| Ollama
  Engine -.->|"selected and eligible"| Bedrock
  Operator -.-> Bedrock
  Bedrock -.->|"B5: approved HTTPS Converse only for inference"| AWS
  Engine --> Jaeger
```

**Knowledge on Bedrock (ADR-041).** The trial runs knowledge-bound prompts through the same
engine. Embeddings, retrieval, budgeting and verification stay local; only the selected excerpts
travel in the Converse request, and only when `BEDROCK_KNOWLEDGE_EGRESS`,
`BEDROCK_KNOWLEDGE_TARGETS` and `BEDROCK_KNOWLEDGE_APPROVAL_REFERENCE` all allow the base and the
exact target. These exist only in the trial Compose override and are set per run by the launcher.
Runtime Configuration shows which bases each target may receive.

**B5** transfers the approved synthetic prompt, conversation and inference settings to the
exact approved model or inference profile. The endpoint is in Mumbai; opting into an
inference profile may route processing outside Mumbai and requires approval for that
profile's routing scope. An authorized metadata operation may use a separately approved
regional Bedrock control-plane endpoint without sending prompts.
The deployment operator controls destinations, credential sources and data scope; a
`config:write` grant allows selection within that policy, not changing it. The browser,
configuration and audit stores, and trace query path never receive AWS credentials.
Because `/reference` accepts anonymous free text on loopback, cloud trials are limited
to a controlled disposable installation with synthetic operators and inputs; the
browser's best-effort credential heuristic is not an egress control.

The selector offers the models and inference profiles enabled for the local trial.
It displays each target's routing scope.
It marks the provider unavailable in the default installation and does not claim that
the key can invoke the model. The catalog snapshot is operator evidence.
Readiness must not issue an inference request; a reachable metadata endpoint cannot
prove the identity may run the selected model. The same execution span binds both
provider choices to the exact resolved revisions. Existing Ollama traces keep their
current fields, and legacy traces without evidence of provider or revision identity
do not gain invented metadata.

## 9. Configuration layers

| Layer | Where it lives | Who changes it | Examples | Takes effect |
|---|---|---|---|---|
| Bootstrap | Environment variables, from the git-ignored `.env` | Platform operator | `POSTGRES_*`, `OLLAMA_BASE_URL`, `OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_SERVICE_NAME`, `CORS_ALLOWED_ORIGINS`, `ASSISTANT_PROMPT_KEY`, `JAEGER_QUERY_URL`, `JAEGER_ALLOWED_HOSTS`, `JAEGER_QUERY_TIMEOUT_SECONDS` | Restart |
| Runtime | P1: environment variables. P3: the `runtime_config_versions` table | P1: operator. P3: IT admin with `config:write` | Model, temperature, output-token limit, timeout, keep-alive | P1: restart. P3: next request |

In P3 the environment values become the seed for runtime configuration version 1; after that the database is the source of truth (ADR-010). Bootstrap settings never move into the database because the API needs them before it can reach the database.
Saving or restoring requires the expected active version and a change note. Writers serialize
with a transaction-level lock; the active row switch, new revision and audit event commit together.
Restore copies the older settings into a new revision. The selected model is verified at mutation
time and verified again on every execution.

The prompt registry holds editable business instructions. The engine adds code-owned guidance
separately. Real controls (session permission checks, local-only validation, no tool calls,
plain-text rendering and content-free telemetry) do not depend on the model following that guidance.

## 10. API surface

### 10.1 Phase 1

| Method and path | Purpose | Success | Errors |
|---|---|---|---|
| `POST /api/v1/assistant/messages` | Ask the assistant | 200 | 422, 429 (with `Retry-After`), 502, 503, 504 |
| `GET /api/v1/health/live` | Process is up | 200 | none |
| `GET /api/v1/health/ready` | Database, model (installed and local) and active prompt checks | 200 | 503 |

**Request body** for `POST /api/v1/assistant/messages`:

| Field | Type | Rules |
|---|---|---|
| `message` | string | 1 to 2,000 characters after trimming |
| `history` | array of `{role, content}` | Up to 10 items; `role` is `user` or `assistant`; `content` 1 to 4,000 characters |

Unknown fields are rejected.

**Response body (200):**

| Field | Type | Meaning |
|---|---|---|
| `reply` | string | Assistant answer, rendered as plain text |
| `prompt.key`, `prompt.version` | string, integer | The prompt version that produced the answer |
| `model` | string | Model reported by Ollama |
| `finish_reason` | string or null | Ollama `done_reason`, for example `stop` or `length` |
| `usage.input_tokens`, `usage.output_tokens` | integer or null | Ollama `prompt_eval_count` and `eval_count` |
| `latency_ms` | integer | Measured engine duration |
| `trace_id` | string | 32-character hex reference ID |

**Error envelope** (all non-2xx responses):

```json
{
  "error": {
    "code": "ai_backend_timeout",
    "message": "The AI service took too long to respond. Try again.",
    "trace_id": "<32 hex characters>"
  }
}
```

Validation errors add `details`, a list of `{loc, type, msg}` entries without the rejected input.

### 10.2 Admin workspace (Phase 2)

| Method and path (under `/api/v1`) | Purpose | Security |
|---|---|---|
| `POST /auth/login` | Sign in with a local account | Exact Origin; throttling |
| `POST /auth/logout`, `GET /auth/me` | Revoke the session or get current permissions | Session; CSRF for logout |
| `GET /admin/prompts`, `GET /admin/prompts/{key}/versions` | List prompts and immutable history | `prompts:read` |
| `POST /admin/prompts`, `POST /admin/prompts/{key}/versions` | Create a prompt or draft | `prompts:write`; CSRF |
| `POST /admin/prompts/{key}/versions/{n}/publish` | Publish a draft or re-activate an archived revision | `prompts:publish`; CSRF; change note |
| `GET /admin/users`, `PUT /admin/users/{id}/bundles` | List users and replace bundle assignments | `users:manage`; CSRF for replacement |
| `GET /admin/audit-events` | Read audit history (see section 10.5) | `audit:read` |

### 10.3 Runtime configuration and playground (Phase 3)

| Method and path (under `/api/v1`) | Purpose | Security |
|---|---|---|
| `GET /admin/runtime-config`, `GET /admin/runtime-config/versions` | Read current settings or newest-first history | `config:read` |
| `GET /admin/models` | List local models filtered on each call; handover additionally requires operator-pinned exact tag and digest and excludes research-only models | `config:read` |
| `POST /admin/runtime-config` | Validate settings and save a new active version (201) | `config:write`; CSRF |
| `POST /admin/runtime-config/versions/{n}/restore` | Create a new active version using earlier settings (201) | `config:write`; CSRF |
| `POST /admin/playground` | Run `{prompt_key, prompt_version, message}` and return reply, actual revisions and reference ID (200) | `playground:run`; CSRF |

Configuration mutations require `expected_version` and `change_note`; a stale version gets 409.
Request bodies reject unknown fields, including any bootstrap settings or content capture.

`POST /admin/playground` also accepts `knowledge_revision` for a knowledge-bound prompt version and
returns `knowledge` (revision, passages with identifiers and scores, citations, status, reasons and
any withheld reply). `POST /assistant/messages` returns `grounding` with readable sources only.

### 10.3a Knowledge Base (ADR-032 to ADR-035)

| Method and path (under `/api/v1/admin`) | Purpose | Security |
|---|---|---|
| `GET /knowledge-bases`, `POST /knowledge-bases` | List or create knowledge bases | `knowledge:read`; `knowledge:write` and CSRF to create |
| `GET`/`POST /knowledge-bases/{key}/documents` | List documents or upload a version (202) | `knowledge:read`; `knowledge:write` and CSRF to upload |
| `GET /knowledge-bases/{key}/documents/{doc}/versions[/{n}[/chunks]]` | Version history, extracted text and sections | `knowledge:read` |
| `POST .../versions/{n}/reprocess`, `POST .../versions/{n}/revoke` | Retry failed processing; revoke permanently | `knowledge:write`; `knowledge:publish`; CSRF and change note |
| `GET`/`POST /knowledge-bases/{key}/revisions`, `GET .../revisions/{n}` | Revision history, create a draft, revision detail | `knowledge:read`; `knowledge:write` and CSRF to create |
| `PUT`/`DELETE .../revisions/{n}/members/{doc}` | Edit draft membership | `knowledge:write`; CSRF |
| `POST .../revisions/{n}/submit`, `/withdraw` | Freeze for review; withdraw | `knowledge:write`; CSRF |
| `POST .../revisions/{n}/approve`, `/reject` | Review the manifest (not by a contributor) | `knowledge:approve`; CSRF |
| `POST .../revisions/{n}/publish`, `/restore` | Make live (not by a contributor); restore a superseded revision | `knowledge:publish`; CSRF |
| `GET /knowledge/chunks/{id}` | One section with the revisions that contain it | `knowledge:read` |
| `POST /knowledge-bases/{key}/retrieval-preview` | Retrieval without generation | `knowledge:read` and `playground:run`; CSRF |

`GET /admin/models` adds `knowledge_bases` to each Bedrock model option (ADR-041).

### 10.4 Trace Explorer (Phase 4)

| Method and path (under `/api/v1`) | Purpose | Security |
|---|---|---|
| `GET /admin/traces` | Search executions, newest first. Query: `start`, `end` (RFC 3339; default the last hour; at most 7 days), `outcome` (`failed`, `succeeded` or `unknown`), `source` (`employee_assistant` or `admin_playground`), `min_duration_ms`, `max_duration_ms`, `prompt_key`, `prompt_version`, `config_version`, `limit` (1 to 50, default 20). Returns the items, the window, the number of traces examined and whether more may match. | `traces:read` |
| `GET /admin/traces/{trace_id}` | Analysed trace: summary, execution metadata (prompt and configuration versions and settings, timings, usage), findings, completeness, and ordered spans with depth, timing, self time, category, status, error code and allow-listed attributes | `traces:read`; 32 hexadecimal characters |

Unknown query fields and invalid values are rejected with 422 before Jaeger is called. Errors:
`trace_not_found` (404; unknown, still arriving or older than retention), `invalid_trace_search`
(422), `trace_store_unavailable` (503) and `trace_store_invalid_response` (502). Reads are not
written to the audit log (ADR-024).

### 10.5 Audit history (Phase 5)

`GET /api/v1/admin/audit-events` retains its existing newest-first array response and
requires `audit:read`. Filters are `actor` (exact username, case-insensitive), `actor_id`
(UUID, mutually exclusive with `actor`), `start` (inclusive), `end` (exclusive),
`action`, `target_type`, `before_id` (last event seen) and `limit` (1–100, default 100).
Times are timezone-aware RFC 3339 values. The actual data is ordered by timestamp then
event ID, both descending. The UI displays 25 rows at a time and uses the next row to
indicate more results. Date controls are inclusive local calendar days.

The response includes each recorded actor and target ID, action, safe before/after fields,
administrative change note and request reference ID. Account names use current identity lookup;
the immutable ID remains when no name is available. Prompt links are resolved in batch
through the public prompt service and are returned only for users with `prompts:read`, including
for older records. Configuration and request trace links are permission-gated and their
destination APIs independently authorize every read. No audit record is rewritten.

### 10.6 Workspace routes and query state (UI refinement, ADR-026; ADR-029)

`GET /api/v1/admin/workspace` (any signed-in account, `Cache-Control: no-store`) returns `{"reference_prompt_key", "deployment_mode"}` from bootstrap settings so the Overview never hard-codes a deployment value.

The browser app has no client-side router; each address below is a full page load, so state that
must survive navigation, reload or Back lives in the address. Unknown or malformed values are
ignored, never trusted. None of this adds an API.

| Address | Query parameters | Meaning |
|---|---|---|
| `/` | any | Redirects to `/admin` (ADR-029). |
| `/admin`, `/admin/overview` | none | Overview, the default landing for every signed-in account. |
| `/reference` | none | Reference application (Policy Assistant). |
| `/admin/prompts/<key>` | `version` | Selected saved version (also updated as the selection changes). |
| `/admin/playground` | `prompt`, `version` | Preselects a prompt and saved version. A prompt or version that does not exist is reported, never replaced. |
| `/admin/configuration` | `version`, `revisionId` | Selected configuration revision; when present, ID and number must both match. |
| `/admin/traces` | `range`, `from`, `to`, `outcome`, `source`, `min_ms`, `max_ms`, `prompt`, `prompt_version`, `config_version`, `limit` | The applied search. |
| `/admin/traces/<reference ID>` | none | One trace. "Back to results" returns to the last applied search, kept in `sessionStorage` (filter settings only). |
| `/admin/audit` | `actor`, `from`, `through`, `action`, `target` | The applied audit filters. |

Permissions decide which sections are listed; a direct address the account may not use shows
"Access not available" without requesting data, and the API refuses it independently. When any
signed-in request returns 401 the API client dispatches `aiops:session-expired` and the workspace
returns to sign-in with an explanation.

## 11. Repository layout (target)

```text
/
├── AGENTS.md                  engineering and validation standards
├── README.md
├── docker-compose.yml
├── .env.example               placeholders only
├── docs/
│   ├── DISCOVERY.md  REQUIREMENTS.md  ARCHITECTURE.md  DECISIONS.md  IMPLEMENTATION_PLAN.md
│   └── evidence/phase1/       test logs, trace JSON, screenshots
├── infra/jaeger/config.yaml
├── backend/
│   ├── pyproject.toml  uv.lock  Dockerfile  alembic.ini
│   ├── alembic/versions/
│   ├── app/
│   │   ├── core/              config, telemetry, errors
│   │   ├── db/                declarative base, sessions
│   │   └── modules/           ai_engine, prompts, assistant, health (P1); iam, audit (P2); runtime_config (P3); trace_query (P4)
│   └── tests/                 unit/, integration/, e2e/
└── frontend/
    ├── package.json  package-lock.json  vite.config.ts  Dockerfile  nginx.conf
    ├── src/                   app shell, features/assistant, features/admin, components/ui (shadcn/ui), lib
    └── e2e/                   Playwright browser tests (incl. journeys J1-J4, ui-quality) and tools/ for capture
```
