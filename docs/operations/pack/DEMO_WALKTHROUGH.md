# Project 12 | Seven-minute operational demonstration

## Preflight
Use a verified isolated synthetic stack, not aiops_hub or aiops_hub_test. Confirm the latest actual source/build and effective database through operator preflight. Read docs/FDE_DEMO_RUNBOOK.md; reuse an existing approved demonstration stack if current and verified. If a new stack is needed and approved, from backend run `uv run --frozen python -m scripts.demo_environment`. Keep credentials private. Sign in to Admin Centre at the URL printed by the script; open reference assistant on the same verified deployment. Warm the model privately. Rehearse the exact AI question (typed input must actually invoke the model), draft and timeout drill; record working config and active prompt IDs. Do not test in actual customer mode with unapproved model, or bypass eligibility. Use the research/synthetic demonstration profile as documented. Check all links and screen sharing. Keep prior genuine captures available clearly labelled as prior evidence. Do not run destructive commands or show environment files.

| Time | Show | Say / evidence |
|---|---|---|
| 0:00–0:45 | Original Project 12 requirement | Customer operations should not depend on the FDE for routine prompt, trace and runtime work. IT support is just the reference application. Synthetic maintenance scenarios cover the required operations; actual maintenance volume is not known. |
| 0:45–1:15 | Architecture rationale | PostgreSQL for revision integrity; OpenTelemetry/Jaeger for genuine metadata; Ollama local experiments; existing React/FastAPI/Compose. |
| 1:15–1:45 | One rehearsed real AI request in Assistant | Copy genuine reference; distinguish guided response (no AI reference) from a real model execution. This is a controlled preview, not approved employee advice. |
| 1:45–2:45 | Admin Centre → Prompts → Copy to draft → Compare → Test in playground | OPS-001/002: append a harmless formatting instruction to a fresh draft. Show selected draft and active employee revision; show actual playground trace. Do not publish rejected candidates or claim improved quality. |
| 2:45–3:30 | Traces → reference lookup → exact histories | OPS-004: customer can investigate actual execution and identify recorded prompt/config UUIDs; show waterfall and safe metadata. |
| 3:30–5:50 | Configuration → controlled timeout → failed execution → trace → restore → new execution | OPS-007: record baseline; set timeout 1s only in verified disposable demo. If real timeout occurs, copy reference, inspect exact config, restore working values, verify new trace. If not, restore immediately and show labelled prior failure capture instead; mark live drill not demonstrated. Never claim a fabricated failure. |
| 5:50–6:20 | Audit history | OPS-008: show real restore actor/time/note and before/after. Explain distinct support and admin permissions. |
| 6:20–7:00 | Outcome and next gate | All three core operations demonstrated where live evidence succeeds. Existing test and evaluation history is evidence of engineering, not customer ROI. Deployment eligibility, approved guidance, security/DR/governance gates still required. |

## Progress update / opening statement
For Project 12 I have developed ResolveIT Admin Centre, a self-service portal that allows authorized customer IT teams to manage prompts, investigate OpenTelemetry traces and update runtime configurations without raising routine engineering requests. I used an IT assistant as the reference application, rather than treating IT ticket automation as the assignment itself. The core workflows have been implemented and tested, including versioning, draft evaluation, rollback, exact execution history and auditability. I am now aligning the demonstration with AI maintenance scenarios and measuring whether operators can complete those tasks independently. The current evidence is from a controlled local environment, not a production customer pilot.

## What to record
Fill OPERATIONS_RESULTS_TEMPLATE.csv with observed results only. Record each scenario's commit, environment, role, elapsed time, interactions, actual references, before/after IDs and intervention count. Distinguish operator time from automation speed. Mark unexecuted/not demonstrated cases as such. Do not invent traces, savings, outcome or aggregate dashboard numbers.

## Fallbacks
If the model is slow, shorten employee conversation, keep the admin flow central. If trace ingestion is delayed, refresh; never substitute a different reference. If live execution fails, show actual failure or prior labelled evidence. If a change drill cannot be completed, restore baseline settings and report the blocker. Do not publish an unapproved candidate. Keep original evaluation and retained databases intact.
