import pytest

from core.models import DocumentRecord, ExtractedField
from domains.mca.compliance.aoc4.cross_validators import (
    validate_auditor_board_issue_linkage,
)
from domains.mca.compliance.aoc4.evidence_extraction import (
    extract_aoc1_evidence,
    extract_board_issue_responses,
    extract_board_response,
    extract_modified_opinion_issues,
)
from domains.mca.compliance.aoc4.group_validators import (
    validate_aoc1_financial_year,
    validate_aoc1_parent_company,
    validate_aoc1_relationship_types,
)
from domains.mca.compliance.aoc4.schema import (
    AGMDetails,
    AOC4Context,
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


def aoc1_context(fields, relationship_type="SUBSIDIARY"):
    document = DocumentRecord(
        document_id="AOC1-1",
        document_type="AOC_1",
        uploaded=True,
        extracted_fields=fields,
    )
    entity = SubsidiaryDetails(
        name="ABC Technologies Private Limited",
        relationship_type=relationship_type,
    )
    group_arguments = {
        "has_subsidiaries": relationship_type == "SUBSIDIARY",
        "has_associates": relationship_type == "ASSOCIATE",
        "has_joint_ventures": relationship_type == "JOINT_VENTURE",
        "subsidiaries": (
            [entity]
            if relationship_type == "SUBSIDIARY"
            else []
        ),
        "associates": (
            [entity]
            if relationship_type == "ASSOCIATE"
            else []
        ),
        "joint_ventures": (
            [entity]
            if relationship_type == "JOINT_VENTURE"
            else []
        ),
        "cfs_required": True,
        "aoc1_required": True,
    }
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
        group_structure=GroupStructure(**group_arguments),
        documents=[document],
    )


@pytest.mark.parametrize(
    ("name", "confidence", "expected_status"),
    [
        ("ABC Private Limited", 0.94, "PASS"),
        ("Wrong Parent Private Limited", 0.94, "FAIL"),
        (None, 0.0, "REVIEW"),
        ("ABC Private Limited", 0.55, "REVIEW"),
    ],
)
def test_aoc1_parent_company_cross_validation(
    name,
    confidence,
    expected_status,
):
    field = ExtractedField(
        field_name="parent_company_name",
        value=name,
        source_document="aoc1.pdf",
        confidence=confidence,
        page_number=1 if name else None,
    )
    context = aoc1_context({
        "parent_company_name": field,
    })

    finding = validate_aoc1_parent_company(context)

    assert finding.status == expected_status


@pytest.mark.parametrize(
    ("date_value", "confidence", "expected_status"),
    [
        ("31 March 2026", 0.94, "PASS"),
        ("31/03/2026", 0.94, "PASS"),
        ("2025-03-31", 0.94, "FAIL"),
        (None, 0.0, "REVIEW"),
        ("2026-03-31", 0.55, "REVIEW"),
        ("not a date", 0.94, "REVIEW"),
    ],
)
def test_aoc1_financial_year_cross_validation(
    date_value,
    confidence,
    expected_status,
):
    field = ExtractedField(
        field_name="financial_year_end",
        value=date_value,
        source_document="aoc1.pdf",
        confidence=confidence,
        page_number=2 if date_value else None,
    )
    context = aoc1_context({
        "financial_year_end": field,
    })

    finding = validate_aoc1_financial_year(context)

    assert finding.status == expected_status


@pytest.mark.parametrize(
    ("label", "relationship_type"),
    [
        ("Subsidiary", "SUBSIDIARY"),
        ("Associate", "ASSOCIATE"),
        ("Joint Venture", "JOINT_VENTURE"),
    ],
)
def test_aoc1_relationship_types_match(
    label,
    relationship_type,
):
    fields = extract_aoc1_evidence(
        pages(
            f"{label}: ABC Technologies Private Limited"
        ),
        "aoc1.pdf",
    )
    context = aoc1_context(
        fields,
        relationship_type=relationship_type,
    )

    finding = validate_aoc1_relationship_types(context)

    assert finding.status == "PASS"
    assert (
        fields["group_entity_names"]
        .candidate_values[0]["relationship_type"]
        == relationship_type
    )


def test_aoc1_wrong_relationship_type_fails():
    fields = extract_aoc1_evidence(
        pages(
            "Associate: ABC Technologies Private Limited"
        ),
        "aoc1.pdf",
    )
    context = aoc1_context(
        fields,
        relationship_type="SUBSIDIARY",
    )

    finding = validate_aoc1_relationship_types(context)

    assert finding.status == "FAIL"
    assert finding.evidence["mismatches"][0] == {
        "entity": "abc technologies private limited",
        "expected": "SUBSIDIARY",
        "extracted": "ASSOCIATE",
    }


