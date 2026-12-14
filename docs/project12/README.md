# Project 12 final submission: AI Operations Hub

Self-Serve Customer Admin Portal · FDE submission due **11 December 2026**.
The owner reported a successful live presentation on 10 December. This is a demonstrated
local, synthetic POC, not a customer pilot, deployment approval or production release.

## Submission contents

- **Source:** [merged submission baseline `18e9d8c`](https://github.com/syedsofiyan2004/FDE_AI_Ops/tree/18e9d8cb3f394ff2c17571920b386af88465635b);
  [presentation build `6703271`](https://github.com/syedsofiyan2004/FDE_AI_Ops/tree/6703271d5e1ae4e7c812e46eae426d2a42fdfec8).
  Local entry points: [frontend](../../frontend/src/), [backend](../../backend/app/) and
  [Compose](../../docker-compose.yml). See the [engineering handover](ENGINEERING_HANDOVER.md)
  for exact build and runtime identity. The closeout adds documentation and evidence on a
  separate submission branch; it does not change application sources.
- **POC scope:** [problem and boundaries](PROBLEM_FRAMING.md), [assignment mapping](REQUIREMENTS_MAPPING.md),
  [formal requirements](../REQUIREMENTS.md) and [scope decision ADR-029](../DECISIONS.md#adr-029-project-12-scope-correction-ai-operations-hub-and-a-policy-reference-application).
- **Architecture and operation:** [architecture](../ARCHITECTURE.md), [operating runbook](../RUNBOOK.md),
  [demonstration steps](DEMO_SCRIPT.md) and [local presenter handoff](PRESENTATION_HANDOFF.md).
- **Validation:** [operational reconciliation](OPERATIONS_RECONCILIATION.md),
  [uninterrupted closeout regression capture](../evidence/project12/closeout-2026-12-10-full-01/),
  [prior guarded attempts](GUARDED_REGRESSION.md), [closeout checks](CLOSEOUT_CHECKS.md),
  and the [historical delivery report](../evidence/project12/REPORT.md).
- **Dataset:** [50 constructed operational scenarios](../operations/ai-operations-acceptance-dataset.json)
  (12 priority, 38 extended), [original operations pack](../operations/pack/),
  [reference policy and evaluation sets](../reference-application/) and [executed operational rows](../evidence/project12/operations/merged-main-6703271/OPERATIONS_RESULTS.csv).
- **Demonstration screenshots:** [Overview](../evidence/project12/merged-main-6703271-dress-rehearsal/01-overview.png),
  [prompt comparison](../evidence/project12/merged-main-6703271-dress-rehearsal/03-compare.png),
  [genuine trace](../evidence/project12/merged-main-6703271-dress-rehearsal/08-genuine-trace.png),
  [timeout trace](../evidence/project12/merged-main-6703271-dress-rehearsal/10-real-timeout-trace.png)
  and [restore audit](../evidence/project12/merged-main-6703271-dress-rehearsal/12-restore-audit.png).
  These are from the engineering dress rehearsal, not the live presentation.
- **Risks and limitations:** [readiness assessment](READINESS_AND_LIMITATIONS.md),
  [independent review](../reviews/2026-12-09-independent-release-review.md) and
  [finding dispositions and check limits](CLOSEOUT_CHECKS.md).
- **Bedrock enhancement:** [opt-in synthetic trial](BEDROCK_TRIAL.md) and its
  [approval and validation gate](BEDROCK_GATE.md). The demonstrated submission remains Ollama-only.

## Success criteria and evidence

1. **Manage prompts without changing code:** save, compare and test a draft in isolation;
   publish a synthetic policy change and roll it back with audit. The rehearsal returned
   EUR 60 live, EUR 70 in the draft, EUR 70 after publication and EUR 60 after rollback
   ([OPS-001–003](OPERATIONS_RECONCILIATION.md#what-ran)). The separate formatting draft
   failed its semantic criterion and was not published.
2. **Investigate a genuine OpenTelemetry trace:** open an execution by its reference ID,
   inspect the waterfall and follow the exact prompt and configuration revisions. The
   recorded one-second timeout is an actual 504, not fabricated telemetry
   ([OPS-004, OPS-007 and OPS-015](OPERATIONS_RECONCILIATION.md#what-ran)).
3. **Update and restore runtime configuration without a restart:** the next execution
   used the saved revision; the timeout drill recovered on the restored working values,
   with its audit event and unchanged API lifecycle
   ([OPS-006–008](OPERATIONS_RECONCILIATION.md#what-ran)).

These are observed engineering outcomes on a bounded workflow. Human customer effort,
unrestricted answer quality and full operational acceptance were not established.
