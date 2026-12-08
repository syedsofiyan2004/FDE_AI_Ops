# Phase 4 implementation report: Trace Explorer

**8 December 2026 · Tasks 4.1–4.3.** Baseline: merged Phase 3 `main` at `a881459`.
**AC-TRC passed on the real local stack. All 23 verifier steps passed, and no Phase 1–3 check regressed.**
Phase 4 is ready for its gate review. `ai_disclosure: required`. Technical verification does not
grant governance approval or authorize Phase 5.

## Acceptance evidence (AC-TRC)

Every trace below is a genuine Jaeger 2.23.0 result produced by real requests to the local stack
(PostgreSQL 18.7, Ollama with `qwen2.5:1.5b`, the rebuilt API and nginx containers). No span,
trace or statistic was fabricated.

- **Reference ID to root cause.** In the browser, an employee asked a question while the
  configuration timeout was lowered to 1 second (configuration v4), producing a genuine model
  timeout ([assistant error](capture/ac-trc-employee-error.png)). A Support analyst pasted the
  reference ID `649df821d7e03462a6a8ae703fae1e10` into **Traces**. The [trace page](capture/ac-trc-failed-trace.png)
  shows:
  - **What happened:** "Model call failed. The local model did not answer within the configured
    request timeout. The configured timeout was 1 s."
  - **Bottleneck:** model generation took 94% of the trace.
  - **Waterfall:** the failed operations are marked in red.
  - **Model call selected:** `ai_backend_timeout` and its allow-listed metadata.
  - **Versions:** the exact prompt (`employee-it-support` v1, with its version ID) and
    configuration v4 (timeout 1 s, 1,024 output tokens).

  The [stored API response](capture/ac-trc-failed-trace.json) has outcome `failed`, HTTP 504,
  10 operations, `complete: true`, and no marker text or content attributes.
- **Prompt and configuration history.** "Open configuration history" opened
  [configuration v4](capture/ac-trc-configuration-history.png), showing the 1 s timeout and its
  change note. From the [successful trace](capture/ac-trc-successful-trace.png), "Open prompt
  history" opened the exact prompt version. The browser test checks both links.
