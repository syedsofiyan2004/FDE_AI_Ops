# Project 12 presentation handoff

The presentation only is supported on this local disposable stack. Production release remains on
hold; see [limitations](READINESS_AND_LIMITATIONS.md) and [operational results](OPERATIONS_RECONCILIATION.md).

1. Keep Docker Desktop and host Ollama running. The demonstration build is merged `main`
   `6703271d5e1ae4e7c812e46eae426d2a42fdfec8`, running as
   `aiops-regression-4604d863c68d47c4934563fe`.
2. Open the [workspace](http://127.0.0.1:63518/admin) and the [reference application](http://127.0.0.1:63518/reference)
   in separate windows. Do not use the retained stack on port 8080.
3. Before sharing your screen, sign in with the synthetic administrator. Both synthetic accounts
   are in this git-ignored file, accessible to the current Windows account, local Administrators
   and SYSTEM. The analyst already has the Support analyst bundle.

   `D:\Admin_Centre_Project12_Demo\backend\.pytest_cache\aiops-regression-4604d863c68d47c4934563fe\demo-env.json`

4. Confirm the Overview reports four OK readiness checks and active prompt v1. The rehearsed
   baseline configuration is v7, restored from the working settings; leave the model unchanged.
   Warm the model with the meal question, then follow the [seven-minute script](DEMO_SCRIPT.md).
   Publish only if the draft and active answers match the expected values. Restore runtime
   settings after the timeout drill and roll the prompt back to v1 at the end.
5. If the stack was stopped, first check whether Docker Desktop plus Ollama bring it back. If it is
   unavailable, use the [disposable launcher instructions](DEMO_SCRIPT.md#before-you-present-10-minutes)
   and use the new printed URLs and credential file. On Windows, check that a newly generated
   credential file does not inherit broad read access before keeping it for presentation.

The machine-local URLs above identify this run only. The [dress rehearsal capture](../evidence/project12/merged-main-6703271-dress-rehearsal/rehearsal.json)
records the live references, audit IDs and actual model replies. The workflow worked for this
specific change; the model still produced policy errors in [development scenarios](OPERATIONS_RECONCILIATION.md#what-ran).
