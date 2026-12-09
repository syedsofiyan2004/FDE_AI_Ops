# Application integrity remediation gate

Scope: findings 1, 2, 3, 6, 7 and 8 of the [independent release review](../../reviews/2026-12-09-independent-release-review.md).
Customer handover and employee release remain on hold. Source changes have not been deployed to
the retained installation. No model or prompt was approved, and no retained prompt was changed,
published or re-evaluated. Publication tests used new synthetic drafts on disposable databases.

## 1. Protect retained databases and evaluation evidence

The verifier no longer changes the ordinary Compose project or loads its `.env`. Each run
uses a fresh project, distinct database and credentials, separate PostgreSQL and Jaeger
volumes, local image tags and loopback endpoints. Before resetting fixture rows or running
Alembic, it checks the exact target, Docker volume ownership, port binding, and a random
database marker. Alembic checks the marker on its migration connection and refuses
`aiops_hub_test` independently. E2E clients check that their endpoints belong to the run.

[Baseline](retained-before.txt) and [post-static snapshot](retained-after-static.txt) capture
prompt UUIDs, text hashes, active state, runtime revision UUIDs, settings fingerprints, lineage
and application row counts in both retained databases using read-only transactions. The ordinary
database is still at v1. The research database retains prompt v1 active, drafts v2–v4 including
candidate B, and runtime history v1–v3 with v3 active. `evaluations/` is unchanged. The operator
preflight [refused `aiops_hub`](operator-preflight/retained-wrong-db-refused.txt) as the expected
source because the API serves `aiops_hub_test`; it
[accepted the matching name](operator-preflight/retained-effective-db-confirmed.txt) in a
read-only check. No backup or restore ran.

Unit checks reject ordinary/research/wrong-run names and a mismatched ownership marker. The
[wrong-target probe](wrong-target/wrong-target-refused.txt) entered both actual pytest paths
(fixture reset and Alembic downgrade); both refused the fabricated target before Docker or
database access. A [run interrupted after storage verification](injected-interruption/11b-verify-storage.txt)
exited 130; its [post-interruption snapshot](retained-after-injected-interruption.txt)
matched the baseline byte-for-byte. The [live database suite](full-run-05/12-backend-integration.txt)
passed all 46 tests on its own verified PostgreSQL and Jaeger volumes, including downgrade,
upgrade and drift checks. See the run and cleanup disposition below.

## 2. Navigate to the recorded revision

New traces carry prompt and configuration version UUIDs, using existing database identities.
Trace and audit links carry number plus UUID; registry pages show no selected revision or
substituted-row actions for a missing/mismatched link. Legacy traces remain readable and state
when no revision identity was recorded. Handover uses a separate trace volume by default.
Unit/UI checks cover matching, missing, reused-number/different-ID and legacy links. A live
integration test checked the UUID read from Jaeger against the runtime registry. The
[connected browser journeys](full-run-05/19-frontend-e2e.txt) passed, including J1 tracing
a reference to both exact revisions and restoring the analyst's search on Back.

## 3. Enforce customer model deployment eligibility

Customer mode defaults to an empty deployment catalog. `/api/tags` is queried fresh; an exact
operator-pinned tag and manifest digest must match for catalog, save, restore and execution.
Cloud names and remote markers remain prohibited; the tested research-only 3B tag family and
digest are denied even if entered into the customer policy. Historical configuration stays
readable. Unit tests cover correct synthetic pins, digest replacement, research-only aliases
and remote entries. The live integration suite passed the catalog, save, restore and execution
denials and confirmed that historical configuration was unchanged. In the actual customer mode,
the [loopback-only handover smoke](full-run-05/23-handover-port-check.txt) refused execution
with a real reference and showed the expected readiness failure. The separate synthetic
overlay used for the recovery walkthrough grants no deployment eligibility.

The 1.5B/v1 control remains synthetic, candidate B remains unpublished, and the revealed holdout
was not used as an acceptance set. Employee advice still requires a fixed model, prompt and
settings, unseen repeated cases, review by the human policy owner, and no critical failures.

## 6. Own and sanitize traces

