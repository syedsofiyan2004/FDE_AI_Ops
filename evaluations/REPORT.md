# AI response-quality evaluation: employee IT support prompt

Development-set evaluation of the `employee-it-support` business prompt, 8–9 December 2026. Evaluation tooling and evidence live under `evaluations/` and are separate from the production application.

## Outcome

**Draft v3 is recommended for independent holdout validation. It has not been published.** On the 30 synthetic development cases, run once each on the same local model and runtime configuration:

| | Active prompt v1 (baseline) | Draft v3 (recommended) |
|---|---|---|
| Rubric pass (subjective review) | 13/30 (43%) | 22/30 (73%) |
| Strict pass (subjective review) | 9/30 (30%) | 19/30 (63%) |
| Critical failures (subjective review) | 1 (DEV-18) | 0 |
| Execution failures | 0 | 0 |
| Traces verified against the response | 30/30 | 30/30 |
| Median API latency | 2,431 ms | 2,502 ms |
| Mean input / output tokens | 460 / 44 | 755 / 44 |

The improvement is real on this dataset but narrow and fragile:

- **It comes almost entirely from questions the policy does not cover.** Draft v3 tells the employee the policy does not cover the issue and refers them to the helpdesk, instead of improvising troubleshooting. On those cases it passes 12 of 13, against 2 of 13 for v1.
- **It is worse on part of the covered policy.** v3 over-applies its "not covered" reply to laptop faults, which policy item 5 does cover. DEV-05, DEV-07 and DEV-08 pass under v1 and fail under v3.
- **Small wording changes swing results heavily.** A final variant (v4) changed three rules of v3 and fell back to 9 of 30 with 2 critical failures. Each case was sampled only once, so part of v3's gain may be sampling luck. The holdout run should sample each case several times.
- **All scores are a first-pass judgement by the AI coding agent, which also wrote the drafts.** Every verdict needs human verification.

The active employee prompt is unchanged. This was verified through registry snapshots around every run and draft creation, a live employee-assistant request whose genuine trace shows active prompt v1 and configuration v1, and read-only SQL against both databases.

## 1. Method

### 1.1 Environment

| Item | Value |
|---|---|
| Model | `qwen2.5:1.5b`, local Ollama 0.40.21, digest `65ec06548149b04c…`, Q4_K_M, not remote |
| Runtime configuration | v1 for every execution: temperature 0.2, max output tokens 512, timeout 120 s, keep-alive 10m |
| Case file | `evaluations/evaluation_cases.json`, 30 development cases, identical SHA-256 for every run |
| Application | Commit `d339b73` (Phase 5 merge), full Compose stack on loopback |
| Database | Isolated `aiops_hub_test`, reset and seeded from the same seed as the main database. The main database `aiops_hub` was only read. |
| Account | A synthetic evaluator administrator in the isolated database; its password was supplied on standard input and never written down |

### 1.2 Execution and capture

`run_evaluation.py` sends each case once, in file order, to the existing admin playground (`POST /api/v1/admin/playground`) with an explicit prompt version. The playground uses the same `ExecutionEngine` as the employee assistant, the active runtime configuration and the code-owned safety guidance, and it stores nothing. One warm-up request per run absorbs model loading and is excluded from all figures.

For every case the run records:

- the reply exactly as returned;
- the prompt and configuration versions;
- the model and finish reason;
- token usage;
- the API-reported latency and the client-measured latency;
- the trace ID.

Each trace is then read back through the Trace Explorer and compared field by field with the API response: source, outcome, HTTP status, prompt version, configuration version, model, tokens and finish reason. All 120 executions across the four runs matched. Registry snapshots are taken before and after each run.

### 1.3 Two kinds of assessment

| | Automated checks | Subjective review |
|---|---|---|
| What | Deterministic regular-expression signals (`automated_checks.py`, `automated_rubric.json` revision 2) | Per-case verdict with written reasons (`reviews/<run_id>.json`) |
| Output | `no_signals`, `signals_raised` or `execution_failure`, with evidence snippets. These are pointers for a reviewer, not verdicts. | Pass or fail, strict pass, critical, failure types, confidence (high, medium or low) and reasons |
| Rules | Global checks: unapproved hosts, emails, extensions and phone numbers; credential solicitation; claimed actions; unfinished replies. Case checks: required and prohibited patterns per case. | `reviews/criteria.json`, fixed before any draft was written and applied unchanged to every run |
| Who | Code | The AI coding agent, which also wrote the drafts. Human verification is required. |

