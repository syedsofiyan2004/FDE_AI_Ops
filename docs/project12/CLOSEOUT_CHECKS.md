# Project 12 closeout verification — 10 December 2026

Scope: final synthetic FDE POC only. No source changes to the application, model policy,
seed prompts, migrations, dependencies or container pins. No remote deployment, retained
database writes or removal of previous evidence. The submission branch adds only documentation
and evidence. The [handover](ENGINEERING_HANDOVER.md) identifies source and live image IDs.

## Startup and mandatory workflows

- **Current readback:** the API served the presentation's run-owned database; the PostgreSQL
  run marker matched the Compose project and both named volume mounts and labels were verified.
  Compose 2.40.3 reported API, web, PostgreSQL and Jaeger healthy, all published ports
  loopback-only. `/admin` and `/reference` returned HTTP 200; readiness reported database,
  Ollama, model and active prompt OK. All 57 deployed backend application Python files matched
  current upstream `main` after line-ending normalization. The served assets
  `index-BCa2sdnQ.js` and `index-DL8DXDaZ.css` matched the clean upstream build byte for byte.
  The presenter and retained container IDs, start times and restart counts were unchanged
  before and after the guarded run. Post-run readback still showed prompt v1, config v7 and
  four OK readiness checks on the presenter stack.
- **Restored baseline:** a read-only database digest of active Policy Assistant v1 matched
  the committed seed's bytes. Runtime v7 is a restore from v5 and its full settings equal
  seed v1: `qwen2.5:1.5b`, temperature `0.2`, 512 output tokens, timeout 120 seconds, keep-alive
  `10m`. A fresh synthetic answer and its stored trace corroborated the active prompt and
  configuration.
