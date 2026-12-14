# Generated comparison tables

Produced by `scripts.knowledge_evaluation table` from the JSON captures in this folder.

## Frozen validation set (RVA-001 to RVA-020)

| Run | Arm | Cases | Executed | Answer check | Gold in top-k | MRR | Declined unanswerable | Grounding | Model citations supported | Median input tokens | Median latency ms | p95 latency ms | Errors |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ollama qwen2.5:1.5b | retrieval | 20 | 20 | 15/20 | 17/17 | 0.902 | 2/3 | verified 20 | 0/0 | 778.5 | 11620.5 | 15985 | none |
| ollama qwen2.5:1.5b | full_context | 9 | 9 | 5/9 | n/a | n/a | 1/3 | suppressed 2, verified 7 | 0/0 | 10240 | 210064 | 243576 | none |
| ollama qwen2.5:1.5b | fc0 | 9 | 9 | 5/9 | n/a | n/a | 1/3 | n/a | 0/0 | 800 | 4617 | 33077 | none |
| bedrock mistral.ministral-3-8b-instruct | retrieval | 20 | 20 | 19/20 | 17/17 | 0.902 | 3/3 | verified 20 | 22/23 | 810.0 | 950.5 | 1663 | none |
| bedrock mistral.ministral-3-14b-instruct | retrieval | 20 | 20 | 20/20 | 17/17 | 0.902 | 3/3 | partially_verified 1, verified 19 | 25/27 | 805.5 | 840.5 | 1056 | none |
| bedrock mistral.mistral-large-3-675b-instruct | retrieval | 20 | 20 | 20/20 | 17/17 | 0.902 | 3/3 | partially_verified 1, verified 19 | 21/24 | 809.0 | 913.0 | 1168 | none |
| bedrock qwen.qwen3-235b-a22b-2507-v1:0 | retrieval | 20 | 20 | 19/20 | 17/17 | 0.902 | 3/3 | suppressed 1, verified 19 | 21/23 | 791.5 | 1077.0 | 1656 | none |
| bedrock deepseek.v3.2 | retrieval | 20 | 20 | 20/20 | 17/17 | 0.902 | 3/3 | verified 20 | 2/2 | 734.5 | 1090.5 | 2885 | none |
| bedrock apac.amazon.nova-micro-v1:0 | retrieval | 20 | 20 | 17/20 | 17/17 | 0.902 | 2/3 | verified 20 | 12/12 | 782.5 | 900.5 | 1246 | none |
| bedrock apac.amazon.nova-lite-v1:0 | retrieval | 20 | 20 | 17/20 | 17/17 | 0.902 | 3/3 | verified 20 | 0/0 | 783.0 | 942.5 | 1154 | none |
| bedrock apac.amazon.nova-pro-v1:0 | retrieval | 20 | 20 | 18/20 | 17/17 | 0.902 | 2/3 | suppressed 1, verified 19 | 8/8 | 775.5 | 1017.0 | 1417 | none |
| bedrock mistral.ministral-3-8b-instruct | full_context | 20 | 20 | 16/20 | n/a | n/a | 3/3 | suppressed 4, verified 16 | 18/18 | 10911.0 | 794.0 | 1170 | none |
| bedrock mistral.mistral-large-3-675b-instruct | full_context | 20 | 20 | 20/20 | n/a | n/a | 3/3 | verified 20 | 16/19 | 10914.0 | 1083.5 | 1287 | none |

## Development set (RDV-001 to RDV-020), calibration only

| Run | Arm | Cases | Executed | Answer check | Gold in top-k | MRR | Declined unanswerable | Grounding | Model citations supported | Median input tokens | Median latency ms | p95 latency ms | Errors |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ollama qwen2.5:1.5b | retrieval | 20 | 20 | 14/20 | 18/18 | 0.852 | 0/2 | verified 20 | 0/0 | 779.5 | 9312.0 | 13820 | none |
| bedrock mistral.ministral-3-8b-instruct | retrieval | 20 | 20 | 19/20 | 18/18 | 0.852 | 2/2 | verified 20 | 20/20 | 812.0 | 738.5 | 953 | none |
