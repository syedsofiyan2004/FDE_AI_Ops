# Project 12: seven-minute customer administration demonstration

Synthetic data only. Run on a verified disposable stack, never on the retained installation.

## Before you present (10 minutes)

1. Docker Desktop and Ollama running on the host, `qwen2.5:1.5b` installed.
2. Reuse the verified presentation stack if it is already running. Otherwise, from `backend/`
   in a clean checkout of the merged baseline in the [engineering handover](ENGINEERING_HANDOVER.md), run `uv sync --frozen`,
   then `uv run --frozen --no-sync python -m scripts.demo_environment` after obtaining approval
   for synthetic account provisioning. This creates a new local project with run-owned storage
   and loopback ports. Do not rebuild or use the retained installation. The launcher prints the
   workspace and reference URLs and synthetic usernames. Open the git-ignored `demo-env.json`
   privately for the passwords; never put it on screen or copy it into evidence.
3. Sign in as the synthetic administrator. A draft must be published by someone other than
   its author (ADR-031), so prepare a second reviewer: use an existing Prompt manager account, or
   in Access Management give the synthetic analyst **Prompt manager**. Sign the reviewer in
   privately in a separate browser profile.
4. Warm the model: ask one question in the reference application (the first answer can take up
   to a minute).
5. Check the Overview: readiness all OK, the reference prompt's active version is v1, and note the
   active configuration version and values. The recorded presenter stack has v7 active after
   restoration; a fresh stack starts at v1.
6. Two windows at 1440 px: the workspace (administrator) and the reference application.

## Script

| Time | Show | Say |
|---|---|---|
| 0:00 to 0:40 | Overview | "Project 12: the customer's IT team manages prompts, investigates OpenTelemetry traces and changes runtime settings without filing a ticket. This Overview shows live readiness, the instructions the application runs and its active settings. There are no invented dashboard numbers. Every operation is in the sidebar, described in task language." |
| 0:40 to 1:20 | Reference application: ask **How much can I spend on meals on a full travel day?** | "This small policy assistant is the reference application. It answers from a versioned travel and expense policy through the same engine the workspace manages. The expected answer is 60. The support reference is under Technical details." |
| 1:20 to 2:40 | Prompt Management → select v1 → **Copy to draft** → change `up to 60` to `up to 70` and `up to 30` to `up to 35` in rule TE-06 and change the knowledge-set label to TE 1.1 → note → **Save draft** → **Compare with active** → **Test in Playground** with the same question → **New conversation** in the reference application and ask again before publishing | "Finance raised the allowance. The saved draft can be tested without publishing it. Expect 70 in the draft test and 60 in the live test." |
| 2:40 to 3:20 | Only if the draft answered 70 and the live answer stayed 60: point to **Needs a second reviewer** on the administrator's draft → in the reviewer's window open the draft → **Publish version** (note, confirm) → **New conversation** and ask the same question in the reference application | "The author cannot publish their own change; a second person reviews and publishes it. The next request uses the published version without a restart. Check that the answer is 70." |
| 3:20 to 4:10 | Open **Technical details** on the answer → **Investigate in Observability** (or paste the reference ID on the Overview) → **Open prompt history** | "The reference ID opens the genuine OpenTelemetry trace: timings, the model call and the exact prompt and configuration revisions used, by version and ID. No message text is recorded." |
| 4:10 to 5:40 | Runtime Configuration → **Edit settings** → timeout 1 s → note → save → ask **Explain every hotel, meal and taxi rule in detail, step by step.** → open the error's reference in **Technical details** → **Restore settings** on the previous version → ask again | "If the model exceeds the configured timeout, the trace links the exact faulty revision. Restoring creates a new runtime revision with the working settings. The published policy stays the same." |
| 5:40 to 6:20 | Change History → filter **Configuration restored** → **View details** | "Who changed what, when and why: actor, time, note and before/after values. It is read-only. An analyst can investigate but cannot change settings; the server enforces that." |
| 6:20 to 7:00 | Roll the prompt back to v1 with a note and verify the reference application returns 60 in a **New conversation**; return to Overview | "All three mandatory operations were done live by an authorised customer role, without source changes, restarts or developer help. Limits: this is a local preview; validation found wrong answers from this small model, so no prompt or model is approved for unrestricted use, and security, recovery and governance sign-offs remain before any production handover." |

## If something goes wrong

