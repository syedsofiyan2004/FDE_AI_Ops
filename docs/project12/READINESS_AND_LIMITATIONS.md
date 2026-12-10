# Project 12: remediation, limitations and release readiness

## Release-readiness assessment

| Gate | Status | Basis |
|---|---|---|
| **FDE demonstration** | **Delivered (owner-reported, 10 December 2026)** | [Engineering rehearsal](OPERATIONS_RECONCILIATION.md) separately records the bounded workflow; [handover](ENGINEERING_HANDOVER.md) records presenter feedback and restored state. |
| Full regression gate | Passed in one uninterrupted disposable run | [10 December closeout and prior failures](GUARDED_REGRESSION.md): static and build checks; 167 backend unit, 46 integration, 7 backend E2E, 116 frontend unit and 18 browser tests passed. Used-storage repeatability is not established. |
| Customer pilot | Not ready | No customer operator acceptance session or human effort baseline is documented. |
| Production or unrestricted use | **Not ready** | No approved prompt and model; open governance approvals; deferred security and recovery items (below). |

The [presentation handoff](PRESENTATION_HANDOFF.md) identifies the running disposable stack.
The engineering rehearsal is not evidence of production readiness, broad answer quality or
business value. The [original evidence report](../evidence/project12/REPORT.md) is historical.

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
3. **Heuristic meaning checks** miss acceptable phrasings and cannot detect invented facts;
   replies must still be read.
4. **Single-machine, local deployment**, local accounts, no SSO, no multi-tenancy; scale is not
   benchmarked.
5. **Deferred items from the independent review:** component advisory disposition, disaster-recovery
   rehearsal, dialog CSP correction, test repeatability and the [outstanding approvals](../DISCOVERY.md#8-outstanding-approvals).
   The release hold (ADR-027) remains.
6. **Secret scan and editor controls are separate.** Current offline Gitleaks results and the
   unresolved editor and repository protection checks are in [closeout checks](CLOSEOUT_CHECKS.md).
7. **Cosmetic:** seeded prompts end with a newline that UI-saved versions trim, which shows as one
   removed blank line in comparisons.

## Decisions requiring approval

1. Product owner: confirm that the default reference prompt for the retained installation should
   become `business-policy-assistant` when it is next rebuilt. That change is additive (seeding
   inserts a new prompt; nothing existing changes), but it changes what the retained assistant
   answers.
2. Delivery lead: whether to keep or discard the preserved `feature/resolveit-conversation` work.
