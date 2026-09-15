from datetime import datetime
from typing import Optional, List
from domains.mca.compliance.aoc4.deadlines import validate_aoc4_deadline
from core.models import Finding
from domains.mca.compliance.aoc4.schema import AOC4Context
from domains.mca.compliance.aoc4.cross_validators import (
    validate_aoc4_cross_checks
)
from domains.mca.compliance.aoc4.group_validators import (
    validate_aoc4_group_rules
)
from domains.mca.compliance.aoc4.document_validators import (
    validate_aoc4_document_structure
)

# ---------------------------------------------------------
# CONSTANTS
# ---------------------------------------------------------

PASS = "PASS"
FAIL = "FAIL"
REVIEW = "REVIEW"
NOT_APPLICABLE = "NOT_APPLICABLE"

ERROR = "ERROR"
WARNING = "WARNING"
REVIEW_SEVERITY = "REVIEW"
INFO = "INFO"


# ---------------------------------------------------------
# HELPERS
# ---------------------------------------------------------

def parse_date(date_string: Optional[str]):
    """
    Convert YYYY-MM-DD string into a Python date object.
    """

    if not date_string:
        return None

    try:
        return datetime.strptime(
            date_string,
            "%Y-%m-%d"
        ).date()

    except ValueError:
        return None


def get_document(context: AOC4Context, document_type: str):
    """
    Find a document of a particular type
    in the AOC-4 context.
    """

    for document in context.documents:

        if document.document_type == document_type:
            return document

    return None


def create_finding(
    rule_id: str,
    rule_type: str,
    status: str,
    severity: str,
    title: str,
    message: str,
    evidence=None,
    remediation=None,
    confidence: float = 1.0
):
    """
    Helper to consistently create AOC-4 findings.
    """

    return Finding(
        finding_id=f"FIND-{rule_id}",
        compliance="AOC-4",
        rule_id=rule_id,
        rule_type=rule_type,
        status=status,
        severity=severity,
        title=title,
        message=message,
        evidence=evidence or {},
        remediation=remediation,
        confidence=confidence
    )


# ---------------------------------------------------------
# CORE DOCUMENT VALIDATION
# ---------------------------------------------------------

