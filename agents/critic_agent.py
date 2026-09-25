"""Deterministic verifier for consolidated assessments; never a legal decider."""

from __future__ import annotations

from core.decision_support_models import (
    CriticIssue, CriticResult, CriticVerdict, IssueSeverity,
)
from core.orchestration_models import ApplicabilityStatus, ConsolidatedAssessment


_RANK = {IssueSeverity.LOW: 0, IssueSeverity.MEDIUM: 1,
         IssueSeverity.HIGH: 2, IssueSeverity.CRITICAL: 3}


def _issue(code, message, severity, action, modules=(), refs=(), rules=()):
    modules, refs, rules = tuple(sorted(set(modules))), tuple(sorted(set(refs))), tuple(sorted(set(rules)))
    suffix = ":".join(modules + rules) or "ASSESSMENT"
    return CriticIssue(f"CRITIC:{code}:{suffix}", code, message, severity, action,
                       modules, refs, rules)


def _finding_refs(finding):
    evidence = finding.evidence or {}
    values = []
    for key in ("document_id", "source_document", "evidence_document_id"):
        if evidence.get(key):
            values.append(str(evidence[key]))
    for key in ("document_ids", "evidence_refs"):
        value = evidence.get(key, ())
        if isinstance(value, (list, tuple, set)):
            values.extend(str(item) for item in value)
    source = finding.source or {}
    if source.get("document_id"):
        values.append(str(source["document_id"]))
    return tuple(sorted(set(values)))


def _requires_provenance(finding):
    evidence = finding.evidence or {}
    return bool(evidence.get("requires_provenance") or evidence.get("evidence_backed"))


