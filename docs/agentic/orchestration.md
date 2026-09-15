# Phase G: Agentic Orchestration Backbone

## Purpose

Phase G introduces a deterministic coordination layer above the completed
compliance modules. It accepts an organization request, selects supported
modules, records an inspectable execution plan, routes shared evidence, runs
each module in isolation, and produces one consolidated readiness result.

The implemented flow is:

```text
User / API
  -> Orchestrator
  -> Company and native module contexts
  -> Compliance registry
  -> Module-specific applicability
  -> Non-destructive evidence routing
  -> Deterministic compliance pipelines
  -> Consolidated assessment
```

Critic, remediation, approval, conversational, and report agents are outside
Phase G.

## Compliance registry

`services/compliance_registry.py` contains six canonical pipeline entries:
AOC4, MGT7, ADT1, AGM, MOA, and AOA. MGT7A is a supported alias/branch of the
existing combined MGT-7/MGT-7A pipeline. Each immutable entry exposes its ID,
display name, existing pipeline callable, existing applicability adapter,
supported branches, accepted document roles, aliases, and module version.

The registry stores no statutory rule, threshold, deadline, or evidence
sufficiency test. Duplicate IDs/aliases are rejected and an unknown compliance
raises a bounded `UnknownComplianceError`.

## Request and execution planning

The typed contracts live in `core/orchestration_models.py`. An
`OrchestrationRequest` retains each module's native context under
`module_contexts`; the orchestrator does not flatten these legally meaningful
types into a generic replacement. `requested_compliances` selects explicit
scope. A value of `None` enables automatic mode and considers all registered
modules conservatively.

Before execution, every considered module receives a `ModuleExecutionPlan`
with:

- normalized module and requested identity;
- `REQUIRED`, `NOT_REQUIRED`, or `UNRESOLVED` applicability;
- the module applicability reason;
- immutable evidence references routed to it;
- missing native context fields; and
- `EXECUTE`, `SKIP`, or `REVIEW` action.

Applicability is obtained from the existing module-specific implementation.
Missing or unsupported facts remain `UNRESOLVED`; the orchestrator never
guesses a legal branch. `NOT_REQUIRED` is the only status that safely skips a
module without blocking readiness.

## Evidence routing

The orchestrator builds one shared evidence pool from request documents and
documents already held by native module contexts. Classification/document role
is matched against immutable registry metadata. One evidence record may be
routed to several modules—for example, financial statements to AOC4 and MGT7,
or AGM records to AGM, AOC4, and MGT7. Routing never consumes or removes the
source evidence.

Every decision records document ID, type, source context, filename, digest when
available, and limited provenance. Full extracted text is not written to the
audit trail. Native `DocumentRecord` objects are copied into pipelines that
already use that contract; specialized schedule-based modules retain their own
document adapters and context records.

## Isolation and audit trail

Each pipeline receives a deep-copied context and executes behind its own error
boundary. A module exception becomes a structured execution error and a review
outcome; independent modules continue. An execution exception can never become
`READY_FOR_FILING`.

Ordered, timestamp-free audit events record request receipt, modules considered,
applicability, routed document IDs/types, execution start/completion/error, and
consolidation. Omitting clock time makes the same input/configuration produce an
equal orchestration value. Pipeline-generated ephemeral evaluation IDs are
replaced only in the returned orchestration copy by an input-derived stable ID;
native pipeline behavior and direct outputs are unchanged.

## Consolidated readiness

`services/consolidated_assessment.py` applies fixed precedence:

1. Any required module with `NOT_READY_FOR_FILING` makes the organization
   `NOT_READY_FOR_FILING`.
2. Otherwise, a required module review, unresolved applicability, execution
   error, missing required result, or cross-module inconsistency makes it
   `REVIEW_REQUIRED`.
3. Otherwise it is `READY_FOR_FILING`.

`NOT_REQUIRED` modules do not block. Blocking and review findings remain linked
to their source modules, and execution errors remain separate structured data.
Basic cross-module controls compare explicit company identity, financial year,
and AGM date fields and emit review warnings on disagreement. They are not a
general critic or legal reasoning system.

## Legal decision boundary

**Deterministic compliance pipelines remain the legal decision layer. The
orchestrator coordinates those pipelines.** It cannot promote FAIL or REVIEW to
PASS, fabricate evidence, bypass validators, or introduce statutory rules.
Phase G has no LLM or model-provider dependency.

## Demo

Run:

```powershell
python scripts/run_orchestration_demo.py
```

The synthetic demo prints module applicability/readiness, overall readiness,
blocking and review findings, cross-module warnings, and an audit summary.

## Known Phase G limits

- Specialized native document schedules are not rebuilt from generic records;
  their existing loaders/adapters remain authoritative.
- Cross-module checks cover only explicit identity, financial-year, and AGM-date
  consistency.
- Automatic scope considers every supported module but cannot infer missing
  native legal contexts, so those modules remain reviewable.
- No critic, remediation, human approval, report, or conversational agent is
  implemented in this phase.

