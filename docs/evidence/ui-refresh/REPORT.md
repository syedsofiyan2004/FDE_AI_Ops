# UI/UX refinement: delivery report (FDE Project 12)

Date: 9 December 2026. Branch `feature/fde-ui-refresh`, created from `1cc4581`. Nothing is committed,
pushed or merged. `ai_disclosure: required`. This is a technical completion gate for a local,
synthetic-data MVP. It is not a production certification, and it does not approve any prompt or model
for employee use ([ADR-026](../../DECISIONS.md#adr-026-customer-ui-refinement)).

## Outcome

- **P0 is done** and **P1 is done except the optional Overview** (see "Scope decisions"). **P2 was not
  attempted.**
- The change touches only the React/TypeScript/Vite/shadcn frontend, plus docs. No backend, migration,
  infrastructure, nginx, `package.json` or lockfile change; no new dependency; no existing test or spec was
  modified.
- All gates pass on the final code (table below). The browser suites ran against real PostgreSQL, Ollama
  and Jaeger with nothing stubbed.
- Real-browser verification found and fixed two layout defects that the original screenshots and unit tests
  could not show (see "Defects found").

## What changed

| Area | Result |
|---|---|
| Theme and motion | One blue theme for the assistant and the admin (the assistant was neutral black). Semantic success/warning/danger/info tokens. System fonts only. 150 ms CSS transitions; `prefers-reduced-motion` removes them. Every control has a focus ring. |
| Shared shell | Navigation grouped Manage / Investigate / Govern, with a line indicator on the current item. Role and account always visible. Breadcrumb. Per-section tab titles. Skip link. Direct links to forbidden sections show "Access not available" and load nothing. A 401 mid-session returns to sign-in with "Your session has ended". Narrow screens get a modal drawer (inert page behind it, Tab wraps, Escape closes, focus returns). |
| Employee assistant | Welcome and four starter questions (they only fill the box; never send). Reference ID beside a **Copy** button for answers and for errors; an error with no ID says so. Prompt/model/latency/tokens folded into "Technical details". Plain statement that it gives guidance only and cannot act. Length-limit warning. |
| Prompts | Version rail shows status, note and date; selected vs active is explicit ("Employees receive v1"). **Compare with active** highlights changed lines. **Test in playground** carries the prompt and version across. Publish/rollback dialog names the version it replaces, requires a note, and repeats that nothing is approved for unrestricted use. |
| Playground | Setup and reply side by side. Shows the real active configuration before a run (needs `config:read`). Preselects from a link; an unknown prompt or version is reported, never replaced. Truncated reply is distinguished from an execution failure. A finished run is not overwritten by a later selection. |
| Configuration | Selected vs active comparison table ("Differs" is text as well as tint). Edit shows exact before→after values before saving. Restore shows the difference and the new revision number. A stale edit (409) offers **Reload history**. Link to configuration audit events. |
| Traces | Reference-ID lookup first. Time range, outcome and source inline; the rest under "More filters", with every applied value shown as a chip. Results above the fold. **Back to results** restores the last search. |
| Trace detail | Failure explanation as a callout. Copyable reference ID. Waterfall bars use the recorded offsets and durations, with arrow-key row navigation and a sticky inspector. |
| Audit | Master/detail layout. Changed fields are listed in words and tinted; every value is kept. Filters live in the address, so Configuration can link in. |
| User access | Effective permissions per account, a resulting-permissions preview before saving, a self-edit warning, and a note that accounts are created from the command line. |

### Before and after

"Before" was captured first, on the untouched UI. "After" is the final build. Both come from a freshly
seeded disposable stack with the same seed (configuration v1–v3, a draft v2, an employee success, a
playground run, a one-second-timeout drill and its restoration). Trace IDs differ because they are genuine.

| Screen (1440 px) | Before | After |
|---|---|---|
| Employee, answer | <img src="screenshots/before/1440/02-assistant-reply.png" width="380"> | <img src="screenshots/after/1440/02-assistant-reply.png" width="380"> |
| Employee, failed request | <img src="screenshots/before/1440/25-assistant-error.png" width="380"> | <img src="screenshots/after/1440/25-assistant-error.png" width="380"> |
| Prompts, draft selected | <img src="screenshots/before/1440/06-prompt-draft-selected.png" width="380"> | <img src="screenshots/after/1440/06-prompt-draft-selected.png" width="380"> |
| Playground, result | <img src="screenshots/before/1440/09-playground-result.png" width="380"> | <img src="screenshots/after/1440/09-playground-result.png" width="380"> |
| Configuration, older revision | <img src="screenshots/before/1440/11-configuration-historical-faulty.png" width="380"> | <img src="screenshots/after/1440/11-configuration-historical-faulty.png" width="380"> |
| Traces, failed filter | <img src="screenshots/before/1440/15-traces-failed-filter.png" width="380"> | <img src="screenshots/after/1440/15-traces-failed-filter.png" width="380"> |
| Trace detail, timeout | <img src="screenshots/before/1440/16-trace-failed.png" width="380"> | <img src="screenshots/after/1440/16-trace-failed.png" width="380"> |
| Audit, restore details | <img src="screenshots/before/1440/19-audit-restore-details.png" width="380"> | <img src="screenshots/after/1440/19-audit-restore-details.png" width="380"> |

| Screen (390 px) | Before | After |
|---|---|---|
| Employee, welcome | <img src="screenshots/before/390/01-assistant-welcome.png" width="200"> | <img src="screenshots/after/390/01-assistant-welcome.png" width="200"> |
| Traces, failed filter | <img src="screenshots/before/390/15-traces-failed-filter.png" width="200"> | <img src="screenshots/after/390/15-traces-failed-filter.png" width="200"> |
| Trace detail, timeout | <img src="screenshots/before/390/16-trace-failed.png" width="200"> | <img src="screenshots/after/390/16-trace-failed.png" width="200"> |
| Configuration, older revision | <img src="screenshots/before/390/11-configuration-historical-faulty.png" width="200"> | <img src="screenshots/after/390/11-configuration-historical-faulty.png" width="200"> |

All 25 screens at 1440 and 390 are in [`screenshots/before`](screenshots/before) and
[`screenshots/after`](screenshots/after), each with a `metrics.json`. The role landings
(`21`–`24`) show what each role sees. Eight key screens at 1280, 1024 and 768 are in
[`screenshots/after-verify`](screenshots/after-verify); its `metrics.json` covers all 24 screens at each of those widths.

Measured on those captures: **0 pixels of page-level horizontal overflow at 1440, 1280, 1024, 768 and 390 px**
(122 captures, 0 capture failures). Console messages are the same before and after: the expected 401 on the
sign-in page, the expected 504 on the failed request, and the dialog CSP message described below.

## Journeys J1 to J4

Each is a Playwright test in [`frontend/e2e/journeys.spec.ts`](../../../frontend/e2e/journeys.spec.ts)
that drives the real UI and API. Each reverses its own changes. Screenshots and the J1 measurement are in
[`journeys/`](journeys).

| | What the run established |
|---|---|
| **J1** employee → analyst | A starter question fills the box without sending; the employee sends it, copies the reference ID (clipboard verified). An account with no bundle is refused in the UI and by the API (403). The Support analyst filters, opens the row, follows **Open prompt history** and **Open configuration history** to the exact versions in the trace, uses browser Back, then **Back to results** restores outcome and time range. It never touched Jaeger or logs. Observed once: **6 analyst interactions** to reach the exact prompt version. The 0.7–0.9 s is automation speed, not human time; no reduction is claimed. |
| **J2** safe prompt lifecycle | A draft copied from the active version is compared (one added line shown), tested in the playground via **Test in playground**, and its genuine trace records that draft as an admin-playground execution. Employees still got the active version. Cancelling the publish dialog changed nothing. Publishing needed a note, took effect on the next employee request, and the audit record matched and linked back to the exact version. Rolled back with a note. |
| **J3** recovery | A one-second timeout was reviewed before saving. A real employee request failed with HTTP 504; the copied reference ID opened the failed trace ("configured timeout was 1 s"). The configuration link and comparison table led to the restore dialog (difference and new revision shown). The next request succeeded on the new revision. An Auditor saw before/after and the note, had no trace link, and got 403 for the employee trace; the administrator's link opened the separate restore request ("Successful request"). |
| **J4** governed changes | Five roles (no access, support analyst, prompt manager, auditor, administrator): navigation, hidden controls, direct-URL denial, and API status for each permission family (200/403) all matched. Writes the role lacks were refused by the server. Ending the session elsewhere sent the next request to sign-in with an explanation. The last administrator could not be removed (the server's own message is shown). |

Genuine trace IDs from the final screenshot stack (disposable, no longer relevant elsewhere): success
`2f77ffaaafb44934837f3a89b4b58196`, playground `bde0524a12eae26d17e2a852783e15df`, failed
(one-second timeout, HTTP 504) `ee4609c3bb025acc73aa19ff93caae92`, recovered
`71c08270508e9aeb19627166a1aefd17`.

## Tests and gates

Logs (same format as earlier phases) are in [`capture/`](capture). Baseline for comparison: the Phase 5
report (147 backend unit, 44 integration, 5 backend e2e, 26 frontend unit, 7 browser scenarios).

| Gate | Result | Log |
|---|---|---|
| `npm ci --dry-run`, lint, typecheck, production build | pass | 01, 02, 03, 05 |
| Frontend unit (Vitest) | **85 passed** in 14 files (26 existing, unchanged, plus 59 new) | 04 |
| Ruff, format, strict mypy | pass (89 files formatted, 88 sources) | 07, 08, 09 |
| Backend unit | 147 passed | 10 |
| Backend integration | 44 passed, none skipped, against a disposable PostgreSQL and Jaeger (see "Approvals and safety") | 13 |
| Backend e2e | 5 passed (read-only calls to the ordinary stack) | 14 |
| Browser: 5 existing scenarios + J1–J4 + 4 UI-quality checks, fresh database | **13 passed** | 21 |
| Browser: trace store unavailable | passed | 17 |
| Browser: handover profile (timeout, restore, audit) | passed | 19 |

Log **15** is the same browser suite on a long-lived disposable database and shows **12 of 13**. I kept it as
a record because the failure is real but is not a UI defect: the pre-existing `admin.spec` asserts
`getByText("Active: v1")`, a substring match; by then the draft it publishes had reached **v12**, so the
assertion passed against the stale "Active: v12" text and the next employee request correctly reported v12.
It cannot happen on the verifier's fresh database (draft numbers 2–5), and run 21 passes on one. The same
spec also hangs if the analyst already holds the bundle it tries to grant (its "Save access" button is
disabled when nothing changes; that logic is identical in the original UI). I did not edit that spec. Making it
`{ exact: true }` and idempotent would be a sensible follow-up.

The four UI-quality checks ([`ui-quality.spec.ts`](../../../frontend/e2e/ui-quality.spec.ts)) verify, in a real
browser: no horizontal page overflow on ten screens (including an older configuration revision) at five widths;
no request to any other origin; no CSP violation or script error on those screens; the mobile drawer; the skip
link; a visible focus indicator; and reduced motion (a 150 ms transition becomes under 1 ms).

## Defects found by running it

1. **Traces at 1024 px overflowed the page by 5 px** (Search and Reset buttons squeezed into one grid cell). Fixed.
2. **Configuration with an older revision selected overflowed by 126 px at 390 px** (the comparison table
   stretched an implicit single-column grid). Fixed on every two-pane page, and the layout check now covers
   that state; I confirmed it fails on the old build.
3. The mobile drawer let Tab escape to the browser chrome. It now wraps focus. Separately, I caught in review
   that focusing the menu button while the page was still `inert` would silently fail; focus now returns after
   the page becomes active again.
4. Error alerts clipped long messages to one line; they now wrap. Pages now have per-section tab titles.

## Existing issues found, not changed

- **CSP message when any dialog opens.** Radix's scroll lock injects an inline `<style>` that
  `style-src 'self'` blocks. It appears identically before and after, and dialogs still work (only the scroll lock
  is lost). The fix is to replace the dialog primitive (for example the native `<dialog>`), a separate decision
  (ADR-026). I did not weaken the CSP.
- **`verify_phase2.py` and the integration `seeded` fixture delete the prompt and configuration tables of
  `aiops_hub_test`,** which is where the rejected evaluation drafts v2–v4 live. I did not run either against it.
- The backend e2e tests are hard-wired to the ordinary stack's ports and compose project.
- `.cursorignore` is still empty and untracked; GitHub secret scanning is unverified; `gitleaks` is not
  installed. I ran a targeted scan instead: none of the 36 generated passwords appears in docs, source, e2e code
  or evidence, and no password/secret/token assignment appears in the new evidence text.

## Scope decisions (differences from `UI_SPEC.md`)

- **No Overview route.** It is optional; the existing acceptance tests fix the first visible section as the
  landing page, and there is no genuine aggregate data to show.
- **No Summary/Metadata tabs in the trace inspector.** The existing tests require a selected operation's
  recorded metadata to be visible by default, so both are shown together.
- **Labels the tests depend on are kept:** "Traces" (not "Trace explorer"), "Send" (not "Send question"),
  "Prompt version", "Run test", "Version N" button names, and so on.
- **No theme switch** (none existed). **No command menu or animated details** (P2).
- The concept images were layout targets only. No sample value from them is in the application.
- The employee starter questions are static text for the seeded policy topics. They are not read from the
  active prompt, so review them if the customer replaces the policy.
- On narrow screens, wide tables scroll inside their own labelled, keyboard-focusable region rather than
  turning into cards. After selecting an Audit row on a phone the table may scroll sideways to keep the button visible.

## Approvals and safety

- **Not done:** no commit, push, merge, migration, volume deletion, or change to `.env`, the ordinary
  database, or the evaluation evidence. The original `aiops-hub` stack is unchanged (same containers, same web
  image).
- **Disposable stacks.** To avoid the evaluation database I created four separately named Compose projects
  (`aiops-ui`, `-ui2`, `-ui3`, `-ui4`) with their own volumes and ports, plus image tags
  `aiops-hub-web:ui-before` and `:ui-after`. The standing approval covers `docker compose up` for this
  project's services; separately named projects are an extension of that, so I am flagging it. All four are
  **stopped, not deleted**. Removing their volumes needs your approval.
- Backend e2e ran three times against the ordinary stack: read-only, but it produced a few genuine assistant
  executions and traces there.
- Generated throwaway credentials and env files for the disposable stacks are in `%TEMP%\aiops-ui` (outside
  the repository, never printed). Delete that folder when the projects are removed.
- `FDE_UI_Reference_Pack/` is still untracked. Do not commit it to the public repository.

## Unresolved

1. The dialog CSP message above (pre-existing; needs a decision on the dialog primitive).
2. `admin.spec` data dependence (above).
3. The starter questions follow the seeded policy, not the live prompt.
4. A human-measured study of J1 time and clicks was not done; only the automated interaction count exists.
5. Governance items outside this gate remain open: OA1–OA6, secret scanning, licensing and vulnerability
   scans, disaster-recovery validation, and the missing `.cursorignore` content.

## Recommendation

Accept the UI at this gate. The functional claims are backed by genuine browser runs, and no limitation of the
assistant or of the evaluation evidence is hidden. Before any wider use: decide on the dialog primitive; make
`admin.spec` exact and idempotent; and treat the evaluation findings as unchanged, because nothing here
approves a prompt or model for real employees. Then, with your approval: remove the four disposable
projects, commit on this branch, and open a pull request for delivery-lead review.

## Reproduce

From `frontend/` with a disposable stack and its synthetic accounts: `npm run lint`, `npm run typecheck`,
`npm run test`, `npm run build`, `npm run e2e`. Screenshot tooling: `e2e/tools/ui-seed.ts` and
`e2e/tools/ui-capture.ts` (see their headers). Never point them at the ordinary database.
