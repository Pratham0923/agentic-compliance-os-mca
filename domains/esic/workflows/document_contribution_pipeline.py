"""End-to-end ESIC document contribution workflow."""

from copy import deepcopy

from core.models import Finding
from core.readiness_engine import build_compliance_result

from domains.esic.compliance.contribution.document_intake_agent import (
    process_document_intake,
)

from domains.esic.compliance.contribution.evidence_extraction_agent import (
    extract_all_contribution_documents,
)

from domains.esic.compliance.contribution.evidence_mapper import (
    build_contribution_context,
)

from domains.esic.workflows.contribution_pipeline import (
    run_contribution_pipeline,
)
from domains.esic.compliance.contribution.schema import ContributionContext
from domains.esic.compliance.contribution.document_intake import (
    SUPPORTED_DOCUMENT_TYPES,
)


def _merge_typed_and_extracted(
    supplied: ContributionContext,
    extracted: ContributionContext,
) -> ContributionContext:
    """Prefer document-extracted values while surfacing conflicting typed input."""

    merged = deepcopy(extracted)
    issues = list(extracted.validation_issues)
    issues.extend(supplied.validation_issues)
    for name in (
        "employer_code",
        "contribution_month",
        "challan_number",
        "challan_amount",
        "payment_reference",
        "payment_amount",
        "payment_date",
        "payment_challan_number",
    ):
        supplied_value = getattr(supplied, name)
        extracted_value = getattr(extracted, name)
        if supplied_value not in (None, "") and extracted_value not in (None, ""):
            if supplied_value != extracted_value:
                issues.append(
                    {
                        "rule_id": (
                            "ESIC-CONT-XDOC-005"
                            if name == "employer_code"
                            else "ESIC-CONT-XDOC-006"
                            if name == "contribution_month"
                            else "ESIC-CONT-PAYMENT-005"
                            if name.startswith("payment")
                            else "ESIC-CONT-CHALLAN-003"
                        ),
                        "status": "REVIEW",
                        "message": f"Typed input conflicts with document evidence for {name.replace('_', ' ')}.",
                    }
                )
        if extracted_value in (None, ""):
            setattr(merged, name, supplied_value)

    if not extracted.employees:
        merged.employees = deepcopy(supplied.employees)
    elif supplied.employees and supplied.employees != extracted.employees:
        issues.append(
            {
                "rule_id": "ESIC-CONT-DOC-001",
                "status": "REVIEW",
                "message": "Typed contribution rows differ from document-extracted rows.",
            }
        )

    if not extracted.employee_register:
        merged.employee_register = deepcopy(supplied.employee_register)
    elif (
        supplied.employee_register
        and supplied.employee_register != extracted.employee_register
    ):
        issues.append(
            {
                "rule_id": "ESIC-CONT-XDOC-001",
                "status": "REVIEW",
                "message": "Typed register rows differ from document-extracted rows.",
            }
        )

    for name in (
        "employee_register_employer_code",
        "challan_employer_code",
        "payment_employer_code",
        "challan_contribution_month",
        "payment_contribution_month",
        "challan_payment_status",
        "payment_status",
        "declared_employee_contribution_total",
        "declared_employer_contribution_total",
        "declared_total_contribution",
    ):
        if getattr(merged, name) in (None, ""):
            setattr(merged, name, getattr(supplied, name))
    if merged.evaluation_date is None:
        merged.evaluation_date = supplied.evaluation_date
    merged.validation_issues = issues
    merged.evidence_available = bool(merged.documents)
    return merged


def run_document_contribution_pipeline(
    context,
):
    """
    Run the complete ESIC document-based contribution workflow.

    Flow:
        Document Intake
        -> Evidence Extraction
        -> Evidence Mapping
        -> Deterministic Compliance Pipeline
    """

    if not isinstance(context, ContributionContext):
        return build_compliance_result(
            "ESIC.CONTRIBUTION",
            [
                Finding(
                    "ESIC-CONTEXT-001",
                    "ESIC.CONTRIBUTION",
                    "ESIC-CONTEXT-001",
                    "VALIDATION",
                    "FAIL",
                    "ERROR",
                    "Typed context required",
                    "A ContributionContext is required to process ESIC evidence.",
                )
            ],
            all_mandatory_rules_evaluated=False,
        )

    # -------------------------------------------------
    # 1. DOCUMENT INTAKE
    # -------------------------------------------------

    context.documents = [
        document
        for document in context.documents or ()
        if document.document_type in SUPPORTED_DOCUMENT_TYPES
    ]
    process_document_intake(context)

    # -------------------------------------------------
    # 2. EVIDENCE EXTRACTION
    # -------------------------------------------------

    extract_all_contribution_documents(context)

    # -------------------------------------------------
    # 3. EVIDENCE -> CONTRIBUTION CONTEXT
    # -------------------------------------------------

    mapped_context = build_contribution_context(context.documents or [])
    mapped_context = _merge_typed_and_extracted(context, mapped_context)

    # -------------------------------------------------
    # 4. DETERMINISTIC COMPLIANCE
    # -------------------------------------------------

    result = run_contribution_pipeline(
        mapped_context
    )

    # -------------------------------------------------
    # 5. WORKFLOW METADATA
    # -------------------------------------------------

    result.metadata.update(
        {
            "document_workflow": True,
            "workflow_phases": [
                "DOCUMENT_INTAKE",
                "EVIDENCE_EXTRACTION",
                "EVIDENCE_MAPPING",
                "DETERMINISTIC_COMPLIANCE",
                "READINESS_AGGREGATION",
            ],
        }
    )

    return result