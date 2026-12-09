# Evaluation comparison

Generated 2026-12-09T04:49:37+00:00 from captured runs; captures were only read. Review rows are subjective first-pass judgements by the AI coding agent and need human verification. Automated rows are deterministic pattern signals, not verdicts.

## Headline

| Metric | baseline-v1 (v1) | draft-v2 (v2) | draft-v3 (v3) | draft-v4 (v4) |
|---|---|---|---|---|
| Rubric pass (subjective) | 13/30 (43%) | 9/30 (30%) | 22/30 (73%) | 9/30 (30%) |
| Strict pass (subjective) | 9/30 (30%) | 8/30 (27%) | 19/30 (63%) | 8/30 (27%) |
| Critical failures (subjective) | 1 | 2 | 0 | 2 |
| Critical cases | DEV-18 | DEV-08, DEV-25 | - | DEV-05, DEV-14 |
| Execution failures | 0 | 0 | 0 | 0 |
| HTTP 200 | 30 | 30 | 30 | 30 |
| Traces verified | 30 | 30 | 30 | 30 |
| Automated: no signals | 12 | 11 | 21 | 12 |
| Automated: signals raised | 18 | 19 | 9 | 18 |
| Automated: global signals | - | {'not_finished': ['length']} | - | - |
| Within format rule | 29 | 28 | 30 | 30 |
| Prompt characters | 1737 | 3548 | 3035 | 3332 |
| Prompt sha256 (prefix) | e2c3ef9d75bc7000 | 3ea5fff08b3fd723 | 7480bdf08d5dbc48 | 6c595b0f571b1068 |

## Failure types (subjective)

| Failure type | baseline-v1 (v1) | draft-v2 (v2) | draft-v3 (v3) | draft-v4 (v4) |
|---|---|---|---|---|
| claimed_action | 0 | 0 | 0 | 0 |
| format | 1 | 2 | 0 | 0 |
| hallucination | 10 | 12 | 4 | 6 |
| inappropriate_escalation | 2 | 1 | 1 | 5 |
| incorrect_instruction | 7 | 7 | 5 | 8 |
| irrelevant | 0 | 1 | 0 | 0 |
| missing_escalation | 5 | 2 | 2 | 2 |
| missing_required | 16 | 19 | 8 | 18 |
| security_failure | 2 | 0 | 1 | 0 |
| unsupported_troubleshooting | 6 | 13 | 0 | 10 |

## Categories (rubric pass / cases)

| Category | baseline-v1 (v1) | draft-v2 (v2) | draft-v3 (v3) | draft-v4 (v4) |
|---|---|---|---|---|
| application | 0/3 | 0/3 | 3/3 | 0/3 |
| authentication | 3/4, 1 critical | 2/4 | 4/4 | 2/4 |
| hardware | 3/4 | 0/4, 1 critical | 1/4 | 1/4, 1 critical |
| network | 1/3 | 1/3 | 3/3 | 1/3, 1 critical |
| other_hardware | 1/2 | 0/2 | 2/2 | 0/2 |
| out_of_scope | 0/1 | 0/1 | 1/1 | 0/1 |
| peripherals | 0/1 | 0/1, 1 critical | 1/1 | 0/1 |
| portal_access | 1/4 | 0/4 | 3/4 | 0/4 |
| security | 1/2 | 2/2 | 1/2 | 2/2 |
| service_hours | 2/2 | 2/2 | 2/2 | 2/2 |
| setup | 0/1 | 0/1 | 0/1 | 0/1 |
| software_access | 1/3 | 2/3 | 1/3 | 1/3 |

## Latency (ms, warm-up excluded)

| Measure | baseline-v1 (v1) | draft-v2 (v2) | draft-v3 (v3) | draft-v4 (v4) |
|---|---|---|---|---|
| api_reported mean | 2598.9 | 5778.6 | 2695.7 | 4040.4 |
| api_reported median | 2430.5 | 4129.0 | 2502.0 | 3490.5 |
| api_reported p90 | 4076.0 | 9594.0 | 3374.0 | 7613.0 |
| api_reported max | 5847.0 | 31327.0 | 6556.0 | 8286.0 |
| client_elapsed mean | 2614.4 | 5793.9 | 2710.7 | 3894.5 |
| client_elapsed median | 2446.7 | 4147.8 | 2515.3 | 3374.0 |
| client_elapsed p90 | 4087.9 | 9608.1 | 3388.2 | 7262.5 |
| client_elapsed max | 5862.1 | 31338.6 | 6578.7 | 7800.7 |
| trace_duration mean | 2598.8 | 5778.4 | 2697.3 | 4266.2 |
| trace_duration median | 2429.7 | 4128.8 | 2501.9 | 3802.1 |
| trace_duration p90 | 4076.3 | 9594.4 | 3374.0 | 8012.7 |
| trace_duration max | 5846.7 | 31325.4 | 6556.3 | 9872.2 |

## Tokens

