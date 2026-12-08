# Phase 3 implementation report: runtime configuration and playground

**8 December 2026 · Tasks 3.1–3.5.** Baseline: accepted Phase 2 at `e446955`.
**AC-CFG and AC-PLY passed on the real local stack.** Phase 3 is ready for its gate review.
`ai_disclosure: required`. Technical verification does not grant governance approval or authorize Phase 4.

## Acceptance evidence

- **AC-CFG:** In the browser, saving configuration v2 changed temperature from `0.2` to `0.45`
  and the output limit from `512` to `32`. The very next employee run's [stored trace](capture/ac-cfg-updated-trace.json)
  shows v2 and the new parameters. Restoring v1's values created v3; the next employee run's
  [stored trace](capture/ac-cfg-restored-trace.json) shows v3 and the original values. Both
  mutations have [audit rows](capture/ac-cfg-audit-events.json) with before/after settings
  and trace IDs. [Configuration screenshot](capture/ac-cfg-configuration.png).
- **AC-PLY:** The browser ran prompt v3 (draft) on configuration v2. The [stored draft trace](capture/ac-ply-draft-trace.json)
  has `aiops.channel = admin_playground`, the selected prompt and configuration versions and
  actual model parameters. Its trace ID `53a846e8e0a746ca8c4ce9f2bf7eab90` matches the
  [playground screenshot](capture/ac-ply-playground.png). Neither registry changed, no
  audit event was written for the run, and the next employee call still used its published
  prompt. The live integration suite also ran this path as a Prompt manager and verified a
  Support analyst gets 403.

Trace captures are genuine Jaeger API results from these executions. Assertions verify that
the request marker and content attributes are absent from stored traces.

## What changed

- Alembic `0003` adds versioned runtime configuration. Phase 2's migration owner seeds
  v1 from the existing environment defaults once. PostgreSQL enforces one active row;
  the application role can insert revisions and update the active flag but cannot change
  saved values or delete history.
- Configuration saves and restores validate the selected local model, require a change
  note and reject stale edits. A restore copies old values into a new revision. Both
  operations switch the active revision and append the before/after audit event in one
  transaction.
- The employee assistant and draft playground use the existing `ExecutionEngine`. Each
  execution snapshots the actual prompt and current configuration, checks local model
  availability again, then calls Ollama. The engine and chat spans share the native trace
  ID and record the actual revisions, channel and settings, never messages or replies.
- The playground tests one saved prompt version with the active configuration. It neither
  publishes the selected version nor stores the conversation. The admin interface uses the
  Phase 2 design system, permissions, sessions and CSRF protection.
- Business instructions in the prompt registry are separate from code-owned guidance.
  The model cannot invoke tools or access privileged APIs or application credentials.
  Guidance is not a security guarantee: authorization, local-model validation, content-free
  telemetry and plain-text rendering are enforced by the application.

## Verification

The verifier reused the Phase 2 isolation workflow: integration and browser mutations
ran against `aiops_hub_test`, and the ordinary database retained its prompt history.
Services were local PostgreSQL 18.7, Ollama 0.40.21 with `qwen2.5:1.5b`, Jaeger 2.23.0,
and the rebuilt API and nginx containers. No new dependencies were introduced.

- Frozen Python install, Ruff lint and formatting, and strict mypy passed
  ([sync](capture/01-backend-sync.txt), [lint](capture/02-backend-lint.txt),
  [format](capture/03-backend-format.txt), [types](capture/04-backend-types.txt)).
- [Backend unit](capture/05-backend-unit.txt): 84 passed, including validation, request
  parameters, local model verification, and content-free telemetry.
- [Real-service integration](capture/12-backend-integration.txt): 39 passed, none skipped.
  Verified missing/remote model rejection, permissions, CSRF, live settings on the next
  request, two simultaneous writers, audit rollback, and draft isolation. The two
  SQLAlchemy `Result.tuples()` deprecation warnings from Phase 2 are gone.
- [Migration cycle](capture/13-browser-database-clean-migration.txt): downgraded the
  dedicated test schema and upgraded without Alembic drift.
- Frontend install, lint, type-check and production build passed
  ([install](capture/06-frontend-install.txt), [lint](capture/07-frontend-lint.txt),
  [types](capture/08-frontend-types.txt), [build](capture/10-frontend-build.txt)).
  [Frontend unit](capture/09-frontend-unit.txt): 14 passed. npm still reported the
  workstation's existing `devdir` configuration warning.
- [Stack end-to-end](capture/17-backend-e2e.txt): 5 passed, including the shared
  assistant trace and the nginx URI/log and stored-telemetry checks.
- [Playwright](capture/18-frontend-e2e.txt): 4 passed in Edge, including AC-CFG and AC-PLY.
  The verifier [restored the ordinary application stack](capture/20-compose-restore-application.txt);
  a readiness request through nginx then reported `ok` for the database, Ollama, model and prompt.
  The [Python licence inventory](capture/19-python-licences.txt) was also captured; pre-existing flags remain.

## Outstanding at the gate

- The owner deferred the `.cursorignore` fix for Phase 3. The file was left untouched;
  the cause of the workstation quarantine notification has not been established.
- Governance approvals and the Phase 2 merge remain outstanding. Phase 3 is on
  `feature/phase-3-runtime-config` for review; Phase 4 was not started.
- No additional secret scan was run for Phase 3, at the owner's direction.
