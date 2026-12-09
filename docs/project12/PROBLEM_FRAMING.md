# Project 12: problem framing and stakeholders

## Assignment (verbatim)

> A UI where the customer's IT team manages prompts, views OpenTelemetry traces and updates
> configs without filing a ticket.
>
> You build deployments that scale, not permanent consulting dependencies.

## The problem

After an AI application is delivered, routine changes often go back to the team that built it:
adjusting business instructions, checking why an answer went wrong, changing a timeout, or proving
who changed what. Each request is a ticket and a wait, and the delivery team becomes a permanent
dependency. Project 12 removes that dependency **for the supported operations** by giving the
customer's IT team a workspace that does them safely and visibly.

This is a hypothesis about customer operations, not a measured claim. There is no verified
historical export of AI maintenance requests, so no frequency, handling time or saving is stated.
The operational scenarios in `docs/operations/` are constructed acceptance scenarios, not tickets.

## What the product is, and is not

| Is | Is not |
|---|---|
| **AI Operations Hub**: a customer-owned administration workspace for an AI application | An employee IT help desk or ticketing system |
| A **reference application** (Policy Assistant) that produces genuine executions to change, trace and recover | A production assistant approved for unrestricted use |
| Local-first: React, FastAPI, PostgreSQL, Ollama, OpenTelemetry, Jaeger, Docker Compose | A cloud service, RAG platform or model-training pipeline |

## Stakeholders

| Persona (bundle) | Needs | What the product gives them |
|---|---|---|
| Customer AI application owner / Administrator (`administrator`) | Own routine runtime changes and recovery; control who can do what | Runtime Configuration (save, review, restore, no restart), Access Management, Overview readiness |
| Prompt manager (`prompt_manager`) | Change business instructions and check the effect before users see it | Prompt Management (immutable versions, copy to draft, compare, publish/rollback with note and stale-check), Playground |
| Support analyst (`support_analyst`) | Diagnose a reported answer or failure without code, logs or the vendor | Reference ID lookup, Observability filters, failure explanations, exact historical revision links |
| Auditor (`auditor`) | Know who changed what, when and why | Read-only Change History with before/after values |
| Reference application user | Ask a question, get an answer and a reference ID to report | Policy Assistant (no sign-in, nothing stored) |
| Forward-deployed engineer | Hand over bounded operations and leave | Runbook, disposable demo stack, documented limits and escalation for unsupported changes |
| Minfy IT Security / delivery lead | Governance, approvals | AGENTS.md profile, outstanding approvals OA1 to OA3 |

## Scope boundaries

In scope: the three mandatory capabilities (manage prompts, view genuine OpenTelemetry traces,
update runtime configuration) and the connected workflows that make them safe: draft testing,
publication and rollback, exact historical identity, failure diagnosis and recovery, role-based
access and audit.

Removed as outside the assigned scope (ADR-029): IT guided troubleshooting decision trees,
fictional support channels and extensions, ticket-style support summaries, IT action interception,
repeated synthetic-data warnings, and the interrupted employee-conversation work (preserved
unmerged in commit `5c5a4e1`).

Not built (unchanged out-of-scope list): ticketing, analytics dashboards, RAG, vector databases,
model training, SSO, multi-tenancy, streaming, cloud deployment.

## How value should be measured (not yet measured)

Run the priority scenarios with a real customer operator. Record completion, elapsed time,
interactions, assisted steps and failures, and compare with a real baseline of engineering
handling time if one becomes available. Automated browser timings (in the evidence report) show
the workflows complete without developer help; they are not human effort.
