# Knowledge Base, RAG and Bedrock reconciliation: implementation report

14 December 2026. Stopped at the **demonstration-readiness gate**. Nothing is pushed or released.
Decisions: ADR-032 to ADR-041 in [DECISIONS.md](../../DECISIONS.md). Measured results:
[METRICS_SUMMARY.md](METRICS_SUMMARY.md). Design review:
[knowledge base proposal](../../proposals/2026-12-14-knowledge-base-rag-architecture.md).

## Outcome

- Policy knowledge now lives in versioned documents and independently approved revisions, separate
  from prompt text and runtime settings. The Policy Assistant answers from the published revision
  with readable sources; Playground tests unpublished revisions.
- The same `ExecutionEngine` runs grounded answers on Ollama and, on a trial installation, on
  Bedrock. Embeddings, retrieval and verification stay local; excerpts reach Bedrock only for an
  allow-listed knowledge base, exact target and approval reference.
- The full 12-step workflow, the prompt-behaviour change and the Bedrock variant passed live on a
  disposable trial stack: **28 of 28 checks**, with genuine screenshots.
- The bounded comparison ran on the frozen validation set: one local model and eight Bedrock
  targets with retrieval, plus full context on three of them. The results are in the metrics
  summary, including failures.

## What was built

| Area | Delivered |
|---|---|
| Storage | pgvector 0.8.7 compiled into the pinned PostgreSQL 18.7 image; migrations `0004` (knowledge tables, lifecycle triggers, least-privilege grants) and `0005` (prompt binding), both with downgrades |
| Ingestion | Markdown, text, PDF (pypdf 7.3.1 in a time-limited subprocess) and DOCX (standard library, DOCTYPE/entity rejected); size, encoding and hidden-character checks; heading-aware sections with exact offsets; reviewer findings |
| Lifecycle | Immutable document versions; revisions with submit, approve, publish, restore, withdraw, reject; contributors (creator, membership editors, authors of changed versions, submitter) cannot approve or publish, Administrators included; manifest-bound approval; permanent revocation that excludes content on the next query |
| Retrieval | Local `nomic-embed-text` embeddings (`truncate: false`, guarded like chat); exact cosine search fused with PostgreSQL full-text search; superseded sections (same reference, lower precedence) excluded; full-context strategy |
| Grounding | Code-owned guidance, nonce-delimited labelled excerpts, valid-label vs semantic-support checks, figure checks, suppression of unsupported or unsafe replies, code-owned abstention with no model call, conservative budgeting with no truncation |
| Bedrock | Same pipeline on Bedrock; knowledge egress needs base + exact target + approval reference; 32,768-token budget; six owner-approved targets added after read-only discovery; reasoning blocks discarded; per-model knowledge scope shown in Runtime Configuration; launcher flags; egress variables only in the trial override |
| Telemetry | Knowledge, retrieval, embedding and grounding spans with identifiers and numbers only; Observability shows revision, chunk IDs, similarities, superseded count, timings, tokens and grounding |
| Workspace | Knowledge Base pages (upload, inspection, version history, revisions, review, publication, restore, revocation); prompt binding; Playground knowledge revision and grounding panel; grounded runtime settings; audit labels; Policy Assistant sources |
| Permissions | `knowledge:read` (Support analyst, Auditor, Prompt manager, Administrator); `knowledge:write`, `knowledge:approve`, `knowledge:publish` (Prompt manager, Administrator) |
| Corpus | Organisation-neutral synthetic corpus of ten documents, including the 2026 (EUR 60), 2027 (EUR 70) and superseded 2024 travel editions; development and frozen validation sets, labelled as agent-authored |
| Tools | `scripts.demo_accounts`, `scripts.knowledge_evaluation` (setup, run, table, verify-stack, check-ingestion, check-pages, restore-config), `scripts.bedrock_discovery`, `frontend/e2e/tools/knowledge-demo.ts`, `frontend/e2e/tools/architecture-images.ts` |

## Verification

| Check | Result |
|---|---|
| Backend: `ruff check`, `ruff format --check`, `mypy --strict` | Clean |
| Backend unit tests | 264 passed |
| Frontend: ESLint, TypeScript, Vite build | Clean |
| Frontend unit tests | 134 passed. An earlier run under CPU load from the evaluation timed out on 8 tests; all passed on rerun |
| Live walkthrough (trial stack `d893fa28…`) | 28/28 checks; [screenshots and results](2026-12-14-demo-workflow/) |
| Live page endpoints, five accounts | Every page endpoint returned 200 or the expected 403 (stack `32d21f8d…`); console output only, not captured as evidence |
| Live ingestion | Synthetic PDF and DOCX ready, sectioned and embedded; hostile DOCX and fake PDF refused ([record](2026-12-14-live-checks/ingestion-check.json)) |
| Live configuration, audit, supersession, revocation | Ollama configuration restored as version 17; knowledge, prompt and configuration events recorded; 5 superseded sections excluded in trace `fc977987…`; revoked glossary excluded immediately ([record](2026-12-14-evaluation/verify-stack.json)) |
| Bounded comparison | 13 validation arms and 2 development arms; [tables](2026-12-14-evaluation/comparison-table.md) |
| Secret scan (gitleaks 8.30.1, pinned image, no network, redacted, staged tree of 1,587 files) | One finding: rule `generic-api-key` at `docs/reference-application/knowledge-corpus/manifest.json:11`, the value of `"document_key": "travel-expense-policy-2024"`. Reviewed as a false positive (a document identifier). No allowlist was added; that is for `@minfy/security` to decide |

