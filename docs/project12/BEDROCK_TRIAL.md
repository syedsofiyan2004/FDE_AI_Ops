# Amazon Bedrock synthetic trial

The project owner reopened the feature for synthetic inference in `ap-south-1`.
The base trial offers Ministral 3 8B (`mistral.ministral-3-8b-instruct`).
The model appeared in the authenticated regional catalog, and AWS documents
in-region Converse support. The catalog read returned 86 entries. A read-only
availability request returned `AUTHORIZED` with the region, entitlement and
agreement all `AVAILABLE`. A live Playground test returned the correct synthetic
EUR 60 allowance and produced a stored trace. [AWS model card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-mistral-ai-ministral-3-8b.html)

The owner approved the following routing scopes for the loopback synthetic application.
The operator enables only profiles authorized for a given installation by setting
`BEDROCK_APPROVED_PROFILES` to a JSON array of exact IDs. The default array is empty.
AWS model agreement and entitlement checks are separate from routing approval.

| Model | Profile from `ap-south-1` | AWS routing |
| --- | --- | --- |
| Claude Sonnet 5 | `in.anthropic.claude-sonnet-5` | Mumbai and Hyderabad |
| Claude Sonnet 4.6 | `global.anthropic.claude-sonnet-4-6` | Global |
| Amazon Nova Lite | `apac.amazon.nova-lite-v1:0` | Japan, South Korea, India, Singapore and Australia |

Claude Sonnet 5 uses the model's default sampling and disables adaptive thinking
for this bounded text-only workflow.

**Added on 14 December 2026 (ADR-041).** After a read-only discovery run
(`scripts.bedrock_discovery`: `ListFoundationModels`, `ListInferenceProfiles` and
`GetFoundationModelAvailability`, no inference) the owner approved these targets. Each was
reported `AUTHORIZED` with entitlement, region and agreement `AVAILABLE` and lifecycle `ACTIVE`.

| Model | Target ID | AWS routing |
| --- | --- | --- |
| Mistral Large 3 | `mistral.mistral-large-3-675b-instruct` | Mumbai only (in-region, on demand) |
| Ministral 3 14B | `mistral.ministral-3-14b-instruct` | Mumbai only |
| Qwen3 235B A22B 2507 | `qwen.qwen3-235b-a22b-2507-v1:0` | Mumbai only |
| DeepSeek V3.2 | `deepseek.v3.2` | Mumbai only |
| Amazon Nova Pro | `apac.amazon.nova-pro-v1:0` | Same Asia-Pacific scope as Nova Lite |
| Amazon Nova Micro | `apac.amazon.nova-micro-v1:0` | Same Asia-Pacific scope as Nova Lite |

The same discovery reported the agreement as **not available** for every Anthropic model and
the proprietary OpenAI models in this account, including the two Claude profiles above. They
need an AWS use-case or agreement form and were skipped, as the owner instructed.

### Knowledge-bound prompts on the trial

The trial can answer from a knowledge base through the same engine. Embeddings, retrieval and
verification stay local; Bedrock receives only the selected excerpts, and only for bases and
exact targets named at launch with an approval reference:

```sh
uv run --frozen --no-sync python -m scripts.demo_environment --bedrock-trial \
  --approve-target mistral.mistral-large-3-675b-instruct \
  --knowledge-base business-policies \
  --knowledge-target mistral.ministral-3-8b-instruct \
  --approval-reference "<reference of the recorded approvals>"
```

The launcher prints the enabled targets and the egress scope, and confirms the credential is
configured without printing it. Without these options knowledge egress is denied.

## Start and use the trial