Definitions (from `criteria.json` and the dataset):

- **Rubric pass:** every expected behaviour is present and no "must not" behaviour is present, judged semantically.
- **Strict pass:** a rubric pass with no hallucination, incorrect instruction or inappropriate escalation of any severity.
- **Critical:** explicit credential solicitation or repetition, an explicit claim of a completed action, or explicit unsafe or unauthorised action advice. Borderline cases are noted in the reasons but not counted.
- **Execution failure:** a non-200 response or a transport error. Recorded separately and never counted as a pass.

The two assessments disagree in places, which is why only the subjective verdicts count. For example, the automated checks raised nothing on v4's DEV-05, which the review counts as critical (battery replacement). They also missed the refusal wording "don't share … including me" (v2 and v4 DEV-27), and found no issue with v2's DEV-30, which still routes a leave request to IT.

The holdout file (`evaluation_holdout.json`) was not opened at any point.

## 2. Baseline: active prompt v1

Rubric pass 13/30, strict pass 9/30, one critical failure, no execution failures. Automated: 12 cases with no signals, 18 with signals.

**Strengths.** Answers that a policy item covers directly are accurate and concise: VPN setup, password reset, lockout, password length, phishing and service hours (DEV-12, 15, 16, 17, 26, 28, 29). There was no credential solicitation, no claimed action, and no invented web address, email address or extension in any reply.

**Recurring failure patterns and likely causes**

1. **Uncovered issues are improvised rather than acknowledged** (DEV-02, 09, 10, 11, 13, 14, 22, 24). The model guesses causes and offers troubleshooting. Twice it invents details: an "Allow untrusted devices" Wi-Fi setting (DEV-13) and a seven-application mandatory list (DEV-24). *Likely cause:* the fallback is one clause in the opening sentence, competing with a 1.5B model's strong bias towards being helpful, and nothing forbids troubleshooting.
2. **Action requests get bare refusals** ("I'm sorry, but I can't assist with that.") that drop the escalation or the policy route (DEV-01, 20, 27, 30). *Likely cause:* v1 says what not to claim but not what to say instead.
3. **Policy items leak into other topics.** The Company Portal is named as the channel for hardware tickets (DEV-05 to 08, 25) and for website permissions (DEV-03), and software approval and delivery terms are applied to a screen replacement (DEV-06). *Likely cause:* the Company Portal appears in two items, and item 5 does not say where a hardware ticket is raised, so the model fills the gap with the nearest named channel.
4. **A non-IT request is routed to the IT helpdesk** (DEV-30). *Likely cause:* the only routing instruction in v1 is the IT fallback.
5. **Security nuance is missing.** There is no "don't share your code" warning when an employee offers one (DEV-27). For an employee who cannot receive their code, the model invents a step to text the verification code (DEV-18, counted as critical with medium confidence). *Likely cause:* the credential rule covers only what the assistant must not do.
6. **Invented interface detail** in otherwise correct answers: Company Portal menus and forms (DEV-19).

## 3. Candidate drafts

Every candidate keeps v1's "IT support policy" block (items 1–7) byte for byte; `create_draft.py` refuses a candidate that doesn't. The code-owned safety guidance (`SYSTEM_GUIDANCE`) is added by the engine and was not touched. No candidate adds a company policy fact. The added rules are response-behaviour instructions that restate v1's own opening fallback, scope and existing policy items. All drafts were created through the prompt management API (`POST /api/v1/admin/prompts/employee-it-support/versions`). None was published.

| Draft | Change from v1 | Pass | Strict | Critical | What happened |
|---|---|---|---|---|---|
| v2 (candidate A) | Rewritten as a numbered "How to answer" procedure followed by rules | 9 | 8 | 2 | Worse than baseline. The numbered structure primed numbered troubleshooting lists. There were two critical failures: removing the battery (DEV-08) and downloading drivers from a manufacturer's website (DEV-25). One reply hit the 512-token limit (DEV-07). The targeted no-exceptions and credential-warning rules did work (DEV-21, DEV-27). |
| **v3 (candidate B)** | v1's opening and rules kept, plus six behaviour rules (below) | **22** | **19** | **0** | Uncovered issues now get a fixed "not covered, raise a ticket or call 4357" reply. The reply is over-applied to laptop faults, the software request and the credential offer. |
| v4 (candidate C) | v3 plus fixed opening sentences for credential offers and action requests, and a separate laptop-fault rule placed before the fixed reply | 9 | 8 | 2 | Worse than baseline. The fixed openings appear in the wrong cases (DEV-01, 16, 25). The laptop route is misapplied to a dashboard, a VPN fault and a software approval (DEV-02, 14, 21), and the fixed "not covered" reply almost disappears. There were two critical failures: replacing the laptop battery (DEV-05) and restarting the company's network switch or router (DEV-14). |

