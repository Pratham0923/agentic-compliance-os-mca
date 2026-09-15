import re
from typing import List, Optional

from core.models import Finding, DocumentRecord
from domains.mca.compliance.aoc4.schema import AOC4Context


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
            status=REVIEW,
            severity=REVIEW_SEVERITY,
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
            status=REVIEW,
            severity=REVIEW_SEVERITY,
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

    if confidence < 0.70:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Low-confidence financial year extraction",
            message=(
                "A financial year was extracted from the Financial "
                "Statements, but confidence is too low for automatic "
                "comparison."
            ),
            evidence={
                "extracted_financial_year_end": extracted_year
            },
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
            status=REVIEW,
            severity=REVIEW_SEVERITY,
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

    extracted = set(normalize_name_list(extracted_names))
    signatories = context.financial_statement_signatories

    def role(signatory):
        return "_".join(signatory.designation.upper().split())

    def names_for(roles):
        return {
            normalize_text(signatory.name)
            for signatory in signatories
            if role(signatory) in roles
        }

    director_roles = {"DIRECTOR", "MANAGING_DIRECTOR", "CHAIRPERSON"}
    director_names = names_for(director_roles)
    md_names = names_for({"MANAGING_DIRECTOR"})
    authorized_chairs = {
        normalize_text(signatory.name)
        for signatory in signatories
        if signatory.authorized_by_board_as_chairperson is True
        and role(signatory) == "CHAIRPERSON"
    }

    if context.company.company_type.upper() == "OPC":
        if not director_names:
            missing_roles = ["DIRECTOR"]
        else:
            missing_roles = []
        matched_directors = extracted.intersection(director_names)
        if not missing_roles and matched_directors:
            return create_finding(
                rule_id=rule_id,
                status=PASS,
                severity=INFO,
                title="OPC Financial Statement signatory verified",
                message="A declared OPC director signed the Financial Statements.",
                evidence={
                    "statutory_configuration": "OPC_ONE_DIRECTOR",
                    "matched_signatories": sorted(matched_directors),
                },
                confidence=confidence,
            )
    elif authorized_chairs:
        matched_chairs = extracted.intersection(authorized_chairs)
        if matched_chairs:
            return create_finding(
                rule_id=rule_id,
                status=PASS,
                severity=INFO,
                title="Authorised chairperson signature verified",
                message=(
                    "The explicitly Board-authorised chairperson signed "
                    "the Financial Statements."
                ),
                evidence={
                    "statutory_configuration": "AUTHORISED_CHAIRPERSON",
                    "matched_signatories": sorted(matched_chairs),
                },
                confidence=confidence,
            )
        missing_roles = ["AUTHORISED_CHAIRPERSON"]
    else:
        appointment_facts = {
            "managing_director": context.company.managing_director_appointed,
            "chief_executive_officer": (
                context.company.chief_executive_officer_appointed
            ),
            "chief_financial_officer": (
                context.company.chief_financial_officer_appointed
            ),
            "company_secretary": context.company.company_secretary_appointed,
        }
        unresolved = [key for key, value in appointment_facts.items() if value is None]
        if unresolved:
            return create_finding(
                rule_id=rule_id,
                status=REVIEW,
                severity=REVIEW_SEVERITY,
                title="Financial Statement signing configuration unresolved",
                message=(
                    "Officer-appointment facts are insufficient to resolve "
                    "the section 134(1) signing configuration."
                ),
                evidence={"unresolved_appointment_facts": unresolved},
                confidence=confidence,
            )

        matched_directors = extracted.intersection(director_names)
        missing_roles = []
        if len(director_names) < 2 or len(matched_directors) < 2:
            missing_roles.append("TWO_DIRECTORS")
        if appointment_facts["managing_director"] and not extracted.intersection(md_names):
            missing_roles.append("MANAGING_DIRECTOR")
        officer_roles = (
            ("chief_executive_officer", {"CHIEF_EXECUTIVE_OFFICER", "CEO"}),
            ("chief_financial_officer", {"CHIEF_FINANCIAL_OFFICER", "CFO"}),
            ("company_secretary", {"COMPANY_SECRETARY", "CS"}),
        )
        for fact, roles in officer_roles:
            if appointment_facts[fact]:
                declared_names = names_for(roles)
                if not declared_names or not extracted.intersection(declared_names):
                    missing_roles.append(fact.upper())

        if not missing_roles:
            return create_finding(
                rule_id=rule_id,
                status=PASS,
                severity=INFO,
                title="Financial Statement signing configuration verified",
                message="The resolved section 134(1) signatory configuration is present.",
                evidence={
                    "statutory_configuration": "TWO_DIRECTORS_AND_APPOINTED_OFFICERS",
                    "matched_signatories": sorted(
                        extracted.intersection(
                            set(declared_signatory_names(signatories))
                        )
                    ),
                    "appointment_facts": appointment_facts,
                },
                confidence=confidence,
            )

    if missing_roles:
        return create_finding(
            rule_id=rule_id,
            status=FAIL,
            severity=ERROR,
            title="Financial Statement signing configuration incomplete",
            message=(
                "High-confidence evidence does not contain the required "
                "resolved section 134(1) signatory configuration."
            ),
            evidence={
                "missing_required_roles": missing_roles,
                "declared_signatories": declared_signatory_names(signatories),
                "extracted_signatories": sorted(extracted),
            },
            remediation=(
                "Verify the Financial Statement signatory "
                "information and uploaded document."
            ),
            confidence=confidence
        )

    raise AssertionError("Unhandled Financial Statement signatory configuration")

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
            status=REVIEW,
            severity=REVIEW_SEVERITY,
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

    extracted = set(normalize_name_list(extracted_names))
    signatories = context.board_report_signatories

    def role(signatory):
        return "_".join(signatory.designation.upper().split())

    director_roles = {"DIRECTOR", "MANAGING_DIRECTOR", "CHAIRPERSON"}
    director_names = {
        normalize_text(signatory.name)
        for signatory in signatories
        if role(signatory) in director_roles
    }
    md_names = {
        normalize_text(signatory.name)
        for signatory in signatories
        if role(signatory) == "MANAGING_DIRECTOR"
    }
    authorized_chairs = {
        normalize_text(signatory.name)
        for signatory in signatories
        if signatory.authorized_by_board_as_chairperson is True
        and role(signatory) == "CHAIRPERSON"
    }

    if authorized_chairs:
        matches = extracted.intersection(authorized_chairs)
        configuration = "AUTHORISED_CHAIRPERSON"
        valid = bool(matches)
    elif context.company.number_of_directors == 1:
        matches = extracted.intersection(director_names)
        configuration = "ONE_DIRECTOR_COMPANY"
        valid = bool(matches)
    elif context.company.number_of_directors is None:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Board's Report signing configuration unresolved",
            message=(
                "Director-count and chairperson-authority evidence is "
                "insufficient to resolve the section 134(6) alternative."
            ),
            evidence={
                "number_of_directors": None,
                "authorized_chairperson_declared": False,
            },
            confidence=confidence,
        )
    elif context.company.managing_director_appointed is None:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Board's Report managing-director requirement unresolved",
            message=(
                "Managing-director appointment information is missing for "
                "the multi-director signing configuration."
            ),
            confidence=confidence,
        )
    else:
        matches = extracted.intersection(director_names)
        configuration = "TWO_DIRECTORS"
        valid = len(matches) >= 2
        if context.company.managing_director_appointed:
            configuration = "TWO_DIRECTORS_INCLUDING_MANAGING_DIRECTOR"
            valid = valid and bool(extracted.intersection(md_names))

    if not valid:
        return create_finding(
            rule_id=rule_id,
            status=FAIL,
            severity=ERROR,
            title="Board's Report signing configuration incomplete",
            message=(
                "High-confidence evidence does not contain the resolved "
                "section 134(6) signing configuration."
            ),
            evidence={
                "statutory_configuration": configuration,
                "declared_signatories": declared_signatory_names(signatories),
                "extracted_signatories": sorted(extracted),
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
            "The resolved section 134(6) signing alternative is present."
        ),
        evidence={
            "statutory_configuration": configuration,
            "matched_signatories": sorted(matches),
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
            status=REVIEW,
            severity=REVIEW_SEVERITY,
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


def _normalize_identifier(value):
    if value is None:
        return None
    return "".join(
        character
        for character in str(value).upper()
        if character.isalnum()
    )


def _validate_auditor_identifier(
    context: AOC4Context,
    field_name: str,
    declared_value,
    rule_id: str,
    display_name: str
) -> Finding:
    if context.auditor is None or not declared_value:
        return create_finding(
            rule_id=rule_id,
            status=NOT_APPLICABLE,
            severity=INFO,
            title=f"Auditor {display_name} comparison not applicable",
            message=(
                f"No auditor {display_name} was declared "
                "for comparison."
            )
        )

    document = get_document(context, "AUDITORS_REPORT")
    if document is None or not document.uploaded:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title=f"Auditor {display_name} check unavailable",
            message="Auditor's Report is unavailable."
        )

    extracted, confidence = get_extracted_value(
        document,
        field_name
    )
    if extracted is None or confidence < 0.70:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title=f"Auditor {display_name} requires review",
            message=(
                f"The auditor {display_name} could not be extracted "
                "with sufficient confidence."
            ),
            evidence={
                "expected": declared_value,
                "extracted": extracted
            },
            confidence=confidence
        )

    if _normalize_identifier(extracted) != _normalize_identifier(
        declared_value
    ):
        return create_finding(
            rule_id=rule_id,
            status=FAIL,
            severity=ERROR,
            title=f"Auditor {display_name} mismatch",
            message=(
                f"The auditor {display_name} in the Auditor's Report "
                "does not match the AOC-4 auditor declaration."
            ),
            evidence={
                "expected": declared_value,
                "extracted": extracted
            },
            remediation=(
                f"Verify the declared auditor {display_name} and "
                "the uploaded Auditor's Report."
            ),
            confidence=confidence
        )

    return create_finding(
        rule_id=rule_id,
        status=PASS,
        severity=INFO,
        title=f"Auditor {display_name} verified",
        message=(
            f"The auditor {display_name} matches the "
            "AOC-4 auditor declaration."
        ),
        evidence={
            "verified_value": extracted
        },
        confidence=confidence
    )


