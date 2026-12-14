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
