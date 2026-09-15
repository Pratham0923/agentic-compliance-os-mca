from typing import List

from core.models import Finding, ComplianceResult


READY = "READY_FOR_FILING"
NOT_READY = "NOT_READY_FOR_FILING"
REVIEW_REQUIRED = "REVIEW_REQUIRED"


def calculate_readiness(
    findings: List[Finding],
    all_mandatory_rules_evaluated: bool = True
) -> str:
    """
    Determine the final compliance readiness status.

    Priority:
    1. Hard ERROR -> NOT READY
    2. Material REVIEW -> REVIEW REQUIRED
    3. Missing mandatory rule evaluation -> REVIEW REQUIRED
    4. Otherwise -> READY
    """

    has_error = any(
        finding.status == "FAIL"
        and finding.severity == "ERROR"
        for finding in findings
    )

    if has_error:
        return NOT_READY

    has_review = any(
        finding.status == "REVIEW"
        or finding.severity == "REVIEW"
        for finding in findings
    )

    if has_review:
        return REVIEW_REQUIRED

    if not all_mandatory_rules_evaluated:
        return REVIEW_REQUIRED

    return READY


def build_compliance_result(
    compliance: str,
    findings: List[Finding],
    all_mandatory_rules_evaluated: bool = True
) -> ComplianceResult:

    readiness = calculate_readiness(
        findings=findings,
        all_mandatory_rules_evaluated=all_mandatory_rules_evaluated
    )

    passed = sum(
        1 for finding in findings
        if finding.status == "PASS"
    )

    failed = sum(
        1 for finding in findings
        if finding.status == "FAIL"
    )

    review = sum(
        1 for finding in findings
        if finding.status == "REVIEW"
    )

    not_applicable = sum(
        1 for finding in findings
        if finding.status == "NOT_APPLICABLE"
    )

    return ComplianceResult(
        compliance=compliance,
        readiness=readiness,
        findings=findings,
        rules_evaluated=len(findings),
        rules_passed=passed,
        rules_failed=failed,
        rules_review=review,
        rules_not_applicable=not_applicable
    )