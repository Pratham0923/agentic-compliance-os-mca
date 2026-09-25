"""Deterministic organization-level readiness aggregation."""

from __future__ import annotations

from core.models import Finding
from core.orchestration_models import (
    ApplicabilityStatus, ConsolidatedAssessment, ConsolidatedReadiness,
    ModuleExecutionResult, OrchestrationWarning,
)


def _review_finding(module_id: str, rule_id: str, message: str) -> Finding:
    return Finding(
        finding_id=f"ORCHESTRATION:{module_id}:{rule_id}", compliance=module_id,
        rule_id=rule_id, rule_type="ORCHESTRATION_CONTROL", status="REVIEW",
        severity="REVIEW", title="Orchestration review required", message=message,
        source={"layer": "ORCHESTRATION"},
    )


def consolidate(
    module_results: tuple[ModuleExecutionResult, ...] | list[ModuleExecutionResult],
    *,
    cross_module_findings: tuple[OrchestrationWarning, ...] = (),
) -> tuple[str, tuple[Finding, ...], tuple[Finding, ...]]:
    """Return overall readiness and classified findings using fixed precedence."""
    blocking: list[Finding] = []
    review: list[Finding] = []
    required_not_ready = False
    needs_review = bool(cross_module_findings)

    for execution in module_results:
        status = execution.plan.applicability_status
        if status is ApplicabilityStatus.NOT_REQUIRED:
            continue
        if execution.execution_error is not None:
            needs_review = True
            review.append(_review_finding(
                execution.module_id, "ORCH-EXECUTION-ERROR",
                f"{execution.execution_error.error_type}: {execution.execution_error.message}",
            ))
            continue
        if status is ApplicabilityStatus.UNRESOLVED:
            needs_review = True
            review.append(_review_finding(
                execution.module_id, "ORCH-APPLICABILITY-UNRESOLVED", execution.plan.reason,
            ))
            continue
        result = execution.compliance_result
        if result is None:
            needs_review = True
            review.append(_review_finding(
                execution.module_id, "ORCH-RESULT-MISSING", "Required module produced no compliance result.",
            ))
            continue
        if result.readiness == ConsolidatedReadiness.NOT_READY_FOR_FILING.value:
            required_not_ready = True
        elif result.readiness != ConsolidatedReadiness.READY_FOR_FILING.value:
            needs_review = True
        for finding in result.findings:
            if finding.status == "FAIL" and finding.severity == "ERROR":
                blocking.append(finding)
            elif finding.status == "REVIEW" or finding.severity == "REVIEW":
                review.append(finding)

    if required_not_ready or blocking:
        overall = ConsolidatedReadiness.NOT_READY_FOR_FILING.value
    elif needs_review or review:
        overall = ConsolidatedReadiness.REVIEW_REQUIRED.value
    else:
        overall = ConsolidatedReadiness.READY_FOR_FILING.value
    return overall, tuple(blocking), tuple(review)
