# ResolveIT FDE demonstration: readiness report

Date: 9 December 2026. Status: **ready for the demonstration readiness gate review; not
approved, not pushed, not handed over.** Decision record: ADR-028. Presenter steps:
[FDE_DEMO_RUNBOOK.md](../../FDE_DEMO_RUNBOOK.md).

## What changed

- **Rebrand only.** ResolveIT Assistant (employees) and ResolveIT Admin Centre (administrators).
  `employee_assistant`, prompt keys, database names, Compose projects, API paths and all
  retained evidence are unchanged.
- **Employee interface redesigned** from the two ITSM screenshots, used as visual reference only
  (no proprietary code; `itsm-chat.sppkg` was not opened): navy header, composer with Enter /
  Shift+Enter and counter, six issue cards, message hierarchy, loading bubble, collapsible
  technical details, contextual quick replies, "Browse all topics".
- **Guided help** (deterministic, client-side, no AI) for six scenarios, sourced from policy items
  1 to 7 and checked against `seed_data.py` by a drift test. Gaps are stated and handed over.
- **Honesty controls.** Guided and AI turns are labelled differently; fictional extensions and
  `.example` addresses are labelled and never linked; no message claims an action; a copyable
  support summary replaces ticket and reset pretence; credential and action requests are
  intercepted before any request (best effort).
- **Unchanged:** the shared `ExecutionEngine`, prompt lifecycle, local-model eligibility checks,
  runtime configuration, telemetry, audit, APIs, schema and dependencies. No dependency added.

## Verification (actual running build)

Environment: disposable project `aiops-regression-23fd5fac9bc8435dae464b2c`, own PostgreSQL and
Jaeger volumes, loopback ports only, run marker verified, synthetic accounts only, started with
`backend/scripts/demo_environment.py` (new). The retained stack (`aiops-hub-*`, `aiops_hub`,
`aiops_hub_test`, `pgdata`, `jaeger_badger`) was not touched and still serves the previous UI.
Model: local `qwen2.5:1.5b`, warmed first.

| Check | Result |
|---|---|
| `ruff check`, `ruff format --check`, `mypy --strict` (backend, 95 files) | pass |
| Backend unit tests | 158 passed |
| Frontend `eslint --max-warnings 0`, `tsc`, `vite build` | pass |
| Frontend unit tests | 169 passed (guided content, safety, summary, UI flows, drift) |
| Browser E2E on the real stack, full suite | **19 passed** (`e2e-full.txt`) |
| New journeys R1 to R6 | pass: branding and mobile; guided lockout with zero API calls; resolved flow and policy gap; credential and action interception with zero requests; real AI answer with genuine reference and unresolved summary; employee reference to Admin Centre trace, plus unknown and malformed references |
| Earlier journeys (AC-S1, AC-IAM/PRM, AC-CFG/PLY, AC-TRC, J1 to J4, UI-quality at 5 widths) | pass; J1 and UI-quality were updated for the intentional new contract (cards start guided help; heading "How can we help?") |
| Secret check | No demo password in code, docs or evidence (searched by value). gitleaks is not installed on this workstation, so no scanner was run. |

Screenshots (real Edge, 1280 and 390 px): `screenshots/` (welcome desktop and mobile, guided
question and answer, support summary, resolved, credential and action interception, loading, AI
answer, technical details, unresolved summary, admin sign-in, admin trace, unknown reference).
`regression/` holds artefacts written by the earlier suites during the same run.

## Limitations (please read)

1. **Nothing here approves an AI answer.** Prompt v1 and `qwen2.5:1.5b` are a synthetic research
   control. Candidate B stays rejected; no evaluation prompt was published; no customer model was
   enabled; retained evaluation evidence is untouched. AI answers are labelled and can be wrong.
2. **No integrations.** There is no ticketing, identity, directory or telephony. The assistant
   cannot raise a ticket, reset or unlock an account, or contact anyone, and says so.
3. **All support channels are fictional.** Extension 4357 and 4300, the helpdesk `.example`
   address and the "Company Portal" come from the demo policy and are labelled as fictional.
4. **Guided content lives in the frontend.** It must be re-reviewed when the policy changes; the
   drift test will fail first. Only six scenarios exist.
5. **Credential and action detection is a heuristic.** It will miss some inputs and may withhold
   some harmless ones. It is not a security boundary.
6. **AI answers are non-deterministic.** The R5 text differs on each run. The runbook uses
   structure-based expectations, and the E2E test asserts structure, not wording.
7. **Full disposable verifier run (approved by the project owner, 9 December 2026).**
   `scripts.verify_phase2 --run-disposable` ran on a second, separate disposable project
   (`aiops-regression-9089e5a586b345148e937ce8`) and all 32 captured steps exited 0. Captured
   output is in `verifier/` (never edited): backend unit 158, **integration 46**, **backend
   e2e 7**, frontend unit 169, frontend e2e 19, trace-store-unavailable 1, handover recovery and
   audit 1, handover port check, edge-unavailable contract, and the Python licence report.
   gitleaks is not installed on this workstation, so no secret scanner ran; I searched by value
   for the demo credentials instead. No dependency changed.
8. **Two disposable stacks are still present** (`aiops-regression-23fd5fac…` for rehearsal and
   `aiops-regression-9089e5a5…` left by the verifier). Removing either needs separate scoped
   approval. Credentials for the first sit in a git-ignored file. The main installation's web
   container was rebuilt on request (web only; API, databases and volumes untouched).
9. **Governance is unchanged:** outstanding approvals OA1 to OA3 remain open, the release hold
   stands, nothing was committed, pushed or deployed, and customer handover is still on hold.
