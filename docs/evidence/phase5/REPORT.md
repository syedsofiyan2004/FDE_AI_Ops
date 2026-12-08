# Phase 5 technical delivery report

Baseline: merged Phase 4 `main` at `2c5de23`. Scope: tasks 5.1, 5.2 and 5.4 and the
Phase 5 trace outcome review. **AC-AUD and AC-HND passed on the local stack.**
`ai_disclosure: required`. This is a technical gate;
it does not authorize public release or a wider deployment.

## Delivered

- **Audit history:** a read-only workspace with actor, date, action and target filters,
  newest-first pages and an expandable before/after comparison. Details include the recorded
  change note, actor and target IDs, and the request reference ID. Prompt and configuration
  links open the relevant saved version; request trace links require `traces:read`. The server
  independently enforces permissions. Existing API consumers still receive an array and
  old audit records resolve through the current registries without rewriting history.
- **Handover:** the Compose override removes direct PostgreSQL, API and Jaeger host port
  bindings, while preserving internal service addresses and named volumes. Third-party
  images and build stages are pinned by tag and digest. The assistant has a global rolling
  rate and in-flight limit for the packaged single API worker; a denied request never enters
  the engine and returns `429` and `Retry-After`. A static import gate checks module-private
  imports and adapter boundaries without adding a dependency.
- **Trace interpretation:** terminal HTTP or engine failures are not confused with failed
  child operations on a successful request. Insufficient terminal evidence is marked
  `unknown`. A pre-engine failure can be opened by reference ID. Execution searches keep
  their 7-day window, 50-result and 200-candidate bounds and surface when results may be
  incomplete. No new content is captured.
- **Operator delivery:** [operating runbook](../../RUNBOOK.md) for installation, accounts,
  prompt/configuration changes, traces, audit, backup, disaster recovery and upgrades;
  [connected recovery walkthrough](../../DEMO.md) and a repeatable Playwright scenario.

## Connected acceptance: timeout to recovery to audit

The [handover run](capture/24-customer-recovery-and-audit.txt) used the sole published web
port. The Administrator saved a one-second timeout in v6, an actual Ollama request timed out
with HTTP `504`, and the employee’s reference ID opened its genuine Jaeger trace. The
waterfall identified the model call and the link opened the exact failing configuration.
The Administrator restored v5’s working settings into v7; the next employee request returned
`200` and its trace recorded v7.

The Auditor filtered by Administrator username, local dates and the restore action.
The event showed the one-second timeout before, the restored 120-second timeout after, and the change
note. The configuration link opened the restored revision without edit controls. The
Auditor got `403` for trace details; the Administrator could follow the audit event to
the **separate** restore request trace (`201`). The [JSON evidence](capture/ac-aud-recovery.json)
ties both employee executions to the audit records and request trace. The
[timeout](capture/ac-aud-timeout.png) and [successful execution](capture/ac-aud-recovered.png)
screenshots are from the same run.

![Auditor inspecting the timeout restored from one second to the working value](capture/ac-aud-restore-details.png)

The [runtime port check](capture/23-handover-port-check.txt) confirmed
`127.0.0.1:8080` only; no host ports on the API, PostgreSQL or Jaeger. PostgreSQL 18.7,
Jaeger 2.23.0, host Ollama with `qwen2.5:1.5b`, and the built API and nginx were all real.

## Regression and evidence

All 26 verifier steps ran successfully. The verification used `aiops_hub_test` for
mutations, and [restored the ordinary project stack](capture/26-compose-restore-application.txt)
afterward. The restored workspace reported `ready` with database, Ollama, model and active
prompt checks all `ok`. No captured output from prior phases was edited.

- Frozen Python install, [Ruff lint](capture/02-backend-lint.txt),
  [format](capture/03-backend-format.txt) and [strict mypy](capture/04-backend-types.txt):
  passed. [Backend unit](capture/05-backend-unit.txt): **147 passed**, including module
  boundaries, rolling and concurrent limits, and HTTP/partial/recovered trace outcomes.
- [Real-service integration](capture/12-backend-integration.txt): **44 passed, none skipped**.
  Verified filtered and paginated audit reads, historical prompt references, append-only
  privileges, and a genuine traceable 429 without model execution. The
  [migration round trip](capture/13-browser-database-clean-migration.txt) passed.
- npm install, [lint](capture/07-frontend-lint.txt), [type-check](capture/08-frontend-types.txt)
  and [production build](capture/10-frontend-build.txt) passed. [Frontend unit](capture/09-frontend-unit.txt):
  **26 passed**. npm retained the workstation’s `devdir` configuration warning.
- [Full-stack API](capture/17-backend-e2e.txt): **5 passed**.
  [Browser regressions](capture/19-frontend-e2e.txt): **5 passed**.
  [Unreachable Jaeger](capture/21-frontend-e2e-trace-store-unavailable.txt): **1 passed**.
  [Handover recovery and audit](capture/24-customer-recovery-and-audit.txt): **1 passed**.
- The [Phase 4 demonstration workload](capture/18-demo-workload.txt) confirmed all eight
  genuine executions, including the intended missing-version failure. No runtime or build
  package was added or upgraded; the [Python licence inventory](capture/25-python-licences.txt)
  was recaptured.

## Security review and red lines

- The employee and playground still share `ExecutionEngine`. Model access and the
  no-cloud check remain in the existing adapter. Jaeger reads still use the metadata-only
  trace service. Admin reads and mutations keep their granular session and CSRF controls.
- Audit access exposes administrative notes as plain text, by design. Operators must not
  put credentials, employee data or ticket text in notes. Unrecognized snapshot fields are
  not returned. Application-role update/delete/truncate protections remain in PostgreSQL.
- Handover removes host exposure to unauthenticated Jaeger but does not add authentication
  to Jaeger itself. A local Docker administrator, host operator or DB owner is outside the
  protection boundary. Database backups contain password hashes and must be protected.
  Audit history is not cryptographically tamper-evident.
- This is a synthetic, loopback-only MVP, with an anonymous employee assistant and
  single-worker, in-memory admission counters. Counters start fresh on restart.
  TLS, multiple workers/instances, corporate SSO and live customer data handling were not
  validated. Image pinning does not replace vulnerability scanning or patch maintenance.
- Trace completeness is based on the stored span tree, not proof that every span was exported.
  Jaeger retention is seven days; recovery of the PostgreSQL backup does not restore traces.
  The connected demonstration exercises **configuration** recovery, not a customer's
  disaster recovery or Badger restore rehearsal.

## Outstanding at the gate

Governance approvals [OA1–OA6](../../DISCOVERY.md#8-outstanding-approvals) remain open:
delivery-lead and engagement profile details, profile confirmation, IT Security approval of
public repository/data classification, Docker Desktop commercial licensing, formal ADR
acceptance including ADR-025, and stakeholder decisions recorded in discovery. Prior
licence flags remain for review. `.cursorignore` remains untracked and untouched; its
quarantine cause and GitHub secret scanning/push protection have not been verified.
No separate secret scan was run. No remote push, streaming, response-quality evaluation,
AWS, RAG, historical ticket import or broad UI redesign was performed.
