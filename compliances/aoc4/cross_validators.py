from typing import List, Optional

from core.models import Finding, DocumentRecord, ExtractedField
from compliances.aoc4.schema import AOC4Context


PASS = "PASS"
FAIL = "FAIL"
REVIEW = "REVIEW"
NOT_APPLICABLE = "NOT_APPLICABLE"

ERROR = "ERROR"
INFO = "INFO"
REVIEW_SEVERITY = "REVIEW"


# ---------------------------------------------------------
# HELPERS
# ---------------------------------------------------------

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
        rule_type="CROSS_VALIDATION_RULE",
        status=status,
        severity=severity,
        title=title,
        message=message,
        evidence=evidence or {},
        remediation=remediation,
        confidence=confidence
    )


def get_document(
    context: AOC4Context,
    document_type: str
) -> Optional[DocumentRecord]:

    for document in context.documents:
        if document.document_type == document_type:
            return document

    return None


def get_extracted_value(
    document: DocumentRecord,
    field_name: str
):
    """
    Return extracted field value + confidence.
    """

    field = document.extracted_fields.get(field_name)

    if field is None:
        return None, 0.0

    return field.value, field.confidence


def normalize_text(value):
    """
    Very basic normalization for comparisons.
    """

    if value is None:
        return None

    return " ".join(
        str(value).strip().lower().split()
    )

def normalize_name_list(value):
    """
    Convert extracted signatory names into a normalized list.

    Accepts:
    - ["Rahul Sharma", "Amit Kumar"]
    - "Rahul Sharma"
    """

    if value is None:
        return []

    if isinstance(value, list):
        return [
            normalize_text(name)
            for name in value
            if name
        ]

    return [normalize_text(value)]


def declared_signatory_names(signatories):
    """
    Return normalized names from AOC-4 declared signatories.
    """

    return [
        normalize_text(signatory.name)
        for signatory in signatories
        if signatory.name
    ]


# ---------------------------------------------------------
# FINANCIAL STATEMENT COMPANY NAME
# ---------------------------------------------------------

def validate_financial_statement_company_name(
    context: AOC4Context
) -> Finding:

    rule_id = "AOC4-XVAL-FS-COMPANY-001"

    document = get_document(
        context,
        "FINANCIAL_STATEMENTS"
    )

    if document is None or not document.uploaded:
        return create_finding(
            rule_id=rule_id,
            status=NOT_APPLICABLE,
            severity=INFO,
            title="Financial statement identity check unavailable",
            message="Financial Statements are not available for cross-validation."
        )

    extracted_name, confidence = get_extracted_value(
        document,
        "company_name"
    )

    if extracted_name is None:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Company name could not be extracted",
            message=(
                "The company name could not be reliably identified "
                "from the Financial Statements."
            ),
            confidence=confidence
        )

    if confidence < 0.70:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Low-confidence company name extraction",
            message=(
                "A company name was extracted from the Financial Statements, "
                "but confidence is too low for automatic validation."
            ),
            evidence={
                "extracted_company_name": extracted_name,
                "expected_company_name": context.company.company_name
            },
            confidence=confidence
        )

    expected = normalize_text(
        context.company.company_name
    )

    extracted = normalize_text(
        extracted_name
    )

    if extracted != expected:
        return create_finding(
            rule_id=rule_id,
            status=FAIL,
            severity=ERROR,
            title="Financial Statement company mismatch",
            message=(
                "The company name identified in the Financial Statements "
                "does not match the AOC-4 company profile."
            ),
            evidence={
                "expected": context.company.company_name,
                "extracted": extracted_name
            },
            remediation=(
                "Verify that the correct company's Financial Statements "
                "have been uploaded."
            ),
            confidence=confidence
        )

    return create_finding(
        rule_id=rule_id,
        status=PASS,
        severity=INFO,
        title="Financial Statement company verified",
        message=(
            "The company name in the Financial Statements "
            "matches the AOC-4 company profile."
        ),
        evidence={
            "company_name": extracted_name
        },
        confidence=confidence
    )


# ---------------------------------------------------------
# FINANCIAL STATEMENT FINANCIAL YEAR
# ---------------------------------------------------------

