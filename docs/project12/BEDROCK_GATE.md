# Project 12 Bedrock trial approval and validation

The owner reopened the enhancement and authorized synthetic Bedrock inference in
`ap-south-1`. The [trial implementation](BEDROCK_TRIAL.md) offers one in-region model
and explicitly enabled inference profiles through the shared engine and Runtime
Configuration. Ollama remains the default. The demonstrated submission used its
original Ollama-only build.

## What was verified

- **Source:** the requested `main` baseline `ebe14fe` did not resolve in this checkout.
  The checked-out branch was `feature/project12-submission-closeout` at `7f81125`. Its backend,
  frontend and Compose paths matched `18e9d8c` in a Git tree comparison. The
  [closeout](CLOSEOUT_CHECKS.md) establishes the run at `18e9d8c`, not at `ebe14fe`.
  Confirm the exact requested baseline before merging the trial into `main`.
- **Credential handling:** Git ignores `.env` and it is not tracked. The root `.cursorignore`
  was initially empty and untracked and was not present on recheck. An effective explicit
  editor exclusion was not verified (NFR-SEC-02). The operator must supply and verify
  the workspace exclusion using a credential-free check. The authorized catalog discovery used the
  key locally and reported model metadata only.
- **Application path:** the original submission wires only Ollama. The trial implementation
  selects a provider inside the same `ExecutionEngine` and records the provider in versioned
  settings, audit snapshots and traces. See [architecture §8.4](../ARCHITECTURE.md#84-opt-in-bedrock-trial-boundary).

## Discovery and offline work

The owner authorized read-only discovery. `ListFoundationModels` returned 80 active and
six legacy entries in `ap-south-1`. The base trial allows `mistral.ministral-3-8b-instruct`.
The per-model availability request reported `AUTHORIZED`, with region, entitlement
and agreement all `AVAILABLE`. No model was invoked by either metadata request.

An isolated worktree on `feature/bedrock-offline-contract` (based on local `7f81125`)
contains a pure Converse request/response contract and 30 unit cases. It separates system
instructions, conversation history and inference parameters; accepts model IDs and profile
ARNs without treating their shape as eligibility; and extracts text, token usage, service
latency and known stop reasons without fabricating a response model. Offline tests cover
malformed responses and classification of documented SDK error codes. No SDK client,
credentials, network calls, application wiring or migrations were added. Ruff lint/format,
strict mypy and all 197 backend unit tests passed in that credential-free checkout.

## Decisions needed before AWS access

1. **Delivery lead:** name the responsible lead (OA1), confirm the governance profile
   (OA2), and approve reopening the frozen feature scope for a separate, bounded enhancement.
   Record the exact source baseline and the scope of any governance amendment. The local POC
   sign-off and owner's feature request are not cloud-inference or customer release approval.
2. **Minfy IT Security:** approve the explicit editor exclusions, API-only credential injection,
   authentication and least-privilege policy, egress, and evidence/logging controls. Review
   AWS/model data handling, including invocation logging and retention settings. The public
   repository classification in OA3 does not authorize an external data transfer.
3. **Data residency:** the delivery lead must identify the data owner or residency approver;
   that authority and IT Security must approve the synthetic data scope, exact processing
   region and destinations. A regional endpoint is insufficient if an
   [inference profile can route elsewhere](https://docs.aws.amazon.com/bedrock/latest/userguide/cross-region-inference.html).
   The base trial is single-region. Each cross-region profile needs approval for its
   routing scope before opt-in. Real employee and customer data are out of scope.
4. **Cloud-inference authorization:** record the delivery and security approval of the exception
   and the AWS account owner's authorization for the workload identity, region, exact eligible
   model or profile, model access/terms, permitted operations (including any metadata discovery),
   channels, and smoke-test spend and call limits. Verify invocation permissions separately
   from catalog visibility. Credentials alone establish none of these facts.

The owner's decisions cover reopening, regional discovery, a synthetic trial in
`ap-south-1`, and the routing scopes named in the [trial record](BEDROCK_TRIAL.md).
This checkout does not record separate delivery lead, IT Security, data owner or
AWS account sign-offs. Obtain any outstanding sign-offs and confirm the trial boundaries
before starting another credentialed inference run.

## Proposed verification after approval

1. On a credential-free checkout, exercise provider dispatch, settings validation, denial
   of unapproved profiles, no automatic fallback, historical restore, auth, throttling,
   timeout, malformed responses and telemetry sanitization with test doubles. Run the existing
   [guarded regression](GUARDED_REGRESSION.md) with local services and verified disposable
   volumes only. No AWS credentials or calls belong in the default suite.
2. Separately, prove an Ollama execution on verified run-owned storage. Record its prompt
   and configuration IDs. Select exactly the approved Bedrock model/region through Runtime
   Configuration and use synthetic travel policy cases only. Proposed ceiling: three
   Converse attempts total, no SDK retries, at most 256 output tokens per attempt, and an
   approved deadline and spend bound. Stop on failure or if the approved budget is exhausted.
   Readiness, discovery and configuration changes must not invoke the model.
3. Use the existing synthetic meal-cap change: run the EUR 70 draft in Playground, check
   the active EUR 60 policy on `/reference` before publication, then publish and check EUR 70
   on `/reference`. Review each actual reply against the policy, including any invented
   exception or claim of action. Compare the reference IDs in Observability with the actual
   provider, requested model, prompt/configuration UUIDs, token use and latency. Transport
   success, one correct reply or these rehearsed cases do not establish improved accuracy.
4. Restore the original prompt and Ollama configuration; verify a fresh local execution
   and the provider/model changes in Change History. Capture actual sanitized screenshots,
   trace references and test output for this new run, leaving prior evidence intact.
   Follow the [operating rollback](../RUNBOOK.md#bedrock-synthetic-trial)
   if the trial cannot finish.

**Current outcome:** the [trial record](BEDROCK_TRIAL.md) documents authenticated discovery,
reported synthetic Ministral and Nova Lite executions, a Nova Lite trace reference, and
restoration to Ollama. These bounded trial observations do not replace the full guarded
service regression or constitute the outstanding approvals. The
[existing Ollama evidence](CLOSEOUT_CHECKS.md#regression-status) remains the validation for
the original submission. Customer handover and production remain on hold.

## 14 December 2026: knowledge-bound prompts and added targets

**Authorization recorded:** the owner authorized the application to load the existing Bedrock
credential from the local `.env` through the launcher's server-side injection (agents checked its
presence only through the launcher's "credential configured" line), confirmed that the sign-offs
above are recorded **without supplying their references**, approved six more targets after
read-only discovery ([trial record](BEDROCK_TRIAL.md)) and set a ceiling of 400 Bedrock requests.
No delivery lead, IT Security, data-residency or AWS account reference was provided to the agent,
so none is recorded; filing them remains outstanding.

**Run:** disposable trial stack `aiops-regression-d893fa289dd1401d944619c3` with knowledge egress
limited to the synthetic `evaluation-policies` and `business-policies` bases and eight exact
targets. Requests: 221 of 400 (1 walkthrough answer, 20 development, 200 frozen-validation). No
authentication, access, throttling or timeout errors. The Ollama configuration was restored
afterwards (configuration version 17) and the restore appears in Change History. Results, including
the defects found, are in the [implementation report](../evidence/knowledge-rag/IMPLEMENTATION_REPORT.md)
and [metrics summary](../evidence/knowledge-rag/METRICS_SUMMARY.md). These observations do not
replace the guarded regression, which was not authorized in this session.