def test_ambiguous_aoc1_relationship_requires_review():
    field = ExtractedField(
        field_name="group_entity_names",
        value=["ABC Technologies Private Limited"],
        source_document="aoc1.pdf",
        confidence=0.90,
        candidate_values=[{
            "value": "ABC Technologies Private Limited",
            "relationship_type": None,
            "confidence": 0.55,
            "page_number": 2,
        }],
    )
    context = aoc1_context({
        "group_entity_names": field,
    })

    finding = validate_aoc1_relationship_types(context)

    assert finding.status == "REVIEW"


def linkage_context(
    issue_field,
    response_field,
    presence_field,
):
    auditor = DocumentRecord(
        document_id="AUD-1",
        document_type="AUDITORS_REPORT",
        uploaded=True,
        extracted_fields={
            "auditor_opinion": ExtractedField(
                field_name="auditor_opinion",
                value="QUALIFIED",
                source_document="auditor.pdf",
                confidence=0.96,
                page_number=2,
            ),
            "modified_opinion_issues": issue_field,
        },
    )
    board = DocumentRecord(
        document_id="BR-1",
        document_type="BOARD_REPORT",
        uploaded=True,
        extracted_fields={
            "board_issue_responses": response_field,
            "auditor_qualification_response_present": presence_field,
        },
    )
    return AOC4Context(
        company=CompanyDetails(
            cin="U12345KA2020PTC123456",
            company_name="ABC Private Limited",
            company_type="PRIVATE",
        ),
        filing=FilingDetails(statement_nature="ADOPTED"),
        agm=AGMDetails(held=True),
        reporting=ReportingDetails(
            auditor_has_qualification=True,
        ),
        documents=[auditor, board],
    )


def test_modified_audit_issue_links_to_board_response():
    issue_field = extract_modified_opinion_issues(
        pages(
            "Independent Auditor's Report",
            "Basis for Qualified Opinion\n"
            "Inventory records were not physically verified at year end.",
        ),
        "auditor.pdf",
    )
    response_field = extract_board_issue_responses(
        pages(
            "Board's Report",
            "Board's response to auditor qualification\n"
            "Inventory records have now been physically verified "
            "and reconciled.",
        ),
        "board.pdf",
    )
    presence_field = extract_board_response(
        pages(
            "Board's response to auditor qualification\n"
            "Inventory records have now been physically verified."
        ),
        "board.pdf",
    )

    finding = validate_auditor_board_issue_linkage(
        linkage_context(
            issue_field,
            response_field,
            presence_field,
        )
    )

    assert finding.status == "PASS"
    assert finding.evidence["linked"][0]["issue"].startswith(
        "Inventory records"
    )
    assert issue_field.page_number == 2
    assert response_field.page_number == 2


def test_modified_audit_issue_with_explicit_missing_response_fails():
    issue_field = extract_modified_opinion_issues(
        pages(
            "Basis for Qualified Opinion\n"
            "Inventory records were not physically verified."
        ),
        "auditor.pdf",
    )
    board_pages = pages(
        "The Board has not provided a response "
        "to the auditor's qualification."
    )
    response_field = extract_board_issue_responses(
        board_pages,
        "board.pdf",
    )
    presence_field = extract_board_response(
        board_pages,
        "board.pdf",
    )

    finding = validate_auditor_board_issue_linkage(
        linkage_context(
            issue_field,
            response_field,
            presence_field,
        )
    )

    assert finding.status == "FAIL"
    assert response_field.page_number == 1


def test_ambiguous_issue_response_linkage_requires_review():
    issue_field = extract_modified_opinion_issues(
        pages(
            "Basis for Qualified Opinion\n"
            "Inventory records were not physically verified."
        ),
        "auditor.pdf",
    )
    response_field = extract_board_issue_responses(
        pages(
            "Board's response to auditor qualification\n"
            "The company has improved controls over bank reconciliation."
        ),
        "board.pdf",
    )
    presence_field = ExtractedField(
        field_name="auditor_qualification_response_present",
        value=True,
        source_document="board.pdf",
        confidence=0.92,
        page_number=1,
    )

    finding = validate_auditor_board_issue_linkage(
        linkage_context(
            issue_field,
            response_field,
            presence_field,
        )
    )

    assert finding.status == "REVIEW"
    assert finding.evidence["unlinked_issues"]


def test_aoc1_semantic_evidence_multi_page_provenance():
    fields = extract_aoc1_evidence(
        pages(
            "FORM AOC-1\nParent Company: ABC Private Limited",
            "Financial year ended 31 March 2026",
            "Associate: ABC Technologies Private Limited",
        ),
        "aoc1.pdf",
    )

    assert fields["parent_company_name"].page_number == 1
    assert fields["financial_year_end"].page_number == 2
    assert fields["group_entity_names"].page_number == 3
    assert fields["parent_company_name"].raw_text
    assert fields["financial_year_end"].extraction_method
    assert fields["group_entity_names"].candidate_values