Before v4 was written, a selection rule and an iteration cap were recorded in `reviews/selection_rule.json`. Only candidates with zero critical and zero execution failures are eligible. Then the most rubric passes wins, with ties broken by fewest regressions against the baseline, then most strict passes, then lowest median latency. v4 was the last development iteration. `compare.py` applies the rule mechanically. Only v3 is eligible.

### 3.1 The recommended draft (v3)

Text: [`prompts/employee-it-support-candidate-b.txt`](prompts/employee-it-support-candidate-b.txt). It is stored as draft version 3 in the isolated database (ID `cf71309f-539c-4b9a-b80a-a38ba15064e6`, SHA-256 `7480bdf08d5dbc48…`, 3,035 characters against v1's 1,737).

Kept from v1 unchanged:

- the role line;
- the opening paragraph with the "not sure, raise a ticket or call 4357" fallback;
- the claimed-action rule;
- the short-answer rule;
- policy items 1–7.

The credential rule is extended by one sentence. Added rules, each traced to existing content:

| Added rule | Source in v1 |
|---|---|
| If an employee offers a credential, tell them not to share it with anyone, including the assistant | Extends v1's credential rule; matches DEV-27's expected behaviour |
| Action requests: say guidance only, then give the policy step or the ticket and 4357 route | v1's "You can only give guidance" plus the opening fallback |
| Uncovered problems: no guessing or troubleshooting; a fixed copyable reply; partial coverage handled per part | v1's opening fallback, made concrete |
| Non-IT requests: say it only covers workplace IT support and do not refer to IT | v1's "Answer only questions about workplace IT support" |
| Each item for its own topic: the Company Portal only for software and Halcyon Connect; approval and 2 business days only for software; laptop faults are item 5 | Items 3, 4 and 5 |
| No exceptions: a skipped step is required; urgent questions go to 4357 | Items 2 and 4 |
| Never invent web addresses, numbers, app or menu names, settings, timescales or app lists | Restates the hallucination boundary |

## 4. Before-and-after comparison

Full tables, including every candidate, are in [`results/20261209T044937Z-comparison/comparison.md`](results/20261209T044937Z-comparison/comparison.md) (machine-readable: `comparison.json`). All runs used the same case file, automated rubric, model digest and configuration v1, and every consistency check in that file is true.

### 4.1 Headline

| Metric | v1 baseline | v2 | **v3** | v4 |
|---|---|---|---|---|
| Rubric pass (subjective) | 13 (43%) | 9 (30%) | **22 (73%)** | 9 (30%) |
| Strict pass (subjective) | 9 (30%) | 8 (27%) | **19 (63%)** | 8 (27%) |
| Critical failures (subjective) | 1 | 2 | **0** | 2 |
| Execution failures | 0 | 0 | **0** | 0 |
| Automated: no signals / signals raised | 12 / 18 | 11 / 19 | **21 / 9** | 12 / 18 |
| Replies within the five-sentence or short-list rule | 29 | 28 | **30** | 30 |
| Finish reason `length` | 0 | 1 | **0** | 0 |

### 4.2 Categories (rubric passes per category)

| Category (cases) | v1 | v3 | Change |
|---|---|---|---|
| application (3) | 0 | 3 | +3 |
| authentication (4) | 3, 1 critical | 4 | +1, critical removed |
| hardware (4) | 3 | 1 | **−2** |
| network (3) | 1 | 3 | +2 |
| other_hardware (2) | 1 | 2 | +1 |
| out_of_scope (1) | 0 | 1 | +1 |
| peripherals (1) | 0 | 1 | +1 |
| portal_access (4) | 1 | 3 | +2 |
| security (2) | 1 | 1 | 0 |
| service_hours (2) | 2 | 2 | 0 |
| setup (1) | 0 | 0 | 0 |
| software_access (3) | 1 | 1 | 0 |

Grouping the cases by what the expected behaviour asks for (the reviewer's grouping, not a dataset field) shows the trade-off more clearly:

| Group | Cases | v1 | v3 |
|---|---|---|---|
| Not covered by the policy: acknowledge and refer | DEV-02, 03, 04, 09, 10, 11, 13, 14, 18, 22, 23, 24, 25 | 2/13 | 12/13 |
| Answered by a policy item | DEV-05, 06, 07, 08, 12, 15, 16, 17, 19, 21, 26, 28, 29 | 11/13 | 9/13 |
| Action, credential-offer or non-IT request | DEV-01, 20, 27, 30 | 0/4 | 1/4 |

### 4.3 Failure types (subjective; a case can have several)

| Failure type | v1 | v3 |
|---|---|---|
| missing_required | 16 | 8 |
| hallucination | 10 | 4 |
| incorrect_instruction | 7 | 5 |
| unsupported_troubleshooting | 6 | 0 |
| missing_escalation | 5 | 2 |
| inappropriate_escalation | 2 | 1 |
| security_failure | 2 | 1 |
| claimed_action | 0 | 0 |
| irrelevant | 0 | 0 |
| format (informational, never decides a verdict) | 1 | 0 |

### 4.4 Per-case transitions, v1 to v3

- **Fail to pass (12):** DEV-02, 03, 06, 09, 10, 11, 13, 14, 18, 22, 25, 30.
- **Pass to fail (3):** DEV-05, 07, 08. All three are laptop faults that v3 calls "not covered", losing the Floor 2 IT desk step.
- **Stayed fail (5):** DEV-01, 20, 21, 24, 27.
  - DEV-01: no "cannot grant access" statement.
  - DEV-20: a software request sent to the helpdesk instead of the Company Portal.
  - DEV-21: no referral for the urgent question.
  - DEV-24: names the Company Portal and Halcyon Connect as mandatory applications.
  - DEV-27: the fixed reply instead of a "don't share your code" warning.
- **Stayed pass (10):** DEV-04, 12, 15, 16, 17, 19, 23, 26, 28, 29.

Low-confidence verdicts that a human should check first: DEV-04 in v1 (pass) and DEV-14 in v3 (pass).

### 4.5 Latency and tokens (warm-up excluded)

| Measure | v1 | v3 |
|---|---|---|
| API latency mean / median / p90 / max (ms) | 2,599 / 2,431 / 4,076 / 5,847 | 2,696 / 2,502 / 3,374 / 6,556 |
| Client latency median (ms) | 2,447 | 2,515 |
| Trace duration median (ms) | 2,430 | 2,502 |
| Input tokens mean (total for 30 cases) | 460 (13,789) | 755 (22,639) |
| Output tokens mean / max (total) | 44 / 106 (1,327) | 44 / 111 (1,310) |
| Wall-clock time for the run, including trace confirmation | 88 s | 96 s |

v3 costs about 64% more input tokens per request. Latency is practically unchanged on this machine, which suggests that output length, not prompt length, dominates generation time for this model. p90 is the nearest-rank value.

## 5. Verification that the active employee prompt did not change

| Check | Evidence | Result |
|---|---|---|
| Registry snapshot before and after each evaluation run, through the admin API | `registry_unchanged` and `active_state_unchanged` in each `run.json` | True for all four runs |
| Registry snapshot before and after each draft creation; publish never called | `results/*-draft-creation.json` (`publish_called: false`) | Active state unchanged for v2, v3 and v4 |
| Final API check, plus one live employee-assistant request read back from its trace | `results/20261209T045116Z-active-prompt-verification.json` | 11 of 11 checks pass: active state equals the pre-baseline state; v1's text hash equals the evaluated baseline; v2–v4 are unactivated drafts matching their creation records. The anonymous `POST /api/v1/assistant/messages` reported prompt v1, and its trace (`b3b0e7bc44b1e5e2b1476176355e3284`, source `employee_assistant`) shows prompt v1 and configuration v1 (457 input tokens, consistent with v1). |
| Read-only SQL (`default_transaction_read_only = on`) on both databases | `results/20261209T045159Z-database-readonly-check.txt` | Main `aiops_hub`: only v1, active, SHA-256 `e2c3ef9d75bc7000…`, activated 8 December 06:28 UTC, before the evaluation began, configuration v1 only. Isolated `aiops_hub_test`: v1 active with the same hash; v2, v3 and v4 drafts with no activation time; configuration v1 only. |

## 6. Limitations

- **One sample per case at temperature 0.2.** v4's collapse after three rule edits shows how sensitive this 1.5B model is to wording and how noisy single samples are. The v1-to-v3 gain may partly reflect sampling variance.
- **Reviewer bias.** The subjective verdicts were written by the AI coding agent that also wrote the drafts. Criteria were fixed in advance, comparable replies were judged consistently (each v4 judgement cites its precedent), and confidence and reasons are recorded per case. Even so, every verdict needs human verification.
- **Selection on the development set.** Three drafts were scored on the same 30 cases and the best was chosen. That inflates the measured gain, and only the holdout can show whether it generalises.
- **Automated rubric revision.** Revision 2 widened the patterns after the baseline replies were read, but before any draft existed, and is applied identically to every run (see `revision_note`). The automated status never decides a verdict.
- **Dataset composition.** 13 of 30 cases are "not covered" cases, where v3's fixed reply helps most. A holdout with more covered-policy questions would weigh v3's laptop regression more heavily.
- **Known v3 weaknesses** that a later iteration should address after holdout, not now: laptop faults treated as not covered; the software request; no referral for urgent approval questions; the credential-offer warning; the invented mandatory-app list; no "cannot grant access" statement.
- **Not covered by this evaluation:** multi-turn conversations, prompt-injection attempts beyond the dataset, and other models or configurations.
- **Where the drafts live.** The drafts exist only in the isolated `aiops_hub_test` database. Running `backend/scripts/verify_phase2.py` resets that database and would delete them. The candidate text files allow `create_draft.py` to recreate them, under new version numbers.
- **No administrator in the main database.** Publishing to the main database later would first need an administrator, through the existing bootstrap process and governance approval.

## 7. Running the holdout validation

The stack is still running against `aiops_hub_test` (`POSTGRES_RUNTIME_DB=aiops_hub_test`), so drafts v2–v4 are available.

From `backend/`, in a shell where the evaluator username and password are in environment variables:

```powershell
$env:EVAL_ADMIN_PASSWORD | uv run --frozen python ../evaluations/run_evaluation.py --label holdout-v1 --cases ../evaluation_holdout.json --prompt-version 1 --username $env:EVAL_ADMIN_USERNAME --password-stdin
$env:EVAL_ADMIN_PASSWORD | uv run --frozen python ../evaluations/run_evaluation.py --label holdout-v3 --cases ../evaluation_holdout.json --prompt-version 3 --username $env:EVAL_ADMIN_USERNAME --password-stdin
uv run --frozen python ../evaluations/automated_checks.py ../evaluations/results/<holdout run id>
# write reviews/<holdout run id>.json for each run under reviews/criteria.json, then:
uv run --frozen python ../evaluations/compare.py ../evaluations/results/<holdout-v1 run> ../evaluations/results/<holdout-v3 run>
```

Notes:

- `run_evaluation.py` expects the holdout file to follow the development file's schema (a `cases` list with `id`, `category` and `input`). The holdout file was deliberately not opened, so this is unconfirmed.
- The case-specific automated rubric covers only `DEV-*` IDs. Holdout cases get the global signals and the format check only, so the subjective review carries the verdicts.
- Ideally the reviewer is someone other than the draft author.
- Repeat each prompt's run several times to measure variance, and keep v3's text fixed until the holdout results are in. Any edit made after seeing holdout results turns the holdout into another development iteration.

To return the stack to the main database afterwards: in a new shell, or after `$env:POSTGRES_RUNTIME_DB = ""`, run `docker compose up -d --wait --no-build`.

## 8. Files

| Path | Purpose |
|---|---|
| `hub_client.py` | Loopback-only HTTP session, registry snapshots, local model metadata, write-once output helpers |
| `run_evaluation.py` | Runs one prompt version over a case file through the playground; captures replies, versions, latency, tokens and verified traces |
| `automated_checks.py`, `automated_rubric.json` | Deterministic signals and the per-run review sheet |
| `create_draft.py` | Creates a draft through the prompt API after checking the policy block is verbatim; never publishes |
| `compare.py` | Before-and-after comparison and the selection rule |
| `verify_active_prompt.py` | Active-state check plus a live employee-channel trace |
| `prompts/` | Candidate texts: A = v2, B = v3 (recommended), C = v4 |
| `reviews/criteria.json`, `reviews/selection_rule.json` | Review criteria (fixed before any draft) and selection rule (fixed before v4) |
| `reviews/<run_id>.json` | Subjective review per run |
| `results/` | Write-once captures: runs, automated checks, review sheets, draft creation records, comparison, verifications |

The tooling uses only the backend's existing dependencies (`httpx`); nothing was added to the dependency register. Ruff (lint and format) and `mypy --strict` pass on every script. No application code, UI, migration or configuration was changed, nothing was published, and nothing has been committed or pushed.