Screenshots in [`2026-12-14-demo-workflow/`](2026-12-14-demo-workflow/): Knowledge Base list (01),
EUR 60 with source (02), upload (03), inspection and extracted text (04, 05), draft revision and
independent-reviewer notice (06, 07), Playground draft test at EUR 70 (08), live still EUR 60 (09),
approval and publication (11 to 13), EUR 70 with citation (14), retrieval trace (15), restore (16,
17), EUR 60 again (18), unchanged prompt (19), audit (20), read-only and no-role views (21, 22),
prompt behaviour change (25, 26), Bedrock knowledge scope (28), Bedrock answer and trace (29, 30),
Ollama restored (31, 32). They were captured before the Policy Assistant label was reworded from
"Supported by the cited sources" to "Each statement matches a listed source".

## Defects found by live verification and fixed

1. **Revision list `TypeError`** (SQLAlchemy 2.1 `Result.tuples()` behaves like a mapping): the
   Knowledge Base page failed. Fixed; every page endpoint then checked for five roles.
2. **Superseded edition outranked the current one**: the 2024 travel figures were retrieved and
   "verified". Fixed by ADR-040; confirmed live (five sections excluded).
3. **Over-suppression of correct answers**: label ranges and echoed delimiters were read as figures.
   Fixed after the validation run and unit-tested; not re-measured live (see the metrics summary).
4. **Misleading wording**: code-matched sources were called "cited". Reworded.
5. Earlier in the session: a migration with several statements in one call (asyncpg) and Bedrock
   egress variables in the base Compose file (moved to the trial override, as ADR-030 requires).

## Known limitations

- Semantic support is not entailment: a wrong answer that reuses figures from a retrieved passage
  can be shown as supported. Status names describe support, not correctness.
- `qwen2.5:1.5b` on CPU is slow (median 11.6 s with retrieval, 210 s with full context) and less
  accurate than every Bedrock target tested.
- Unanswerable questions are mostly declined by the model, not abstained by the code; thresholds
  were not tuned.
- The test sets are small and agent-authored; the answer check is a keyword heuristic.
- Not live-tested: database-trigger refusals through direct SQL, document revocation of a version
  inside an unpublished revision, knowledge upload limits at the 192 KiB boundary (unit-tested only).
- No integration test suite for the knowledge module against real PostgreSQL was added; live
  coverage came from the walkthrough and harness runs.

## Authorization status and blockers

| Item | Status |
|---|---|
| Bedrock gate sign-offs (delivery lead, IT Security, data residency, AWS account owner) | The owner confirmed on 14 December 2026 that they are recorded but **supplied no reference**. The trial stack records exactly that. The references are still to be filed. |
| Governance profile, engagement fields, data classification (OA1 to OA3) | Outstanding, unchanged |
| `AGENTS.md` reconciliation | Edited to match ADR-030/041 and the owner's credential instruction; needs `@minfy/security` review under CODEOWNERS before merge |
| Guarded regression on its own stack | **Not run**: not authorised in this session |
| `npm run e2e` (full Playwright suite) | Not run; the knowledge walkthrough ran as a separate tool against the trial stack |
| Anthropic and proprietary OpenAI models | Skipped: the AWS agreement is not accepted for this account |
| Push or pull request | Not done; each push needs its own approval |

## Start it

Follow [DEMO_SCRIPT.md, Knowledge Base demonstration](../../project12/DEMO_SCRIPT.md#knowledge-base-demonstration).
In short, from `backend/`: `uv sync --frozen`; `ollama pull nomic-embed-text` (approved download);
`uv run --frozen --no-sync python -m scripts.demo_environment` (add `--bedrock-trial` and the
egress options only with recorded approvals); `uv run --frozen --no-sync python -m scripts.demo_accounts --credentials <demo-env.json> prompt_manager support_analyst auditor`;
then the walkthrough steps, by hand or with `node e2e/tools/knowledge-demo.ts <output-dir>` from
`frontend/` with `DEMO_ENV` and `DEMO_ACCOUNTS` set.

## Stacks left running

- `aiops-regression-d893fa289dd1401d944619c3` (trial, port 57795): its API container holds the
  injected Bedrock key in memory. Remove it when the demonstration is over (needs approval).
- `aiops-regression-32d21f8dff124352b7346a61` (port 63869): the earlier showcase stack.
- `aiops-regression-38d15e110c4f4b30a64c3560` (10 December) and the normal installation were not touched.
