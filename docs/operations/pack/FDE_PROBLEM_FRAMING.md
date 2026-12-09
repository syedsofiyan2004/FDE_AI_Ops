# Project 12 | Self-Serve Customer Admin Portal

## Original assignment (verbatim)
> A UI where the customer's IT team manages prompts, views OpenTelemetry traces and updates configs without filing a ticket.
> You build deployments that scale, not permanent consulting dependencies.

## Define the problem
After delivering an AI application, routine changes to business instructions, runtime settings and incident diagnosis can depend on the original engineering team. That is the dependency this project is designed to remove for supported operations. It is a hypothesis about customer operations, not a measured claim about a specific organization.

**Primary deliverable:** ResolveIT Admin Centre, a self-service AI operations workspace. **Reference application:** ResolveIT Assistant, an illustrative IT support assistant. Conventional IT support remains responsible for device/account issues that need actual intervention. The admin centre is for maintaining the AI application, not a replacement ticket queue.

## Discovery and evidence boundaries
- The assignment directly establishes the required capabilities. The existing implementation documents and tests establish what was built.
- Historical employee IT tickets can motivate the reference use case only. Do not use their count or escalations to infer FDE maintenance demand. This pack has not rechecked that raw spreadsheet.
- We have no verified historical AI maintenance request export. AI_OPERATIONS_CASES.json contains 14 newly authored synthetic maintenance scenarios, not historical customer records. No invented frequency, SLA, financial benefit or baseline.
- For real discovery, ask the customer application owner and engineering lead for approved, redacted maintenance requests (category, timestamp, handling minutes, handoffs, outcome, repeat occurrence); interview operators about skill, approval and workload; measure before/after with a pilot. Do not collect credentials, employee names or conversation contents.

## Stakeholders and responsibilities
| Persona | Need | Existing capability |
|---|---|---|
| Customer AI application owner / administrator | Own routine runtime changes and recovery | Administrator, config history/restore, audit |
| Prompt manager | Maintain business instructions and validate drafts | Prompts, Playground, publish/rollback with note and reviewed active ID |
| Support analyst | Diagnose failures without source code or raw logs | Trace lookup, filters, exact revision links, safe metadata |
| Auditor | Understand who changed what | Read-only audit and permitted history links |
| Employee | Receive IT guidance and a support reference where AI executed | Reference assistant, not the central FDE outcome |
| FDE | Deliver and hand over bounded operations | Runbook, deployment preflight, escalation for unsupported changes |

## Architecture rationale (existing stack)
PostgreSQL: relational identities, single-active revision constraint, atomic lifecycle/audit changes and history. FastAPI: shared validated API/engine and backend authorization. React + TypeScript/shadcn: connected operator workflows. OpenTelemetry: portable execution instrumentation; Jaeger: real local trace storage and query, not application logs. Ollama: controlled local inference; current model is research-only in this demonstration, not approved employee advice. Docker Compose: repeatable local deployment with isolated test storage. Local modular monolith minimizes infrastructure for this MVP; production scale is not benchmarked.

## Acceptance and value measurement
Mandatory: manage prompts, view genuine OpenTelemetry traces, update runtime configuration independently. Supporting: draft test, rollback, audit, permission boundaries and exact historical identities. Run the operational scenarios with a customer operator, record actual completion and elapsed time. Core target: all rehearsed P0 scenarios complete without developer intervention, source edits or redeployment. This is a proposed target, not achieved measurement. Count assisted cases as assisted, not self-service. Record failures and blocked cases separately. Compare paired baseline engineering handling time only when real baseline is available. Capture operator time, engineer time and maintenance overhead; do not equate API latency or automated click time with human effort. Avoid extrapolating from a small synthetic sample. Customer handover remains on hold pending security, recovery, governance and human policy/model acceptance.

## Existing evidence at baseline
- main ae17e8993b777d522592bd6f14ac93eae122bf68; PR #12.
- docs/REQUIREMENTS.md: FR-PRM, FR-CFG, FR-TRC, FR-IAM and AC-PRM/CFG/PLY/TRC/AUD/UX/RIT.
- docs/evidence/resolveit-demo/REPORT.md: 158 backend unit, 169 frontend unit, 46 integration, 7 backend E2E, 19 ordinary browser + 1 outage + 1 handover recovery = 401 passing recorded checks. Not independently rerun in this pack.
- docs/evidence/integrity-remediation/REPORT.md: six scoped fixes; retained evidence protected; customer mode blocks execution without approved model.
- evaluations/REPORT.md, HOLDOUT_REPORT.md, MODEL_COMPARISON.md: 300 historical experimental executions; no approved candidate; preserve untouched.
- docs/reviews/2026-12-09-independent-release-review.md: original release findings; remaining container advisory disposition, recovery rehearsal, governance, CSP/test repeatability require attention.
