# Project 12: seven-minute customer administration demonstration

Synthetic data only. Run on a verified disposable stack, never on the retained installation.

## Before you present (10 minutes)

1. Docker Desktop and Ollama running on the host, `qwen2.5:1.5b` installed.
2. To present on the main installation (`http://127.0.0.1:8080`), it must first be rebuilt from
   this branch (`docker compose up --build -d`); until then it serves the earlier ResolveIT build.
   Rebuilding seeds the new `business-policy-assistant` prompt into the retained database
   (insert-only) and switches the reference application to it. Otherwise start a disposable stack from `backend/` (standing approval covers
   `docker compose up` and migrations on a new local container database):
   `uv run --frozen python -m scripts.demo_environment`. It prints the workspace URL, the
   reference application URL and two synthetic usernames. Open the git-ignored `demo-env.json`
   privately for the passwords; never show it.
3. Sign in as the synthetic administrator. In Access Management, give the synthetic analyst
   **Support analyst** if it has no access yet.
4. Warm the model: ask one question in the reference application (the first answer can take up
   to a minute).
5. Check the Overview: readiness all OK, the reference prompt's active version is v1, and note the
   active configuration version.
6. Two windows at 1440 px: the workspace (administrator) and the reference application.

## Script

| Time | Show | Say |
|---|---|---|
| 0:00 to 0:40 | Overview | "Project 12: the customer's IT team manages prompts, investigates OpenTelemetry traces and changes runtime settings without filing a ticket. This Overview shows live readiness, the instructions the application runs and its active settings. There are no invented dashboard numbers. Every operation is in the sidebar, described in task language." |
| 0:40 to 1:20 | Reference application: ask **How much can I spend on meals on a full travel day?** | "This small policy assistant is the reference application. It answers from a versioned travel and expense policy through the same engine the workspace manages. Note the answer, 60, and its reference ID." |
| 1:20 to 2:40 | Prompt Management → select v1 → **Copy to draft** → change `up to 60` to `up to 70` and `up to 30` to `up to 35` in rule TE-06 → note → **Save draft** → **Compare with active** → **Test in Playground** with the same question | "Finance raised the allowance. No code change: a new immutable draft, compared line by line, then tested in the Playground. The draft answers 70. The live application still answers 60, because nothing is published." |
| 2:40 to 3:20 | **Publish version** (note, confirm) → ask the same question in the reference application | "Publishing needs a note and checks nobody else published first. The very next request uses the new version, with no restart. Answer: 70." |
| 3:20 to 4:10 | Click **Investigate in Observability** on the answer (or paste the ID on the Overview) → trace → **Open prompt history** | "The reference ID opens the genuine OpenTelemetry trace: timings, the model call and the exact prompt and configuration revisions used, by version and ID. No message text is recorded." |
| 4:10 to 5:40 | Runtime Configuration → **Edit settings** → timeout 1 s → note → save → ask any question → error with reference ID → open it → **Restore settings** on the previous version → ask again | "Someone sets the timeout too low. The application fails, and the failure has a reference ID. The trace says the model did not answer within the configured timeout and links the exact faulty revision. Restoring creates a new version with the working values; the next answer succeeds, again with no restart." |
| 5:40 to 6:20 | Change History → filter **Configuration restored** → **View details** | "Who changed what, when and why: actor, time, note and before/after values. It is read-only. An analyst can investigate but cannot change settings; the server enforces that." |
| 6:20 to 7:00 | Roll the prompt back to v1 (optional), Overview | "All three mandatory operations were done live by an authorised customer role, without source changes, restarts or developer help. Limits: this is a local preview; validation found wrong answers from this small model, so no prompt or model is approved for unrestricted use, and security, recovery and governance sign-offs remain before any production handover." |

## If something goes wrong

| Symptom | Action |
|---|---|
| Answer is slow | Wait; the loading message is genuine. Warm the model before presenting. |
| Trace "not found" right after an answer | Trace storage is asynchronous. Wait a few seconds and press Refresh. |
| The 1 s timeout does not fail | Restore the working settings immediately and say the drill did not reproduce; show the captured failure in `docs/evidence/project12/operations/run-01/screens/ops-007-*` labelled as prior evidence. Never claim a failure that did not happen. |
| The draft answer does not say 70 | Say so: the lifecycle worked and the model did not follow the change. That is why changes are tested before publishing. |
| Sign-in fails | Re-read `demo-env.json`. Do not reset accounts or touch the retained installation. |

After the demonstration the stack stays running. Removing it or its volumes needs separate approval.