- **Latency and generation.** The successful trace names its bottleneck ("Most time was spent
  in model generation") and reports Ollama's measured token counts and durations. Values that
  Jaeger did not record show as "Not reported".
- **Filters.** A search for failures in the last 15 minutes [listed only failed executions](capture/ac-trc-search-failed.png):
  the employee timeout and the workload's failed playground run, with `outcome=failed` kept in
  the URL ([API result](capture/ac-trc-search-failed.json)). The playground source filter
  [listed only playground runs](capture/ac-trc-search-playground.png), including the
  `prompt_version_not_found` failure. The live integration test checks that searches by
  outcome, source, prompt version, configuration version and minimum and maximum latency return
  exactly the expected traces.
- **Employee and playground executions** carry distinct source badges in results and on trace
  pages, taken from the recorded `aiops.channel`.
- **Unavailable Jaeger.** With the API pointed at a closed local port, the explorer showed
  ["Trace data is unavailable because the trace store cannot be reached. No trace data is shown."](capture/ac-trc-trace-store-unavailable.png)
  with a reference ID and "Try again". It showed no table, no empty state and no data. Trace
  pages showed "Trace unavailable". The employee assistant kept answering
  ([run](capture/21-frontend-e2e-trace-store-unavailable.txt)).
- **Authorization.** A Support analyst can read traces. An Auditor (no `traces:read`) gets 403,
  and an unauthenticated caller gets 401 on both endpoints. Out-of-range queries are rejected
  with 422 before Jaeger is called.

![Failed execution explained from its reference ID](capture/ac-trc-failed-trace.png)

![Failed executions filtered in the Trace Explorer](capture/ac-trc-search-failed.png)

### Synthetic demonstration workload

[`scripts/demo_workload.py`](capture/18-demo-workload.txt) sent one synthetic question per
scenario through nginx. It then read every execution back through the Trace Explorer, waiting
for each trace to be complete and checking its source and outcome:

| Scenario | Source | Outcome | Duration | Reference ID |
|---|---|---|---|---|
| Portal access | Employee assistant | Succeeded | 3.73 s | `f346994b157af979c3d0aba869d5d1c7` |
| Application issue | Employee assistant | Succeeded | 4.13 s | `a06c2bfd809c14ee42a7235e6bb41b20` |
| Laptop troubleshooting | Employee assistant | Succeeded | 4.71 s | `fc6bf8e603ece789d6abeac5da17b423` |
| Network connectivity | Employee assistant | Succeeded | 5.26 s | `9b50ce435e27275491836ecd21477ead` |
| Authentication | Employee assistant | Succeeded | 4.49 s | `e4305ea5919c2c35a65543485739be44` |
| Software request | Employee assistant | Succeeded | 11.65 s | `d223ab74c877af7969caf379706fec0a` |
| Playground test | Admin playground | Succeeded | 1.96 s | `d9dd73165de82c38422a31a5adef007a` |
| Playground, missing version | Admin playground | Failed, `prompt_version_not_found` | 3 ms | `b4195e45d967cbe10cce9539d60bb2a8` |

The questions are invented and contain no real employee or ticket data. The administrator
password reaches the script on standard input, never as an argument.

### Edge states

| State | Behaviour | Verified by |
|---|---|---|
| Unknown or expired trace | 404 `trace_not_found`: it may still be arriving or be older than the 7-day retention; "Try again" | Live integration, unit, Vitest |
| Delayed export | A trace less than two minutes old with missing spans is "still arriving" and offers "Refresh trace". The workload and browser test wait for `complete` | Unit, Vitest; live waits |
| Partial trace | Missing parents, no root, cycles or more than 1,000 spans give "This trace is incomplete"; orphans stay visible | Unit, Vitest |
| Empty results | "No executions match these filters." (a Jaeger 404 counts as no results) | Live contract, Vitest |
| Jaeger unreachable | 503 `trace_store_unavailable`; UI shows the unavailable state with no data | Live integration, browser |
| Jaeger contract break | 502 `trace_store_invalid_response`, without the upstream body | Unit |

A partial trace cannot be produced from genuine spans on demand without fabricating telemetry,
so partial and still-arriving states are verified with unit tests that use the verified
Jaeger response shape.

## What changed

- **Verified Jaeger contract (4.1).** The search parameters were confirmed against
  `query_parser.go` and live calls. They are the camelCase `query.*` names, with a
  required service and time window, search depth up to 10,000, Go durations and JSON
  attributes. The contract is recorded in ADR-006 and
  [ARCHITECTURE.md section 7.7](../../ARCHITECTURE.md#77-jaeger-api-v3-contract-used-by-trace-investigation-p4),
  and pinned by live contract tests. Risk B8 is resolved.
- **`trace_query` module (4.1, 4.2).**
  - A Jaeger client with Pydantic contract models, a 32 MiB response cap and safe errors.
  - Analysis that builds the span tree, self times, root cause, bottleneck, completeness and
    an attribute allowlist.
  - A service that applies the bounds (7-day window, 1-hour default, 50 results, 200 traces
    examined, 1,000 spans) and re-checks every filter.
  - `GET /api/v1/admin/traces` and `GET /api/v1/admin/traces/{trace_id}`, guarded by
    `traces:read`.
  - The query URL must be on an allow-listed local host. The client ignores proxy settings and
    is not instrumented.
- **Trace Explorer UI (4.3).**
  - Reference ID lookup, and filters kept in the URL.
  - A results table with source and outcome badges.
  - A trace page with a "what happened" summary, versions used, a waterfall with a keyboard
    selectable span list, safe metadata and measured timings.
  - Explicit not-found, partial and unavailable states.
  - Playground results link to their trace, and prompt and configuration pages honour
    `?version=`.
  - Built with the existing shadcn/ui components and Tailwind, under the existing strict CSP
    (no inline styles).
- **Decisions.** ADR-024 records the bounds, the allowlist, the read-only authorization (reads
  are not audited) and the cut of the "open in Jaeger" link (FR-TRC-06, Could). The Jaeger UI
  has no authentication and shows unfiltered attributes, so a link would bypass both the
  permission check and the allowlist. FR-TRC-02 and FR-TRC-05 were widened, and FR-TRC-07 to
  FR-TRC-10 were added, to match the Phase 4 brief.
- **Verifier.** New steps run the demonstration workload and the trace browser test, then point
  the API at an unreachable trace store, run the unavailable browser test, and restore the stack.
  No dependency was added or changed; the [licence inventory](capture/22-python-licences.txt) is
  identical to Phase 3's.

## Verification

The verifier used the Phase 2 isolation workflow: browser and integration mutations ran
against `aiops_hub_test`, so the ordinary database kept its prompt and configuration history.

- Frozen install, Ruff lint and format, and strict mypy passed
  ([sync](capture/01-backend-sync.txt), [lint](capture/02-backend-lint.txt),
  [format](capture/03-backend-format.txt), [types](capture/04-backend-types.txt)).
- [Backend unit](capture/05-backend-unit.txt): 138 passed (84 in Phase 3). The new tests cover
  contract parsing, client errors without upstream content, the tree and timing analysis,
  allowlisting of unsafe names and values, edge states, filters, bounds and the HTTP envelopes.
- [Real-service integration](capture/12-backend-integration.txt): 42 passed (39 in Phase 3),
  none skipped. The new tests are the live Jaeger contract, four genuine executions explained
  and searched, and an unreachable trace store.
- [Migration cycle](capture/13-browser-database-clean-migration.txt) completed without drift.
- Frontend install, lint, type-check and build passed
  ([install](capture/06-frontend-install.txt), [lint](capture/07-frontend-lint.txt),
  [types](capture/08-frontend-types.txt), [build](capture/10-frontend-build.txt)).
  [Frontend unit](capture/09-frontend-unit.txt): 23 passed (14 in Phase 3). npm still reports
  the workstation's existing `devdir` warning.
- [Stack end-to-end](capture/17-backend-e2e.txt): 5 passed, including the genuine assistant
  trace and the checks that markers reach no response, log or stored trace.
- [Playwright](capture/19-frontend-e2e.txt): 5 passed in Edge. AC-IAM, AC-PRM, AC-S1, AC-S8,
  AC-CFG and AC-PLY still pass, and AC-TRC is new.
  [Unavailable run](capture/21-frontend-e2e-trace-store-unavailable.txt): 1 passed.
- The verifier [restored the application stack](capture/23-compose-restore-application.txt). A
  readiness request through nginx then reported `ready`, with the database, Ollama, model and
  active prompt all `ok`.
- After capture, no stored trace response contained the browser marker or any content, SQL or
  full-URL attribute. No secret appeared in any captured output.

## Notes and limitations

- **"Jaeger stopped" was simulated.** AC-TRC says "with Jaeger stopped". The tests instead point
  the API's query address at a closed local port, which causes the same connection failure.
  Stopping the shared Jaeger container is outside the standing approval and would also
  interrupt span export for the rest of the run.
- **Some searches can miss matches.** Searches for successful executions or with a latency bound
  examine at most 200 traces. When more may match, the UI says "More executions may match".
- **The Jaeger UI is still published** on `127.0.0.1:16686` for operators. Not publishing it in
  a handover is the existing Phase 5 hardening item.
- **Weak test accounts during development.** One PowerShell 5.1 command produced two synthetic
  accounts with a predictable password in the disposable test database. They existed for under
  a minute, were never used, and were removed by the migration round trip. The verifier's
  accounts use Python's `secrets` module.

## Outstanding at the gate

- Governance approvals OA1 to OA6 remain outstanding, including formal acceptance of the ADRs
  still marked Proposed and of the new ADR-024.
- The owner deferred the `.cursorignore` fix. The file is untracked and was left untouched.
- No separate secret scan was run, at the owner's direction.
- Phase 4 is on the local branch `feature/phase-4-trace-explorer`, uncommitted and not pushed.
  Phase 5 was not started.