def review_assessment(assessment: ConsolidatedAssessment) -> CriticResult:
    if not isinstance(assessment, ConsolidatedAssessment):
        raise TypeError("assessment must be a ConsolidatedAssessment")
    issues = []
    overall = assessment.overall_readiness

    for execution in assessment.module_results:
        plan, result = execution.plan, execution.compliance_result
        if plan.applicability_status is ApplicabilityStatus.NOT_REQUIRED:
            continue
        if execution.execution_error is not None:
            issues.append(_issue("REQUIRED_MODULE_EXECUTION_ERROR",
                "A required or unresolved module failed execution.", IssueSeverity.CRITICAL,
                "Resolve the execution error and rerun the deterministic module.",
                (execution.module_id,)))
            continue
        if plan.applicability_status is ApplicabilityStatus.UNRESOLVED:
            issues.append(_issue("APPLICABILITY_UNRESOLVED", plan.reason,
                IssueSeverity.HIGH, "Escalate the unresolved legal branch for professional review.",
                (execution.module_id,)))
            continue
        if result is None:
            issues.append(_issue("REQUIRED_RESULT_MISSING",
                "A required module has no deterministic result.", IssueSeverity.CRITICAL,
                "Rerun the required deterministic module.", (execution.module_id,)))
            continue
        if result.readiness == "READY_FOR_FILING" and result.metadata.get("mandatory_rules_complete") is not True:
            issues.append(_issue("MANDATORY_EVALUATIONS_UNSUPPORTED",
                "A READY result does not affirm completion of mandatory evaluations.", IssueSeverity.HIGH,
                "Verify mandatory rule coverage in the source module.", (execution.module_id,)))
        if result.readiness == "NOT_READY_FOR_FILING" and not any(
            finding.status == "FAIL" and finding.severity == "ERROR" for finding in result.findings
        ):
            issues.append(_issue("MODULE_NOT_READY_WITHOUT_BLOCKER_DETAIL",
                "A required module is NOT_READY but exposes no blocking finding detail.", IssueSeverity.CRITICAL,
                "Inspect the module result and preserve its blocking basis.", (execution.module_id,)))
        if result.readiness == "REVIEW_REQUIRED" and not any(
            finding.status == "REVIEW" or finding.severity == "REVIEW" for finding in result.findings
        ):
            issues.append(_issue("MODULE_REVIEW_WITHOUT_ISSUE_DETAIL",
                "A required module requires review but exposes no review finding detail.", IssueSeverity.HIGH,
                "Inspect the module review gates and preserve the unresolved basis.", (execution.module_id,)))
        missing = result.metadata.get("missing_evidence") or result.metadata.get("missing_required_evidence")
        if result.readiness == "READY_FOR_FILING" and missing:
            issues.append(_issue("MISSING_MANDATORY_EVIDENCE_OVERLOOKED",
                "A READY result records missing mandatory evidence.", IssueSeverity.CRITICAL,
                "Supply the recorded mandatory evidence and rerun the module.",
                (execution.module_id,), rules=tuple(map(str, missing))))
        for finding in result.findings:
            refs = _finding_refs(finding)
            if finding.status == "FAIL" and finding.severity == "ERROR":
                issues.append(_issue("BLOCKING_FAIL_PRESENT", finding.message,
                    IssueSeverity.CRITICAL, "Resolve the deterministic blocking finding before filing.",
                    (execution.module_id,), refs, (finding.rule_id,)))
            elif finding.status == "REVIEW" or finding.severity == "REVIEW":
                issues.append(_issue("UNRESOLVED_REVIEW_PRESENT", finding.message,
                    IssueSeverity.HIGH, "Complete the stated review without changing the source finding.",
                    (execution.module_id,), refs, (finding.rule_id,)))
            if _requires_provenance(finding) and not refs and not (finding.source or {}).get("provenance"):
                issues.append(_issue("EXPECTED_PROVENANCE_MISSING",
                    "An evidence-backed finding has no inspectable evidence reference.", IssueSeverity.MEDIUM,
                    "Attach traceable document/page provenance and rerun verification.",
                    (execution.module_id,), rules=(finding.rule_id,)))

    for warning in assessment.cross_module_findings:
        if warning.code.endswith("IDENTITY_MISMATCH"):
            code, message = "MATERIAL_IDENTITY_MISMATCH", "Material company identity values conflict across modules."
        elif warning.code.endswith("FINANCIAL_YEAR_MISMATCH"):
            code, message = "FINANCIAL_YEAR_MISMATCH", "Financial-year values conflict across modules."
        elif warning.code.endswith("AGM_DATE_MISMATCH"):
            code, message = "AGM_DATE_CONTRADICTION", "AGM-date values conflict across modules."
        else:
            code, message = "CROSS_MODULE_CONFLICT", warning.message
        issues.append(_issue(code, message, IssueSeverity.HIGH,
            "Reconcile the conflicting source records and rerun affected modules.",
            warning.module_ids, warning.evidence_references))

    has_blocker = any(issue.severity is IssueSeverity.CRITICAL for issue in issues)
    if overall == "READY_FOR_FILING" and assessment.blocking_findings:
        issues.append(_issue("OVERALL_READY_IGNORED_BLOCKER",
            "Overall READY conflicts with a preserved blocking finding.", IssueSeverity.CRITICAL,
            "Correct aggregation and rerun; do not override the source FAIL.",
            tuple(f.compliance for f in assessment.blocking_findings),
            rules=tuple(f.rule_id for f in assessment.blocking_findings)))
        has_blocker = True
    if overall == "READY_FOR_FILING" and assessment.review_findings:
        issues.append(_issue("OVERALL_READY_IGNORED_REVIEW",
            "Overall READY conflicts with unresolved review findings.", IssueSeverity.HIGH,
            "Restore REVIEW_REQUIRED until every material review is resolved.",
            tuple(f.compliance for f in assessment.review_findings),
            rules=tuple(f.rule_id for f in assessment.review_findings)))

    # Deterministic ordering and de-duplication make repeated verification equal.
    unique = {issue.issue_id: issue for issue in issues}
    issues = tuple(sorted(unique.values(), key=lambda item: (-_RANK[item.severity], item.issue_id)))
    has_blocker = has_blocker or any(issue.severity is IssueSeverity.CRITICAL for issue in issues)
    verdict = CriticVerdict.BLOCKED if has_blocker else CriticVerdict.REVIEW_REQUIRED if issues else CriticVerdict.VERIFIED
    if overall == "NOT_READY_FOR_FILING" or verdict is CriticVerdict.BLOCKED:
        effective = "NOT_READY_FOR_FILING"
    elif overall == "REVIEW_REQUIRED" or verdict is CriticVerdict.REVIEW_REQUIRED:
        effective = "REVIEW_REQUIRED"
    else:
        effective = "READY_FOR_FILING"
    severity = issues[0].severity if issues else None
    action = issues[0].recommended_action if issues else "No critic action required."
    modules = tuple(sorted({module for issue in issues for module in issue.affected_modules}))
    refs = tuple(sorted({ref for issue in issues for ref in issue.evidence_refs}))
    return CriticResult(verdict, overall, effective, issues, severity, action, modules, refs,
                        assessment.input_fingerprint)


run_critic = review_assessment
