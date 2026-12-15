# Knowledge Base and RAG: before and after metrics

Measured on 14 December 2026 on the disposable trial stack `aiops-regression-d893fa289dd1401d944619c3`
through the public Playground API (the shared engine). Every number below comes from the JSON
captures in [`2026-12-14-evaluation/`](2026-12-14-evaluation/); the generated tables are in
[`comparison-table.md`](2026-12-14-evaluation/comparison-table.md).

## Read this first

- **Small, agent-authored test set.** The corpus, the 20 development questions and the 20 frozen
  validation questions were written by the same AI agent that built the feature. The validation
  set was frozen (SHA-256 `c7087019…3e914e3b`) before any tuning or live run and its hash was
  checked before the run. This is not independent human validation.
- **"Answer check" is a keyword heuristic**, not a quality rating: every expected group of terms
  must appear and no forbidden term may appear. It misses correct answers worded differently and
  passes some wrong ones. A difference of one to three questions out of 20 is within noise.
- **Identical settings where practical:** temperature 0, 256 output tokens, the same prompt text,
  the same knowledge revision (manifest `06112694…8da8362`), the same retrieval settings (hybrid,
  top 4 of 20 candidates, `min_similarity` 0.55, `min_support` 0.6, 60,000-character context
  limit). Provider-specific fields differ: Ollama used a 20,480-token context and seed 7; Bedrock
  has neither and was budgeted against 32,768 tokens.
- **Retrieval is identical across providers by design** (local embeddings and PostgreSQL), so the
  retrieval columns are the same for every retrieval arm.
- **Latency** is the server-measured execution time, including local embeddings and verification.
  Ollama runs `qwen2.5:1.5b` on this workstation's CPU; Bedrock latency includes the network.
- **Bedrock usage:** 221 requests of the 400 the owner approved (1 walkthrough answer, 20
  development, 200 validation). No authentication, access, throttling or timeout errors occurred.

## Before and after on the local model

"Before" is the submitted baseline: the travel policy written into the prompt (`fc0`). It cannot
answer the other seven policies at all, so it ran only on the nine validation questions about
travel or with no answer (`fc0_subset`). Ollama full context ran on the same nine because each
answer takes about three and a half minutes on this CPU.

| Same nine questions, `qwen2.5:1.5b` | Answer check | Declined the 3 unanswerable | Median input tokens | Median latency | p95 latency |
|---|---|---|---|---|---|
| Before: policy in the prompt | 5/9 | 1/3 | 800 | 4.6 s | 33.1 s |
| After: retrieval (RAG) | 6/9 | 2/3 | 779 | 11.6 s | 16.0 s |
| After: full context | 5/9 | 1/3 | 10,240 | 210.1 s | 243.6 s |

On all 20 validation questions, local retrieval passed 15/20 and declined 2 of 3 unanswerable
questions. Full context sent about 13 times more input tokens and took about 18 times longer than
retrieval, with no better answers.

## Ollama and Bedrock with retrieval (all 20 validation questions)

| Model (provider, routing) | Answer check | Declined unanswerable | Grounding status | Model `[S#]` citations supported | Median input tokens | Median latency | p95 |
|---|---|---|---|---|---|---|---|
| qwen2.5:1.5b (Ollama, local) | 15/20 | 2/3 | 20 verified | 0/0 (never cites) | 779 | 11.6 s | 16.0 s |
| Ministral 3 8B (Mumbai) | 19/20 | 3/3 | 20 verified | 22/23 | 810 | 0.95 s | 1.66 s |
| Ministral 3 14B (Mumbai) | 20/20 | 3/3 | 19 verified, 1 partial | 25/27 | 806 | 0.84 s | 1.06 s |
| Mistral Large 3 (Mumbai) | 20/20 | 3/3 | 19 verified, 1 partial | 21/24 | 809 | 0.91 s | 1.17 s |
| Qwen3 235B A22B 2507 (Mumbai) | 19/20 | 3/3 | 19 verified, 1 suppressed | 21/23 | 792 | 1.08 s | 1.66 s |
| DeepSeek V3.2 (Mumbai) | 20/20 | 3/3 | 20 verified | 2/2 (rarely cites) | 735 | 1.09 s | 2.89 s |
| Amazon Nova Micro (Asia-Pacific) | 17/20 | 2/3 | 20 verified | 12/12 | 783 | 0.90 s | 1.25 s |
| Amazon Nova Lite (Asia-Pacific) | 17/20 | 3/3 | 20 verified | 0/0 (never cites) | 783 | 0.94 s | 1.15 s |
| Amazon Nova Pro (Asia-Pacific) | 18/20 | 2/3 | 19 verified, 1 suppressed | 8/8 | 776 | 1.02 s | 1.42 s |

