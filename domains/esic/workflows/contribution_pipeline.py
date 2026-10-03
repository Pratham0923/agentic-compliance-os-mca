"""Deterministic ESIC contribution compliance pipeline."""

from core.models import Finding
from core.readiness_engine import build_compliance_result

from domains.esic.compliance.contribution.applicability import (
    assess_applicability,
)
from domains.esic.compliance.contribution.deadlines import (
    validate_payment_timing,
)
from domains.esic.compliance.contribution.mandatory import (
    validate_mandatory_evidence,
)
from domains.esic.compliance.contribution.validators import (
    ValidationFinding,
    validate_employees,
    validate_monthly_totals,
)
from domains.esic.compliance.contribution.cross_validators import (
    validate_cross_documents,
)
from domains.esic.compliance.contribution.schema import (
    ContributionContext,
)
from domains.esic.legal.provenance import (
    provenance_for_rule,
    remediation_for_rule,
)


MIN_EXTRACTION_CONFIDENCE = 0.80
_CRITICAL_EXTRACTED_FIELDS = {
    "employer_code",
    "contribution_month",
    "ip_number",
    "wage",
    "days_worked",
    "employee_contribution",
    "employer_contribution",
    "total_contribution",
    "employee_contribution_total",
    "employer_contribution_total",
    "grand_total",
    "challan_number",
    "challan_amount",
    "payment_reference",
    "payment_amount",
    "payment_date",
    "payment_status",
}
_SEVERITY_BY_STATUS = {
    "PASS": "INFO",
    "FAIL": "ERROR",
    "REVIEW": "REVIEW",
    "NOT_APPLICABLE": "INFO",
}


def _context_finding(context):
    """Reject malformed native contexts before business validators run."""

    if not isinstance(context, ContributionContext):
        return Finding(
            "ESIC-CONTEXT-001",
            "ESIC.CONTRIBUTION",
            "ESIC-CONTEXT-001",
            "VALIDATION",
            "FAIL",
            "ERROR",
            "Typed context required",
            "A ContributionContext is required.",
        )
    if not isinstance(context.employees, (list, tuple)) or not all(
        hasattr(employee, "ip_number") for employee in context.employees
    ):
        return Finding(
            "ESIC-CONTEXT-002",
            "ESIC.CONTRIBUTION",
            "ESIC-CONTEXT-002",
            "VALIDATION",
            "FAIL",
            "ERROR",
            "Invalid contribution rows",
            "Employee contributions must be a list of typed ESIC employee records.",
        )
    if not isinstance(context.employee_register, (list, tuple)) or not all(
        hasattr(employee, "ip_number") for employee in context.employee_register
    ):
        return Finding(
            "ESIC-CONTEXT-003",
            "ESIC.CONTRIBUTION",
            "ESIC-CONTEXT-003",
            "VALIDATION",
            "FAIL",
            "ERROR",
            "Invalid employee register",
            "Employee register rows must be a list of typed ESIC register records.",
        )
    return None


def _finding_from_validation(finding: ValidationFinding) -> Finding:
    """Convert an ESIC validation result into the shared structured Finding."""

    provenance = provenance_for_rule(finding.rule_id)
    source_ids = finding.source_ids or tuple(provenance["source_ids"])
    source = {
        **provenance,
        "source_ids": list(source_ids),
        "location": provenance.get("location"),
    }
    evidence = dict(finding.evidence or {})
    return Finding(
        finding_id=finding.rule_id,
        compliance="ESIC.CONTRIBUTION",
        rule_id=finding.rule_id,
        rule_type=finding.rule_id.removeprefix("ESIC-CONT-").split("-")[0],
        status=finding.status,
        severity=_SEVERITY_BY_STATUS.get(finding.status, "ERROR"),
        title=finding.rule_id,
        message=finding.message,
        evidence=evidence,
        remediation=finding.remediation or remediation_for_rule(finding.rule_id),
        source=source,
    )