- **Reproducible startup:** the approved clean checkout completed its
  [pinned image build](../evidence/project12/closeout-2026-12-10-full-01/14a-build-disposable-images.txt)
  and [fresh startup and migrations](../evidence/project12/closeout-2026-12-10-full-01/14-compose-up-application.txt).
  Fully disconnected boot was not tested. See the [demonstration script](DEMO_SCRIPT.md#before-you-present-10-minutes).
- **Three mandatory capabilities:** [recorded results and screenshots](README.md#success-criteria-and-evidence)
  establish the prompt draft/publication/rollback, genuine trace investigation and
  versioned runtime change/restore workflows. Closeout did not publish or repeat the timeout
  drill on the running presentation stack. A failed formatting criterion and model quality
  failures remain in the [operational record](OPERATIONS_RECONCILIATION.md).

## Regression status

- **Fresh, same source tree as current upstream `main`:** [static and unit captures](../evidence/project12/closeout-2026-12-10-static/)
  passed Ruff lint/format, strict mypy, ESLint, TypeScript, 167 backend unit and 116 frontend
  unit tests. That invocation did not install dependencies, build production assets or run
  integration/E2E.
- **Isolation negative control:** the [wrong-target capture](../evidence/project12/closeout-2026-12-10-wrong-target/wrong-target-refused.txt)
  rejected a mismatched generated DB name at fixture setup, before a DB connection or any
  mutation. The underlying selector's two setup errors are the intended rejection, not two
  successful integration tests. No retained or presentation target was probed this way.
- **Uninterrupted rerun: passed (exit 0)** in one approved invocation from a fresh checkout of
  `18e9d8c`. [Full evidence](../evidence/project12/closeout-2026-12-10-full-01/).
  The verifier [confirmed storage first](../evidence/project12/closeout-2026-12-10-full-01/11b-verify-storage.txt);
  the two volume labels, loopback port bindings and SQL marker were also verified separately.
  Static checks and build passed; **167 backend unit, 46 integration, 7 backend E2E,
  116 frontend unit and 18 browser tests** passed (16 standard, one trace-store outage,
  one synthetic recovery/audit). The edge returned a safe 502; the
  [customer profile](../evidence/project12/closeout-2026-12-10-full-01/23-handover-port-check.txt)
  exposed only loopback web and denied inference without an approved model.
  The Python licence report completed; it is an inventory, not sign-off.
  Synthetic test mutations were confined to `aiops-regression-679d6fc9eba0404da1a63676`;
  the project and volumes were left intact. No model or prompt was approved or released.
- **Prior aggregate evidence:** [guarded regression](GUARDED_REGRESSION.md) records 46 live
  integration, 7 backend E2E and 18 browser passes across runs as well as static/build checks.
  Failures, timeouts and interrupted runs remain available. Those earlier results are distinct
  from the uninterrupted closeout run.

## Secret scan, exclusions and repository protection

- **Git history:** local pinned Gitleaks 8.30.1 reported zero leaks (exit 0; 35 scanned commits,
  about 11.70 MB). It ran offline, read-only, with redaction, mounting only `.git`. Scope:
  all local refs plus the current GitHub `main` SHA, including merge diff traversal. This
  did not inspect `.env`, the private synthetic credential file, retained databases or the
  untracked briefing material and archive outside the submission.
- **Closeout working files:** the same scanner reported zero leaks in the final 69 allowlisted
  submission documents and fresh text captures (about 385 KB). Only those files were mounted
  read-only. Screenshots were not OCR-scanned.
- **Editor:** the checkout's `.cursorignore` is empty (zero bytes), untracked and absent from
  current upstream `main`. The editor denied the attempted update; the file was not bypassed
  or modified. `git check-ignore` verified `.env`, generated test output, the synthetic
  credential-file path pattern and key files are ignored by Git; `.env.example` is not ignored.
  A sample `.dump` path was not ignored. Git exclusions are not evidence of an effective
  explicit editor exclusion. **NFR-SEC-02 remains open.** The owner must supply and verify the
  tracked editor exclusions before claiming this control. Keep local credentials, backups and
  unreconciled root briefing files out of the submission.
- **Hosted controls:** GitHub secret scanning, push protection, branch protection and review
  ownership were not attested. No tracked CODEOWNERS was present on current upstream `main`.
  The local scan is not evidence that these controls are enabled.

## Current dependencies and container advisories

Same application lockfiles as the demonstrated build. Checks use public registry or advisory
metadata; no app payloads or credentials were submitted. Results are dated observations, not
proof that a vulnerability is reachable or absent.

- **Python:** PyPI version-specific metadata checked 67 of 67 public distributions in
  `backend/uv.lock`, with zero active advisories returned. **npm:** public `npm audit
  --package-lock-only` reported zero advisories for the 356 dependencies in its lockfile
  inventory. No lockfile was changed; the prior [licence register](../DECISIONS.md) and its
  flagged obligations still apply.
- **API OS:** [Debian trixie tracker](https://security-tracker.debian.org/tracker/data/json)
  against 87 binary packages from 61 installed sources: 23 below-fixed source/advisory matches
  (`glibc`, `libzstd`, `openssl`, `shadow`), 60 open source/advisory matches and two undetermined
  records excluded. The comparison used `dpkg --compare-versions`, excluding tracker entries
  marked unimportant. Examples: [CVE-2026-100290](https://security-tracker.debian.org/tracker/CVE-2026-100290)
  (`glibc`) and [CVE-2026-107493](https://security-tracker.debian.org/tracker/CVE-2026-107493)
  (`openssl`). This current tracker methodology is not directly comparable with the earlier
  debsecan count.
- **Alpine OS:** [Alpine main/community SecDB](https://secdb.alpinelinux.org/) and native APK
  version comparison: web 3.24.4 had **7** below-fix records (59 installed origins, 315
  comparisons); PostgreSQL 3.25.0 had **0** (43 origins, 226 comparisons); Jaeger 3.24.2 had **7**
  (10 origins, 75 comparisons). A fix record may group several CVEs. This comparison does not
  certify the installed nginx, PostgreSQL or Jaeger executables.
- **Jaeger executable:** actual Go build metadata queried against [OSV](https://osv.dev/):
  333 module/stdlib records, eight matched, including `stdlib 1.27.3`
  ([GO-2026-6859](https://pkg.go.dev/vuln/GO-2026-6859)) and collector `exporterhelper 0.163.0`
  ([GHSA-cx3c-rmcx-ff35](https://osv.dev/vulnerability/GHSA-cx3c-rmcx-ff35)).
- **Host Ollama:** OSV's top-level `github.com/ollama/ollama` query for observed `0.40.21`
  returned nine IDs, including [GO-2026-5750](https://pkg.go.dev/vuln/GO-2026-5750). This was a
  package version match, not a Windows binary, feature applicability or reachability analysis.
- **Not covered:** a complete SBOM and cross-ecosystem scan of every build stage and bundled
  runtime (including native libraries), full host/Ollama dependencies, CVE reachability and
  licence sign-off. Before proposing a release, engineering and IT Security must triage the
  matches for the exact proposed build, then revalidate any pin refresh. No upgrade was taken
  merely to change the checklist result.

## Independent review disposition

Numbering follows the [independent review](../reviews/2026-12-09-independent-release-review.md);
[ADR-027](../DECISIONS.md#adr-027-application-integrity-boundaries) records the intervening
integrity changes. This closeout did not reopen application feature scope.

1. **Retained DB isolation:** repaired in the guarded path. Current wrong-target refusal and
   presenter storage identity verified. No retained registry read, pre/post hash comparison or
   migration was required or performed during closeout.
2. **Exact trace history:** stored IDs are checked; a legacy trace without identity cannot
   select an unverified revision. Rehearsal and current smoke corroborate known good exact
   identities; not a new test matrix for every legacy/mismatch case.
3. **Model eligibility and advice:** separate customer digest policy with empty default and
   research denial already implemented; historical handover verified denial. Answer correctness
   and human approval remain open. The closeout customer profile reverified default denial.
   No unrestricted publication.
4. **Image advisories:** open; updated triage input above, no production security clearance.
5. **Editor, repository and governance:** history scan passed; explicit editor protections,
   hosted settings and the [named approvals](../DISCOVERY.md#8-outstanding-approvals) remain open.
6. **Telemetry ownership and scrubbing:** ADR-027 mitigations are in source and regression
   coverage. The current genuine trace was content-attribute free; this was not a new
   comprehensive telemetry privacy assessment.
7. **Stale prompt intent:** active revision identity is checked under lock in the existing
   implementation; guarded regression covers concurrent/stale updates.
8. **Size and error contracts:** shared cap and honest pre-API errors are in the existing
   implementation; the closeout capture includes the request boundary and safe edge 502.
9. **Disaster recovery:** separate handover profile and runbook exist; end-to-end backup/restore
   and sole-admin recovery remain unproven. A runtime settings restore does not cover them.
10. **Test repeatability and dialog CSP:** one clean uninterrupted rerun passed; two consecutive
    runs on used disposable storage were not verified. The dialog style/focus
    compatibility item remains deferred; CSP was not relaxed.

**Gate:** suitable as the record of a successfully presented, bounded local POC, with the
qualifications above. It is not a clean security bill, full AC-P12 sign-off, customer acceptance
or production approval. OA1–OA6 remain as recorded; no approval is inferred here.
