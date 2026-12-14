# Requirements: AI Operations Hub

| | |
|---|---|
| Status | Reviewed 8 December 2026 and amended per project-owner review. Project 12 closeout maps evidence to the frozen POC scope; items tagged [A] remain assumptions. |
| Date | Originally 8 December 2026; closeout 10 December 2026 |
| Related | [DISCOVERY.md](DISCOVERY.md), [ARCHITECTURE.md](ARCHITECTURE.md), [DECISIONS.md](DECISIONS.md), [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) |

## How to read this document

**Source tags** (same as [DISCOVERY.md](DISCOVERY.md)):

- **[C] Confirmed**: stated in the project brief, the workspace governance rules, or a recorded project-owner decision.
- **[A] Assumption**: working assumption that needs stakeholder sign-off.
- **[D] Derived**: follows necessarily from one or more confirmed items.

Where a capability is confirmed but its details are not, the row says so, for example "[C] capability; [A] details".

**Phase** maps to the [implementation plan](IMPLEMENTATION_PLAN.md): P1 is the vertical slice,
P2 identity, audit and prompts, P3 runtime configuration, P4 trace investigation, P5 audit UI
and hardening. P12 denotes the [Project 12 scope correction](project12/README.md).

**Priority** uses MoSCoW: **M** must have for the 11 December submission, **S** should have, **C** could have if time allows.

## 1. Functional requirements

### 1.1 Shared AI execution engine (FR-ENG)

| ID | Requirement | Source | Phase | Priority |
|---|---|---|---|---|
| FR-ENG-01 | One execution engine serves both the employee assistant and the admin portal. No other code path calls the model. | [C] | P1 | M |
| FR-ENG-02 | On every employee execution, the engine reads the active prompt version from PostgreSQL. Playground runs read the explicitly selected version (FR-ENG-09). | [C] | P1, P3 | M |
| FR-ENG-03 | The engine runs inference on a local model through Ollama. | [C] | P1 | M |
| FR-ENG-04 | Each execution produces genuine OpenTelemetry spans exported to Jaeger v2: the HTTP request, the engine execution, the prompt lookup (with its database query) and the model call (with its HTTP call to Ollama), all in one trace. | [C] | P1 | M |
| FR-ENG-05 | Each result includes the reply text, prompt key and version, model, finish reason, input and output token counts, latency and trace ID. | [D] from FR-ENG-04 and the trace investigation objective | P1 | M |
| FR-ENG-06 | Local-model guard. On **every** execution, before any chat request: the Ollama base URL must be an allow-listed local host; the model name must not be a cloud-style name (`:cloud` or `-cloud` suffix); and the model must be listed by `/api/tags` without `remote_host` or `remote_model`. Verification results are never cached. A reply that reports a different model from the one requested is rejected. | [D] from local-first; [C] no stale verification (owner review) | P1 | M |
| FR-ENG-07 | Failures map to stable error codes: `prompt_not_configured`, `ai_backend_unavailable`, `ai_backend_timeout`, `ai_backend_invalid_response`, `ai_model_not_permitted`. Each error response carries the trace ID. | [D] from FR-ENG-04 | P1 | M |
| FR-ENG-10 | Error responses, logs, span status descriptions and span events never contain user input or raw upstream error content (Ollama or Jaeger response bodies and error strings, database parameters). Spans record a stable `error.type` code instead of exception messages. | [C] (owner review) | P1 | M |
| FR-ENG-08 | Each execution reads a snapshot of the active model, temperature, output-token limit, timeout and keep-alive. The engine and chat spans carry the actual configuration revision and parameters, prompt version and execution channel in the same trace. | [D] from configuration management | P1 (env), P3 (database) | M |
| FR-ENG-09 | A user with `playground:run` can pick a prompt version (including a draft), enter one message and see the reply, actual revisions and reference ID. The same engine runs with channel `admin_playground` and the active runtime configuration; it stores no conversation and changes neither active version. | [C] in scope (owner review); [A] details | P3 | M |

### 1.2 Employee assistant (FR-AST)