def validate_financial_statement_year(
    context: AOC4Context
) -> Finding:

    rule_id = "AOC4-XVAL-FS-FY-001"

    document = get_document(
        context,
        "FINANCIAL_STATEMENTS"
    )

    if document is None or not document.uploaded:
        return create_finding(
            rule_id=rule_id,
            status=NOT_APPLICABLE,
            severity=INFO,
            title="Financial year check unavailable",
            message="Financial Statements are unavailable."
        )

    extracted_year, confidence = get_extracted_value(
        document,
        "financial_year_end"
    )

    if extracted_year is None:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Financial year could not be extracted",
            message=(
                "The financial year could not be reliably identified "
                "from the Financial Statements."
            ),
            confidence=confidence
        )

    if context.company.financial_year is None:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Expected financial year missing",
            message=(
                "The AOC-4 company profile does not contain "
                "a financial year for comparison."
            )
        )

    expected_year = context.company.financial_year.end_date

    if str(extracted_year) != str(expected_year):
        return create_finding(
            rule_id=rule_id,
            status=FAIL,
            severity=ERROR,
            title="Financial year mismatch",
            message=(
                "The financial year identified in the Financial Statements "
                "does not match the AOC-4 filing period."
            ),
            evidence={
                "expected_financial_year_end": expected_year,
                "extracted_financial_year_end": extracted_year
            },
            remediation=(
                "Upload Financial Statements for the correct financial year."
            ),
            confidence=confidence
        )

    return create_finding(
        rule_id=rule_id,
        status=PASS,
        severity=INFO,
        title="Financial year verified",
        message=(
            "The Financial Statements correspond to "
            "the AOC-4 filing financial year."
        ),
        confidence=confidence
    )

def validate_financial_statement_signatories(
    context: AOC4Context
) -> Finding:

    rule_id = "AOC4-XVAL-FS-SIGNATORY-001"

    document = get_document(
        context,
        "FINANCIAL_STATEMENTS"
    )

    if document is None or not document.uploaded:
        return create_finding(
            rule_id=rule_id,
            status=NOT_APPLICABLE,
            severity=INFO,
            title="Financial Statement signatory check unavailable",
            message="Financial Statements are unavailable."
        )

    if not context.financial_statement_signatories:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Declared Financial Statement signatories missing",
            message=(
                "No Financial Statement signatories "
                "have been supplied in the AOC-4 context."
            )
        )

    extracted_names, confidence = get_extracted_value(
        document,
        "signatory_names"
    )

    if extracted_names is None or confidence < 0.70:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Financial Statement signatories could not be confirmed",
            message=(
                "The system could not extract Financial Statement "
                "signatories with sufficient confidence."
            ),
            confidence=confidence
        )

    extracted = set(
        normalize_name_list(extracted_names)
    )

    declared = set(
        declared_signatory_names(
            context.financial_statement_signatories
        )
    )

    matches = extracted.intersection(declared)

    if not matches:
        return create_finding(
            rule_id=rule_id,
            status=FAIL,
            severity=ERROR,
            title="Financial Statement signatory mismatch",
            message=(
                "None of the signatories identified in the "
                "Financial Statements match the signatories "
                "declared for AOC-4."
            ),
            evidence={
                "declared_signatories": list(declared),
                "extracted_signatories": list(extracted)
            },
            remediation=(
                "Verify the Financial Statement signatory "
                "information and uploaded document."
            ),
            confidence=confidence
        )

    return create_finding(
        rule_id=rule_id,
        status=PASS,
        severity=INFO,
        title="Financial Statement signatory verified",
        message=(
            "At least one Financial Statement signatory "
            "matches the AOC-4 declaration."
        ),
        evidence={
            "matched_signatories": list(matches)
        },
        confidence=confidence
    )

# ---------------------------------------------------------
# Board Report signatory validator
# ---------------------------------------------------------