def validate_core_documents(
    context: AOC4Context
) -> List[Finding]:

    findings = []

    required_documents = {
        "FINANCIAL_STATEMENTS": "Financial Statements",
        "BOARD_REPORT": "Board's Report",
        "AUDITORS_REPORT": "Auditor's Report"
    }

    for document_type, display_name in required_documents.items():

        document = get_document(
            context,
            document_type
        )

        rule_id = f"AOC4-DOC-{document_type}"

        # -------------------------------------------------
        # CASE 1 — DOCUMENT NOT SUPPLIED AT ALL
        # -------------------------------------------------

        if document is None or not document.uploaded:

            findings.append(
                create_finding(
                    rule_id=rule_id,
                    rule_type="DOCUMENT_REQUIREMENT",
                    status=FAIL,
                    severity=ERROR,
                    title=f"{display_name} missing",
                    message=(
                        f"{display_name} is a mandatory "
                        f"AOC-4 document but has not been supplied."
                    ),
                    remediation=(
                        f"Upload the required {display_name}."
                    )
                )
            )

            continue

        # -------------------------------------------------
        # CASE 2 — DOCUMENT SUPPLIED BUT INTAKE NOT RUN
        # -------------------------------------------------

        intake_status = document.metadata.get(
            "intake_status"
        )

        if intake_status is None:

            findings.append(
                create_finding(
                    rule_id=rule_id,
                    rule_type="DOCUMENT_REQUIREMENT",
                    status=REVIEW,
                    severity=REVIEW_SEVERITY,
                    title=f"{display_name} intake not verified",
                    message=(
                        f"{display_name} was marked as uploaded, "
                        f"but the document intake layer has not "
                        f"verified the physical file."
                    ),
                    remediation=(
                        "Run the document intake process before "
                        "compliance validation."
                    )
                )
            )

            continue

        # -------------------------------------------------
        # CASE 3 — FILE DOES NOT EXIST
        # -------------------------------------------------

        if intake_status == "FILE_NOT_FOUND":

            findings.append(
                create_finding(
                    rule_id=rule_id,
                    rule_type="DOCUMENT_REQUIREMENT",
                    status=FAIL,
                    severity=ERROR,
                    title=f"{display_name} file not found",
                    message=(
                        f"{display_name} was marked as uploaded, "
                        f"but the physical file could not be found."
                    ),
                    evidence={
                        "file_path": document.file_path,
                        "intake_status": intake_status
                    },
                    remediation=(
                        f"Provide a valid {display_name} file."
                    )
                )
            )

            continue

        # -------------------------------------------------
        # CASE 4 — INVALID FILE TYPE
        # -------------------------------------------------

        if intake_status == "INVALID_FILE_TYPE":

            findings.append(
                create_finding(
                    rule_id=rule_id,
                    rule_type="DOCUMENT_REQUIREMENT",
                    status=FAIL,
                    severity=ERROR,
                    title=f"Invalid {display_name} file type",
                    message=(
                        f"The supplied {display_name} is not "
                        f"a valid PDF document."
                    ),
                    evidence={
                        "intake_status": intake_status
                    },
                    remediation=(
                        f"Upload {display_name} in PDF format."
                    )
                )
            )

            continue

        # -------------------------------------------------
        # CASE 5 — PDF CANNOT BE READ
        # -------------------------------------------------

        if intake_status == "PDF_READ_ERROR":

            findings.append(
                create_finding(
                    rule_id=rule_id,
                    rule_type="DOCUMENT_REQUIREMENT",
                    status=FAIL,
                    severity=ERROR,
                    title=f"{display_name} cannot be read",
                    message=(
                        f"The supplied {display_name} could not "
                        f"be opened or processed as a valid PDF."
                    ),
                    evidence={
                        "intake_status": intake_status,
                        "intake_error": document.metadata.get(
                            "intake_error"
                        )
                    },
                    remediation=(
                        f"Upload a readable copy of {display_name}."
                    )
                )
            )

            continue

        # -------------------------------------------------
        # CASE 6 — SCANNED / OCR REQUIRED
        # -------------------------------------------------

        if intake_status == "OCR_REQUIRED":

            findings.append(
                create_finding(
                    rule_id=rule_id,
                    rule_type="DOCUMENT_REQUIREMENT",
                    status=REVIEW,
                    severity=REVIEW_SEVERITY,
                    title=f"{display_name} requires OCR",
                    message=(
                        f"{display_name} appears to contain "
                        f"insufficient machine-readable text."
                    ),
                    evidence={
                        "intake_status": intake_status,
                        "page_count": document.metadata.get(
                            "page_count"
                        )
                    },
                    remediation=(
                        "Run OCR or document-AI extraction before "
                        "automatic compliance validation."
                    )
                )
            )

            continue

        if intake_status == "DOCUMENT_TYPE_MISMATCH":
            findings.append(
                create_finding(
                    rule_id=rule_id,
                    rule_type="DOCUMENT_REQUIREMENT",
                    status=FAIL,
                    severity=ERROR,
                    title=f"Incorrect {display_name} document",
                    message=(
                        f"The supplied file was declared as "
                        f"{display_name}, but its detected "
                        f"document type does not match."
                    ),
                    evidence={
                        "declared_type": document.document_type,
                        "detected_type": document.metadata.get(
                            "detected_document_type"
                        ),
                        "identity_confidence": document.metadata.get(
                            "identity_confidence"
                        )
                    },
                    remediation=(
                        f"Upload the correct {display_name}."
                    )
                )
            )

            continue

        if intake_status == "IDENTITY_REVIEW_REQUIRED":
            findings.append(
                create_finding(
                    rule_id=rule_id,
                    rule_type="DOCUMENT_REQUIREMENT",
                    status=REVIEW,
                    severity=REVIEW_SEVERITY,
                    title=f"{display_name} identity requires review",
                    message=(
                        f"The file is readable, but the system "
                        f"could not confidently identify it as "
                        f"{display_name}."
                    ),
                    evidence={
                        "detected_type": document.metadata.get(
                            "detected_document_type"
                        ),
                        "identity_confidence": document.metadata.get(
                            "identity_confidence"
                        )
                    }
                )
            )

            continue
        # -------------------------------------------------
        # CASE 7 — ACCEPTED
        # -------------------------------------------------

        if intake_status == "ACCEPTED":

            findings.append(
                create_finding(
                    rule_id=rule_id,
                    rule_type="DOCUMENT_REQUIREMENT",
                    status=PASS,
                    severity=INFO,
                    title=f"{display_name} available",
                    message=(
                        f"{display_name} has been supplied "
                        f"and passed document intake validation."
                    ),
                    evidence={
                        "file_exists": document.metadata.get(
                            "file_exists"
                        ),
                        "file_readable": document.metadata.get(
                            "file_readable"
                        ),
                        "has_extractable_text": document.metadata.get(
                            "has_extractable_text"
                        ),
                        "page_count": document.metadata.get(
                            "page_count"
                        )
                    }
                )
            )

            continue

        # -------------------------------------------------
        # CASE 8 — UNKNOWN INTAKE STATUS
        # -------------------------------------------------

        findings.append(
            create_finding(
                rule_id=rule_id,
                rule_type="DOCUMENT_REQUIREMENT",
                status=REVIEW,
                severity=REVIEW_SEVERITY,
                title=f"{display_name} intake requires review",
                message=(
                    f"{display_name} has an unrecognized "
                    f"document intake status."
                ),
                evidence={
                    "intake_status": intake_status
                }
            )
        )

    return findings