| ID | Requirement | Source | Phase | Priority |
|---|---|---|---|---|
| FR-AST-01 | A user of the reference application can type a question and receive an answer from the engine. (Reworded by ADR-029: the reference application is a policy assistant, not an IT help desk.) | [C] | P1 | M |
| FR-AST-02 | Conversations are multi-turn within a browser session. The client sends up to 10 previous messages with each request; the server keeps no conversation state. | [A] | P1 | M |
| FR-AST-03 | Input is validated: the message is 1 to 2,000 characters after trimming; history items are 1 to 4,000 characters with role `user` or `assistant` only; unknown fields are rejected. Both nginx and API cap the wire body at 512 KiB, enough for compact JSON even with all supported history and message code points escaped. | [D] from secure-by-default | P1 | M |
| FR-AST-04 | The UI shows a loading state while the answer is generated and prevents duplicate submissions. | [D] from CPU latency (R1) | P1 | M |
| FR-AST-05 | Every API answer and API error makes a genuine reference ID available under **Technical details** that the employee can give to IT. Transport and proxy-generated failures clearly indicate when there is no reference. | [D] from the trace investigation objective; [C] reply display feedback | P1, UX | M |
| FR-AST-06 | The UI states that answers are AI-generated and may be inaccurate, and asks employees not to enter passwords or personal data. | [A] | P1 | M |
| FR-AST-07 | "New conversation" clears the current session history. | [A] | P1 | S |
| FR-AST-08 | The server does not store questions or answers. | [A] (data minimisation, ADR-011) | P1 | M |
| FR-AST-09 | **Superseded in part by FR-AST-10 (ADR-028): the issue cards no longer fill the question box.** The reference ID of an answer or an error can be copied, an error without a reference ID says so, technical details (prompt, model, latency, tokens) are folded away by default, and the page says the assistant gives guidance only and cannot act. | [C] UI refinement brief (ADR-026) | UX | S |
| FR-AST-10 | **Superseded by ADR-029 (Project 12 scope correction); removed from the active product, kept for provenance.** The employee page is branded **ResolveIT Assistant** and offers six common-issue cards (sign-in, VPN, software, laptop, suspicious email, service desk hours). A card starts deterministic **guided help**: short choice-led questions answered only from the reviewed demo policy, each node naming its policy item. Guided turns make no API request and have no reference ID. Where the policy is silent the guidance says so and hands over rather than inventing a procedure. A test fails if guided content drifts from the seeded policy. | [C] FDE demonstration brief (ADR-028) | DEMO | M |
| FR-AST-11 | **Superseded by ADR-029 (Project 12 scope correction); removed from the active product, kept for provenance.** Guided help and AI answers are always distinguishable: guided messages are badged "Guided help · reviewed demo policy · no AI", AI answers "AI-generated answer · may be inaccurate" with the genuine reference ID and folded technical details. AI answers offer quick replies ("That solved it", "I still need help", guided help for a topic) that never send text to the model. | [C] (ADR-028) | DEMO | M |
| FR-AST-12 | **Superseded by ADR-029 (Project 12 scope correction); removed from the active product, kept for provenance.** Fictional demonstration references (the policy's extensions and `.example` addresses) are labelled "Fictional in this demonstration". `.example` addresses in AI replies are labelled and never rendered as links. No message claims that a ticket was raised, an account was reset or anything was changed. Where no integration exists, the employee is offered a copyable **support summary** built only from fixed choices, policy sources and AI reference IDs, never from typed text. | [C] (ADR-028) | DEMO | M |
| FR-AST-14 | The reference application is the **Policy Assistant** at `/reference`. It answers questions about the synthetic travel and expense policy (knowledge set TE) through the shared engine, offers suggested questions that only fill the composer, and shows one Preview indicator and one concise limitation line. Every answer and API error provides its reference ID and an "Investigate in Observability" link under collapsed **Technical details**. A message that appears to contain a password or one-time code is withheld before any request (best effort, not a security boundary). | [C] Project 12 scope correction (ADR-029) and reply display feedback | P12 | M |
| FR-AST-13 | **Superseded by ADR-029 (Project 12 scope correction); removed from the active product, kept for provenance.** A message that appears to contain a password or one-time code is not sent; it is shown as withheld, and a guided safety response follows. A request that the assistant act on the employee's behalf receives a guided "cannot do that" response with no AI call. This is best effort and not a security boundary. The synthetic-demo status and credential warning stay visible at every screen width. | [C] (ADR-028) | DEMO | M |

### 1.3 Prompt lifecycle (FR-PRM)

| ID | Requirement | Source | Phase | Priority |
|---|---|---|---|---|
| FR-PRM-01 | Admins can list prompts with their active version, latest version and last change. | [C] capability; [A] columns | P2 | M |
| FR-PRM-02 | Admins can create a new version, either blank or copied from an existing version. | [C] capability; [A] details | P2 | M |
| FR-PRM-03 | Versions are immutable once saved. Any change produces a new version number. | [A] (ADR-009) | P2 | M |
| FR-PRM-04 | Version states are `draft`, `active` and `archived`. Publishing a version makes it active and archives the previously active version in the same transaction. The database guarantees at most one active version per prompt. | [A] states; [D] single active | P2 | M |
| FR-PRM-05 | Rollback re-activates an earlier version, using the same publish operation. | [D] from lifecycle management; [A] mechanism | P2 | M |
| FR-PRM-06 | Publishing and rollback require a change note and the reviewed active revision identity (explicit null for first publication). A stale confirmation fails with conflict and no mutation or audit event. | [A] | P2 | M |
| FR-PRM-07 | Admins can compare any two versions of a prompt side by side. | [A] | P2 | S |
| FR-PRM-08 | A published change takes effect on the next engine execution without a restart. | [D] from FR-ENG-02 | P2 | M |
| FR-PRM-09 | Every lifecycle action writes an audit event (FR-AUD-01). | [D] | P2 | M |
| FR-PRM-10 | A draft is published only by a `prompts:publish` holder other than its author, including Administrators. The server refuses self-publication with HTTP 403 `prompt_self_publish_forbidden` and no audit event; the workspace hides **Publish version** from the author and asks for a second reviewer. Rolling back to an archived version, which was approved when first published, needs no second person. | [C] owner request (ADR-031) | P12 | M |

### 1.4 Runtime configuration (FR-CFG)

| ID | Requirement | Source | Phase | Priority |
|---|---|---|---|---|
| FR-CFG-01 | Admins can view the current runtime configuration and its version history. | [C] capability; [A] history | P3 | M |
| FR-CFG-02 | Editable settings: model (chosen from locally installed, non-remote Ollama models), temperature (0 to 2), maximum output tokens (1 to 4,096), request timeout (1 to 600 seconds) and model keep-alive. Message content capture is **not** a setting in the MVP (NFR-OBS-03). | [A] list; [C] no content capture (owner review) | P3 | M |
| FR-CFG-03 | The server validates every change and rejects invalid values with field-level errors. The model must be installed locally and not remote. Customer model listing, save, restore and execution also require an exact operator-pinned digest for a deployment-eligible model; research history remains readable. | [D] | P3 | M |
| FR-CFG-04 | Every save or restore creates a new configuration version with a change note. Restore preserves the old revision and copies its settings without changing the published prompt or policy text. Stale writes are rejected. | [A] | P3 | M |
| FR-CFG-05 | Changes take effect on the next engine execution without a restart. | [D] from "without support tickets" | P3 | M |
| FR-CFG-06 | Every change writes an audit event with before and after values. | [D] | P3 | M |
| FR-CFG-07 | Bootstrap settings (database credentials, OTLP endpoint, Ollama base URL) are not editable in the portal. | [A] (ADR-010) | P3 | M |

### 1.5 Trace investigation (FR-TRC)

| ID | Requirement | Source | Phase | Priority |
|---|---|---|---|---|
| FR-TRC-01 | Analysts can look up a trace by the reference ID an employee provides. | [D] from FR-AST-05 | P4 | M |
| FR-TRC-02 | Analysts can search executions by time range, outcome (failed, succeeded or unknown), minimum and maximum latency, execution source (employee assistant or admin playground), prompt key, prompt version and configuration version. Results show the source of every execution. Pre-engine requests without an execution span are only available by reference ID. | [C] Phases 4 and 5 briefs | P4, P5 | M |
| FR-TRC-03 | Trace detail shows the span tree and a timing waterfall with status, errors and the safe `gen_ai.*` and `aiops.*` attributes, including the exact prompt and configuration versions used. | [C] capability; [D] contents | P4 | M |
| FR-TRC-04 | Trace data comes only from Jaeger through its API v3. If Jaeger is unavailable, the UI says so and shows no data. | [C] (no fake telemetry) | P4 | M |
| FR-TRC-05 | A trace links to the recorded prompt and configuration revisions by both number and UUID. Missing or mismatched revisions do not resolve to a different row, and legacy links without a recorded identity are explicitly unverifiable. | [C] (Phase 4 brief) | P4 | M |
| FR-TRC-06 | A trace can be opened in the Jaeger UI for deeper analysis. **Cut in P4** (ADR-024): the Jaeger UI has no authentication and shows unfiltered attributes. | [A] | P4 | C |
| FR-TRC-07 | Trace detail explains in plain language what happened: the failed operation and its error, the latency bottleneck, model errors, and measured generation statistics, without needing knowledge of Jaeger's data format. | [C] (Phase 4 brief) | P4 | M |
| FR-TRC-08 | Partial traces, traces still arriving, unknown or expired traces, empty results and an unavailable Jaeger are each reported distinctly. | [C] (Phase 4 brief) | P4 | M |
| FR-TRC-09 | Searches are bounded: at most a 7-day window, 50 results and 200 traces examined; trace detail shows at most 1,000 spans. Invalid filters are rejected before Jaeger is called. | [C] bounded queries (Phase 4 brief) | P4 | M |
| FR-TRC-10 | Trace responses contain only allow-listed metadata. Message content, prompt text, credentials, SQL statements and full URLs are never returned. | [C] metadata-only telemetry (Phase 4 brief) | P4 | M |

### 1.6 Audit history (FR-AUD)

| ID | Requirement | Source | Phase | Priority |
|---|---|---|---|---|
| FR-AUD-01 | Every administrative change, sign-in and failed sign-in writes an audit event. | [C] admin changes; [A] sign-in events | P2 | M |
| FR-AUD-02 | An audit event records event ID, time, actor, action, target type and ID, before and after values, change note and the request's trace ID. | [D] | P2 | M |
| FR-AUD-03 | Audit events are append-only. The application's database role cannot update or delete them. | [D] | P2 | M |
| FR-AUD-04 | Users with `audit:read` can browse paginated audit history filtered by actor and date range. They can inspect administrative change details, before/after values and notes. Links to prompt, configuration or request trace details require the destination's read permission. | [C] Phase 5 brief | P5 | M |
| FR-AUD-05 | Audit history can also be filtered by action and target. | [A] | P5 | S |

### 1.7 Identity and access (FR-IAM)

| ID | Requirement | Source | Phase | Priority |
|---|---|---|---|---|
| FR-IAM-01 | The admin portal and all admin API endpoints require an authenticated session. | [D] from audit history and security | P2 | M |
| FR-IAM-02 | Local accounts with Argon2id password hashes; server-side sessions in PostgreSQL; `HttpOnly`, `SameSite=Strict` cookies (`Secure` when served over TLS); 30-minute idle timeout. | [A] (ADR-020) | P2 | M |
| FR-IAM-03 | Every admin endpoint checks a granular permission on the server: `prompts:read`, `prompts:write`, `prompts:publish`, `playground:run`, `config:read`, `config:write`, `traces:read`, `audit:read`, `users:manage`. Endpoints never check role names. | [C] granular backend permissions (owner review); [A] permission list | P2 | M |
| FR-IAM-08 | Admins assign permissions through simple role bundles: **Support analyst** (`traces:read`, `prompts:read`, `config:read`), **Prompt manager** (`prompts:read`, `prompts:write`, `prompts:publish`, `playground:run`, `traces:read`, `config:read`), **Auditor** (`audit:read`, `prompts:read`, `config:read`) and **Administrator** (all permissions). A user may hold several bundles; effective permissions are their union. | [C] approved for Phase 2 (ADR-022) | P2 | M |
| FR-IAM-04 | State-changing requests are protected against cross-site request forgery. | [D] from cookie sessions | P2 | M |
| FR-IAM-05 | The first admin account is created with a command-line tool. There are no default passwords. | [D] from governance (no hard-coded credentials) | P2 | M |
| FR-IAM-06 | Repeated failed sign-ins are rate-limited. | [D] from sign-in security; [A] thresholds | P2 | M |
| FR-IAM-07 | The employee assistant does not require sign-in in this release. | [A] (Q7) | P1 | M |

### 1.8 Customer workspace (FR-WSP)

Added by ADR-029 (Project 12 scope correction, 10 December 2026).

| ID | Requirement | Source | Phase | Priority |
|---|---|---|---|---|
| FR-WSP-01 | The product is branded **AI Operations Hub**, subtitle **Self-Serve Customer Admin Portal**. `/` opens the administration workspace; the reference application lives at `/reference`. | [C] Project 12 scope correction | P12 | M |
| FR-WSP-02 | Every signed-in account lands on an **Overview** that shows only genuine, permitted state (live readiness checks, the reference application's prompt versions, the active runtime configuration, recent prompt/runtime/access changes with their scope stated), role-filtered task shortcuts, a reference ID lookup for `traces:read`, and the preview limitations once. It shows no aggregate metrics and requests nothing the account cannot read. | [C] Project 12 scope correction | P12 | M |
| FR-WSP-03 | Navigation uses customer task language with a short description per section (Prompt Management, Playground, Runtime Configuration, Observability, Reference Application, Change History, Access Management). Existing routes and APIs are unchanged. One discreet Preview indicator is shown; the approval restriction is stated where a prompt is published. | [C] Project 12 scope correction | P12 | M |
| FR-WSP-04 | Policy Assistant and Playground show model replies as plain text, removing paired `**` emphasis markers around ordinary text. Policy Assistant also hides bracketed internal policy citations such as `[TE-06]`; Playground retains them for prompt testing. Neither view interprets HTML or changes the original reply. | [C] Reply formatting feedback; [D] plain-text rendering | UX | S |

### 1.9 Knowledge Base (FR-KB)

Added by ADR-032 to ADR-035 and ADR-040 (owner feature request, 14 December 2026).

| ID | Requirement | Source | Phase | Priority |
|---|---|---|---|---|
| FR-KB-01 | A `knowledge:write` holder creates knowledge bases and uploads synthetic Markdown, plain text, PDF or DOCX documents up to 192 KiB, attesting that the content is synthetic. Every upload creates an immutable document version; the schema accepts only `synthetic` classification. | [C] owner request | KB | M |
| FR-KB-02 | Uploads are decoded, checked (UTF-8, hidden characters, structure limits), normalised and split into sections at headings with exact offsets. PDF parsing runs in a time-limited subprocess; DOCX parsing rejects DOCTYPE and entity declarations. Failures report a stable code and never echo document content. | [C] safe parsing | KB | M |
| FR-KB-03 | Each version shows its processing state, extracted text, sections with references, reviewer findings and fingerprints. Sections are embedded locally (FR-RAG-01); a revision is usable only when all its sections are indexed. | [C] inspection and status | KB | M |
| FR-KB-04 | A revision is a set of document versions with its own history. Drafts are edited; submission freezes the set and records a manifest fingerprint; findings such as repeated section references must be acknowledged. | [C] immutable revisions | KB | M |
| FR-KB-05 | Everyone who created the revision, changed its membership, authored a changed document version or submitted it is a contributor and cannot approve or publish it, including Administrators. Approval is bound to the manifest; publication checks the expected baseline. | [C] four-eyes correction | KB | M |
| FR-KB-06 | A superseded revision can be restored in one action unless it contains revoked content. Revoking a document version is permanent and excludes it from every answer immediately. | [C] restore and fail-closed revocation | KB | M |
| FR-KB-07 | Unpublished revisions can be tested only in Playground, selected independently of the prompt version. The live assistant always uses the published revision. | [C] Playground testing | KB | M |
| FR-KB-08 | When two member documents share a section reference, only the higher-precedence (then later-effective) section is evidence; the excluded count is recorded. | [D] measured defect (ADR-040) | KB | M |

### 1.10 Grounded answers (FR-RAG)

Added by ADR-034, ADR-036 to ADR-039 and ADR-041.

| ID | Requirement | Source | Phase | Priority |
|---|---|---|---|---|
| FR-RAG-01 | Embeddings are produced only by a local, digest-checked Ollama embedding model through `ai_engine`, never truncated and never sent to a cloud provider. Embedding-only models never appear as generation models. | [C] local embeddings | KB | M |
| FR-RAG-02 | A prompt version binds at most one knowledge base with a strategy: `retrieval` (exact dense search fused with full-text search, top-k sections) or `full_context` (every current section). Prompt text and knowledge revisions change independently. | [C] binding and strategies | KB | M |
| FR-RAG-03 | Excerpts are supplied as labelled, nonce-delimited data with code-owned grounding guidance. Valid citation labels are distinguished from semantic support; unsupported figures, mostly unsupported answers, action claims and credential requests are suppressed, not only flagged. | [C] verifiable citations | KB | M |
| FR-RAG-04 | When no section is relevant enough, the assistant abstains with a fixed message and no model call. | [C] safe abstention | KB | M |
| FR-RAG-05 | Context is budgeted conservatively before inference; retrieval drops whole sections, full context is refused rather than truncated, and a reply whose measured input fills the window fails closed. | [C] no silent truncation | KB | M |
| FR-RAG-06 | The Policy Assistant shows readable sources (document, section, version, effective date) for supported citations, and the related sections when an answer is withheld. Playground shows every supplied passage with similarity, ranks and identifiers, and any withheld reply. | [C] readable sources | KB | M |
| FR-RAG-07 | Traces record the knowledge revision, strategy, retrieval counts, chunk identities, similarities, timings, tokens and grounding findings, with no document, query or reply text. Change History records every knowledge action. | [C] retrieval-aware telemetry | KB | M |
| FR-RAG-08 | Runtime configuration adds the Ollama context window, seed and retrieval settings; saving preserves values the dialog does not show. | [D] controlled settings (ADR-039) | KB | S |
| FR-RAG-09 | On a Bedrock trial installation, knowledge-bound prompts run through the same engine with local embeddings. Excerpts reach Bedrock only when the knowledge base, the exact target and an approval reference are configured; otherwise the request is refused before retrieval. | [C] owner request (ADR-041) | KB | M |
| FR-RAG-10 | Runtime Configuration states, for each Bedrock model, which knowledge bases may be sent to it. Credentials never leave the API container. | [C] owner request (ADR-041) | KB | M |

## 2. Non-functional requirements

| ID | Requirement | Source | Phase |
|---|---|---|---|
| NFR-LOC-01 | No cloud infrastructure. The system runs with Docker Compose plus Ollama on the same machine. | [C] | P1 |
| NFR-LOC-02 | No runtime calls to internet services. Inference stays on the machine (FR-ENG-06). **Exception (ADR-030, ADR-041):** an installation started with the opt-in Bedrock trial may call the approved regional Bedrock endpoint for synthetic data on exactly enabled targets. Embeddings, retrieval and every other runtime path stay local. | [D]; exception [C] owner decision | P1 |
| NFR-LOC-03 | Once images and the model are downloaded, the system works with no network connection. | [A] | P1 |
| NFR-SEC-01 | Every published port binds to `127.0.0.1`. | [D] from R6 | P1 |
| NFR-SEC-02 | No secrets in the repository. `.env` is git-ignored and Cursor-ignored; `.env.example` contains placeholders only. | [C] | P1 |
| NFR-SEC-03 | All database access goes through SQLAlchemy with bound parameters; no SQL built from strings. | [C] | P1 |
| NFR-SEC-04 | Error responses never contain stack traces, internal messages or echoed user input (see FR-ENG-10 for logs and spans). | [D]; [C] (owner review) | P1 |
| NFR-SEC-05 | Containers run as non-root users. | [D] (least privilege) | P1 |
| NFR-SEC-06 | Every dependency is listed with version and licence; copyleft and unknown licences are flagged for review. | [C] | P1 |
| NFR-SEC-07 | The web server sends security headers: Content-Security-Policy, `X-Content-Type-Options: nosniff`, `Referrer-Policy` and `frame-ancestors 'none'`. | [D] | P1 |
| NFR-SEC-08 | The anonymous assistant enforces bounded start rate and concurrency before invoking the engine; rejected requests return a stable HTTP 429 error and a retry delay. | [C] Phase 5 brief | P5 |
| NFR-SEC-09 | Customer handover publishes only nginx on loopback; the direct API, database, Jaeger UI/query and receivers have no host port bindings. All third-party Compose and Dockerfile images are pinned by digest. | [C] Phase 5 brief | P5 |
| NFR-OBS-01 | Only genuine telemetry is shown anywhere. No synthetic spans, sample traces or placeholder statistics. | [C] | All |
| NFR-OBS-02 | Spans follow OpenTelemetry semantic conventions for HTTP, database and GenAI (as shipped in `opentelemetry-semantic-conventions` 0.67b1). | [D] | P1 |
| NFR-OBS-03 | Prompt and response text is never recorded on spans or in logs during the MVP. There is no setting to enable content capture. | [C] (owner review; Q6, ADR-007) | All |
| NFR-OBS-04 | Health endpoints report real checks: database reachable, configured model installed and local, active assistant prompt present. | [D] | P1 |
| NFR-OBS-05 | All traces are sampled (100%) because volume is low on a single machine. | [A] | P1 |
| NFR-PERF-01 | p95 assistant latency of 30 seconds or less on the reference workstation for questions up to 300 characters with a 512-token output limit. Measured and reported in P1; not a release gate. | [A] (Q9) | P1 |
| NFR-PERF-02 | Engine overhead outside the model call (the engine span's duration minus the chat span's duration) has a p95 of 200 ms or less. | [A] | P1 |
| NFR-REL-01 | Calls to Ollama have a bounded timeout (default 120 s) and fail with a stable error code. | [D] | P1 |
| NFR-REL-02 | Database data and traces survive container restarts (named volumes; Jaeger Badger storage). | [D] from trace investigation (R5) | P1 |
| NFR-REL-03 | Every migration has a tested downgrade. | [A] | P1 |
| NFR-MNT-01 | Modular monolith with documented, enforced module boundaries. | [C] | P1 |
| NFR-MNT-02 | Exact version pins and committed lockfiles (`uv.lock`, `package-lock.json`). | [C] | P1 |
| NFR-MNT-03 | Lint, type-check and all test suites pass before a change merges. | [D] | P1 |
| NFR-MNT-04 | Every architectural decision is recorded as an ADR in [DECISIONS.md](DECISIONS.md). | [C] | All |
| NFR-DATA-01 | Synthetic data only. The fictional customer is Halcyon Freight Ltd; all URLs and emails use the reserved `.example` domain. | [C] | All |
| NFR-DATA-02 | No production or real personal data in seeds, tests, fixtures, logs or evidence. | [C] | All |
| NFR-ACC-01 | The UI meets basic WCAG 2.2 AA: keyboard operable, labelled controls, visible focus and sufficient contrast. | [A] | P1 |
| NFR-ACC-02 | Every screen fits the page without horizontal scrolling at 1440, 1280, 1024, 768 and 390 px (wide tables scroll inside their own region). Narrow screens use a modal navigation drawer that wraps Tab, closes with Escape and returns focus. A skip link is the first tab stop. `prefers-reduced-motion` removes non-essential transitions. The application loads nothing from another origin and triggers no CSP violation outside the pre-existing dialog scroll-lock message (ADR-026). | [C] UI refinement brief | UX |

## 3. Acceptance criteria

**Project 12 submission interpretation (10 December 2026):** the three mandatory POC
capabilities are prompt management, investigation of genuine OpenTelemetry traces, and
versioned runtime configuration without a restart or redeployment. The
[submission evidence mapping](project12/README.md#success-criteria-and-evidence) records
what worked. That does not mark AC-P12, NFR-SEC-02, customer acceptance or production
readiness as fully passed; see the [operational reconciliation](project12/OPERATIONS_RECONCILIATION.md)
and [closeout checks](project12/CLOSEOUT_CHECKS.md).

### 3.1 Vertical slice (Phase 1)

The slice is accepted only when every criterion below passes against the running stack: real PostgreSQL, real Ollama with `qwen2.5:1.5b`, and real Jaeger v2. Unit tests with test doubles support these criteria but cannot satisfy them alone.

| ID | Given | When | Then | Covers |
|---|---|---|---|---|
| AC-S1 | The stack is running and the Policy Assistant prompt has an active version (version 1 on a fresh seed) | An employee submits a travel policy question in the assistant UI | The answer is shown as plain text. Opening **Technical details** reveals the prompt key and version, model, latency and reference ID. The displayed version matches the version recorded in Jaeger. | FR-AST-01, FR-AST-05, FR-ENG-05, FR-WSP-04 |
| AC-S2 | AC-S1 has completed | The reference ID is looked up with `GET /api/v3/traces/{trace_id}` on Jaeger | One trace from service `aiops-hub-api` contains, in this parent-child order: the HTTP server span `POST /api/v1/assistant/messages`; `ai_engine.execute`; `prompt.resolve_active` with at least one database child span; `chat qwen2.5:1.5b` (kind CLIENT) with an HTTP client child span to Ollama | FR-ENG-04 |
| AC-S3 | AC-S2 has completed | The chat span's attributes are compared with the API response | `gen_ai.usage.input_tokens` and `gen_ai.usage.output_tokens` equal the response's token counts; `aiops.prompt.version` equals the response's prompt version; `gen_ai.response.model` equals the response's model | FR-ENG-04, FR-ENG-05 |
| AC-S4 | A second version is made active directly in the database (integration test fixture) | The next request is sent, with no restart | The response and its spans report the new version | FR-ENG-02, FR-PRM-08 |
| AC-S5 | The prompt has no active version | A request is sent | HTTP 503 with code `prompt_not_configured` and a trace ID; the engine span has status ERROR and `error.type = prompt_not_configured` | FR-ENG-07 |
| AC-S6 | Ollama is unreachable, or the configured model is not installed | A request is sent | HTTP 503 with code `ai_backend_unavailable` and a trace ID; the chat span has status ERROR | FR-ENG-07 |
| AC-S7 | The configured model has a cloud-style name, or is reported as remote by Ollama, or was verified as local on an earlier request but has since become remote | A request is sent | HTTP 503 with code `ai_model_not_permitted`; no request is made to `/api/chat`. A reply naming a different model from the one requested fails with `ai_backend_invalid_response`. An Ollama base URL outside the local allow-list is rejected at start-up. | FR-ENG-06 |
| AC-S8 | Any client | It sends an empty message, an over-long message, an unknown field or a `system` role in history | HTTP 422 with code `validation_error`; the response does not echo the submitted text | FR-AST-03, NFR-SEC-04 |
| AC-S9 | Any request has completed | Its spans are inspected | No span carries `gen_ai.input.messages`, `gen_ai.output.messages` or `gen_ai.system_instructions`, and no span attribute contains the submitted message text | NFR-OBS-03 |
| AC-S10 | Any dependency is down (database, Ollama, model, active prompt) | `GET /api/v1/health/ready` is called | HTTP 503 naming the failed check; with every dependency healthy, HTTP 200 | NFR-OBS-04 |
| AC-S11 | The repository | The validation gates in [AGENTS.md](../AGENTS.md) run | Ruff, strict mypy, backend unit, integration and end-to-end tests, and frontend lint, type-check, tests and build all pass | NFR-MNT-03 |
| AC-S12 | AC-S1 to AC-S11 and AC-S13 to AC-S15 pass | Evidence is collected | `docs/evidence/phase1/` contains the test logs, the Jaeger trace JSON for one run, a screenshot of the assistant UI and a screenshot of the same trace in the Jaeger UI | Brief: "verify using actual tests and runtime evidence" |
| AC-S13 | The Compose stack is running | Published ports and container users are inspected | Every published port binds to `127.0.0.1`; the API and web containers run as non-root | NFR-SEC-01, NFR-SEC-05 |
| AC-S14 | Ollama fails with an error body containing a unique marker string, and separately a request with a unique marker message fails inside the engine or with an unexpected exception | The error response, the captured logs and every span (attributes, status descriptions, events) are inspected | Neither marker appears anywhere; spans carry only the stable `error.type` code and no exception events with messages | FR-ENG-10, NFR-SEC-04 |
| AC-S15 | The `api` container image is built | The first check of task 1.2 runs inside it | It reaches host Ollama's `/api/version` and `/api/tags` before any other slice work proceeds | ADR-002 |

### 3.2 Identity, audit and prompt lifecycle (Phase 2)

| ID | Given | When | Then |
|---|---|---|---|
| AC-IAM | An unauthenticated caller, an administrator and a restricted local account; real PostgreSQL | The caller and both accounts use the admin endpoints; the administrator assigns bundles; a client forges an Origin or CSRF token, exceeds the sign-in failure limit, signs out or reuses an expired session | Unauthenticated calls are rejected with 401, missing permissions or CSRF with 403, repeated failures with 429; permissions are the exact union of assigned bundles. Sign-in, sign-out, failures and access changes produce audit events. The runtime DB role cannot update, delete or truncate audit rows. |
| AC-PRM | A seeded employee prompt and a local user with write and publish permissions | The user copies the active version into a draft, compares, publishes with a note, then rolls back; two publishes are also attempted concurrently | Publication and rollback each take effect on the next assistant execution, and the published revision is confirmed in Jaeger. Exactly one version remains active, and all mutations and corresponding audit events commit or roll back together. |

### 3.3 Later capabilities (summary level)

| ID | Acceptance summary | Covers |
|---|---|---|
| AC-CFG | A config admin changes the temperature and output limit; the next request's chat span shows the new values. Selecting a remote or missing model is rejected. A restore returns the previous values. Each change is audited with before and after values. | FR-CFG-01 to FR-CFG-07 |
| AC-PLY | A prompt manager runs a draft version in the playground; the reply shows that version, and its trace carries `aiops.channel = admin_playground` and the draft's version number. A user without `playground:run` gets 403. Nothing is stored. | FR-ENG-09 |
| AC-TRC | An analyst (Support analyst bundle) enters the reference ID of a genuine employee failure and sees the matching trace: the failed operation and its explanation, the timing waterfall, safe metadata, and the exact prompt and configuration versions with working links to their history. A successful trace shows its latency bottleneck. A search for failures returns only failed executions; a source filter returns only playground executions; filters for prompt version, configuration version and latency return exact sets on live Jaeger. An auditor without `traces:read` gets 403. No trace response contains the test's marker text. When the API cannot reach Jaeger, the page shows an "unavailable" state and no data. Unknown, partial and empty results are each reported distinctly. | FR-TRC-01 to FR-TRC-05, FR-TRC-07 to FR-TRC-10 |
| AC-AUD | An Administrator investigates a genuine employee timeout, restores working settings and confirms a succeeding execution on the restored revision. An Auditor filters the resulting change by actor and date, inspects before/after values and follows the configuration link; a trace link requires `traces:read`. A user without `audit:read` gets 403, and attempts to mutate audit rows through the application database role fail. | FR-AUD-01 to FR-AUD-05, FR-TRC-05 |
| AC-HND | With the customer Compose override, only nginx has a published loopback port and the connected AC-AUD workflow still works. A real request over a lowered assistant rate limit gets a traceable 429 without starting the model. The static module boundary check and all earlier suites pass. | NFR-SEC-01, NFR-SEC-08, NFR-SEC-09, NFR-MNT-01 |
| AC-UX | Four connected browser journeys pass against the real stack, with nothing stubbed. **J1:** an employee's copied reference ID leads a Support analyst, through search filters, to the exact prompt and configuration versions and back to the same search; a user with no bundle cannot reach the trace. **J2:** a draft is compared with the active version and tested in the playground from the Prompts page; its trace records that version; employees still receive the active version; publishing needs a note, cancelling changes nothing, and the audit record links back to the version. **J3:** a real model timeout is diagnosed from its reference ID, recovered by restoring the working settings after reviewing the difference, the next request succeeds on the new revision, and an Auditor sees before and after without a trace link. **J4:** each of five roles sees and can do only what its permissions allow, the server refuses everything else, an ended session returns to sign-in with an explanation, and the last administrator cannot be removed. | FR-AST-09, FR-PRM, FR-CFG, FR-TRC, FR-AUD, FR-IAM, NFR-ACC-01, NFR-ACC-02 |
| AC-RIT | **Superseded by AC-P12 (ADR-029).** Six browser journeys pass against a verified disposable stack with a real model, nothing stubbed. **R1:** the page is branded ResolveIT with six issue cards, and the demo status and credential warning are visible at 1280 and 390 px. **R2:** a guided lockout conversation reaches a hand-over with fictional references labelled and a support summary whose clipboard copy equals what is shown, with zero API requests. **R3:** a resolved conversation closes cleanly, and a topic the policy does not cover is stated as a gap. **R4:** a credential offer and an action request are intercepted with zero API requests. **R5:** a typed question returns a labelled AI answer with a genuine reference ID, no links, folded technical details, and an unresolved summary naming that reference. **R6:** that reference opens the matching successful trace in the ResolveIT Admin Centre, and unknown and malformed references are reported safely. Earlier journeys still pass. | FR-AST-10 to FR-AST-13, FR-AST-05, FR-TRC-01 |
| AC-P12 | Against a verified disposable stack with a real model, nothing stubbed: `/` opens the AI Operations Hub sign-in; every account lands on an Overview that shows live readiness, the reference prompt and active configuration only where permitted, and no aggregate metrics; the reference application answers with a genuine reference that opens the matching trace. The priority operational scenarios in `docs/operations/ai-operations-acceptance-dataset.json` (OPS-001 to OPS-004, OPS-006 to OPS-009, OPS-015 to OPS-017, OPS-047) complete through the UI with no source change, restart, redeployment or developer intervention, and semantic usefulness is reported separately from HTTP success. | FR-AST-14, FR-WSP-01 to FR-WSP-03, FR-PRM, FR-CFG, FR-TRC, FR-AUD, FR-IAM |

Every requirement with priority **M** and every acceptance criterion above is mandatory for the submission. Only items with priority S or C that no acceptance criterion depends on can be cut (see [IMPLEMENTATION_PLAN.md section 5](IMPLEMENTATION_PLAN.md#5-cut-line)).

### 3.4 Bedrock synthetic trial

[ADR-030](DECISIONS.md#adr-030-proposed-regional-amazon-bedrock-provider-exception) and
the [Bedrock gate](project12/BEDROCK_GATE.md) define an opt-in synthetic extension. The
normal installation and the submitted presentation stay Ollama-only.
FR-ENG-06, FR-CFG-02/03 and NFR-LOC-01/03 remain in force; NFR-LOC-02 carries the scoped trial
exception. ADR-041 extends the trial to knowledge-bound prompts (AC-KB-07).

- **AC-BRK-01 — selection and history:** permitted administrators can select Ollama or an
  approved Bedrock model/region in Runtime Configuration, with appropriate settings and honest
  availability. Unknown fields, invalid or revoked targets, unauthorized writes and stale
  revisions are rejected. Saving and restoring create new audited revisions; older rows still
  resolve to their original Ollama model and earlier traces remain readable.
- **AC-BRK-02 — shared execution:** approved bounded live requests from Playground and
  `/reference` use the selected Bedrock model through the same engine. A draft affects only the
  Playground until publication. Restoring a known-good Ollama revision restores local inference
  without fallback or a restart.
- **AC-BRK-03 — investigation and failure:** genuine traces expose provider, requested model,
  measured latency, token usage, recognized finish reason and exact revision identities.
  Reported model identity appears only when the response actually provides it. Offline tests
  verify authentication, denial, unsupported model, throttling, timeout, malformed response
  and service failure handling, and prove that credentials, content and SDK error bodies do
  not enter logs, traces, API errors or history. No Ollama-only timing appears on Bedrock spans.
- **AC-BRK-04 — validation isolation:** pass the unmodified guarded Ollama regression and run
  the opt-in AWS smoke only on approved disposable storage. Keep live AWS out of default
  tests. Record actual responses against policy separately from connection success, with
  screenshots and references from the real workflow.

### 3.5 Knowledge Base and grounded answers

Evidence: [knowledge demonstration](evidence/knowledge-rag/2026-12-14-demo-workflow/) and the
[implementation report](evidence/knowledge-rag/IMPLEMENTATION_REPORT.md).

- **AC-KB-01 — publish and answer:** on a verified disposable stack with a real model, a published
  revision makes the Policy Assistant answer EUR 60 for a full travel day, with a readable source
  and a reference that opens the matching trace.
- **AC-KB-02 — draft isolation:** uploading the EUR 70 policy as a new document version and testing
  an unpublished revision in Playground returns EUR 70 there, while the live assistant still
  answers EUR 60.
- **AC-KB-03 — four eyes:** the revision's contributor, an Administrator, is refused approval with
  `knowledge_self_approval_forbidden` and sees no Approve or Publish control; a second account
  approves against the manifest and publishes; the live answer becomes EUR 70 with a citation.
- **AC-KB-04 — restore and revocation:** restoring the earlier revision returns the live answer to
  EUR 60 in one action, without changing the prompt text. Revoked content is excluded immediately.
- **AC-KB-05 — investigation and audit:** the trace shows the provider, requested model, knowledge
  revision, chunk identities, timings, tokens and grounding; an Auditor sees every knowledge
  action in Change History; no trace or audit entry contains document, query or reply text.
- **AC-KB-06 — access:** a Support analyst reads but cannot change knowledge; an Auditor cannot
  create revisions; an account with no role is refused; the server returns 403 for each.
- **AC-KB-07 — Bedrock:** with egress configured for the base and target, the same workflow answers
  through Bedrock with local embeddings, and restoring Ollama is one configuration restore. Without
  that configuration, a knowledge-bound prompt on Bedrock is refused before retrieval.
- **AC-KB-08 — measured comparison:** full context and retrieval, and Ollama and Bedrock, are compared
  on the frozen validation set with identical settings where practical, reporting retrieval
  accuracy, answer checks, citation support, tokens and latency, including failures.

## 4. Out of scope for this release

| Item | Reason | Source |
|---|---|---|
| Cloud infrastructure of any kind (AWS or otherwise) | Brief forbids it. The opt-in Bedrock trial uses an existing regional API, provisions nothing and is out of the default installation (ADR-030, ADR-041). | [C] |
| ~~Retrieval-augmented generation, document upload, vector search~~ | **Brought into scope by ADR-032** (owner request, 14 December 2026); see FR-KB and FR-RAG. | [C] owner request |
| Streaming responses | Outside the approved Phase 5 scope | [C] (Phase 5 brief, ADR-012) |
| Multi-tenancy (one deployment serving several customers) | One deployment per customer | [A] (ADR-019) |
| Corporate SSO (OIDC or SAML) | Local accounts first | [A] (ADR-020) |
| Employee sign-in and per-employee history | Assistant reachable from the local machine only | [A] (Q7) |
| Tool use or actions (resetting passwords, creating tickets) | Raises prompt-injection impact; not in the brief | [A] |
| Metrics dashboards and log aggregation | Traces satisfy the brief; avoid unnecessary infrastructure | [C] (avoid unnecessary infrastructure) |
| A separate approver role or "Submitted for review" state | Two-person publication is enforced within the existing roles instead (FR-PRM-10, ADR-031) | [C] owner request |
| Languages other than English | Not requested | [A] (Q8) |