The HTTP boundary starts a sampled root in an empty context, including on the direct API,
and preserves normal parenting internally to engine, database and HTTP client spans. The
adapter, exporter and Explorer suppress unsupported provider finish reasons and unexpected
provider fields. Unit tests exercise both incoming sampling flags and an unexpected provider
value in exported spans and stored trace rendering. The
[direct API and live Jaeger check](full-run-05/trusted-trace-references.json) confirmed
that both incoming sampling flags produced distinct, resolvable local references and that
the engine span remained a child of the application-owned HTTP root.

## 7. Reject stale publication and rollback

Both use the locked prompt transaction to compare the reviewed active version UUID, or explicit
null for first publication. A stale request fails before lifecycle and audit writes; the dialog
can reload and shows the newly active version before a new confirmation. UI/unit checks cover
the contract and reload. The disposable PostgreSQL suite passed concurrent publication, stale
rollback with unchanged audit state, required explicit null for first publication and successful
audited fresh confirmation. The [browser suite](full-run-05/19-frontend-e2e.txt) also exercised
the publish and rollback dialogs, the following employee execution, and the audit trail.

## 8. Align request limits and safe errors

The UI counts Unicode code points. The final nginx and API cap is 512 KiB, sufficient for
compact JSON containing the largest supported message and history even with supplementary
characters fully escaped. The API also bounds streamed bodies. Readiness failures keep
their check names and the actual request reference. Proxy-generated errors have no reference.
Unexpected-error logs contain only the stable code, exception class and real reference.
Unit checks cover truncated and escaped Unicode history, streamed oversize, invalid input and
sanitized error logging. Live integration passed dependency and timeout checks. The first
complete run [accepted a 120,406-byte UTF-8 request and distinguished proxy and API size errors](full-run-05/request-size-boundary.json).
Stopping only that run's API confirmed the [safe, reference-free nginx 502](full-run-05/19c-edge-unavailable-contract.txt).

## Verification and disposition

Restricted operations were approved for verified disposable projects only. The first attempts
exposed an outdated configuration UUID assertion, an image export race on the shared
API/migration tag, and missing disposable Compose variables in read-only E2E diagnostics.
Those were corrected without weakening checks or accessing any retained data for tests.

[Run 05](full-run-05/) passed the entire verifier: 157 backend and 92 frontend unit tests,
46 live integrations, 7 backend E2Es, 13 ordinary browser E2Es (including J1–J4), the
unavailable-Jaeger browser test, and the synthetic handover recovery/audit browser test.
Ruff, strict mypy, ESLint, TypeScript, the frontend build and both Docker builds passed.
[Run 06](full-run-06/) also passed 158 backend unit tests and 46 integrations, but Compose
timed out waiting for the web container. A later read-only check found it healthy; the
[targeted live check](targeted-final-size/request-size-boundary.json) accepted 480,406 bytes
of escaped Unicode history and rejected exactly 524,289 bytes at both boundaries. The
API error's trace resolved in Jaeger; the nginx error had no trace. The
verifier now rechecks ownership and retries that specific startup timeout once. Run 06
does not count as a complete pass.

[Run 08](full-run-08/) was the second complete pass, on a fresh project with separate volumes.
Final results: 158 backend unit tests, 92 frontend unit tests, 46 live integrations, 7 backend
E2Es and 15 browser E2Es. The browser count includes J1–J4 in the ordinary layout, the
unavailable-Jaeger test, and the synthetic handover recovery/audit test. Static checks and
builds passed. The [final wire test](full-run-08/request-size-boundary.json) reproduced the
exact boundary results, and the [customer-mode smoke](full-run-08/23-handover-port-check.txt)
again confirmed loopback web-only publication and refusal to execute with no approved model.

After both passes and scoped cleanup, the [final retained snapshot](retained-after-regression.txt)
matched the [baseline](retained-before.txt) byte-for-byte. The evaluations and prior tracked
evidence match the reviewed baseline. Cleanup was limited to the approved run-owned containers,
networks, volumes and image tags. None of those resources remain; the retained stack still runs.

The six scoped findings are technically remediated. No remote push occurred. This gate
does not authorize deployment, customer handover or employee use.

Container advisories, disaster recovery rehearsal, governance sign-off and dialog CSP correction
are deferred as requested.
