from typing import List

from core.models import Finding
from compliances.aoc4.schema import AOC4Context


PASS = "PASS"
FAIL = "FAIL"
REVIEW = "REVIEW"
NOT_APPLICABLE = "NOT_APPLICABLE"

ERROR = "ERROR"
INFO = "INFO"
REVIEW_SEVERITY = "REVIEW"


def create_finding(
    rule_id: str,
    status: str,
    severity: str,
    title: str,
    message: str,
    evidence=None,
    remediation=None,
    confidence: float = 1.0
):
    return Finding(
        finding_id=f"FIND-{rule_id}",
        compliance="AOC-4",
        rule_id=rule_id,
        rule_type="DOCUMENT_STRUCTURE_RULE",
        status=status,
        severity=severity,
        title=title,
        message=message,
        evidence=evidence or {},
        remediation=remediation,
        confidence=confidence
    )


def get_document(context: AOC4Context, document_type: str):
    for document in context.documents:
        if document.document_type == document_type:
            return document

    return None


def normalize_heading(value):
    if value is None:
        return None

    return " ".join(
        str(value).lower().strip().split()
    )


# ---------------------------------------------------------
# FINANCIAL STATEMENT STRUCTURE
# ---------------------------------------------------------

def validate_financial_statement_structure(
    context: AOC4Context
) -> Finding:

    rule_id = "AOC4-DOCSTRUCT-FS-001"

    document = get_document(
        context,
        "FINANCIAL_STATEMENTS"
    )

    if document is None or not document.uploaded:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Financial Statement structure check unavailable",
            message="Financial Statements are unavailable."
        )

    field = document.extracted_fields.get(
        "detected_sections"
    )

    if field is None:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Financial Statement structure could not be determined",
            message=(
                "The expected sections could not be "
                "identified from the Financial Statements."
            )
        )

    if field.confidence < 0.70:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Low-confidence Financial Statement structure",
            message=(
                "Financial Statement sections were detected, "
                "but confidence is too low for automatic validation."
            ),
            confidence=field.confidence
        )

    detected_sections = {
        normalize_heading(section)
        for section in field.value
    }

    required_sections = {
        "balance sheet",
        "statement of profit and loss"
    }

    missing_sections = (
        required_sections - detected_sections
    )

    if missing_sections:
        return create_finding(
            rule_id=rule_id,
            status=FAIL,
            severity=ERROR,
            title="Financial Statement structure incomplete",
            message=(
                "One or more expected Financial Statement "
                "sections were not identified."
            ),
            evidence={
                "missing_sections": sorted(missing_sections),
                "detected_sections": sorted(detected_sections)
            },
            remediation=(
                "Verify that the uploaded Financial Statements "
                "contain the expected reporting sections."
            ),
            confidence=field.confidence
        )

    return create_finding(
        rule_id=rule_id,
        status=PASS,
        severity=INFO,
        title="Financial Statement structure verified",
        message=(
            "The expected Balance Sheet and Statement "
            "of Profit and Loss sections were identified."
        ),
        evidence={
            "detected_sections": sorted(detected_sections)
        },
        confidence=field.confidence
    )


# ---------------------------------------------------------
# BOARD REPORT STRUCTURE
# ---------------------------------------------------------

def validate_board_report_structure(
    context: AOC4Context
) -> Finding:

    rule_id = "AOC4-DOCSTRUCT-BR-001"

    document = get_document(
        context,
        "BOARD_REPORT"
    )

    if document is None or not document.uploaded:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Board's Report structure check unavailable",
            message="Board's Report is unavailable."
        )

    document_type_field = document.extracted_fields.get(
        "document_identity"
    )

    if document_type_field is None:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Board's Report identity could not be confirmed",
            message=(
                "The system could not confidently determine "
                "whether the uploaded document is a Board's Report."
            )
        )

    if document_type_field.confidence < 0.70:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Low-confidence Board's Report identification",
            message=(
                "The document appears to be a Board's Report, "
                "but confidence is too low for automatic validation."
            ),
            confidence=document_type_field.confidence
        )

    if normalize_heading(document_type_field.value) not in {
        "board report",
        "board's report",
        "directors report",
        "directors' report"
    }:
        return create_finding(
            rule_id=rule_id,
            status=FAIL,
            severity=ERROR,
            title="Incorrect Board's Report document",
            message=(
                "The uploaded document was not identified "
                "as a Board's Report."
            ),
            evidence={
                "identified_as": document_type_field.value
            },
            remediation=(
                "Upload the correct Board's Report."
            ),
            confidence=document_type_field.confidence
        )

    return create_finding(
        rule_id=rule_id,
        status=PASS,
        severity=INFO,
        title="Board's Report identified",
        message=(
            "The uploaded document was identified "
            "as a Board's Report."
        ),
        confidence=document_type_field.confidence
    )


# ---------------------------------------------------------
# AUDITOR'S REPORT STRUCTURE
# ---------------------------------------------------------

def validate_auditors_report_structure(
    context: AOC4Context
) -> Finding:

    rule_id = "AOC4-DOCSTRUCT-AUD-001"

    document = get_document(
        context,
        "AUDITORS_REPORT"
    )

    if document is None or not document.uploaded:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Auditor's Report structure check unavailable",
            message="Auditor's Report is unavailable."
        )

    field = document.extracted_fields.get(
        "detected_sections"
    )

    if field is None:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Auditor's Report structure could not be determined",
            message=(
                "Expected Auditor's Report sections "
                "could not be identified."
            )
        )

    if field.confidence < 0.70:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Low-confidence Auditor's Report structure",
            message=(
                "Auditor's Report sections were detected, "
                "but confidence is too low for automatic validation."
            ),
            confidence=field.confidence
        )

    detected_sections = {
        normalize_heading(section)
        for section in field.value
    }

    # MVP structural indicators.
    expected_indicators = {
        "independent auditor's report",
        "opinion"
    }

    matches = (
        detected_sections
        .intersection(expected_indicators)
    )

    if not matches:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Auditor's Report structure requires review",
            message=(
                "The system could not identify the expected "
                "Auditor's Report structural indicators."
            ),
            evidence={
                "detected_sections": sorted(detected_sections)
            },
            confidence=field.confidence
        )

    return create_finding(
        rule_id=rule_id,
        status=PASS,
        severity=INFO,
        title="Auditor's Report structure verified",
        message=(
            "Expected Auditor's Report structural "
            "indicators were identified."
        ),
        evidence={
            "detected_sections": sorted(detected_sections)
        },
        confidence=field.confidence
    )


# ---------------------------------------------------------
# MASTER DOCUMENT STRUCTURE VALIDATOR
# ---------------------------------------------------------

def validate_aoc4_document_structure(
    context: AOC4Context
) -> List[Finding]:

    return [
        validate_financial_statement_structure(context),
        validate_board_report_structure(context),
        validate_auditors_report_structure(context)
    ]
