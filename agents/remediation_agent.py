"""Deterministic remediation planning from preserved machine/critic findings."""

from __future__ import annotations

from core.decision_support_models import (
    CriticResult, IssueSeverity, RemediationAction, RemediationPlan, RemediationPriority,
)
from core.orchestration_models import ConsolidatedAssessment


_ORDER = {RemediationPriority.CRITICAL: 0, RemediationPriority.HIGH: 1,
          RemediationPriority.MEDIUM: 2, RemediationPriority.LOW: 3}


def _priority(severity, *, blocking=False):
    if blocking and severity == "ERROR":
        return RemediationPriority.HIGH
    return {"CRITICAL": RemediationPriority.CRITICAL, "HIGH": RemediationPriority.HIGH,
            "ERROR": RemediationPriority.HIGH, "REVIEW": RemediationPriority.HIGH,
            "MEDIUM": RemediationPriority.MEDIUM, "WARNING": RemediationPriority.MEDIUM,
            "LOW": RemediationPriority.LOW, "INFO": RemediationPriority.LOW}.get(
                str(severity), RemediationPriority.MEDIUM)


def _classify(module, rule_id, message, status, severity):
    text = f"{rule_id} {message}".upper()
    blocking = status == "FAIL" and severity == "ERROR"
    priority = _priority(severity, blocking=blocking)
    role, evidence = "Compliance reviewer", ()
    if any(token in text for token in ("CONFIDENCE", "EXTRACTION", "OCR", "PROVENANCE", "UNIDENTIFIED")):
        action = "Verify extraction against the source document and attach page-level provenance."
        evidence = ("Readable source document", "Page-level provenance")
        role = "Evidence reviewer"
        priority = RemediationPriority.MEDIUM if not blocking else priority
    elif any(token in text for token in ("DOCUMENT", "DOC-", "ATTACH", "MISSING FILE", "NOT SUPPLIED")):
        action = "Supply the identified missing or corrected source document and rerun the deterministic module."
        evidence = ("Requested source document with traceable provenance",)
    elif any(token in text for token in ("CIN", "IDENTITY", "COMPANY NAME")):
        action = "Verify company identity against authoritative records and correct the inconsistent input or document."
        evidence = ("Authoritative company identity record", "Corrected source document")
        role = "Company Secretary"
    elif any(token in text for token in ("DEADLINE", "DUE DATE", "LATE", "TIMELINESS")):
        action = "Verify the controlling date evidence and rerun the module deadline calculation."
        evidence = ("Dated event and filing records",)
        role = "Company Secretary"
    elif any(token in text for token in ("LEGAL", "GATE", "APPLICABILITY", "BRANCH", "REGIME")):
        action = "Escalate the unresolved legal branch to a qualified Company Secretary or legal reviewer."
        evidence = ("Case-specific legal review record",)
        role = "Company Secretary / Legal reviewer"
    elif "AGM" in text and any(token in text for token in ("DATE", "CONTRADICTION", "MISMATCH")):
        action = "Reconcile the AGM date against notice, minutes, resolutions, and filing declarations."
        evidence = ("AGM notice", "AGM minutes or resolution")
        role = "Company Secretary"
    else:
        action = "Resolve the preserved deterministic finding and rerun the affected module."
    return priority, action, evidence, role, blocking


def generate_remediation(assessment: ConsolidatedAssessment, critic: CriticResult) -> RemediationPlan:
    if not isinstance(assessment, ConsolidatedAssessment) or not isinstance(critic, CriticResult):
        raise TypeError("assessment and critic must use Phase H typed contracts")
    actions = {}
    for execution in assessment.module_results:
        if execution.execution_error:
            action = RemediationAction(
                f"REMEDIATE:{execution.module_id}:EXECUTION_ERROR", execution.module_id,
                RemediationPriority.CRITICAL, str(execution.execution_error.message),
                "Correct the execution failure and rerun the deterministic compliance pipeline.",
                (), "Technical operator", True, ("ORCH-EXECUTION-ERROR",), ())
            actions[action.action_id] = action
        result = execution.compliance_result
        if result is None:
            continue
        for finding in result.findings:
            if finding.status not in ("FAIL", "REVIEW") and finding.severity not in ("ERROR", "REVIEW"):
                continue
            priority, required, evidence, role, blocking = _classify(
                execution.module_id, finding.rule_id, finding.message, finding.status, finding.severity)
            action = RemediationAction(
                f"REMEDIATE:{execution.module_id}:{finding.finding_id}", execution.module_id,
                priority, finding.message, required, evidence, role, blocking,
                (finding.rule_id,), tuple(sorted(set(critic.evidence_refs))))
            actions[action.action_id] = action
    for issue in critic.issues:
        if issue.code in {"BLOCKING_FAIL_PRESENT", "UNRESOLVED_REVIEW_PRESENT"}:
            continue  # represented directly from its authoritative source finding
        modules = issue.affected_modules or ("ORCHESTRATION",)
        for module in modules:
            priority, required, evidence, role, blocking = _classify(
                module, issue.code, issue.message, "FAIL" if issue.severity is IssueSeverity.CRITICAL else "REVIEW",
                issue.severity.value)
            action = RemediationAction(
                f"REMEDIATE:{module}:CRITIC:{issue.code}", module, priority, issue.message,
                required if required else issue.recommended_action, evidence, role,
                blocking or issue.severity is IssueSeverity.CRITICAL,
                issue.source_rule_ids or (issue.code,), issue.evidence_refs)
            actions[action.action_id] = action
    ordered = tuple(sorted(actions.values(), key=lambda item: (_ORDER[item.priority], item.module, item.action_id)))
    return RemediationPlan(ordered, any(action.blocking for action in ordered),
                           assessment.input_fingerprint)


run_remediation = generate_remediation