def validate_auditor_frn(
    context: AOC4Context
) -> Finding:
    declared = (
        context.auditor.firm_registration_number
        if context.auditor
        else None
    )
    return _validate_auditor_identifier(
        context=context,
        field_name="firm_registration_number",
        declared_value=declared,
        rule_id="AOC4-XVAL-AUD-FRN-001",
        display_name="firm registration number"
    )


def validate_auditor_membership_number(
    context: AOC4Context
) -> Finding:
    declared = None
    if context.auditor:
        declared = (
            context.auditor.signing_member_membership_number
            or context.auditor.membership_number
        )
    return _validate_auditor_identifier(
        context=context,
        field_name="membership_number",
        declared_value=declared,
        rule_id="AOC4-XVAL-AUD-MEMBERSHIP-001",
        display_name="membership number"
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
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Audit qualification check unavailable",
            message="Auditor's Report is unavailable."
        )

    opinion, opinion_confidence = get_extracted_value(
        document,
        "auditor_opinion"
    )

    modified_opinions = {
        "QUALIFIED",
        "ADVERSE",
        "DISCLAIMER"
    }

    if opinion is not None:
        confidence = opinion_confidence
        if opinion == "UNKNOWN" or confidence < 0.70:
            return create_finding(
                rule_id=rule_id,
                status=REVIEW,
                severity=REVIEW_SEVERITY,
                title="Auditor opinion requires review",
                message=(
                    "The auditor opinion could not be classified "
                    "with sufficient confidence."
                ),
                evidence={
                    "auditor_opinion": opinion
                },
                confidence=confidence
            )
        if opinion == "UNMODIFIED":
            extracted_value = False
        elif opinion in modified_opinions:
            extracted_value = True
        else:
            return create_finding(
                rule_id=rule_id,
                status=REVIEW,
                severity=REVIEW_SEVERITY,
                title="Unsupported auditor opinion classification",
                message=(
                    "The extracted auditor opinion is not a recognized "
                    "AOC-4 opinion classification."
                ),
                evidence={
                    "auditor_opinion": opinion
                },
                confidence=confidence
            )
    else:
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
                "auditor_opinion": opinion,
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
                "auditor_opinion": opinion,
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
            "The Auditor's Report opinion is consistent with "
            "the backward-compatible AOC-4 qualification declaration."
        ),
        evidence={
            "auditor_opinion": opinion,
            "qualification_detected": extracted_value
        },
        confidence=confidence
    )

