# Demonstration: diagnose a timeout and verify recovery

> **Note (ADR-029, 10 December 2026).** Section names changed: Prompts is now Prompt Management, Configuration is Runtime Configuration, Traces is Observability, Audit history is Change History, User access is Access Management, and the employee assistant is the reference application at `/reference`. Routes and behaviour are unchanged.

Run this in a dedicated local test installation with synthetic data. Use one Administrator
and one Auditor. The Administrator performs the recovery; the Auditor independently reviews
the recorded change. Do not induce a timeout on the customer’s working installation.

1. In **Configuration**, note the active working version. Edit the configuration, keeping the
   installed local model. Set **Request timeout** to `1` second and **Maximum output tokens** to
   `1024`, and save with the note `Synthetic recovery drill: set a one-second model timeout.`
2. In **ResolveIT Assistant**, type (do not use a guided issue card, which makes no model call) a request for a detailed step-by-step guide for troubleshooting VPN
   sign-in on a fictional work laptop. On the reference CPU the model call times out. Copy the
   actual reference ID from the error. A fast workstation might answer in time; in that case
   retry with a longer synthetic task or report that the timeout did not occur. Never stand
   in a canned error or trace.
3. In **Traces**, paste the reference ID. Confirm **Failed execution**, HTTP `504`,
   `ai_backend_timeout`, and the one-second timeout. The waterfall identifies the model call;
   the **Versions used** card shows the exact configuration revision.
4. Follow **Open configuration history**, select the last working version, and **Restore
   settings**. Use the note `Synthetic recovery drill: restore the last working settings.`
   Even if the drill is interrupted, restore working settings before leaving the environment.
5. In a new assistant conversation, ask where you can get IT help in one sentence. Open the
   new reference ID in **Traces**. Confirm that the real request succeeded with HTTP `200`
   and that its configuration version is the newly created restored revision.
6. Sign in as the Auditor. Open **Audit history**, filter by the Administrator’s username
   and the local dates of the drill, then select **Configuration restored**. Expand the
   matching event. Check the actor, note, original and restored timeout values, and the
   configuration history link. The Auditor does not have trace access. The Administrator
   can follow **Open request trace** for the separate restore request (HTTP `201`): it is
   not the employee’s successful execution.

The connected Playwright test `frontend/e2e/audit.spec.ts` performs this sequence against
the customer handover profile, through the sole published web port. The local verifier
automatically provisions disposable browser accounts, exercises the flow, and records the
actual request IDs, screenshots and audit records. From `backend/`:

```sh
uv run --frozen python -m scripts.verify_phase2 --run-disposable --evidence-dir ../docs/evidence/example-new-run
```

See the [delivery report](evidence/phase5/REPORT.md) for the recorded run and the
[operating runbook](RUNBOOK.md) for normal day-to-day use.
