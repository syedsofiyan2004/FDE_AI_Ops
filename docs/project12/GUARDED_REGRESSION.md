# Project 12 guarded regression follow-up

Source: merged `main` `6703271d5e1ae4e7c812e46eae426d2a42fdfec8`, with test-only
corrections in the verifier checkout. The presentation image was built from unmodified merged
`main`. No application, model, migration or evaluation dataset changed.

The [historical interruption](../evidence/project12/verifier-interrupted-run/) is not a pass.
The [first new attempt](../evidence/project12/merged-main-6703271-regression/) stopped at
integration: 44 passed and two assertions still assumed the entire database contained just one
prompt. The [second attempt](../evidence/project12/merged-main-6703271-regression-rerun/)
got to 45 passed: the final runtime assertion still compared the winning version number to a
row containing both key and version.

The [next guarded run](../evidence/project12/merged-main-6703271-regression-final/) passed the
backend unit (167), live integration (46) and backend Compose E2E (7) suites, the frontend unit
suite (116), static checks and frontend build. The full-stack workload resolved eight genuine
executions, including one expected failure. The browser process timed out after the workstation
resumed, so its partial captures do not count as a browser pass.

The [browser continuation](../evidence/project12/merged-main-6703271-regression-browser/) reused
the passed backend gates and used a fresh guarded stack for the remaining checks. It recorded
13 passes and three failures in the 16-test standard browser suite. J1, J3 and J4 all failed
at the same navigation helper: a string arrow function returned `undefined` instead of the
section names. The test now reads the visible section names and still checks the exact order.
The [focused rerun](../evidence/project12/merged-main-6703271-regression-journeys-rerun/19-frontend-e2e.txt)
passed all three after that correction. A [Windows command failure](../evidence/project12/merged-main-6703271-regression-journeys/19-frontend-e2e.txt)
before the focused rerun did not execute those tests and is not counted.

The edge returned the expected safe 502 during the controlled API outage. The trace-store
outage test and synthetic handover recovery/audit test each passed. On the handover profile, only
the loopback web port was published, and customer execution without an approved model was
refused. The Python licence report command completed.

The fixes assert one active v1 per seeded prompt, verify that a concurrent publish changes only
the selected policy prompt, and compare the next live response with the winning prompt identity.
Browser assertions were updated to match the actual publication restriction and recovery
wording. The operational runner now waits for complete traces rather than counting a missing
or partially exported recovery trace as success or failure.

The verifier used its own PostgreSQL identity, marker, Compose project and Jaeger volume.
No volumes or historical evidence were removed. The local demonstration does not change the
production hold.

Final results across guarded captures: **167 backend unit, 46 backend integration, 7 backend
E2E, 116 frontend unit, and 18 browser tests passed** (13 standard in the continuation, three
corrected standard journeys on the focused rerun, one trace-store outage and one synthetic
handover). Static checks and frontend build passed. These are aggregate verified results
across runs, not a single uninterrupted all-green invocation.

## Final closeout run on current merged main

The approved [10 December closeout run](../evidence/project12/closeout-2026-12-10-full-01/)
completed in one uninterrupted invocation (exit 0) on
`18e9d8cb3f394ff2c17571920b386af88465635b`, in fresh and independently verified disposable storage.
Static checks and build passed; 167 backend unit, 46 integration, 7 backend E2E,
116 frontend unit and 18 browser tests passed (16 standard, one trace-store outage, one
synthetic handover). The safe edge 502, customer-mode model denial, loopback-only handover
and Python licence inventory checks completed in that run. It does not replace earlier
captures or establish repeatability on a used database. The separate
[wrong-target refusal](../evidence/project12/closeout-2026-12-10-wrong-target/wrong-target-refused.txt)
also passed; see the [closeout checks](CLOSEOUT_CHECKS.md#regression-status).