| Symptom | Action |
|---|---|
| Answer is slow | Wait; the loading message is genuine. Warm the model before presenting. |
| Trace "not found" right after an answer | Trace storage is asynchronous. Wait a few seconds and press Refresh. |
| The 1 s timeout does not fail | Restore the working settings immediately and say the drill did not reproduce; show the captured failure in `docs/evidence/project12/operations/run-01/screens/ops-007-*` labelled as prior evidence. Never claim a failure that did not happen. |
| The draft answer does not say 70 | Do not publish it. Say that the lifecycle worked but the model did not follow the change; label any prior result as prior evidence. |
| Sign-in fails | Re-read `demo-env.json`. Do not reset accounts or touch the retained installation. |

After the demonstration, verify that prompt v1 and the original working settings are active;
restoring settings creates a new revision. The stack stays running. Removing it or its volumes
needs separate approval.

## Knowledge Base demonstration

Synthetic documents only, on a fresh verified disposable stack. The recorded run is in
[`docs/evidence/knowledge-rag/2026-12-14-demo-workflow/`](../evidence/knowledge-rag/2026-12-14-demo-workflow/);
the same steps are automated by `frontend/e2e/tools/knowledge-demo.ts`.

**Before you present.** From `backend/`:

1. `uv run --frozen --no-sync python -m scripts.demo_environment` (add the Bedrock options below
   only for a trial stack). Note the URLs.
2. `uv run --frozen --no-sync python -m scripts.demo_accounts --credentials <demo-env.json> prompt_manager support_analyst auditor`.
   Passwords are in the git-ignored `demo-accounts.json` beside `demo-env.json`; never show either file.
3. Prepare the baseline: as the administrator create the `business-policies` knowledge base,
   upload the eight current documents from `docs/reference-application/knowledge-corpus/`
   (not the 2024 edition), create revision 1, submit it; as the Prompt manager approve and publish it.
   As the administrator save a new `business-policy-assistant` version bound to `business-policies`
   (strategy `retrieval`, button **Use grounded instructions**); the Prompt manager publishes it.
   `knowledge-demo.ts` performs exactly this baseline through the API.
4. Warm the model with one question in the Policy Assistant.

| Step | Who | Show | Expect |
|---|---|---|---|
| 1 | Anyone | Policy Assistant: **What is the meal allowance for a full travel day?** | 60, with the TE-06 source; Technical details show knowledge revision 1 |
| 2 | Administrator | Knowledge Base → Business policies → **Upload document**: `travel-expense-policy-2027.md` saved as `travel-expense-policy`, effective 2027-01-01 | "Adds version 2"; Ready, sections and extracted text visible |
| 3 | Administrator | **New revision** → **Create draft** → Document `travel-expense-policy`, Version 2 → **Use this version** → **Submit for review** | "Needs an independent reviewer"; no Approve or Publish control for the uploader |
| 4 | Administrator | **Test in Playground** → same question | 70, with grounding, sources and similarity; reference ID |
| 5 | Anyone | Policy Assistant, **New conversation**, same question | Still 60 |
| 6 | Prompt manager | Revision 2 → **Approve** (paste the Playground reference) → **Publish revision** | "Revision 2 is now published." |
| 7 | Anyone | Policy Assistant, same question | 70 with the TE-06 source, version 2, effective 2027-01-01 |
| 8 | Support analyst | **Investigate in Observability** | Knowledge revision 2, retrieved sections with similarity, citation and grounding results, timings, tokens |
| 9 | Administrator | Revision 1 → **Restore** | Warns that newer versions exist; "Revision 1 has been restored." |
| 10 | Anyone | Policy Assistant, same question | 60 again |
| 11 | Administrator | Prompt Management | The active prompt version and text did not change |
| 12 | Auditor; Support analyst; no-role account | Change History; the knowledge base; `/admin` | Every knowledge action recorded; read-only view; "No access assigned" |

**Prompt behaviour without document changes.** Save a new bound prompt version that adds one
formatting rule; its author is refused publication; the Prompt manager publishes; the answer
changes format while the knowledge revision stays the same; roll back in one step.

**Bedrock trial.** Launch with `--bedrock-trial`, `--approve-target` for each approved target,
`--knowledge-base business-policies`, `--knowledge-target` for each target allowed to receive
excerpts and `--approval-reference "<reference of the recorded approvals>"`. In Runtime
Configuration choose Amazon Bedrock and a model; the dialog states which knowledge bases it may
receive. Ask the same question, open the trace (provider Amazon Bedrock, local embeddings), then
restore the Ollama revision. Never use a reference you have not been given.

| Symptom | Action |
|---|---|
| `knowledge_index_incomplete` | A document is still being embedded; wait until every version is Ready. |
| `knowledge_egress_not_permitted` | The Bedrock target is not allowed to receive this knowledge base; select Ollama or another allowed target. |
| `knowledge_context_too_large` | Full context does not fit; use retrieval or raise the context limits deliberately. |
| An answer is withheld | Grounding found unsupported or unsafe content; show the related sections and the Playground detail. |
