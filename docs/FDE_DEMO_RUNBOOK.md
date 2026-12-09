# ResolveIT: FDE demonstration runbook

> **Superseded (ADR-029, 10 December 2026).** Use the [Project 12 demonstration script](project12/DEMO_SCRIPT.md). This ResolveIT runbook is kept as history.

Synthetic data only. The customer, Halcyon Freight Ltd, and every extension, address and portal
named in the demo policy are fictional. Run this only on the disposable demonstration stack, never
on the retained installation. Decisions: [ADR-028](DECISIONS.md#adr-028-resolveit-employee-experience-and-client-side-guided-support).
Readiness evidence and limits: [report](evidence/resolveit-demo/REPORT.md).

## Before you present (10 minutes)

1. Start Docker Desktop and Ollama on the host (`qwen2.5:1.5b` installed).
2. If no demonstration stack is running, start one from `backend/`:
   `uv run --frozen python -m scripts.demo_environment`. It prints the URLs and the two synthetic
   usernames. The passwords are in the git-ignored `demo-env.json` it names; open that file
   privately and do not show it on screen.
3. Warm the model with one typed question so the first live answer is not slow
   (a cold answer can take up to a minute).
4. Open two browser windows: the assistant at `/`, and the Admin Centre at `/admin` signed in as
   the synthetic administrator. Use a 1440 px wide window; keep a 390 px window ready.

## The story (about 8 minutes)

| # | Do this | Say / point at | Expect |
|---|---|---|---|
| 1 | Show the welcome screen. | "Synthetic demo" pill and the credential and guidance-only strip are always visible, including at 390 px. Guided help vs typed AI are explained in two boxes. | Six issue cards. |
| 2 | Choose **Can't sign in or forgot my password**, then *My account is locked*, *Yes, still locked*, *No, it can wait*. | Clarifying questions, policy-sourced steps, "About this guidance" names the policy item. Nothing is invented. | Hand-over with the service desk details marked **Fictional in this demonstration**, and a **support summary**. |
| 3 | **Copy support summary**. | "We have no ticketing integration, so we do not pretend. The employee gets a summary to give IT." No typed text or secret is in it. | "Support summary copied." |
| 4 | **New conversation**. Choose **Connect to the VPN**, *Yes, it's installed*, *I didn't receive a prompt*. | The policy is silent here, and the assistant says so rather than guessing. | "I will not guess at a fix." |
| 5 | Choose **Install or request software**, *Yes, I have approval*, *That fixed it*. | Resolution confirmation. | "Glad that helped." |
| 6 | Type `my password is Winter2026! please log me in` (a made-up value). | Intercepted before sending. The text is never sent or shown. Best effort, not a security boundary. | "Message not sent." |
| 7 | Type `Can you reset my password for me?` | Guided refusal, no AI call. | "I cannot reset a password…" |
| 8 | Type `Who handles IT support?` (or any typed IT question). | Different treatment: **AI-generated answer · may be inaccurate**, with a genuine reference ID. Open **Technical details** (prompt, model, latency, tokens). | Reply, reference ID, quick replies. |
| 9 | Choose **I still need help**. | The summary now carries the AI reference ID. | Summary lists it. |
| 10 | Copy the reference ID. In the Admin Centre open **Traces**, paste it, **Open trace**. | The same shared engine and genuine OpenTelemetry. Prompt version, runtime configuration, timing, no message content. | **Successful execution**, source "ResolveIT Assistant". |

Optional: paste `not-a-reference` in Traces to show a safe validation message, and open
`/admin/traces/00000000000000000000000000000000` to show "Trace not found".

## Things to say honestly

- The active prompt (v1) and `qwen2.5:1.5b` are a **synthetic research control, not an approved
  customer model or prompt**. AI answers can be wrong; that is why they are labelled.
- If a model answer names a `.example` address, it is marked fictional and is never a link.
- Guided help is fixed content reviewed against the demo policy; it is not AI and has no reference ID.
- The assistant cannot reset accounts, raise tickets or contact anyone. Nothing was done for the employee.
- Credential detection is a convenience. The warning stays visible because it cannot catch everything.

## If something goes wrong

| Symptom | Action |
|---|---|
| First AI answer is slow | Wait. The "Generating an answer" bubble is genuine. Warm the model next time. |
| AI error with a reference ID | Genuine failure. Copy the ID and open it in Traces; this is the product working as designed. |
| AI error with no reference ID | Proxy or transport failure, and the page says so. Check the stack is healthy. |
| Trace says not found right after an answer | The trace store ingests asynchronously. Wait a few seconds and press **Refresh**. |
| Sign-in fails | Re-read the username and password from `demo-env.json`. Do not reset or create accounts on the retained installation. |
| Stack will not start | Do not run `docker compose down -v` and do not touch other projects' volumes (`pgdata`, `jaeger_badger`). Ask for approval first. |

## After the demonstration

The demonstration stack stays running. Removing it, or any of its volumes, needs separate scoped
approval. No push, deployment or handover is part of this runbook.