# ---------------------------------------------------------
# AGM NOT HELD DOCUMENT RULE
# ---------------------------------------------------------

def validate_no_agm_statement(
    context: AOC4Context
) -> Finding:

    rule_id = "AOC4-DOC-NO-AGM"

    if context.agm.held:

        return create_finding(
            rule_id=rule_id,
            rule_type="DOCUMENT_REQUIREMENT",
            status=NOT_APPLICABLE,
            severity=INFO,
            title="No-AGM statement not applicable",
            message=(
                "The AGM was held, so the statement "
                "explaining non-holding of AGM is not required."
            )
        )

    document = get_document(
        context,
        "NO_AGM_STATEMENT"
    )

    if document is None or not document.uploaded:

        return create_finding(
            rule_id=rule_id,
            rule_type="DOCUMENT_REQUIREMENT",
            status=FAIL,
            severity=ERROR,
            title="Statement explaining non-holding of AGM missing",
            message=(
                "The AGM was not held, but the required "
                "statement explaining the reasons was not provided."
            ),
            evidence={
                "agm_held": False,
                "document_uploaded": False
            },
            remediation=(
                "Provide the statement explaining the fact "
                "and reasons for not holding the AGM."
            )
        )

    return create_finding(
        rule_id=rule_id,
        rule_type="DOCUMENT_REQUIREMENT",
        status=PASS,
        severity=INFO,
        title="No-AGM statement available",
        message=(
            "The statement explaining why the AGM "
            "was not held has been provided."
        )
    )


# ---------------------------------------------------------
# AGM EXTENSION DOCUMENT RULE
# ---------------------------------------------------------

def validate_extension_approval(
    context: AOC4Context
) -> Finding:

    rule_id = "AOC4-DOC-EXTENSION"

    if not context.agm.extension_granted:

        return create_finding(
            rule_id=rule_id,
            rule_type="DOCUMENT_REQUIREMENT",
            status=NOT_APPLICABLE,
            severity=INFO,
            title="Extension approval not applicable",
            message="No AGM extension has been declared."
        )

    document = get_document(
        context,
        "AGM_EXTENSION_APPROVAL"
    )

    if document is None or not document.uploaded:

        return create_finding(
            rule_id=rule_id,
            rule_type="DOCUMENT_REQUIREMENT",
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="AGM extension attachment requirement requires review",
            message=(
                "An AGM extension was declared. Section 96 supports the "
                "underlying extension event, but a current MCA V3 authority "
                "requiring the approval as an AOC-4 attachment is not verified."
            ),
            evidence={
                "extension_granted": True,
                "document_uploaded": False,
                "statutory_event_authority": "CA2013-S96",
                "current_form_attachment_verified": False,
                "historical_attachment_source": "AOC4-XBRL-2015-HISTORICAL"
            },
            remediation=(
                "Confirm the current MCA V3 attachment requirement and "
                "retain the Registrar's extension evidence."
            )
        )

    return create_finding(
        rule_id=rule_id,
        rule_type="DOCUMENT_REQUIREMENT",
        status=PASS,
        severity=INFO,
        title="AGM extension approval available",
        message="The declared extension approval document is available."
    )


