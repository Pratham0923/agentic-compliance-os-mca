import pytest

from domains.mca.evidence.evidence_extraction_agent import (
    extract_board_report_evidence,
)
from core.models import DocumentRecord, ExtractedField
from domains.mca.compliance.aoc4.cross_validators import (
    validate_auditor_frn,
    validate_auditor_membership_number,
    validate_auditor_name,
    validate_board_response_to_auditor_qualification,
)
from domains.mca.compliance.aoc4.evidence_extraction import (
    extract_aoc1_evidence,
    extract_board_response,
)
from domains.mca.compliance.aoc4.group_validators import (
    validate_aoc1_entities,
)
from domains.mca.compliance.aoc4.schema import (
    AGMDetails,
    AOC4Context,
    AuditorDetails,
    CompanyDetails,
    FilingDetails,
    FinancialYear,
    GroupStructure,
    ReportingDetails,
    SubsidiaryDetails,
)


def pages(*texts):
    return [
        {"page_number": index, "text": text}
        for index, text in enumerate(texts, start=1)
    ]


def extracted(
    field_name,
    value,
    confidence=0.95,
    page_number=1,
):
    return ExtractedField(
        field_name=field_name,
        value=value,
        source_document="fixture.pdf",
        confidence=confidence,
        page_number=page_number,
    )


def make_context(
    documents,
    auditor=None,
    group_structure=None,
    qualification=None,
):
    return AOC4Context(
        company=CompanyDetails(
            cin="U12345KA2020PTC123456",
            company_name="ABC Private Limited",
            company_type="PRIVATE",
            financial_year=FinancialYear(
                start_date="2025-04-01",
                end_date="2026-03-31",
            ),
        ),
        filing=FilingDetails(statement_nature="ADOPTED"),
        agm=AGMDetails(
            held=True,
            actual_date="2026-09-20",
        ),
        auditor=auditor,
        reporting=ReportingDetails(
            auditor_has_qualification=qualification,
        ),
        group_structure=group_structure or GroupStructure(),
        documents=documents,
        evaluation_date="2026-10-10",
    )


def auditor_document(opinion):
    return DocumentRecord(
        document_id="AUD-1",
        document_type="AUDITORS_REPORT",
        uploaded=True,
        extracted_fields={
            "auditor_opinion": extracted(
                "auditor_opinion",
                opinion,
            ),
        },
    )


def board_document(response_field):
    return DocumentRecord(
        document_id="BR-1",
        document_type="BOARD_REPORT",
        uploaded=True,
        extracted_fields={
            "auditor_qualification_response_present": response_field,
        },
    )


def test_modified_opinion_board_response_present_with_provenance():
    page_data = pages(
        "BOARD'S REPORT\nOperations overview",
        "Board's response to auditor qualification\n"
        "The Board explains that the inventory records were corrected.",
    )
    response = extract_board_response(page_data, "board.pdf")
    context = make_context(
        [
            auditor_document("QUALIFIED"),
            board_document(response),
        ],
        qualification=True,
    )

    finding = validate_board_response_to_auditor_qualification(
        context
    )

    assert response.value is True
    assert response.page_number == 2
    assert response.raw_text
    assert response.extraction_method == (
        "audit_issue_board_response_window"
    )
    assert finding.status == "PASS"
    assert finding.evidence["auditor_opinion"] == "QUALIFIED"
    assert finding.evidence["page_number"] == 2


@pytest.mark.parametrize(
    "opinion",
    ["QUALIFIED", "ADVERSE", "DISCLAIMER"],
)
def test_each_modified_opinion_requires_board_response(opinion):
    response = extract_board_response(
        pages(
            "The Board has not provided an explanation "
            "for the auditor's qualification."
        ),
        "board.pdf",
    )
    context = make_context(
        [
            auditor_document(opinion),
            board_document(response),
        ],
        qualification=True,
    )

    finding = validate_board_response_to_auditor_qualification(
        context
    )

    assert response.value is False
    assert response.confidence >= 0.70
    assert finding.status == "FAIL"
    assert finding.evidence["auditor_opinion"] == opinion


def test_ambiguous_board_response_produces_review():
    response = extract_board_response(
        pages(
            "The statutory auditor issued a qualified opinion. "
            "The matter is noted."
        ),
        "board.pdf",
    )
    context = make_context(
        [
            auditor_document("QUALIFIED"),
            board_document(response),
        ],
        qualification=True,
    )

    finding = validate_board_response_to_auditor_qualification(
        context
    )

    assert response.value is None
    assert response.confidence < 0.70
    assert finding.status == "REVIEW"


def test_unmodified_opinion_makes_board_response_not_applicable():
    context = make_context(
        [auditor_document("UNMODIFIED")],
        qualification=False,
    )

    finding = validate_board_response_to_auditor_qualification(
        context
    )

    assert finding.status == "NOT_APPLICABLE"


def test_board_report_orchestrator_adds_response_evidence():
    document = DocumentRecord(
        document_id="BR-1",
        document_type="BOARD_REPORT",
        file_name="board.pdf",
        uploaded=True,
    )
    text = (
        "BOARD'S REPORT\n"
        "Board's explanation of the auditor's adverse remark\n"
        "The Board explains the corrective controls implemented."
    )

    fields = extract_board_report_evidence(
        document,
        text,
        pages(text),
    )

    assert (
        fields["auditor_qualification_response_present"].value
        is True
    )


