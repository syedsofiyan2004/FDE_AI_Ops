# Project 12 engineering handover

Closeout: **10 December 2026** · FDE submission due **11 December 2026**. Feature scope is frozen.
The [submission index](README.md) is the entry point; the [closeout checks](CLOSEOUT_CHECKS.md)
record the coverage and release blockers.

## Exact source and runtime identity

- **GitHub `main` at closeout:** [`18e9d8cb3f394ff2c17571920b386af88465635b`](https://github.com/syedsofiyan2004/FDE_AI_Ops/commit/18e9d8cb3f394ff2c17571920b386af88465635b),
  tree `774982a5929fa7d6d6c5bb18e28904b982805ff0`. This is the merge of the
  demonstration-verification branch. Its tree equals the working branch's baseline
  `901dfdad83038cbdb672dae89b6ada27b0593b23`; the local `main` branch had not been updated.
  Closeout documents and new captures are on the submission branch, not part of that merge.
- **Demonstrated build:** [`6703271d5e1ae4e7c812e46eae426d2a42fdfec8`](https://github.com/syedsofiyan2004/FDE_AI_Ops/commit/6703271d5e1ae4e7c812e46eae426d2a42fdfec8),
  tree `d362d1186ea2e6be0fc9e24acdc0dc5b2d2b0e57`. The later merge changed tests and
  evidence/documents, not application sources, image definitions, Compose configuration or
  lockfiles. The running project is `aiops-regression-4604d863c68d47c4934563fe`, not `aiops-hub`.
- **Running image IDs** (Linux amd64):
  - API: `sha256:a99a1193ad8bac51782c178da5f016ba92f24c9192d8b8f13e2ad7c2686006d7`
  - Web: `sha256:85265b65e82dc749f60f3729a4baae9845f2704795f9e9f9cd0be022cadf9403`
  - PostgreSQL 18.7 Alpine: `sha256:4239b4eefbca93fc6c8acc998198c6fdccfdf74d1c05f4aebf882998bdc01411`
  - Jaeger 2.23.0: `sha256:3823829974ccfc2485d2e48b165579091f32295022ae80ca49704e2f4834116e`
- **Runtime:** Alembic `0003`; host Ollama `0.40.21`; research mode with local
  `qwen2.5:1.5b`, manifest `65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b`.
  The original `business-policy-assistant` v1 (`83d363f7-fbb1-4369-b599-cf6265ffac17`)
  is active. Configuration v7 (`1959e083-4a94-46f2-8166-d220c83183a6`) was restored from
  v5; its complete settings equal seed v1: temperature `0.2`, 512 output tokens, timeout
  **120 seconds** (the drill used one second) and keep-alive `10m`. No prompt or configuration
  was changed during closeout.

## What was implemented and observed

The workspace provides immutable prompt revisions with comparison, isolated Playground trials
and guarded publication/rollback; Observability looks up genuine traces and exact recorded
revisions by reference ID; Runtime Configuration saves and restores settings for the next
request without a restart. Local role bundles limit access, and Change History shows audited
mutations. Policy Assistant at `/reference` exercises the shared execution engine; it has no
authority to approve claims or take other actions.

Engineering observed EUR 60 → 70 → 60 in the live application, draft isolation, a genuine
504 with the faulty revision, and an HTTP 200 on the restored configuration without an API
restart. At closeout the four readiness checks were OK and a new synthetic meal question
returned EUR 60 on prompt v1; Jaeger stored ten spans on reference
`bb8f9988135399bb33b6660d727f1dd1`, with the exact IDs for prompt v1 and config v7 and no
GenAI message-content attributes in that trace. [Operational reconciliation](OPERATIONS_RECONCILIATION.md)
separates these observations from the failed formatting criterion and unexecuted scenarios.
Twelve of the 50 constructed cases ran as named scenarios in the rehearsal cycle, one was
partially established, and 37 were not rerun end to end. Development semantics scored 13/16
on the bounded heuristic, not a human quality rating. Earlier unseen validation found wrong
answers and an unsafe offer to approve a claim; it is historical, not a fresh test or sign-off.

The approved [uninterrupted closeout regression](GUARDED_REGRESSION.md#final-closeout-run-on-current-merged-main)
verified a fresh build and startup, 167 backend unit tests, 46 integration tests, seven backend
E2E tests, 116 frontend unit tests and 18 browser tests on separately verified disposable
storage. It did not change the presenter stack or promote the customer-mode profile.

**Presenter feedback (owner-reported, 10 December 2026):** the live FDE presentation was
successfully delivered. No duration, assessor comments, customer sign-off or customer outcome
was supplied. The automated rehearsal captures are separate evidence and do not measure human
operator effort.

## Transfer and future work

Reproduce on a new [disposable stack](DEMO_SCRIPT.md#before-you-present-10-minutes). Keep
application, PostgreSQL and Jaeger resources isolated from retained installations; do not copy
presenter credentials into the submission. Use the [runbook](../RUNBOOK.md) for documented
procedures, not as evidence that disaster recovery was rehearsed. Keep earlier data, failed
captures and the superseded conversation branch intact.

After submission, before any pilot or customer release:

1. Delivery lead and IT Security: resolve the [governance approvals](../DISCOVERY.md#8-outstanding-approvals),
   establish tracked editor exclusions and verify repository protections, and disposition
   component advisories and licence obligations on a proposed release build.
2. Engineering and operations: verify used-storage test repeatability, address the dialog
   CSP/accessibility issue, and rehearse
   PostgreSQL/Jaeger recovery under approved procedures.
3. Product and policy owner: choose a deployment-eligible fixed model, prompt and settings;
   conduct new unseen human-reviewed scenarios with no critical failures. Observe a real
   operator pilot and establish a baseline before claiming time savings or broader readiness.

**Future model provider option — AWS Bedrock.** The owner reported adding Bedrock settings to
the local, Git-ignored `.env`; those settings were not inspected or tested. Bedrock could
provide access to a broader model catalog in a future, separately approved cloud integration.
The submitted build lists and runs local Ollama models only. It does not read Bedrock
settings or list or invoke Bedrock models, and the demo does not depend on them.

No phase approval, model approval, remote deployment, customer acceptance or production
readiness is conferred by this handover.