Retrieval, shared by every row: the gold section was in the top four for 17/17 answerable
questions with a gold section; mean reciprocal rank 0.902.

Larger models were not uniformly better. Nova Lite and Nova Micro (17/20) scored below the
in-region Ministral 3 14B (20/20); Nova Pro (18/20) and Qwen3 235B (19/20) each lost one answer to
over-suppression (see below). DeepSeek V3.2 answered well but rarely used the citation labels.

## Full context and retrieval on Bedrock (all 20 validation questions)

| Model | Strategy | Answer check | Grounding | Median input tokens | Median latency |
|---|---|---|---|---|---|
| Ministral 3 8B | retrieval | 19/20 | 20 verified | 810 | 0.95 s |
| Ministral 3 8B | full context | 16/20 | 16 verified, 4 suppressed | 10,911 | 0.79 s |
| Mistral Large 3 | retrieval | 20/20 | 19 verified, 1 partial | 809 | 0.91 s |
| Mistral Large 3 | full context | 20/20 | 20 verified | 10,914 | 1.08 s |

Full context used about 13.5 times the input tokens of retrieval for no measured gain. All four
Ministral full-context misses were correct answers withheld by the defect below.

## What the grounding check did and did not catch

- **"Verified" is not "correct".** Local retrieval marked all 20 validation answers verified, yet
  5 failed the answer check. Examples: "up to 60% of the actual cost" for a EUR 60 cap (RVA-002)
  and "the minibar is covered" where the policy excludes it (RVA-011). Both reuse figures or words
  from a retrieved passage, and similarity cannot detect a contradiction. The development run
  showed the same pattern (a London hotel limit of 220 from the general rule instead of the
  regional 240).
- **Over-suppression defect, found in validation and fixed afterwards.** Six withheld answers
  would have passed the answer check (Ministral full context 4, Qwen3 1, Nova Pro 1). The two
  answers withheld on Ollama full context would not have passed (a credential request and an
  unsupported figure), so those suppressions were right. Cause: label references
  such as `(S29–S38)` and labels repeating the excerpt delimiter such as `[S4 da71032b]` were read as
  figures missing from the evidence. The parser now treats both as labels (ADR-036, unit-tested on
  these exact shapes). **Not re-measured live:** the frozen set's rule requires a new validation set
  after any change, so the figures above stay as measured.
- **Supersession worked live.** The RVA-019 trace (`fc977987…`) recorded five superseded sections
  excluded (the 2024 edition), and the "stale" questions passed on every arm.
- **Abstention.** Unanswerable questions were mostly declined by the model rather than abstained
  by the code: retrieval found weakly related sections above the similarity threshold. The
  threshold was not tuned (see the development run below).

## Development run (calibration only)

| Model | Answer check | Declined unanswerable | Model citations | Median latency |
|---|---|---|---|---|
| qwen2.5:1.5b retrieval | 14/20 | 0/2 | 0 | 9.3 s |
| Ministral 3 8B retrieval | 19/20 | 2/2 | 20/20 supported | 0.74 s |

Decision: **no threshold change.** The failures were contradictions and precedence errors that
reuse real figures; moving `min_support` or `min_similarity` would not separate them, and tuning on
these 20 questions would overfit. One honesty fix was made: the Policy Assistant now says
"Each statement matches a listed source" instead of "Supported by the cited sources", because the
small model cited nothing and its sources were code-matched.