# ---------------------------------------------------------
# Board response to auditor qualification validator
# ---------------------------------------------------------

def validate_board_response_to_auditor_qualification(
    context: AOC4Context
) -> Finding:

    rule_id = "AOC4-XVAL-AUD-BR-001"

    auditor_report = get_document(
        context,
        "AUDITORS_REPORT"
    )
    opinion = None
    opinion_confidence = 0.0
    if auditor_report is not None and auditor_report.uploaded:
        opinion, opinion_confidence = get_extracted_value(
            auditor_report,
            "auditor_opinion"
        )

    if (
        opinion == "UNMODIFIED"
        and opinion_confidence >= 0.70
    ):

        return create_finding(
            rule_id=rule_id,
            status=NOT_APPLICABLE,
            severity=INFO,
            title="Board response to modified opinion not applicable",
            message=(
                "The Auditor's Report contains an unmodified opinion."
            ),
            evidence={
                "auditor_opinion": opinion
            }
        )

    modified_opinions = {
        "QUALIFIED",
        "ADVERSE",
        "DISCLAIMER"
    }
    if opinion is not None and (
        opinion == "UNKNOWN"
        or opinion_confidence < 0.70
        or opinion not in modified_opinions
    ):

        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Auditor opinion requires review",
            message=(
                "The system cannot determine whether a Board response "
                "to a modified auditor opinion is required."
            ),
            evidence={
                "auditor_opinion": opinion
            },
            confidence=opinion_confidence
        )

    if opinion is None:
        if context.reporting.auditor_has_qualification is False:
            return create_finding(
                rule_id=rule_id,
                status=NOT_APPLICABLE,
                severity=INFO,
                title="Auditor qualification response not applicable",
                message=(
                    "No modified opinion has been identified or declared."
                )
            )
        if context.reporting.auditor_has_qualification is None:
            return create_finding(
                rule_id=rule_id,
                status=REVIEW,
                severity=REVIEW_SEVERITY,
                title="Auditor opinion status unknown",
                message=(
                    "The system cannot determine whether a Board response "
                    "to a modified auditor opinion is required."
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
                "A modified auditor opinion exists, but "
                "the Board's Report is unavailable for "
                "checking the directors' response."
            )
        )

    response_present, confidence = get_extracted_value(
        board_report,
        "auditor_qualification_response_present"
    )

    response_field = board_report.extracted_fields.get(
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
                "to the modified auditor opinion."
            ),
            evidence={
                "auditor_opinion": opinion,
                "page_number": (
                    response_field.page_number
                    if response_field
                    else None
                ),
                "raw_text": (
                    response_field.raw_text
                    if response_field
                    else None
                )
            },
            confidence=confidence
        )

    if response_present is False:

        return create_finding(
            rule_id=rule_id,
            status=FAIL,
            severity=ERROR,
            title="Directors' response to auditor qualification missing",
            message=(
                "A modified auditor opinion has been identified, "
                "but no corresponding directors' response "
                "was identified in the Board's Report."
            ),
            remediation=(
                "Review the Board's Report and the response "
                "to the auditor's findings."
            ),
            evidence={
                "auditor_opinion": opinion,
                "page_number": response_field.page_number,
                "raw_text": response_field.raw_text
            },
            confidence=confidence
        )

    return create_finding(
        rule_id=rule_id,
        status=PASS,
        severity=INFO,
        title="Directors' response to auditor qualification identified",
        message=(
            "The Board's Report contains a response "
            "corresponding to the modified auditor opinion."
        ),
        evidence={
            "auditor_opinion": opinion,
            "page_number": response_field.page_number,
            "raw_text": response_field.raw_text
        },
        confidence=confidence
    )


