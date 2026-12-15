# AI Operations Hub operating runbook

AI Operations Hub is a single-workstation POC for the fictional Halcyon Freight Ltd.
Use synthetic accounts and scenarios only. The customer-mode profile serves the admin
workspace and Policy Assistant on `127.0.0.1:8080`; PostgreSQL, the direct API, Jaeger and its
receivers stay on the Compose network. The reference app does not require sign-in. Customer
handover and production are on hold.

For FDE reproduction start with the [disposable launcher](project12/DEMO_SCRIPT.md#before-you-present-10-minutes)
and [engineering handover](project12/ENGINEERING_HANDOVER.md). The commands in the next
section document the separate customer-mode profile, not how to rebuild the presenter demo or
authority to operate on retained storage.

## Install and start

1. Use a supported Docker Engine or Docker Desktop with the Compose v2 plugin (`docker compose version`).
   The handover override uses Compose’s `!reset` merge tag; use Compose v2.40.3 or later as the
   tested baseline. Install and start host Ollama. The application makes no internet calls at
   runtime. The seeded `qwen2.5:1.5b` baseline is for synthetic research only; this project has
   no approved deployment model or prompt.
2. From the delivered project root, copy `.env.example` to `.env` **only if `.env` does not
   exist**. Set independent, randomly generated `POSTGRES_PASSWORD` and
   `POSTGRES_APP_PASSWORD` values in a local credential store and in the local `.env`.
   The runtime password must be 24–128 characters. Keep `.env`, dumps and your credential store
   out of Git, logs and support tickets. Keep owner database values unchanged on existing volumes.
3. Before any authorized handover, confirm the intended `POSTGRES_DB` and start a separate
   project (default `aiops-handover`) with its own PostgreSQL and Jaeger volumes. Never select
   `aiops_hub_test`, the preserved research registry. Use both Compose files for every customer
   operation. Before using the installation, check the effective database and host ports:

   ```sh
   docker compose -f docker-compose.yml -f compose.handover.yml up -d --build --wait
   docker compose -f docker-compose.yml -f compose.handover.yml ps
   uv run --directory backend --frozen python -m scripts.verify_handover --project aiops-handover --expect-db <intended-db>
   ```

   `migrate` must finish successfully; `api`, `web`, `postgres` and `jaeger` should be
   healthy. Only `web` should show a host port binding. A displayed container port without
   a host port is not a host binding.
4. Open [Policy Assistant](http://127.0.0.1:8080/reference) and
   [AI Operations Hub](http://127.0.0.1:8080/admin). Check
   [readiness](http://127.0.0.1:8080/api/v1/health/ready). With no model eligible, it reports
   `not_ready` with the failed `model` check and a request reference. Do not treat successful
   sign-in or a seeded active prompt as employee release approval.

If you change `WEB_PORT`, update `HANDOVER_AUTH_ALLOWED_ORIGINS` to the exact browser origin in `.env`
and use that origin for every operation. Use either `127.0.0.1` or `localhost` consistently;
sessions are host-specific. The default is loopback HTTP. This delivery does not certify
reverse-proxy TLS or network/multi-customer deployments. Keep the workstation access-controlled.

For day-to-day stop/start use `docker compose -f docker-compose.yml -f compose.handover.yml stop`
and `docker compose -f docker-compose.yml -f compose.handover.yml up -d --no-build --pull never --wait`
once the images are built and available locally. Neither requires deleting volumes. Never use `down -v`,
`docker volume rm`, or `prune` to fix a service problem. The development command without
`compose.handover.yml` publishes additional loopback ports for tests and diagnostics; it is
not the customer configuration.

## Provision accounts and assign access

From the project directory, create the first administrator; the CLI prompts for a password
without echoing it. Use a distinct synthetic account per operator. There are no defaults.

```sh
docker compose -f docker-compose.yml -f compose.handover.yml exec api python -m app.admin bootstrap-admin local-admin
docker compose -f docker-compose.yml -f compose.handover.yml exec api python -m app.admin create-user local-auditor --display-name "Local auditor"
```

In the admin workspace, open **Access Management**, select the account, and assign only the required
bundles. A new account starts with no bundles. **Support analyst** investigates traces and
reads prompt/configuration history; **Prompt manager** also edits/publishes prompts and runs
playground tests; **Auditor** reviews history and reads prompts and configuration without
editing or viewing traces; **Administrator** manages all functions. Multiple bundles combine
their permissions. Removing bundles takes effect on the next authenticated request; it does not
delete the account. The system prevents removal of the last active administrator.
Sign out when finished. Do not share sessions. If the only administrator is locked out, use
the workstation’s escalation and approved recovery process; there is no password-reset UI or
default recovery account. `bootstrap-admin` does not bypass an existing active administrator.

## Manage prompts and configuration

- **Prompt Management:** open a prompt and save a new blank draft or copy a saved version. The version
  list marks which version employees receive and which one is selected; **Compare with active**
  highlights the lines that differ. **Test in Playground** opens the Playground on exactly that
  prompt and version, with a synthetic question; it does not publish or store the conversation.
  To activate a draft, another prompt manager or an administrator, not its author, publishes it
  with a change note; the confirmation names the version it replaces. The author sees **Needs a
  second reviewer** instead of **Publish version**. To roll back, use **Roll back** on a previous
  archived version; this needs no second person. The next employee
  request uses the new active version. If another operator changed the active revision, reload
  and review the new active version before confirming again. No prompt and model combination has
  been approved for employee use. Keep
  confidential text out of notes and do not paste in ticket exports.
- **Runtime Configuration:** capture the current working version before editing. Choose an eligible
  local model and adjust temperature, output tokens, timeout or keep-alive; the dialog lists the
  exact before and after values before you save with a note. A stale edit is rejected with a
  **Reload history** button; review the new active settings and retry. To undo, select the last
  working revision (the page compares it with the active settings) and click **Restore
  settings**; the dialog shows what will change, then confirm with a note. This creates a new
  active revision with the old settings; earlier versions remain in history. It does not roll back
  policy text. **View configuration audit events** opens the audit history filtered to configuration changes.
- **Check an unexpected policy answer:** compare the published prompt with the draft in
  **Prompt Management**, then use **New conversation** in the Policy Assistant to retest without
  previous questions and answers. Open the execution's **Technical details** and use its reference
  in **Observability** to verify the prompt revision, runtime revision and model. Check the answer
  against the policy, even if execution succeeded. To isolate the effect of a policy edit, compare
  the two prompt versions in **Playground** with the same model and question.
- **Model eligibility:** handover enables `customer` mode. `CUSTOMER_MODEL_DIGESTS` is a local,
  operator-owned JSON object mapping exact Ollama tags to the approved 64-character lowercase
  manifest digests from `/api/tags`. Do not populate it from the installed inventory. It defaults
  to no approvals; the tested research-only 3B model is excluded by tag and digest. Keep Ollama
  model management restricted to the trusted operator. The API revalidates the manifest on
  listing, save, restore and inference; changing a tag's digest invalidates its eligibility.
  Model eligibility is separate from the human decision to release a fixed model, prompt and
  settings combination after unseen, repeated evaluations with no critical failures.
- **Change History:** filter by an actor’s exact username and inclusive **From**/**Through**
  dates in the browser’s local time zone. Action and target filters can narrow the result.
  **View details** shows before/after fields, the note, IDs and permission-aware links.
  **Older events** continues past the latest 25 matches. Unattributed records include account
  provisioning and failed sign-ins, and do not match a username filter. A trace link is for
  the administrative request, not the employee execution; audit entries can outlive
  their Jaeger traces.

### Bedrock synthetic trial

The [trial launcher](project12/BEDROCK_TRIAL.md#start-and-use-the-trial) starts a separate
loopback installation with its own database and trace store. It passes the local API key
only to the backend workload. Keep the credential out of command lines, repository files,
Compose configuration output and evidence. Use the [approval and smoke-test gate](project12/BEDROCK_GATE.md)
before enabling inference.

**Rollback:** restore the last working Ollama settings through
Runtime Configuration and confirm the next local execution and its audit event. This must
work even if Bedrock connectivity or credentials have been revoked. End trial egress and
remove the API workload's trial credential injection through the approved operator procedure;
on a suspected disclosure, deny egress first. Keep immutable Bedrock revisions, traces and
audit history. Do not point an older Ollama-only binary at a database containing new-format
settings: its strict history decoder does not understand them. For a binary rollback, use an
untouched verified baseline environment or a separately approved and tested restore of its
pre-change backup.

**Knowledge on Bedrock (ADR-041).** Knowledge-bound prompts are refused on Bedrock unless the
trial was launched with `--knowledge-base`, `--knowledge-target` and `--approval-reference`.
Runtime Configuration shows, per Bedrock model, which knowledge bases it may receive. To stop
knowledge egress immediately, restore an Ollama revision; to remove the allowance, relaunch
without those options. Embeddings never leave the machine in either case.

### Knowledge Base

- **Embedding model:** `nomic-embed-text:latest` must be installed in host Ollama
  (`ollama pull nomic-embed-text`, an approved download). Readiness reports `embedding_model` and
  `knowledge` only when the reference prompt is bound to a knowledge base.
- **Processing:** uploads stay `processing` until the in-process worker has embedded every
  section; a restart resumes them. A `failed` version shows its error code and processing trace;
  **Retry processing** re-embeds it without changing the content.
- **Publishing:** the person who prepared or submitted a revision cannot approve or publish it.
  An installation needs two accounts holding `knowledge:approve`/`knowledge:publish`
  (Prompt manager or Administrator) to release knowledge.
- **Rollback:** restore the previous revision from its history; it was approved when first
  published, so restoring is one action. To withdraw content that must not be used, revoke the
  document version: every query excludes it from the next request.
- **Investigation:** traces show the knowledge revision, retrieved and cited chunk IDs,
  similarities, superseded and dropped counts and grounding results, never text. Use
  `GET /api/v1/admin/knowledge/chunks/{id}` (or the trace view) with `knowledge:read` to see the
  section behind a chunk ID.

## Investigate a reference ID

1. Ask for the 32-character reference ID only, not the employee’s question or reply. Open
   **Technical details** on the answer or error to find the ID and **Copy** button. In
   **Observability**, paste it under **Reference ID** and open the trace. **Back to results**
   returns to the search you last applied.
2. Check the outcome, HTTP status, failure explanation, and the highlighted operation.
   Inspect the waterfall and the versions used. Follow a prompt or configuration history link
   when you have its read permission. A missing or mismatched revision never selects another
   row. For older traces that lack a revision ID, the trace still shows the recorded metadata
   but cannot verify the history link. Only allow-listed metadata is shown.
3. A 4xx/5xx HTTP response can fail before the model runs. Conversely, an individual operation
   can report an error while the final request succeeds. If the export lacks evidence of a
   final outcome, look for **Unknown** and refresh after a few seconds. A missing trace may
   never have arrived or its spans may have aged out after seven days.
4. To look for related executions, filter by time, outcome, source, versions or latency.
   Search only includes traces with an engine span; use direct reference-ID lookup for
   pre-engine HTTP failures and for audit requests. The search caps the window at 7 days and
   the results at 50. Outcome or latency queries examine at most 200 candidates. When warned
   that more may match, narrow the time range or add source/version filters. Do not treat
   search results as a complete inventory or use them to calculate failure rates.

## Back up and recover

### PostgreSQL: accounts, prompts, configuration and audit history

Back up before an upgrade and on the customer’s maintenance schedule. Store the archive on
protected local storage outside the checkout. The archive contains account password hashes and
administrative history and, since ADR-032, the full text of every uploaded knowledge document
and its embeddings; restrict access like other credentials. The database image now includes
pgvector, so restore into the same `aiops-hub-postgres:18.7-pgvector-0.8.7` image. Keep a separate approved local
record of the release revision, image pins, model baseline and bootstrap settings. Do not
put credential values in an incident report. A consistent application dump excludes live
sessions and sign-in counters; operators sign in again after restoration.

Confirm the effective API database before dumping. A running legacy installation may serve a
different database from the PostgreSQL service's bootstrap default. Use the same verified name
in the preflight and `pg_dump`; do not infer it from the service's `$POSTGRES_DB`. The following
paths are examples; choose a fresh destination in an access-controlled folder.
Writing inside the container then using `compose cp` avoids PowerShell changing binary output
through stdout redirection. The single quotes in the `sh` command keep variable expansion inside
the container. Verify the archive catalogue without printing the contents of individual rows:

```sh
uv run --directory backend --frozen python -m scripts.operator_preflight --project aiops-handover --purpose backup --expect-db <verified-db>
docker compose -f docker-compose.yml -f compose.handover.yml exec -T postgres sh -ec 'umask 077; pg_dump -U "$POSTGRES_USER" -d "$1" -Fc --exclude-table-data=public.sessions --exclude-table-data=public.sign_in_windows -f /tmp/aiops-backup.dump' sh <verified-db>
docker compose -f docker-compose.yml -f compose.handover.yml exec -T postgres pg_restore --list /tmp/aiops-backup.dump
docker compose -f docker-compose.yml -f compose.handover.yml cp postgres:/tmp/aiops-backup.dump <protected-local-path>
```

After confirming the protected copy, remove the temporary dump from the container using your
approved local housekeeping process. Test restoration to a **fresh** Compose project and
volume, using the backed-up release first. Do not restore over a running database. If you
build a different release for recovery on the same Docker host, supply a recovery-only
Compose override with distinct local image tags for `api` and `migrate` (the same tag)
and for `web`; the default `:local` tags are shared between projects.

1. Choose a new project name, e.g. `aiops-restore`. In a separate protected environment file
   outside the checkout, use the same `POSTGRES_DB` and `POSTGRES_USER`, set fresh independent
   credentials, and choose a different loopback `WEB_PORT` and exact `HANDOVER_AUTH_ALLOWED_ORIGINS`.
   Use a shell without source installation environment overrides. Preserve the source volumes,
   `.env` and archive.
2. Start only the recovery PostgreSQL service, create the known `aiops_runtime` role
   **without** login before restoring stored grants, and restore with a single transaction.

   ```sh
   docker compose --env-file <recovery-env> -p aiops-restore -f docker-compose.yml -f compose.handover.yml up -d --wait postgres
   uv run --directory backend --frozen python -m scripts.operator_preflight --project aiops-restore --purpose restore-empty --expect-db <verified-db>
   docker compose --env-file <recovery-env> -p aiops-restore -f docker-compose.yml -f compose.handover.yml cp <protected-local-path> postgres:/tmp/aiops-restore.dump
   docker compose --env-file <recovery-env> -p aiops-restore -f docker-compose.yml -f compose.handover.yml exec -T postgres sh -ec 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "CREATE ROLE aiops_runtime NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT"'
   docker compose --env-file <recovery-env> -p aiops-restore -f docker-compose.yml -f compose.handover.yml exec -T postgres sh -ec 'pg_restore --single-transaction --exit-on-error --no-owner -U "$POSTGRES_USER" -d "$POSTGRES_DB" /tmp/aiops-restore.dump'
   ```

   Keep archive ACLs; `--no-owner` makes the restore user the local database object owner.
   If a restore fails, inspect the error and retry from an empty target, not a partially
   reconfigured source. Do not give the app the database owner’s credentials.
3. Use the same four Compose options (`--env-file`, `-p`, and both `-f` options) with
   `up -d --build --wait` to bring up the complete recovery project. `migrate` applies any
   pending schema migrations and provisions the runtime role’s new credential. Sign in from a separate browser
   profile (cookies are scoped by host, not port). Verify readiness, an existing account,
   the active prompt and configuration, and an audit record. Send a synthetic question and
   open its trace. Keep the source installation intact until the operator approves cutover.

### Jaeger

The Badger volume survives Compose restarts, separately from PostgreSQL. It is not in the
database dump and it is not the audit record. Existing traces are dispensable during recovery;
the application can continue producing new ones. If the customer requires preserving unexpired
spans, stop Jaeger during a maintenance window, take a **cold snapshot** of the
`jaeger_badger` named volume using the local Docker volume backup facilities, then restart.
Restore that snapshot to a fresh volume while Jaeger is stopped, with the same Jaeger version
and filesystem ownership. Do not copy open Badger files. Restoring a volume does not reset
the seven-day TTL. Expect a gap while the receiver is stopped; do not generate fake traces.

## Upgrade and troubleshoot

Before upgrading, review the release notes, supported database/model versions and changed
image digests. Back up the database, keep the old source and images available, and try the
release against a recovered copy first. With the customer’s maintenance window approved,
start the pinned release via the same two Compose files using `up -d --build --wait`;
the one-shot migration will run before the API starts. Verify readiness, sign-in, a
synthetic assistant request, its trace, and Change History. If a backwards-compatible app
rollback is documented, use the earlier release. If schema compatibility is uncertain,
recover the pre-upgrade backup into a fresh environment rather than starting an older app
against a newer database. PostgreSQL major upgrades require a planned dump/restore or
`pg_upgrade`; changing its tag alone is not a valid data upgrade.

- **Workspace does not load:** check Compose `ps`, then `logs --since 10m web api migrate`.
  Verify the web port is free and the customer override was applied. Do not expose service ports
  to work around a dependency failure.
- **Sign-in or write returns 403:** verify the actor’s bundle and exact workbench origin, then
  sign in again if the session changed. A denied operation is not resolved by bypassing CSRF.
- **Assistant says busy (429):** wait for `Retry-After` seconds on the API, or retry shortly in
  the UI. The defaults are 20 accepted starts per rolling minute and 2 in-flight requests,
  shared across all local browsers; throttled requests do not reach Ollama. They are startup
  settings (`ASSISTANT_STARTS_PER_MINUTE`, `ASSISTANT_CONCURRENT_REQUESTS`).
- **Readiness shows Ollama/model failure:** check `ollama list`, ensure the active model is
  installed locally, and confirm the API can reach host Ollama. Never use a cloud model.
  `ai_backend_timeout` is a request limit, not a prompt publishing problem; compare the
  failing configuration with the last working revision.
- **Traces unavailable:** check `docker compose -f docker-compose.yml -f compose.handover.yml
  logs --since 10m jaeger api` and the Jaeger query configuration. An empty successful search
  is different from an unavailable trace store. Use reference IDs and stable error codes when
  escalating; never include question text, credentials, dumps or raw logs in a ticket.

## Run the connected demonstration

Use the [Project 12 demo script](project12/DEMO_SCRIPT.md) and
[operational reconciliation](project12/OPERATIONS_RECONCILIATION.md). Run on a verified
disposable synthetic environment only; do not lower the timeout or publish a draft on a
retained installation. After the drill, check the original prompt version and compare the
restored runtime values against the pre-drill working revision. The
[Phase 5 report](evidence/phase5/REPORT.md) and [walkthrough](DEMO.md) are historical; neither
establishes backup/restore or customer acceptance.
