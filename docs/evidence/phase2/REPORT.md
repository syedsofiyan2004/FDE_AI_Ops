# Phase 2 implementation report: identity, audit and prompt lifecycle

**8 December 2026 · Tasks 2.1–2.6.** AC-IAM and AC-PRM passed against the local stack.
The Phase 1 regression suite also passed. This is the technical result, not a governance
sign-off. The work stops at the Phase 2 gate; Phase 3 was not started and no changes were
pushed. Baseline: merged `main` at `82d59c6`. `ai_disclosure: required`.

## What was verified

- **Identity and access (AC-IAM):** real PostgreSQL sessions; Argon2id hashes; 401 for
  unauthenticated admin operations; 403 for missing permissions, rejected origins or
  invalid CSRF tokens; 429 after repeated failed sign-ins. Tests verified the exact four
  bundle mappings, the permission union, live bundle revocation, sign-out and idle expiry.
  The browser test assigned Support analyst access and confirmed that the account could
  read prompts but could not access user management.
- **Database and audit:** the deployed API used `aiops_runtime`. A PostgreSQL login as that
  role could neither update, delete nor truncate audit rows, nor alter saved prompt text.
  The tested migration downgraded to base and upgraded back to head without Alembic drift.
  A deliberately rejected audit insert left the existing active version and draft unchanged.
- **Prompt lifecycle (AC-PRM):** the browser created a prompt, copied employee prompt v1
  into v2, compared the versions, published with a required note, and rolled back. The
  next assistant call used v2 without a restart; the next call after rollback used v1.
  [Jaeger trace `9c3a5b0a9c6c28da98742c44a95e216a`](ac-prm-published-trace.json)
  records `aiops.prompt.version = 2` on the real engine, resolver and Ollama chat spans.
  [Audit rows](ac-prm-audit-events.json) record the draft, publication and rollback,
  including the actor, before/after versions, change notes and trace IDs. Two
  concurrent publishes left exactly one active revision.
- **Phase 1 regression:** the same employee engine and Ollama guard still run. The assistant
  checks compare displayed and returned versions to the actual trace instead of requiring
  v1 outside seeded tests. nginx access logs exclude the request URI and its error
  diagnostics are discarded; the live tests verified path and query markers are absent
  even for unmatched paths and requests nginx itself rejects.

[Prompt history screenshot](ac-prm-prompt-history.png) ·
[User access screenshot](ac-iam-user-access.png) ·
[Phase 1 report (unchanged)](../phase1/REPORT.md)

## Validation and capture

| Gate | Result | Captured output |
|---|---|---|
| Backend frozen sync, Ruff lint and format, strict mypy | Passed; 66 source files type-checked | `01`–`04` |
| Backend unit | 66 passed | [05](05-backend-unit.txt) |
| Frontend install, lint, type-check and build | Passed | `06`–`08`, `10` |
| Frontend unit | 10 passed | [09](09-frontend-unit.txt) |
| Compose upgrade and clean test schema migration | Passed | [11](11-compose-up-application.txt), [13](13-browser-database-clean-migration.txt) |
| Backend integration (PostgreSQL and Ollama) | 30 passed, none skipped | [12](12-backend-integration.txt) |
| Dedicated browser database and synthetic account provisioning | Passed | `14`–`16` |
| Backend end-to-end (nginx, Compose and Jaeger) | 5 passed | [17](17-backend-e2e.txt) |
| Playwright (Edge) | 3 passed | [18](18-frontend-e2e.txt) |
| Python licence inventory and normal local stack restoration | Passed | [19](19-python-licences.txt), [20](20-compose-restore-application.txt) |

The initial upgrade failed on an ambiguous PostgreSQL catalog column in the unapplied
migration. The transaction rolled back; the qualified query passed in the full capture
above. The integration run reported two SQLAlchemy deprecation warnings for `Result.tuples()`.
npm reported a workstation `devdir` configuration warning. None of these warnings was suppressed.
Argon2 and its transitive dependencies were registered; pre-existing licence flags remain open.

Verification used PostgreSQL 18.7, host Ollama 0.40.19 with `qwen2.5:1.5b`, Jaeger 2.23.0,
and the built Compose stack. Admin browser tests used `aiops_hub_test`, separate from
the normal application database. The application stack was restored after the run;
readiness reported `ok` for the database, Ollama, model and active prompt. No named
volume was deleted or recreated, and the Phase 1 evidence is unchanged.

## Outstanding at the gate

- **`.cursorignore` is still empty.** The workspace denied writing it, including after the
  owner created the empty file. The owner needs to paste and save the following contents.
  `.gitignore` still excludes `.env`; `.env` was not edited.

  ```gitignore
  .env
  .env.*
  !.env.example
  *.pem
  *.key
  pgdata/
  jaeger_badger/
  ollama_models/
  node_modules/
  .venv/
  dist/
  __pycache__/
  playwright-report/
  test-results/
  ```

- For normal restarts, the operator must set the new independent `POSTGRES_APP_PASSWORD`
  locally and use the [README](../../../README.md#run-it-locally) command to provision the
  first administrator. Browser credentials generated for verification work only in the
  test database. The local verification used loopback HTTP; TLS deployment was not tested.
- Governance approvals OA1–OA6, licence review and GitHub secret scanning/push protection
  remain subject to the existing sign-off process. Phase 2 is ready for technical gate review.