_LINKAGE_STOP_WORDS = {
    "about",
    "after",
    "against",
    "auditor",
    "auditors",
    "board",
    "company",
    "directors",
    "during",
    "explanation",
    "financial",
    "from",
    "have",
    "opinion",
    "qualification",
    "report",
    "response",
    "statements",
    "that",
    "their",
    "there",
    "these",
    "this",
    "were",
    "with"
}


def _linkage_tokens(value):
    return {
        token
        for token in re.findall(
            r"[a-z0-9]+",
            normalize_text(value) or ""
        )
        if len(token) >= 4
        and token not in _LINKAGE_STOP_WORDS
    }


def _issues_link(
    issue,
    response
) -> bool:
    issue_tokens = _linkage_tokens(issue)
    response_tokens = _linkage_tokens(response)
    if not issue_tokens or not response_tokens:
        return False
    overlap = issue_tokens.intersection(response_tokens)
    return (
        len(overlap) >= 2
        and len(overlap) / min(
            len(issue_tokens),
            len(response_tokens)
        ) >= 0.35
    )


def validate_auditor_board_issue_linkage(
    context: AOC4Context
) -> Finding:
    rule_id = "AOC4-XVAL-AUD-BR-ISSUE-001"
    auditor_report = get_document(context, "AUDITORS_REPORT")
    if auditor_report is None or not auditor_report.uploaded:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Auditor-Board issue linkage unavailable",
            message="Auditor's Report is unavailable."
        )

    opinion_field = auditor_report.extracted_fields.get(
        "auditor_opinion"
    )
    if (
        opinion_field
        and opinion_field.value == "UNMODIFIED"
        and opinion_field.confidence >= 0.70
    ):
        return create_finding(
            rule_id=rule_id,
            status=NOT_APPLICABLE,
            severity=INFO,
            title="Auditor-Board issue linkage not applicable",
            message=(
                "The Auditor's Report contains an unmodified opinion."
            ),
            evidence={
                "auditor_opinion": opinion_field.value
            }
        )

    if (
        opinion_field is None
        or opinion_field.value not in {
            "QUALIFIED",
            "ADVERSE",
            "DISCLAIMER"
        }
        or opinion_field.confidence < 0.70
    ):
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Auditor opinion issue linkage requires review",
            message=(
                "A modified auditor opinion could not be confirmed "
                "with sufficient confidence."
            ),
            confidence=(
                opinion_field.confidence
                if opinion_field
                else 0.0
            )
        )

    issue_field = auditor_report.extracted_fields.get(
        "modified_opinion_issues"
    )
    if (
        issue_field is None
        or not issue_field.value
        or issue_field.confidence < 0.70
    ):
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Modified-opinion issues require review",
            message=(
                "Clear issue-level observations could not be extracted "
                "from the modified Auditor's Report."
            ),
            confidence=(
                issue_field.confidence
                if issue_field
                else 0.0
            )
        )

    board_report = get_document(context, "BOARD_REPORT")
    if board_report is None or not board_report.uploaded:
        return create_finding(
            rule_id=rule_id,
            status=FAIL,
            severity=ERROR,
            title="Board response unavailable for auditor issues",
            message=(
                "A modified auditor opinion contains clear issues, "
                "but the Board's Report is unavailable."
            )
        )

    presence_field = board_report.extracted_fields.get(
        "auditor_qualification_response_present"
    )
    response_field = board_report.extracted_fields.get(
        "board_issue_responses"
    )
    explicitly_missing = (
        presence_field is not None
        and presence_field.value is False
        and presence_field.confidence >= 0.70
    ) or (
        response_field is not None
        and response_field.extraction_method
        == "explicit_missing_board_issue_response"
        and response_field.confidence >= 0.70
    )
    if explicitly_missing:
        return create_finding(
            rule_id=rule_id,
            status=FAIL,
            severity=ERROR,
            title="Board response to auditor issues explicitly missing",
            message=(
                "The Board's Report explicitly indicates that no "
                "response or explanation was provided."
            ),
            evidence={
                "auditor_opinion": opinion_field.value,
                "auditor_issues": issue_field.candidate_values,
                "board_response": (
                    response_field.candidate_values
                    if response_field
                    else presence_field.candidate_values
                )
            },
            confidence=(
                response_field.confidence
                if response_field
                else presence_field.confidence
            )
        )

    if (
        response_field is None
        or not response_field.value
        or response_field.confidence < 0.70
    ):
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Board issue responses require review",
            message=(
                "Board responses could not be extracted with "
                "sufficient confidence for issue-level linkage."
            ),
            confidence=(
                response_field.confidence
                if response_field
                else 0.0
            )
        )

    linked = []
    unlinked = []
    for issue in issue_field.value:
        matching_response = next(
            (
                response
                for response in response_field.value
                if _issues_link(issue, response)
            ),
            None
        )
        if matching_response:
            linked.append({
                "issue": issue,
                "response": matching_response
            })
        else:
            unlinked.append(issue)

    if unlinked:
        return create_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Auditor-Board issue linkage requires review",
            message=(
                "One or more auditor issues could not be linked "
                "deterministically to a Board response."
            ),
            evidence={
                "linked": linked,
                "unlinked_issues": unlinked,
                "auditor_issue_candidates": (
                    issue_field.candidate_values
                ),
                "board_response_candidates": (
                    response_field.candidate_values
                )
            },
            confidence=min(
                issue_field.confidence,
                response_field.confidence
            )
        )

    return create_finding(
        rule_id=rule_id,
        status=PASS,
        severity=INFO,
        title="Auditor issues linked to Board responses",
        message=(
            "Each clear modified-opinion issue was linked "
            "to a Board response."
        ),
        evidence={
            "auditor_opinion": opinion_field.value,
            "linked": linked,
            "auditor_issue_candidates": issue_field.candidate_values,
            "board_response_candidates": response_field.candidate_values
        },
        confidence=min(
            issue_field.confidence,
            response_field.confidence
        )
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
        validate_auditor_frn(context),
        validate_auditor_membership_number(context),
        validate_auditor_qualification(context),

        validate_board_response_to_auditor_qualification(context),
        validate_auditor_board_issue_linkage(context)
    ]
