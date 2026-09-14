# Phase H: Deterministic Decision Support

## Purpose and boundary

Phase H extends the Phase G consolidated assessment with verification,
remediation planning, auditable human decisions, and structured report
generation:

```text
Orchestration
  -> Consolidated assessment
  -> Critic verification
  -> Remediation plan
  -> Human review
  -> Final structured report
```

Deterministic compliance pipelines remain authoritative. Phase H components
inspect, explain, recommend, and escalate. They do not introduce legal rules,
fabricate evidence, suppress conflicts, bypass validators, or turn FAIL/REVIEW
into PASS.

## Critic role

`agents/critic_agent.py` verifies internal safety invariants around a
`ConsolidatedAssessment`. It checks required-module execution, mandatory-rule
coverage for READY results, blocking and review findings, recorded evidence
gaps, expected provenance, unresolved applicability, and Phase G identity,
financial-year, and AGM-date conflicts.

Its typed verdict is `VERIFIED`, `REVIEW_REQUIRED`, or `BLOCKED`. The critic
stores original machine readiness separately from effective readiness and uses
a monotonic policy: effective readiness may remain unchanged or worsen, never
improve. A hidden blocking FAIL or missing required result is critical and
blocked. A material unresolved review or cross-module contradiction remains
review-required.

## Remediation role

`agents/remediation_agent.py` transforms preserved deterministic findings,
execution errors, and critic issues into stable `RemediationAction` records.
Actions identify priority, module, issue, requested corrective step, evidence
needed, responsible human role, blocking status, and source rule IDs.

Wording is template-driven from rule IDs and issue categories. It can request a
missing attachment, identity reconciliation, controlling-date evidence,
extraction/provenance verification, or case-specific professional review. It
does not recommend automatic filing or claim that an action establishes legal
correctness. A clean verified assessment produces no fabricated actions.

## Human approval

`services/human_approval_service.py` records these reviewer actions:

- `APPROVE_REPORT`
- `REQUEST_MORE_EVIDENCE`
- `ESCALATE_LEGAL_REVIEW`
- `REJECT_ASSESSMENT`
- `ACKNOWLEDGE_BLOCKER`

Reviewer ID, explicit timestamp, reason, affected modules, requested evidence,
previous state, resulting state, and machine readiness are retained. Approval
is allowed only for a critic-verified `READY_FOR_FILING` assessment.
Acknowledging a blocker closes the review record; it does not remove the
blocker or change `NOT_READY_FOR_FILING`.

The machine assessment and human decision are separate fields. Human actions
never mutate module findings, consolidated readiness, critic issues, or source
evidence.

## Workflow states

Workflow status is operational state, not legal readiness. The supported
states are:

- `ASSESSED`
- `CRITIC_REVIEWED`
- `REMEDIATION_REQUIRED`
- `AWAITING_HUMAN_REVIEW`
- `APPROVED_FOR_REPORT`
- `ESCALATED`
- `CLOSED`

For example, a machine assessment can remain `NOT_READY_FOR_FILING` while its
workflow becomes `CLOSED` after a reviewer acknowledges the blocker.

`services/agentic_workflow_service.py` composes the independently testable
Phase G orchestrator, critic, remediation planner, approval service, and report
agent. It does not merge their responsibilities.

## Report generation

`agents/report_agent.py` creates a typed `AgenticReport` with distinct sections
for company summary, assessed scope, module outcomes, consolidated readiness,
blocking findings, review findings, evidence/provenance summaries,
cross-module issues, critic results, remediation actions, human decision,
audit trail, and limitations.

Reports serialize deterministically to dictionaries and JSON and render to
terminal-friendly Markdown. Deterministic findings, critic observations,
remediation suggestions, and human decisions remain separate; none is rewritten
as another.

Every report carries this standard disclaimer:

> This prototype supports pre-filing assessment only. It does not submit MCA
> forms, does not execute DSC, and does not replace CA, CS, or legal professional
> judgment.

## Audit trail

Phase G audit events are retained and Phase H adds `CRITIC_STARTED`,
`CRITIC_COMPLETED`, `REMEDIATION_GENERATED`, `HUMAN_REVIEW_REQUESTED`,
`HUMAN_ACTION_RECORDED`, and `REPORT_GENERATED`. Human events retain explicit
review timestamps. Automated deterministic events omit wall-clock timestamps,
which supports reproducible output. Audit details contain identifiers, states,
counts, and decisions—not full document contents.

## Phase H limitations

- No conversational interface, LLM, external provider, RAG, or natural-language
  planner is present.
- Remediation templates are bounded operational suggestions, not legal advice.
- Authentication and reviewer authorization are prototype identifiers only.
- Reports support dict, JSON, terminal text, and Markdown; PDF/Word export is
  deferred.
- Cross-module verification remains limited to Phase G structured conflicts.

