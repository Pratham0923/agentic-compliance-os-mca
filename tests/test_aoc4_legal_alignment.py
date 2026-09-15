from domains.mca.compliance.aoc4.cross_validators import (
    validate_board_report_signatories,
    validate_financial_statement_signatories,
)
from domains.mca.compliance.aoc4.deadlines import validate_aoc4_deadline
from domains.mca.compliance.aoc4.document_validators import (
    validate_financial_statement_structure,
)
from domains.mca.compliance.aoc4.group_validators import (
    validate_aoc1_document_requirement,
    validate_group_reporting_applicability,
)
from domains.mca.compliance.aoc4.schema import (
    AGMDetails,
    AOC4Context,
    CompanyDetails,
    FilingDetails,
    FinancialYear,
    GroupStructure,
    ReportingDetails,
    Signatory,
    SubsidiaryDetails,
)
from domains.mca.compliance.aoc4.validators import (
    validate_extension_approval,
    validate_non_adoption_statement,
)
from core.models import DocumentRecord, ExtractedField


def extracted(name, value, confidence=0.95):
    return ExtractedField(
        field_name=name,
        value=value,
        source_document="verified-fixture.pdf",
        confidence=confidence,
        page_number=1,
        extraction_method="verified_fixture",
    )


def context(statement_nature="ADOPTED"):
    return AOC4Context(
        company=CompanyDetails(
            cin="U1",
            company_name="Example Limited",
            company_type="PRIVATE",
            financial_year=FinancialYear("2025-04-01", "2026-03-31"),
        ),
        filing=FilingDetails(statement_nature=statement_nature),
        agm=AGMDetails(held=True, actual_date="2026-09-20"),
        reporting=ReportingDetails(),
        evaluation_date="2026-10-01",
    )


def signatory_document(document_type, names, confidence=0.95):
    return DocumentRecord(
        document_id=document_type,
        document_type=document_type,
        uploaded=True,
        extracted_fields={
            "signatory_names": extracted("signatory_names", names, confidence),
        },
    )


def test_section_130_revision_deadline_is_review_not_guessed():
    item = context("REVISED_130")
    item.filing.competent_authority_order_date = "2026-08-01"
    finding = validate_aoc4_deadline(item)
    assert finding.status == "REVIEW"
    assert finding.evidence["revision_section"] == "130"
    assert finding.evidence["deadline_status"] == "UNRESOLVED"
    assert finding.evidence["competent_authority_order_date"] == "2026-08-01"


def test_section_131_revision_deadline_is_review_not_guessed():
    item = context("REVISED_131")
    item.filing.competent_authority_order_date = "2026-08-02"
    finding = validate_aoc4_deadline(item)
    assert finding.status == "REVIEW"
    assert finding.evidence["revision_section"] == "131"
    assert finding.evidence["deadline_status"] == "UNRESOLVED"


def test_opc_revision_uses_unresolved_revision_branch():
    item = context("REVISED_130")
    item.company.company_type = "OPC"
    finding = validate_aoc4_deadline(item)
    assert finding.rule_id == "AOC4-DATE-REVISION-001"
    assert finding.status == "REVIEW"


def test_financial_statements_correct_role_configuration_passes():
    item = context()
    item.company.managing_director_appointed = True
    item.company.chief_executive_officer_appointed = False
    item.company.chief_financial_officer_appointed = True
    item.company.company_secretary_appointed = False
    item.financial_statement_signatories = [
        Signatory("Asha Rao", "MANAGING_DIRECTOR"),
        Signatory("Ben Das", "DIRECTOR"),
        Signatory("Chen Sen", "CFO"),
    ]
    item.documents = [signatory_document(
        "FINANCIAL_STATEMENTS", ["Asha Rao", "Ben Das", "Chen Sen"]
    )]
    assert validate_financial_statement_signatories(item).status == "PASS"


def test_financial_statements_missing_required_signatory_fails():
    item = context()
    item.company.managing_director_appointed = True
    item.company.chief_executive_officer_appointed = False
    item.company.chief_financial_officer_appointed = True
    item.company.company_secretary_appointed = False
    item.financial_statement_signatories = [
        Signatory("Asha Rao", "MANAGING_DIRECTOR"),
        Signatory("Ben Das", "DIRECTOR"),
        Signatory("Chen Sen", "CFO"),
    ]
    item.documents = [signatory_document(
        "FINANCIAL_STATEMENTS", ["Asha Rao", "Ben Das"]
    )]
    finding = validate_financial_statement_signatories(item)
    assert finding.status == "FAIL"
    assert "CHIEF_FINANCIAL_OFFICER" in finding.evidence["missing_required_roles"]