# ---------------------------------------------------------
# PROVISIONAL FINANCIAL STATEMENT RULE
# ---------------------------------------------------------

def validate_non_adoption_statement(
    context: AOC4Context
) -> Finding:

    rule_id = "AOC4-DOC-NON-ADOPTION"

    if context.filing.statement_nature != "PROVISIONAL_UNADOPTED":

        return create_finding(
            rule_id=rule_id,
            rule_type="DOCUMENT_REQUIREMENT",
            status=NOT_APPLICABLE,
            severity=INFO,
            title="Non-adoption statement not applicable",
            message=(
                "The filing is not for provisional "
                "unadopted financial statements."
            )
        )

    document = get_document(
        context,
        "NON_ADOPTION_STATEMENT"
    )

    if document is None or not document.uploaded:

        return create_finding(
            rule_id=rule_id,
            rule_type="DOCUMENT_REQUIREMENT",
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Non-adoption attachment requirement requires review",
            message=(
                "Section 137 requires provisional filing of the unadopted "
                "statements, but a current MCA V3 authority requiring a "
                "separate non-adoption explanation attachment is not verified."
            ),
            evidence={
                "statement_nature": "PROVISIONAL_UNADOPTED",
                "document_uploaded": False,
                "statutory_filing_authority": "CA2013-S137",
                "current_form_attachment_verified": False,
                "historical_attachment_source": "AOC4-XBRL-2015-HISTORICAL"
            },
            remediation=(
                "Confirm the current MCA V3 attachment requirement; do not "
                "omit the provisional statements required by section 137."
            )
        )

    return create_finding(
        rule_id=rule_id,
        rule_type="DOCUMENT_REQUIREMENT",
        status=PASS,
        severity=INFO,
        title="Non-adoption explanation available",
        message="The required non-adoption statement is available."
    )


# ---------------------------------------------------------
# DATE / CHRONOLOGY VALIDATION
# ---------------------------------------------------------

def validate_adjourned_agm_date(
    context: AOC4Context
) -> Finding:

    rule_id = "AOC4-DATE-ADJOURNED-001"

    if not context.agm.adopted_at_adjourned_agm:

        return create_finding(
            rule_id=rule_id,
            rule_type="DATE_RULE",
            status=NOT_APPLICABLE,
            severity=INFO,
            title="Adjourned AGM validation not applicable",
            message="Financial statements were not adopted at an adjourned AGM."
        )

    original_agm = parse_date(
        context.agm.actual_date
    )

    adjourned_agm = parse_date(
        context.agm.adjourned_agm_date
    )

    if original_agm is None or adjourned_agm is None:

        return create_finding(
            rule_id=rule_id,
            rule_type="DATE_RULE",
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Unable to validate adjourned AGM chronology",
            message=(
                "The AGM dates are missing or invalid, "
                "so the chronology could not be validated."
            )
        )

    if adjourned_agm <= original_agm:

        return create_finding(
            rule_id=rule_id,
            rule_type="DATE_RULE",
            status=FAIL,
            severity=ERROR,
            title="Invalid adjourned AGM date",
            message=(
                "The adjourned AGM date must occur "
                "after the original AGM date."
            ),
            evidence={
                "original_agm": str(original_agm),
                "adjourned_agm": str(adjourned_agm)
            }
        )

    return create_finding(
        rule_id=rule_id,
        rule_type="DATE_RULE",
        status=PASS,
        severity=INFO,
        title="Adjourned AGM chronology valid",
        message="The adjourned AGM occurs after the original AGM."
    )


# ---------------------------------------------------------
# MASTER AOC-4 VALIDATOR
# ---------------------------------------------------------

def validate_aoc4(
    context: AOC4Context
) -> List[Finding]:

    findings = []

    findings.extend(
        validate_core_documents(context)
    )

    findings.append(
        validate_no_agm_statement(context)
    )

    findings.append(
        validate_extension_approval(context)
    )

    findings.append(
        validate_non_adoption_statement(context)
    )

    findings.append(
        validate_adjourned_agm_date(context)
    )

    findings.append(
        validate_aoc4_deadline(context)
    )

    findings.extend(
        validate_aoc4_cross_checks(context)
    )

    findings.extend(
        validate_aoc4_group_rules(context)
    )
    findings.extend(
        validate_aoc4_document_structure(context)
    )

    return findings