def _evidence_quality_findings(context: ContributionContext) -> list[Finding]:
    findings: list[Finding] = []
    for document in context.documents or ():
        if getattr(document, "document_type", None) not in {
            "ESIC_EMPLOYEE_REGISTER",
            "ESIC_MONTHLY_CONTRIBUTION",
            "ESIC_CHALLAN",
            "ESIC_PAYMENT_PROOF",
        }:
            continue
        document_id = str(getattr(document, "document_id", ""))
        metadata = getattr(document, "metadata", {}) or {}
        if metadata.get("extraction_error") or metadata.get("intake_status") not in (
            None,
            "ACCEPTED",
        ):
            findings.append(
                _finding_from_validation(
                    ValidationFinding(
                        "ESIC-CONT-DOC-001",
                        "REVIEW",
                        "An ESIC evidence file could not be accepted or parsed.",
                        evidence={"document_id": document_id} if document_id else None,
                        remediation="Upload a readable PDF of the required ESIC evidence.",
                    )
                )
            )
        for conflict in metadata.get("extraction_conflicts", ()):
            field_name = str(conflict.get("field_name", "extracted field"))
            validation = ValidationFinding(
                "ESIC-CONT-DOC-005",
                "REVIEW",
                f"Conflicting extracted candidates were found for {field_name}.",
                evidence={"document_id": document_id} if document_id else None,
                remediation="Review the source page and confirm the extracted value before relying on it.",
            )
            findings.append(_finding_from_validation(validation))

        for field_name, extracted in getattr(document, "extracted_fields", {}).items():
            if field_name not in _CRITICAL_EXTRACTED_FIELDS:
                continue
            confidence = getattr(extracted, "confidence", None)
            if (
                not isinstance(confidence, (int, float))
                or isinstance(confidence, bool)
                or not 0 <= confidence <= 1
                or confidence < MIN_EXTRACTION_CONFIDENCE
            ):
                validation = ValidationFinding(
                    "ESIC-CONT-DOC-006",
                    "REVIEW",
                    f"Extraction confidence for {field_name} is below the review threshold.",
                    evidence={
                        key: str(value)
                        for key, value in {
                            "document_id": document_id,
                            "field_name": field_name,
                            "page_number": getattr(extracted, "page_number", None),
                        }.items()
                        if value is not None
                    },
                    remediation="Verify the field against the original document before using it in a compliance decision.",
                )
                findings.append(_finding_from_validation(validation))
    return findings


