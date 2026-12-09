# Project 12: scope and requirements mapping

Each clause of the assignment, mapped to the capability, requirement IDs
([REQUIREMENTS.md](../REQUIREMENTS.md)), implementation and the evidence that it works.
Evidence paths are relative to `docs/evidence/project12/` unless stated.

| Assignment clause | Capability | Requirements | Implementation | Evidence |
|---|---|---|---|---|
| "A UI where the customer's IT team…" | AI Operations Hub workspace, Overview, task-language navigation, role-scoped data | FR-WSP-01 to 03, FR-IAM-01 to 08 | `AdminWorkspace.tsx`, `OverviewPage.tsx`, `GET /api/v1/admin/workspace` | OPS-017, OPS-009; screenshots `after/`; unit `AdminWorkspace.test.tsx`, `OverviewPage.test.tsx`; browser P1 |
| "…manages prompts…" | Immutable versions, copy to draft, compare, Playground test, publish and rollback with note and stale-check, audit | FR-PRM-01 to 09, FR-ENG-09 | `PromptsPage.tsx`, `PlaygroundPage.tsx`, prompt services (unchanged) | OPS-001, OPS-002, OPS-003 (TE 1.1 verified 60 → 70 → 60) |
| "…views OpenTelemetry traces…" | Reference ID lookup, filters, failure explanation, waterfall, exact revision links, no message content | FR-TRC-01 to 10, NFR-OBS-03 | `TracesPage.tsx`, `TraceDetailPage.tsx`, `trace_query` (unchanged) | OPS-004, OPS-007, OPS-015; browser P2, AC-S1 |
| "…updates configs…" | Versioned runtime settings applied on the next execution, review before save, restore, model eligibility | FR-CFG-01 to 07 | `ConfigurationPage.tsx`, `runtime_config` (unchanged) | OPS-006, OPS-007; container start time unchanged |
| "…without filing a ticket." | Every operation through the UI by an authorised role; no source edits, restart or redeployment | AC-P12 | All of the above | OPERATIONS_RESULTS.csv (developer interventions 0, restarts 0) |
| "…deployments that scale, not permanent consulting dependencies." | Change history, permissions, runbook, reproducible disposable stacks, honest limits | FR-AUD-01 to 05, FR-IAM | `AuditPage.tsx`, `AccountsPage.tsx`, `scripts/demo_environment.py`, RUNBOOK | OPS-008, OPS-009; READINESS_AND_LIMITATIONS.md |
| Reference application that shows changes in AI behaviour | Policy Assistant on knowledge set TE 1.0, shared engine, reference IDs | FR-AST-01 to 08, FR-AST-14 | `AssistantPage.tsx`, `business-policy-assistant` seed, `docs/reference-application/` | reference-validation (dev 16, unseen 12); browser P2, P3 |

## Brief requirements and where they are met

| Brief item | Where |
|---|---|
| Inspect and recover the interrupted state | REPORT.md section 1; commit `5c5a4e1` |
| Rebrand; admin workspace as the entry point | FR-WSP-01; ADR-029 |
| Remove IT help-desk features; preserve history | ADR-029; `employee-it-support`, `evaluations/` and prior evidence untouched |
| Preserve the engineering foundation | No schema, migration, dependency or telemetry change; shared `ExecutionEngine` unchanged |
| About 50 operational acceptance cases, priority vs regression | `docs/operations/ai-operations-acceptance-dataset.json` (50 cases, 12 priority, constructed, not tickets) |
| Reference knowledge set with development and unseen validation scenarios | `docs/reference-application/` |
| Improve the customer administration experience | FR-WSP-02, FR-WSP-03; screenshots before/after |
| Validate customer independence on a disposable stack | REPORT.md section 4 |
| Semantic usefulness separate from HTTP success | REPORT.md sections 4 and 5 |
| Final FDE delivery documents | This folder and `docs/evidence/project12/` |