def test_financial_statement_signatory_insufficient_context_reviews():
    item = context()
    item.financial_statement_signatories = [Signatory("Asha Rao", "DIRECTOR")]
    item.documents = [signatory_document("FINANCIAL_STATEMENTS", ["Asha Rao"])]
    assert validate_financial_statement_signatories(item).status == "REVIEW"


def test_board_report_authorised_chairperson_alternative_passes():
    item = context()
    item.board_report_signatories = [Signatory(
        "Asha Rao", "CHAIRPERSON", authorized_by_board_as_chairperson=True
    )]
    item.documents = [signatory_document("BOARD_REPORT", ["Asha Rao"])]
    assert validate_board_report_signatories(item).status == "PASS"


def test_board_report_invalid_resolved_configuration_fails():
    item = context()
    item.company.number_of_directors = 3
    item.company.managing_director_appointed = True
    item.board_report_signatories = [
        Signatory("Asha Rao", "MANAGING_DIRECTOR"),
        Signatory("Ben Das", "DIRECTOR"),
    ]
    item.documents = [signatory_document("BOARD_REPORT", ["Ben Das"])]
    assert validate_board_report_signatories(item).status == "FAIL"


def test_board_report_insufficient_authority_context_reviews():
    item = context()
    item.board_report_signatories = [Signatory("Asha Rao", "DIRECTOR")]
    item.documents = [signatory_document("BOARD_REPORT", ["Asha Rao"])]
    assert validate_board_report_signatories(item).status == "REVIEW"


def group_context():
    item = context()
    item.group_structure = GroupStructure(
        has_subsidiaries=True,
        subsidiaries=[SubsidiaryDetails(name="Sub Limited")],
    )
    return item


def test_group_relationship_conclusively_requires_aoc1():
    item = group_context()
    finding = validate_group_reporting_applicability(item)
    assert finding.status == "PASS"
    assert finding.evidence["derived_aoc1_required"] is True
    assert item.group_structure.aoc1_required is True


def test_no_group_relationship_conclusively_does_not_require_aoc1():
    item = context()
    finding = validate_aoc1_document_requirement(item)
    assert finding.status == "NOT_APPLICABLE"
    assert finding.evidence["derived_aoc1_required"] is False


def test_rule6_exemption_missing_facts_requires_review():
    item = group_context()
    item.group_structure.rule6_exemption_claimed = True
    finding = validate_group_reporting_applicability(item)
    assert finding.status == "REVIEW"
    assert finding.evidence["missing_exemption_facts"]


def test_unverified_extension_attachment_is_review_not_failure():
    item = context()
    item.agm.extension_granted = True
    finding = validate_extension_approval(item)
    assert finding.status == "REVIEW"
    assert finding.evidence["current_form_attachment_verified"] is False


def test_unverified_non_adoption_attachment_is_review_not_failure():
    item = context("PROVISIONAL_UNADOPTED")
    finding = validate_non_adoption_statement(item)
    assert finding.status == "REVIEW"
    assert finding.evidence["current_form_attachment_verified"] is False


def test_late_filing_metadata_distinguishes_overdue_from_impossible():
    item = context()
    item.evaluation_date = "2026-11-01"
    finding = validate_aoc4_deadline(item)
    assert finding.status == "FAIL"
    assert finding.evidence["deadline_status"] == "OVERDUE"
    assert finding.evidence["late"] is True
    assert finding.evidence["days_late"] == 12
    assert finding.evidence["filing_still_possible"] is True
    assert "not mean" in finding.message.lower()


def test_minimum_structure_unresolved_component_applicability_reviews():
    item = context()
    item.documents = [DocumentRecord(
        document_id="FS",
        document_type="FINANCIAL_STATEMENTS",
        uploaded=True,
        extracted_fields={
            "detected_sections": extracted(
                "detected_sections",
                [
                    "Balance Sheet",
                    "Statement of Profit and Loss",
                    "Notes to Accounts",
                ],
            ),
        },
    )]
    finding = validate_financial_statement_structure(item)
    assert finding.status == "REVIEW"
    assert finding.evidence["control_scope"] == "MINIMUM_DOCUMENT_STRUCTURE_ONLY"


def test_minimum_structure_missing_required_cash_flow_fails():
    item = context()
    item.reporting.cash_flow_statement_required = True
    item.reporting.statement_of_changes_in_equity_required = False
    item.documents = [DocumentRecord(
        document_id="FS",
        document_type="FINANCIAL_STATEMENTS",
        uploaded=True,
        extracted_fields={
            "detected_sections": extracted(
                "detected_sections",
                [
                    "Balance Sheet",
                    "Statement of Profit and Loss",
                    "Notes to Accounts",
                ],
            ),
        },
    )]
    finding = validate_financial_statement_structure(item)
    assert finding.status == "FAIL"
    assert "cash_flow" in finding.evidence["missing_components"]