def validate_board_report_signatories(
    context: AOC4Context
) -> Finding:

    rule_id = "AOC4-XVAL-BR-SIGNATORY-001"

    document = get_document(
        context,
        "BOARD_REPORT"
    )

    if document is None or not document.uploaded:
        return create_finding(
            rule_id=rule_id,
            status=NOT_APPLICABLE,
            severity=INFO,
            title="Board's Report signatory check unavailable",
            message="Board's Report is unavailable."
        )

    if not context.board_report_signatories:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Declared Board's Report signatories missing",
            message=(
                "No Board's Report signatories have "
                "been supplied in the AOC-4 context."
            )
        )

    extracted_names, confidence = get_extracted_value(
        document,
        "signatory_names"
    )

    if extracted_names is None or confidence < 0.70:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Board's Report signatories could not be confirmed",
            message=(
                "The system could not extract Board's Report "
                "signatories with sufficient confidence."
            ),
            confidence=confidence
        )

    extracted = set(
        normalize_name_list(extracted_names)
    )

    declared = set(
        declared_signatory_names(
            context.board_report_signatories
        )
    )

    matches = extracted.intersection(declared)

    if not matches:
        return create_finding(
            rule_id=rule_id,
            status=FAIL,
            severity=ERROR,
            title="Board's Report signatory mismatch",
            message=(
                "The signatory identified in the Board's Report "
                "does not match the declared AOC-4 signatory."
            ),
            evidence={
                "declared_signatories": list(declared),
                "extracted_signatories": list(extracted)
            },
            remediation=(
                "Verify the Board's Report signatories "
                "and the uploaded report."
            ),
            confidence=confidence
        )

    return create_finding(
        rule_id=rule_id,
        status=PASS,
        severity=INFO,
        title="Board's Report signatory verified",
        message=(
            "A Board's Report signatory matches "
            "the AOC-4 declaration."
        ),
        evidence={
            "matched_signatories": list(matches)
        },
        confidence=confidence
    )



# ---------------------------------------------------------
# AUDITOR NAME
# ---------------------------------------------------------

def validate_auditor_name(
    context: AOC4Context
) -> Finding:

    rule_id = "AOC4-XVAL-AUDITOR-001"

    if context.auditor is None:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Auditor information missing",
            message="AOC-4 auditor information is unavailable."
        )

    document = get_document(
        context,
        "AUDITORS_REPORT"
    )

    if document is None or not document.uploaded:
        return create_finding(
            rule_id=rule_id,
            status=NOT_APPLICABLE,
            severity=INFO,
            title="Auditor cross-check unavailable",
            message="Auditor's Report is unavailable."
        )

    extracted_auditor, confidence = get_extracted_value(
        document,
        "auditor_name"
    )

    if extracted_auditor is None or confidence < 0.70:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Auditor identity could not be confirmed",
            message=(
                "The auditor name could not be extracted "
                "with sufficient confidence from the Auditor's Report."
            ),
            evidence={
                "expected_auditor": context.auditor.name,
                "extracted_auditor": extracted_auditor
            },
            confidence=confidence
        )

    if normalize_text(extracted_auditor) != normalize_text(context.auditor.name):
        return create_finding(
            rule_id=rule_id,
            status=FAIL,
            severity=ERROR,
            title="Auditor mismatch",
            message=(
                "The auditor identified in the Auditor's Report "
                "does not match the auditor declared for AOC-4."
            ),
            evidence={
                "expected_auditor": context.auditor.name,
                "extracted_auditor": extracted_auditor
            },
            remediation=(
                "Verify the auditor information and confirm "
                "that the correct Auditor's Report was uploaded."
            ),
            confidence=confidence
        )

    return create_finding(
        rule_id=rule_id,
        status=PASS,
        severity=INFO,
        title="Auditor verified",
        message=(
            "The auditor identified in the Auditor's Report "
            "matches the AOC-4 auditor information."
        ),
        confidence=confidence
    )


# ---------------------------------------------------------
# AUDITOR QUALIFICATION
# ---------------------------------------------------------