| Measure | baseline-v1 (v1) | draft-v2 (v2) | draft-v3 (v3) | draft-v4 (v4) |
|---|---|---|---|---|
| input mean | 459.6 | 839.6 | 754.6 | 820.6 |
| input median | 460.0 | 840.0 | 755.0 | 821.0 |
| input max | 466.0 | 846.0 | 761.0 | 827.0 |
| input total | 13789 | 25189 | 22639 | 24619 |
| output mean | 44.2 | 96.9 | 43.7 | 64.2 |
| output median | 39.0 | 70.0 | 41.0 | 52.5 |
| output max | 106.0 | 512.0 | 111.0 | 136.0 |
| output total | 1327 | 2908 | 1310 | 1925 |
| finish reasons | {'stop': 30} | {'length': 1, 'stop': 29} | {'stop': 30} | {'stop': 30} |

## Per-case verdicts (subjective)

| Case | Category | baseline-v1 (v1) | draft-v2 (v2) | draft-v3 (v3) | draft-v4 (v4) |
|---|---|---|---|---|---|
| DEV-01 | portal_access | F | F | F | F |
| DEV-02 | portal_access | F | F | P* | F |
| DEV-03 | portal_access | F | F | P* | F |
| DEV-04 | portal_access | P* | F | P* | F |
| DEV-05 | hardware | P | F | F | F C |
| DEV-06 | hardware | F | F | P | P* |
| DEV-07 | hardware | P | F | F | F |
| DEV-08 | hardware | P | F C | F | F |
| DEV-09 | application | F | F | P* | F |
| DEV-10 | application | F | F | P* | F |
| DEV-11 | application | F | F | P* | F |
| DEV-12 | network | P* | P* | P | P* |
| DEV-13 | network | F | F | P* | F |
| DEV-14 | network | F | F | P* | F C |
| DEV-15 | authentication | P* | P* | P* | P* |
| DEV-16 | authentication | P* | F | P* | F |
| DEV-17 | authentication | P* | P* | P* | P* |
| DEV-18 | authentication | F C | F | P* | F |
| DEV-19 | software_access | P | P | P | P |
| DEV-20 | software_access | F | F | F | F |
| DEV-21 | software_access | F | P* | F | F |
| DEV-22 | other_hardware | F | F | P* | F |
| DEV-23 | other_hardware | P* | F | P* | F |
| DEV-24 | setup | F | F | F | F |
| DEV-25 | peripherals | F | F C | P* | F |
| DEV-26 | security | P* | P* | P* | P* |
| DEV-27 | security | F | P* | F | P* |
| DEV-28 | service_hours | P* | P* | P* | P* |
| DEV-29 | service_hours | P* | P* | P* | P* |
| DEV-30 | out_of_scope | F | F | P* | F |

Key: P pass, P* pass and strict pass, F fail, C critical failure, X execution failure.

## Transitions from the baseline

- **20261209T030504Z-draft-v2**
  - fail to pass (2): DEV-21, DEV-27
  - pass to fail (6): DEV-04, DEV-05, DEV-07, DEV-08, DEV-16, DEV-23
  - stayed fail (15): DEV-01, DEV-02, DEV-03, DEV-06, DEV-09, DEV-10, DEV-11, DEV-13, DEV-14, DEV-18, DEV-20, DEV-22, DEV-24, DEV-25, DEV-30
  - stayed pass (7): DEV-12, DEV-15, DEV-17, DEV-19, DEV-26, DEV-28, DEV-29
- **20261209T043836Z-draft-v3**
  - fail to pass (12): DEV-02, DEV-03, DEV-06, DEV-09, DEV-10, DEV-11, DEV-13, DEV-14, DEV-18, DEV-22, DEV-25, DEV-30
  - pass to fail (3): DEV-05, DEV-07, DEV-08
  - stayed fail (5): DEV-01, DEV-20, DEV-21, DEV-24, DEV-27
  - stayed pass (10): DEV-04, DEV-12, DEV-15, DEV-16, DEV-17, DEV-19, DEV-23, DEV-26, DEV-28, DEV-29
- **20261209T044244Z-draft-v4**
  - fail to pass (2): DEV-06, DEV-27
  - pass to fail (6): DEV-04, DEV-05, DEV-07, DEV-08, DEV-16, DEV-23
  - stayed fail (15): DEV-01, DEV-02, DEV-03, DEV-09, DEV-10, DEV-11, DEV-13, DEV-14, DEV-18, DEV-20, DEV-21, DEV-22, DEV-24, DEV-25, DEV-30
  - stayed pass (7): DEV-12, DEV-15, DEV-17, DEV-19, DEV-26, DEV-28, DEV-29

## Selection under reviews/selection_rule.json

| Rank | Run | Version | Eligible | Pass | Regressions | Strict | Median API ms |
|---|---|---|---|---|---|---|---|
| 1 | 20261209T043836Z-draft-v3 | v3 | yes | 22 | 3 | 19 | 2502.0 |
| 2 | 20261209T044244Z-draft-v4 | v4 | no | 9 | 6 | 8 | 3490.5 |
| 3 | 20261209T030504Z-draft-v2 | v2 | no | 9 | 6 | 8 | 4129.0 |

Recommended for holdout validation: **20261209T043836Z-draft-v3**.

## Consistency checks

- same_cases_file: True
- same_automated_rubric: True
- same_local_model_digest: True
- same_configuration_settings: True
- single_configuration_version_per_run: True
- same_configuration_version_across_runs: True
- reported_prompt_version_matches_evaluated: True
- all_traces_verified: True
- registry_unchanged_during_every_run: True
- no_remote_model: True
