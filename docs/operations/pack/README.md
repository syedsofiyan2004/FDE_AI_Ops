# ResolveIT | Project 12 operations alignment pack

Created for the 10 December 2026 progress/demo preparation; final submission planned for Friday 11 December. Baseline main checked: ae17e8993b777d522592bd6f14ac93eae122bf68. The assignment is the source of truth; the IT assistant is a reference workload. No actual AI maintenance data supplied. The 14 cases are synthetic acceptance inputs with no measured results.

1. Extract locally, outside the tracked repo if possible; point the agent at these files. Copy approved documentation/fixtures into the repo only after review.
2. Read FDE_PROBLEM_FRAMING.md and AI_OPERATIONS_CASES.json; use IMPLEMENTATION_PROMPT.md in a fresh GPT-6.2 Sol High session (recommendation for cross-layer alignment, not benchmarked superiority).
3. If a previous agent task is still running, do not start competing changes to the same checkout. Use its completed commit as the new baseline after review.
4. Rehearse P0 cases first and follow DEMO_WALKTHROUGH.md. Fill the CSV only with observed results. No data ingestion or new backend is needed for this alignment.
5. Preserve original evaluations and data; no raw internal export, new model, unapproved prompt, fabricated dashboard or production handover. Model quality and release approvals remain separate gates.

Sources reopened: docs/REQUIREMENTS.md, docs/FDE_DEMO_RUNBOOK.md, docs/evidence/integrity-remediation/REPORT.md, frontend/src/features/admin/AdminWorkspace.tsx and api.ts at the checked commit. No live execution or repo modification was performed to create this pack. Scenario descriptions, proposed priorities, metric fields and presentation timings are author decisions for review.