def validate_auditor_qualification(
    context: AOC4Context
) -> Finding:

    rule_id = "AOC4-XVAL-AUD-QUAL-001"

    document = get_document(
        context,
        "AUDITORS_REPORT"
    )

    if document is None or not document.uploaded:
        return create_finding(
            rule_id=rule_id,
            status=NOT_APPLICABLE,
            severity=INFO,
            title="Audit qualification check unavailable",
            message="Auditor's Report is unavailable."
        )

    extracted_value, confidence = get_extracted_value(
        document,
        "qualification_present"
    )

    if extracted_value is None or confidence < 0.70:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Audit qualification requires review",
            message=(
                "The system could not confidently determine "
                "whether the Auditor's Report contains a qualification."
            ),
            confidence=confidence
        )

    declared_value = (
        context.reporting.auditor_has_qualification
    )

    if declared_value is None:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="AOC-4 qualification declaration missing",
            message=(
                "The Auditor's Report was analysed, but the corresponding "
                "AOC-4 qualification declaration is unavailable."
            ),
            evidence={
                "qualification_detected": extracted_value
            }
        )

    if bool(extracted_value) != bool(declared_value):
        return create_finding(
            rule_id=rule_id,
            status=FAIL,
            severity=ERROR,
            title="Auditor qualification disclosure mismatch",
            message=(
                "The Auditor's Report qualification status does not "
                "match the qualification status declared for AOC-4."
            ),
            evidence={
                "auditor_report": extracted_value,
                "aoc4_declared": declared_value
            },
            remediation=(
                "Review the Auditor's Report and correct the "
                "corresponding AOC-4 disclosure."
            ),
            confidence=confidence
        )

    return create_finding(
        rule_id=rule_id,
        status=PASS,
        severity=INFO,
        title="Auditor qualification disclosure verified",
        message=(
            "The Auditor's Report qualification status matches "
            "the AOC-4 declaration."
        ),
        confidence=confidence
    )

# ---------------------------------------------------------
# Board response to auditor qualification validator
# ---------------------------------------------------------

def validate_board_response_to_auditor_qualification(
    context: AOC4Context
) -> Finding:

    rule_id = "AOC4-XVAL-AUD-BR-001"

    if context.reporting.auditor_has_qualification is False:

        return create_finding(
            rule_id=rule_id,
            status=NOT_APPLICABLE,
            severity=INFO,
            title="Auditor qualification response not applicable",
            message=(
                "No auditor qualification has been declared, "
                "so a corresponding Board response check "
                "is not required."
            )
        )

    if context.reporting.auditor_has_qualification is None:

        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Auditor qualification status unknown",
            message=(
                "The system cannot determine whether a "
                "Board response to an auditor qualification "
                "should be required."
            )
        )

    board_report = get_document(
        context,
        "BOARD_REPORT"
    )

    if board_report is None or not board_report.uploaded:

        return create_finding(
            rule_id=rule_id,
            status=FAIL,
            severity=ERROR,
            title="Board's Report unavailable",
            message=(
                "An auditor qualification exists, but "
                "the Board's Report is unavailable for "
                "checking the directors' response."
            )
        )

    response_present, confidence = get_extracted_value(
        board_report,
        "auditor_qualification_response_present"
    )

    if response_present is None or confidence < 0.70:

        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Directors' response requires review",
            message=(
                "The system could not confidently determine "
                "whether the Board's Report contains a response "
                "to the auditor's qualification."
            ),
            confidence=confidence
        )

    if response_present is False:

        return create_finding(
            rule_id=rule_id,
            status=FAIL,
            severity=ERROR,
            title="Directors' response to auditor qualification missing",
            message=(
                "An auditor qualification has been declared, "
                "but no corresponding directors' response "
                "was identified in the Board's Report."
            ),
            remediation=(
                "Review the Board's Report and the response "
                "to the auditor's qualification."
            ),
            confidence=confidence
        )

    return create_finding(
        rule_id=rule_id,
        status=PASS,
        severity=INFO,
        title="Directors' response to auditor qualification identified",
        message=(
            "The Board's Report contains a response "
            "corresponding to the auditor qualification."
        ),
        confidence=confidence
    )

# ---------------------------------------------------------
# MASTER CROSS VALIDATOR
# ---------------------------------------------------------


def validate_aoc4_cross_checks(
    context: AOC4Context
) -> List[Finding]:

    return [
        validate_financial_statement_company_name(context),
        validate_financial_statement_year(context),
        validate_financial_statement_signatories(context),

        validate_board_report_signatories(context),

        validate_auditor_name(context),
        validate_auditor_qualification(context),

        validate_board_response_to_auditor_qualification(context)
    ]