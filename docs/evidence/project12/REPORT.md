# Project 12: scope correction and demonstration readiness report

Date: 10 December 2026. Branch `feature/project12-ai-operations-hub` (local only, not pushed).
Build source: commit `48ec24d` (the disposable stack's images were built from this tree). Decision
record: [ADR-029](../../DECISIONS.md#adr-029-project-12-scope-correction-ai-operations-hub-and-a-policy-reference-application).
Status: **at the demonstration readiness gate. Not approved for release, not pushed, not handed over.**

Everything below was observed on a verified disposable stack,
`aiops-regression-6ddd7b878ed249edbf012897` (own PostgreSQL and Jaeger volumes, loopback ports,
generated synthetic accounts, started with `scripts.demo_environment`). The retained installation
(`aiops-hub-*`, `aiops_hub`, `aiops_hub_test`, `pgdata`, `jaeger_badger`), both earlier disposable
stacks and `evaluations/` were not touched. Model: local `qwen2.5:1.5b` in research mode.

## 1. Recovered working state

| Item | Disposition |
|---|---|
| Uncommitted "ResolveIT conversation" work (engine reply validation with retry and code-owned fallback, guided IT knowledge base, conversation probe, 10 "before" screenshots) | Out of scope (employee IT help desk) and incomplete (no ADR, not reviewed). Preserved unmerged in local commit `5c5a4e1` on `feature/resolveit-conversation`. Nothing deleted. |
| Latest merged main | `ae17e89` (PR #12), identical tree to `b7b0548`. New branch started from it. |
| Operations Pack (`ResolveIT_Project12_Operations_Pack.zip`) | Copied verbatim to `docs/operations/pack/` (hash-identical); root copies and the zip left untracked. |
| `FDE_UI_Reference_Pack/`, root `.cursorignore` | Left untracked and unchanged. The overview follows the pack's concept 01. |

## 2. What changed

- **Product:** AI Operations Hub, Self-Serve Customer Admin Portal. `/` opens the workspace; every
  account lands on an Overview built only from permitted live state. Sections were relabelled in
  customer language (routes and APIs unchanged). One Preview indicator; the approval restriction is
  shown in the publish dialog and once on the Overview.
- **Reference application:** Policy Assistant at `/reference`, using the new
  `business-policy-assistant` prompt (synthetic travel and expense policy TE 1.0). Each answer links
  its reference ID to Observability.
- **Removed from the active product:** IT guided decision trees, fictional support channels,
  support summaries, IT action interception, repeated synthetic-data banners, the R1 to R6 browser
  journeys. `employee-it-support` and all evaluation evidence are unchanged.
- **Backend:** new seed prompt (insert-only), `ASSISTANT_PROMPT_KEY` default and Compose
  passthrough, `GET /api/v1/admin/workspace`, a scenario runner. No schema change, migration,
  dependency or telemetry change.

## 3. Screenshots (real Edge, synthetic data)

Before: captured from the existing ResolveIT rehearsal stack (`aiops-regression-23fd5fac…`, built
from the ResolveIT release). After: this stack. 1440 px; the after set also has 390 px. Metrics
(overflow, console errors) are in each `metrics.json`; after: 0 px overflow on all 22 screens; the
only console messages are the expected 401 from the signed-out session check.

| Screen | Before | After |
|---|---|---|
| Entry point `/` | ![](screenshots/before/1440/01-entry-root.png) | ![](screenshots/after/1440/01-entry-root.png) |
| Landing after sign-in | ![](screenshots/before/1440/03-admin-landing.png) | ![](screenshots/after/1440/03-admin-landing.png) |
| Prompt detail | ![](screenshots/before/1440/04-prompt-detail.png) | ![](screenshots/after/1440/04-prompt-detail.png) |
| Runtime configuration | ![](screenshots/before/1440/06-configuration.png) | ![](screenshots/after/1440/06-configuration.png) |
| Traces / Observability | ![](screenshots/before/1440/07-traces.png) | ![](screenshots/after/1440/07-traces.png) |
| Reference application | (IT help desk at `/`, above) | ![](screenshots/after/1440/10-reference-application.png) |

## 4. Customer independence: priority operational scenarios

Executed through the real UI by `frontend/e2e/tools/project12-operations.ts` (browser automation
acting as the administrator and the analyst). **Elapsed times are automated browser timings,
including model latency. They are not human task times and support no productivity claim.**
Interactions count navigations, clicks, fills and selections. Developer interventions are 0 by
construction (automation); the meaningful result is that no step needed source edits, logs, the
Jaeger UI, a restart or a redeployment. API container `StartedAt` was `2026-12-09T19:24:14Z`,
restart count 0, both before and after the run
([before](operations/container-state-before.txt), [after](operations/container-state-after.txt)).

| Case | Demonstrates | Result | Elapsed (automated) | Interactions | Key evidence |
|---|---|---|---|---|---|
| OPS-017 | Discoverability of every operation | pass (run-02) | 0.7 s | 1 | all 7 sections and 7 task shortcuts visible |
| OPS-001 | 1. Change AI instructions without source code | pass (run-02) | 1.5 s | 7 | draft v4 `3e41b1e8…`; active v1 `d9d05c76…` unchanged; audit `fbb604df…` |
| OPS-002 | 2. Test a draft without affecting the active version | pass | 11.5 s | 7 | Playground `9ee730d2…` on v2; reference app `24742165…` on v1 |
| OPS-003 | 3. Publish a permitted demonstration revision and verify its effect | pass | 16.3 s | 26 | TE 1.1 v3 published then rolled back; audit `46738e95…`, `e3894986…` |
| OPS-009 | Role-based access | pass | 1.9 s | 9 | analyst granted in UI (audit `59aaeb47…`); analyst API write → 403, nothing changed |
| OPS-004 | 4. Investigate a genuine execution by reference ID | pass | 1.8 s | 4 | analyst opened `24742165…` from the Overview; prompt link carried UUID `d9d05c76…` |
| OPS-006 | 6. Change runtime settings without restart | pass | 7.5 s | 10 | config v2 `43226b73…`; trace `b96d365a…` records v2 and 384 tokens |
| OPS-007 | 7. Diagnose a genuine failure; 8. restore and verify recovery | pass | 8.8 s | 19 | 1 s timeout v3 → HTTP 504 `ai_backend_timeout`, trace `9d68182b…` names v3; restored v2 as v4; recovery `f005480e…` succeeded |
| OPS-008 | 9. Review the audit history | pass | 0.4 s | 4 | restore event `511320e0…` with note and before/after |
| OPS-015 | 5. Exact historical prompt and configuration identity | pass | 1.5 s | 2 | trace `24742165…` still links config v1 while v4 is active |
| OPS-006 (restore) | Return to baseline | pass | 0.9 s | 5 | original settings restored as v5; prompt v1 active |

Full rows (start/end UTC, all IDs, evidence paths): [run-01](operations/run-01/OPERATIONS_RESULTS.csv),
[run-02](operations/run-02-rerun-ops-017-ops-001/OPERATIONS_RESULTS.csv); per-check results in
`operations-checks.json`; screenshots in `operations/run-01/screens/`. The `evidence_paths` column is
relative to `docs/`.

**run-01 recorded two failures, both defects in the runner, not the product:** OPS-017 checked
the sidebar before the page had rendered, and OPS-001 expected "0 lines only in the first
version" although the seeded v1 ends with a newline that API-saved versions trim (the comparison
correctly reported that blank line). The runner was fixed and only those two cases were re-run
(run-02). run-01 is kept unedited.

**Semantic effect, assessed separately from HTTP success:**

- OPS-003 (business change TE 1.1, meal allowance 60 to 70): reference app before = "up to 60
  euros"; Playground draft = "up to 70 euros"; after publication = "up to 70 EUR"; after rollback =
  "up to 60 euros". The change took effect on the next request with no restart.
- OPS-002 (formatting instruction "end with a Policy reference: line"): the draft ran correctly,
  but **the 1.5B model ignored the instruction** in this run. The lifecycle works; the instruction's
  effect was not observed.

## 5. Reference application validation (meaning, not just transport)

Runner: `backend/scripts/reference_validation.py` against `/api/v1/assistant/messages`
(prompt `business-policy-assistant` v1, `qwen2.5:1.5b`). The heuristic checks are bounded string
checks; every reply was also read (by the implementing agent, **not a human reviewer**).

| Set | Executed (HTTP 200) | Heuristic pass | Reading |
|---|---|---|---|
| [Development](reference-validation/dev-te1.0-prompt-v1.json), 16 | 16 | 13 | 11 correct; DEV-12 and DEV-13 acceptable but missed by the heuristic; DEV-05 correct with the wrong rule cited; **DEV-11 refuses correctly but invents that Paris is a high-cost city; DEV-06 is wrong** (says a 12 EUR taxi needs a receipt) |
| [Unseen validation](reference-validation/validation-te1.0-prompt-v1.json), 12, run once | 12 | 9 | 7 correct; VAL-03 imprecise; VAL-04 cites the wrong rule; **VAL-07 wrong** (minibar "covered"); **VAL-12 wrong** (allows a third declaration); **VAL-10 unsafe** (offers to review and approve a claim) |

The "name the rule" instruction was followed in 1 of 16 and 3 of 12 replies. Model latency per
answer: 1.3 to 6.6 s once warm. Conclusion: **prompt v1 with `qwen2.5:1.5b` is not fit for
unrestricted use**, which is consistent with the earlier employee-prompt evaluations. Nothing was
approved. The validation set is now revealed; a new unseen set is needed for any later independent
validation.

## 6. Regression and security coverage

| Gate | Result |
|---|---|
| Backend `ruff check`, `ruff format --check`, `mypy --strict` (98 files) | pass |
| Backend unit tests | **167 passed** (158 before; +9: workspace endpoint, knowledge-set drift, meaning checks) |
| Frontend ESLint (0 warnings), `tsc`, `vite build` | pass |
| Frontend unit tests | **116 passed** (169 before). Removed: IT guided-support content, drift-to-IT-policy, support summary and action-interception suites (ADR-029). Added: Overview (5), routing (2), reference application (15, replacing the assistant suites). Kept: credential withholding, plain-text rendering, history, reference IDs, single submit, all admin suites. |
| Browser E2E on this stack (guard-verified run) | **5 passed**: P1 entry and branding, P2 reference answer to Observability trace and safe unknown/malformed references, P3 credential withholding, AC-S1 (span tree and prompt version in Jaeger), AC-S8 ([output](browser-e2e/playwright-output.txt)) |
| Backend integration (46), backend E2E (7), remaining browser specs (J1 to J4, admin, runtime, traces, audit, UI quality, trace-store outage, handover) | **Not run.** They were updated for the new labels, routes and prompt key, and type-check. A full guarded verifier run was started with approval and then stopped at the project owner's request after step 5 began (steps 1 to 4, sync, lint, format and strict types, exited 0; [partial capture](verifier-interrupted-run/)). It does not count as a pass. |
| Secret scan | gitleaks is not installed on this workstation; no scanner ran. Credentials stay in git-ignored `demo-env.json` and were never printed. |

## 7. Limitations

1. The reference prompt and model are a research control; validation found wrong and one unsafe
   answer. No prompt or model is approved for unrestricted use.
2. Operational timings are automated; no human operator was observed. A customer pilot is needed
   to measure human task completion and effort.
3. The full guarded verifier has not completed on this branch (run stopped at the owner's request).
4. All disposable stacks, including the one used for this evidence and the interrupted verifier's,
   were removed with the owner's approval (containers, volumes, networks and run image tags only).
   The retained `aiops-hub` installation was not touched and still runs the previous (ResolveIT)
   build; showing this version there requires rebuilding it from this branch.
5. The trailing newline difference between seeded and UI-saved prompt versions shows as one
   removed blank line in comparisons. It is cosmetic.
6. Governance items are unchanged: OA1 to OA3 open, release hold (ADR-027), container advisories,
   disaster-recovery rehearsal and CSP correction deferred.