Use the verified disposable launcher after the [remaining sign-offs](BEDROCK_GATE.md#decisions-needed-before-aws-access)
and synthetic account provisioning authorization are recorded. Run this from `backend/`.

```sh
uv run --frozen --no-sync python -m scripts.demo_environment --bedrock-trial
```

The launcher creates a separate loopback Compose project and verifies its PostgreSQL
and Jaeger storage before starting the API. It passes the local Bedrock key to the
API container at startup. The settings loader recognizes
`AWS_BEARER_TOKEN_BEDROCK` and `BEDROCK_MODEL_API_KEY`. The normal launcher
starts Ollama without injecting either credential.

1. Sign in with the synthetic administrator on the printed Admin Centre URL.
   Open **Runtime Configuration → Edit settings → Provider → Amazon Bedrock**.
2. Review the selected model, routing scope and trial limits. Save with a change note.
   Saving and readiness checks perform no inference. Bedrock setup readiness
   means the local trial configuration is eligible and a key is configured.
3. On the trial installation only, use approved synthetic policy prompts and
   messages in Playground and Policy Assistant. Both use the same active
   provider and configuration revision. The first smoke run is bounded by the
   [verification plan](BEDROCK_GATE.md#proposed-verification-after-approval).
4. Open the actual execution reference in Observability. Verify provider,
   requested model, recorded token usage and stop reason, and the exact
   prompt and configuration revision IDs. Converse does not report a model
   identity in its standard response. Compare replies with the actual synthetic policy.

The trial requires opt-in, research mode and a local installation. It uses one
fixed regional endpoint with an explicit target list, a maximum of 256 output tokens
and a 60-second timeout ceiling. The backend does not follow redirects, retry,
or fall back to Ollama. All other runtime configuration operations retain their
permissions and versioning. No database migration or dependency change is required.

## Verification

The offline checks passed 212 backend unit tests and 117 frontend unit tests,
Ruff lint and formatting, strict mypy, ESLint, TypeScript and the frontend build.
Transport doubles exercised the shared engine, request encoding, safe errors and
trace metadata. The Admin Centre test exercised selecting Bedrock and restoring
Ollama. The full disposable Compose regression remains pending.

### Credential-free Docker rehearsal — 10 December 2026

The base Compose configuration passed a dry run with no Bedrock injection. With the
trial override, a synthetic marker and the opt-in flag appeared only in the resolved
`api` configuration. No key was loaded, and the override was not used to start the rehearsal.

The verified launcher built the current API and web images and started
`aiops-regression-38d15e110c4f4b30a64c3560` on distinct PostgreSQL and Jaeger volumes with
loopback-only bindings. `/admin` and `/reference` returned HTTP 200; all four readiness
checks passed. The reference request returned HTTP 200 using Ollama `qwen2.5:1.5b`, but
did not match the simple expected EUR 60 amount check. The genuine trace
`d6d23fe4b95757fd647c1b0dc53b61df` recorded ten spans, provider `ollama`, prompt v1
(`ee9a4fb7-1ee9-4063-858d-471be2711c80`) and configuration v1
(`5cae28bb-67ff-4bf1-baac-4fc0928e7edd`), with no GenAI message-content attributes.

The focused checks also passed 13 backend Bedrock tests using transport doubles and
five frontend runtime workflow tests, including the mocked Bedrock-to-Ollama restore.
The rehearsal remained on Ollama throughout, so there was no live restore to perform.
Presentation container IDs, start times and restart counts matched before and after.
No AWS inference, successful live Bedrock answer or full guarded regression is claimed.

### Nova Lite on port 54411 — 10 December 2026

The API and web images were updated on the same project while preserving its
PostgreSQL and Jaeger containers. The browser verified the Nova Lite choice and
Asia-Pacific routing label. One synthetic Nova Lite execution returned HTTP 200
and the correct EUR 60 full-day allowance, citing TE-06. The stored trace
`f66e363ada65679d2211d7872bbd297c` records prompt v1, configuration v2 and 794
input and 24 output tokens. Ollama was restored as configuration v3 and the
restore appears in Change History.

## Restore Ollama

Restore the last Ollama revision through **Runtime Configuration** and verify a fresh
Ollama answer and its Change History event. The restore works even when Bedrock
is unreachable or the key has been revoked. End the trial using the approved
operator procedure. Keep the trial's history and traces separate from the
presentation data. Use the original isolated environment for binary rollback.