def run_contribution_pipeline(context):
    """Run the complete ESIC contribution compliance pipeline."""

    context_finding = _context_finding(context)
    if context_finding is not None:
        return build_compliance_result(
            "ESIC.CONTRIBUTION",
            [context_finding],
            all_mandatory_rules_evaluated=False,
        )

    findings: list[Finding] = []
    applicability = assess_applicability(context)
    if applicability.decision.value == "UNRESOLVED":
        findings.append(
            _finding_from_validation(
                ValidationFinding(
                    "ESIC-CONT-APP-001",
                    "REVIEW",
                    applicability.reason,
                    remediation="Provide sufficient establishment, employer, and period evidence to assess applicability.",
                )
            )
        )

    # Uploaded evidence is present even when extraction did not yield usable rows.
    allowed_evidence = {
        "ESIC_EMPLOYEE_REGISTER",
        "ESIC_MONTHLY_CONTRIBUTION",
        "ESIC_CHALLAN",
        "ESIC_PAYMENT_PROOF",
    }
    available_evidence = {
        document.document_type
        for document in context.documents or ()
        if getattr(document, "document_type", None) in allowed_evidence
    }
    if context.employee_register:
        available_evidence.add("ESIC_EMPLOYEE_REGISTER")
    if context.employees:
        available_evidence.add("ESIC_MONTHLY_CONTRIBUTION")
    if context.challan_number or context.challan_amount is not None:
        available_evidence.add("ESIC_CHALLAN")
    if context.payment_reference or context.payment_amount is not None:
        available_evidence.add("ESIC_PAYMENT_PROOF")

    for item in validate_mandatory_evidence(available_evidence):
        validation = ValidationFinding(
            item["rule_id"],
            item["status"],
            item["message"],
            remediation=item.get("remediation"),
            evidence={"evidence_type": item["evidence_type"]},
        )
        findings.append(_finding_from_validation(validation))

    for issue in context.validation_issues:
        status = issue.get("status", "REVIEW")
        if status not in _SEVERITY_BY_STATUS:
            status = "REVIEW"
        findings.append(
            _finding_from_validation(
                ValidationFinding(
                    issue.get("rule_id", "ESIC-CONT-DOC-001"),
                    status,
                    issue.get("message", "ESIC input evidence needs review."),
                    evidence=(
                        {"document_id": issue["document_id"]}
                        if issue.get("document_id")
                        else None
                    ),
                    remediation=remediation_for_rule(
                        issue.get("rule_id", "ESIC-CONT-DOC-001")
                    ),
                )
            )
        )

    findings.extend(_evidence_quality_findings(context))

    findings.extend(
        _finding_from_validation(item)
        for item in validate_employees(context.employees, context.contribution_month)
    )

    findings.extend(
        _finding_from_validation(item)
        for item in validate_monthly_totals(
            context.employees,
            context.contribution_month,
            declared_employee_total=context.declared_employee_contribution_total,
            declared_employer_total=context.declared_employer_contribution_total,
            declared_grand_total=context.declared_total_contribution,
        )
    )

    findings.extend(
        _finding_from_validation(item)
        for item in validate_cross_documents(context)
    )

    timing_finding = validate_payment_timing(
        context.contribution_month,
        context.payment_date,
        evaluation_date=context.evaluation_date,
        payment_evidence_present=bool(
            context.payment_reference or context.payment_amount is not None
        ),
        payment_status=context.payment_status or context.challan_payment_status,
    )
    findings.append(_finding_from_validation(timing_finding))
    if timing_finding.status == "FAIL" and (
        "after the contribution deadline" in timing_finding.message
        or "missing after the contribution deadline" in timing_finding.message
    ):
        findings.append(
            _finding_from_validation(
                ValidationFinding(
                    "ESIC-CONT-TIMING-002",
                    "REVIEW",
                    "Potential additional statutory exposure requires legal review; interest or damages are not calculated.",
                    source_ids=("ESIC-ACT-1948", "ESIC-CONTRIBUTION-RATES"),
                    remediation=remediation_for_rule("ESIC-CONT-TIMING-002"),
                )
            )
        )

    mandatory_complete = not any(
        finding.status == "REVIEW"
        for finding in findings
    )
    deterministic_ready = (
        not any(finding.status in {"FAIL", "ERROR"} for finding in findings)
        and mandatory_complete
        and applicability.decision.value != "UNRESOLVED"
    )
    result = build_compliance_result(
        "ESIC.CONTRIBUTION",
        findings,
        all_mandatory_rules_evaluated=mandatory_complete,
    )
    result.metadata.update(
        {
            "pipeline_phases": [
                "CONTEXT_VALIDATION",
                "APPLICABILITY",
                "MANDATORY_EVIDENCE",
                "EVIDENCE_QUALITY",
                "EMPLOYEE_VALIDATION",
                "MONTHLY_TOTAL_VALIDATION",
                "CROSS_DOCUMENT_VALIDATION",
                "PAYMENT_TIMING",
                "READINESS_AGGREGATION",
            ],
            "applicability": applicability,
            "mandatory_rules_complete": mandatory_complete,
            "deterministic_ready": deterministic_ready,
            "legal_source_status": "OFFICIAL_REFERENCES_WITH_CURRENTNESS_LIMITATIONS",
            "production_legal_certification": False,
        }
    )
    return result
