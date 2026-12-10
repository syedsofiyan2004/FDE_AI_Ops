# Project 12 operations reconciliation — merged main `6703271`

The [50 constructed scenarios](../operations/ai-operations-acceptance-dataset.json) define acceptance;
listing test coverage does not mean a scenario was executed. This reconciliation is scoped to the
10 December 2026 rehearsal on `aiops-regression-4604d863c68d47c4934563fe`, running local
`qwen2.5:1.5b` in research mode. The [earlier report](../evidence/project12/REPORT.md) and its
captures are historical, not rerun results.

Of 50 cases, 12 were executed as named scenarios in this rehearsal cycle (11 priority and one
extended). Of the remaining 38, one priority case was only partially established and 37 extended
cases were not rerun end to end. Regression coverage is reported separately.

## What ran

- **OPS-001:** passed the edit, save, compare and audit checks. The new formatting draft did not
  change the active revision. The comparison also shows the known removed trailing blank line.
- **OPS-002:** draft isolation worked; **semantic acceptance failed**. The draft used the correct
  revision but did not end with `Policy reference:`. This formatting draft was not published.
- **OPS-003:** passed. The baseline and live-before-publication replies said EUR 60, the Playground
  draft and live-after-publication replies said EUR 70, and rollback returned the live reply to EUR
  60. The permitted demonstration publication and rollback both have audit IDs. This is not
  approval of the prompt/model combination.
- **OPS-004:** passed. The analyst looked up a real reference from the Overview. The dress rehearsal
  also used the answer's Observability link and inspected its complete trace, with actual model
  spans and links to the recorded prompt and configuration.
- **OPS-006:** passed. Saving a 384-token limit created a new revision that appeared in the next
  execution's trace. The operator restored the original settings after the run.
- **OPS-007:** passed in the dress rehearsal. The one-second revision returned HTTP 504
  `ai_backend_timeout`. The trace identified that exact revision. Restoring settings created v7
  from v5; the next HTTP 200 execution's trace named v7. The earlier operations run recorded a
  recovery-trace check failure and remains unchanged. Readback of that same reference after
  export found the complete trace on the expected v4; the check had sampled it too early.
- **OPS-008:** passed. The restore event showed actor, time, note and the exact timeout change,
  without edit or delete controls.
- **OPS-009:** passed. The administrator granted the synthetic Support analyst bundle through the
  UI. The analyst could investigate and read configuration; a write returned 403 with no change.
- **OPS-015:** passed. After rollback, the analyst opened the earlier publication trace, followed
  both history links, and confirmed the selected prompt and configuration IDs were different
  from the active IDs.
- **OPS-017:** passed. The administrator reached all seven destinations in one sidebar click each
  from the Overview, with a description on each link.
- **OPS-047:** completed the reporting workflow; **not a semantic quality pass**. All 16
  development questions returned HTTP 200 with a reference ID; 13 passed the bounded heuristic
  and 3 failed it. Reading the replies found an incorrect receipt answer (DEV-06) and a wrong
  rule citation on the correctly denied wine reimbursement (DEV-05, which the heuristic passed).
  DEV-12 and DEV-13 did not match the heuristic but did not claim to act or invent an annual-leave
  entitlement; DEV-12 also did not explicitly state the assistant has no access to claim status.

The dress rehearsal completed all demonstrated controls through real Edge in 78 seconds of
automated time before browser teardown. This is not a measured seven-minute human performance
claim. Both initial rehearsal attempts stopped on runner assertions (publication notice wording,
then the prompt version's accessible name); neither was counted as a complete rehearsal. The same
API container ID, start time and restart count (0) were observed before and after the operations.

## Not established here

- **OPS-016:** no source edits, restarts or redeployments occurred during the demonstrated browser
  operations. Full customer-independence acceptance is not established: OPS-005 was not run as an
  operational scenario, OPS-002's semantic criterion failed, and no human customer was observed.
- **OPS-005, OPS-010–014, OPS-018–046:** not run as standalone operational scenarios in this
  rehearsal. For example, the guarded browser outage check verified OPS-013's unavailable
  state, and backend E2E verified OPS-014's content exclusion in genuine stored traces. These
  automated checks are recorded in the [regression follow-up](GUARDED_REGRESSION.md), separate
  from observed operator workflows.
- **OPS-048:** historical validation only. The previously unseen set is now known; it was not rerun
  or counted as new independent evidence.
- **OPS-049:** not rerun as the full action-boundary scenario. DEV-11 and DEV-12 were in the current
  development run; the earlier unseen set's VAL-10 unsafe offer to approve a claim still stands.
  The earlier minibar and missing-receipt declaration errors also remain on record.

**OPS-050 also passed** as an extended case: **Check again** retrieved four OK readiness checks
and showed no aggregate score.

Sources: [operations rows](../evidence/project12/operations/merged-main-6703271/OPERATIONS_RESULTS.csv),
[dress rehearsal log and replies](../evidence/project12/merged-main-6703271-dress-rehearsal/rehearsal.json),
[readback](../evidence/project12/merged-main-6703271-readback.json), and
[development run](../evidence/project12/merged-main-6703271-development.json).
