# Project 12: remediation, limitations and release readiness

## Release-readiness assessment

| Gate | Status | Basis |
|---|---|---|
| **FDE demonstration** | **Ready** | Priority scenarios pass live on a disposable stack (evidence report, section 4); local static checks, 167 backend and 116 frontend unit tests, 5 browser tests on the stack pass. |
| Full regression gate | **Pending approval** | The guarded verifier (`scripts.verify_phase2 --run-disposable`) has not been re-run on this branch: 46 integration tests, 7 backend E2E tests and the remaining browser journeys were updated but not executed. |
| Customer pilot | Not ready | No human operator has run the scenarios; no baseline exists. |
| Production or unrestricted use | **Not ready** | No approved prompt and model; open governance approvals; deferred security and recovery items (below). |

The engineering demonstration shows that the customer-operated workflows work end to end. It is
not evidence of production readiness, answer quality or business value.

## Remediation in this change

| Problem | Remediation |
|---|---|
| Product drifted into an employee IT help desk | Refocused on AI Operations Hub; IT guided support, fictional channels and summaries removed from the active product (ADR-029) |
| Entry point was the employee chat | `/` opens the workspace; authenticated Overview as landing |
| Engineering labels, repeated disclaimers | Task-language navigation with descriptions; one Preview indicator; restriction stated where it applies |
| Reference use case depended on fictional IT portals and extensions | New organisation-neutral, versioned policy knowledge set with drift test |
| No way to show that a prompt change changes behaviour | TE 1.1 business change and formatting change defined, executed and checked for meaning |
| Interrupted, unreviewed engine change in the working tree | Preserved unmerged (`5c5a4e1`); shared engine left unchanged |

## Remaining limitations

1. **Answer quality.** Prompt v1 with `qwen2.5:1.5b` gave wrong answers in development (1 wrong,
   1 with an invented fact) and unseen validation (2 wrong, 1 unsafe offer to approve a claim) and
   mostly ignored rule-citation and formatting instructions. Fixing this needs a stronger approved
   model or prompt work, followed by a fresh unseen set and human policy-owner review.
2. **Human effort not measured.** Timings are automated; a pilot with customer operators is
   needed before any productivity claim.
3. **Full verifier not re-run** on this branch (approval required).
4. **Heuristic meaning checks** miss acceptable phrasings and cannot detect invented facts;
   replies must still be read.
5. **Single-machine, local deployment**, local accounts, no SSO, no multi-tenancy; scale is not
   benchmarked.
6. **Deferred items from the independent review:** container image advisories, disaster-recovery
   rehearsal, dialog CSP correction, test repeatability; outstanding approvals OA1 to OA3; release
   hold (ADR-027).
7. **No secret scanner on this workstation** (gitleaks not installed).
8. **Cosmetic:** seeded prompts end with a newline that UI-saved versions trim, which shows as one
   removed blank line in comparisons.

## Decisions requiring approval

1. Run the full guarded verifier on this branch (destructive fixture resets and migrations on its
   own new disposable database).
2. Remove disposable stacks no longer needed (`aiops-regression-23fd5fac…`,
   `aiops-regression-9089e5a5…`, and this demonstration's `aiops-regression-6ddd7b87…` after the demo).
3. Push `feature/project12-ai-operations-hub` and open a pull request (`ai_disclosure: required`).
4. Product owner: confirm that the default reference prompt for the retained installation should
   become `business-policy-assistant` when it is next rebuilt. That change is additive (seeding
   inserts a new prompt; nothing existing changes), but it changes what the retained assistant
   answers.
5. Delivery lead: whether to keep or discard the preserved `feature/resolveit-conversation` work.