def test_auditor_name_and_membership_match_but_frn_mismatches():
    document = DocumentRecord(
        document_id="AUD-1",
        document_type="AUDITORS_REPORT",
        uploaded=True,
        extracted_fields={
            "auditor_name": extracted(
                "auditor_name",
                "XYZ & Associates",
            ),
            "firm_registration_number": extracted(
                "firm_registration_number",
                "999999W",
            ),
            "membership_number": extracted(
                "membership_number",
                "123456",
            ),
        },
    )
    context = make_context(
        [document],
        auditor=AuditorDetails(
            auditor_type="FIRM",
            name="XYZ & Associates",
            firm_registration_number="123456W",
            signing_member_membership_number="123456",
        ),
    )

    assert validate_auditor_name(context).status == "PASS"
    assert validate_auditor_frn(context).status == "FAIL"
    assert (
        validate_auditor_membership_number(context).status
        == "PASS"
    )


def test_auditor_membership_mismatch_fails():
    document = DocumentRecord(
        document_id="AUD-1",
        document_type="AUDITORS_REPORT",
        uploaded=True,
        extracted_fields={
            "membership_number": extracted(
                "membership_number",
                "654321",
            ),
        },
    )
    context = make_context(
        [document],
        auditor=AuditorDetails(
            auditor_type="FIRM",
            name="XYZ & Associates",
            membership_number="123456",
        ),
    )

    assert (
        validate_auditor_membership_number(context).status
        == "FAIL"
    )


def test_missing_auditor_identifier_extraction_requires_review():
    document = DocumentRecord(
        document_id="AUD-1",
        document_type="AUDITORS_REPORT",
        uploaded=True,
    )
    context = make_context(
        [document],
        auditor=AuditorDetails(
            auditor_type="FIRM",
            name="XYZ & Associates",
            firm_registration_number="123456W",
        ),
    )

    assert validate_auditor_frn(context).status == "REVIEW"


def aoc1_context(field, declared_names):
    document = DocumentRecord(
        document_id="AOC1-1",
        document_type="AOC_1",
        uploaded=True,
        extracted_fields={"group_entity_names": field},
    )
    group = GroupStructure(
        has_subsidiaries=True,
        subsidiaries=[
            SubsidiaryDetails(
                name=name,
                relationship_type="SUBSIDIARY",
            )
            for name in declared_names
        ],
        cfs_required=True,
        aoc1_required=True,
    )
    return make_context(
        [document],
        group_structure=group,
    )


def test_valid_aoc1_extracts_parent_year_and_subsidiary():
    fields = extract_aoc1_evidence(
        pages(
            "FORM AOC-1\n"
            "Parent Company: ABC Private Limited\n"
            "Financial year ended 31 March 2026\n"
            "Subsidiary: ABC Technologies Private Limited"
        ),
        "aoc1.pdf",
    )

    finding = validate_aoc1_entities(
        aoc1_context(
            fields["group_entity_names"],
            ["ABC Technologies Private Limited"],
        )
    )

    assert fields["parent_company_name"].value == (
        "ABC Private Limited"
    )
    assert fields["financial_year_end"].value == "2026-03-31"
    assert fields["group_entity_names"].value == [
        "ABC Technologies Private Limited"
    ]
    assert finding.status == "PASS"


def test_aoc1_missing_declared_subsidiary_fails():
    fields = extract_aoc1_evidence(
        pages(
            "FORM AOC-1\n"
            "Parent Company: ABC Private Limited\n"
            "Subsidiary: Other Technologies Private Limited"
        ),
        "aoc1.pdf",
    )

    finding = validate_aoc1_entities(
        aoc1_context(
            fields["group_entity_names"],
            ["ABC Technologies Private Limited"],
        )
    )

    assert finding.status == "FAIL"
    assert "abc technologies private limited" in (
        finding.evidence["missing_entities"]
    )


def test_aoc1_extra_entity_requires_review():
    fields = extract_aoc1_evidence(
        pages(
            "FORM AOC-1\n"
            "Subsidiary: ABC Technologies Private Limited\n"
            "Associate: Extra Ventures Limited"
        ),
        "aoc1.pdf",
    )

    finding = validate_aoc1_entities(
        aoc1_context(
            fields["group_entity_names"],
            ["ABC Technologies Private Limited"],
        )
    )

    assert finding.status == "REVIEW"
    assert "extra ventures limited" in (
        finding.evidence["unexpected_entities"]
    )


def test_low_confidence_aoc1_entities_require_review():
    field = extracted(
        "group_entity_names",
        ["ABC Technologies Private Limited"],
        confidence=0.55,
    )

    finding = validate_aoc1_entities(
        aoc1_context(
            field,
            ["ABC Technologies Private Limited"],
        )
    )

    assert finding.status == "REVIEW"


def test_aoc1_entity_multi_page_provenance():
    fields = extract_aoc1_evidence(
        pages(
            "FORM AOC-1\nParent Company: ABC Private Limited",
            "Financial year ended 31 March 2026",
            "Joint Venture: ABC Ventures Private Limited",
        ),
        "aoc1.pdf",
    )

    entities = fields["group_entity_names"]
    assert entities.page_number == 3
    assert entities.candidate_values[0]["page_number"] == 3
    assert entities.candidate_values[0]["relationship_type"] == (
        "JOINT_VENTURE"
    )
