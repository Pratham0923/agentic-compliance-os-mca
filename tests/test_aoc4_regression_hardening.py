import json
from pathlib import Path

import pytest

from agents.document_intake_agent import process_document_intake
from agents.evidence_extraction_agent import extract_all_aoc4_documents
from compliances.aoc4.evidence_extraction import (
    classify_auditor_opinion,
    extract_aoc1_evidence,
    extract_company_name,
    extract_financial_year_end,
    extract_signatories,
)
from compliances.aoc4.schema import (
    AGMDetails,
    AOC4Context,
    AuditorDetails,
    CompanyDetails,
    FilingDetails,
    FinancialYear,
    GroupStructure,
    ReportingDetails,
    Signatory,
    SubsidiaryDetails,
)
from compliances.aoc4.validators import validate_aoc4
from core.models import DocumentRecord, ExtractedField
from core.readiness_engine import build_compliance_result
from services.aoc4_pipeline import (
    _MANDATORY_RULE_SLOTS,
    evaluate_mandatory_rule_completeness,
    run_aoc4_pipeline,
)


ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "data" / "sample_inputs"


def field(name, value, confidence=0.95, page=1, method="fixture"):
    return ExtractedField(
        field_name=name,
        value=value,
        source_document="fixture.pdf",
        confidence=confidence,
        page_number=page,
        raw_text=str(value) if value is not None else None,
        extraction_method=method,
    )


def core_documents():
    return [
        DocumentRecord(
            document_id="FS-1",
            document_type="FINANCIAL_STATEMENTS",
            file_name="financial_statements_multipage.pdf",
            file_path=str(
                SAMPLES / "financial_statements_multipage.pdf"
            ),
            uploaded=True,
            extracted_fields={
                "detected_sections": field(
                    "detected_sections",
                    [
                        "Balance Sheet",
                        "Statement of Profit and Loss",
                        "Notes to Accounts",
                    ],
                    confidence=0.99,
                    method="human_verified_fixture",
                ),
            },
        ),
        DocumentRecord(
            document_id="BR-1",
            document_type="BOARD_REPORT",
            file_name="board_report_sample.pdf",
            file_path=str(SAMPLES / "board_report_sample.pdf"),
            uploaded=True,
        ),
        DocumentRecord(
            document_id="AUD-1",
            document_type="AUDITORS_REPORT",
            file_name="auditors_report_sample.pdf",
            file_path=str(SAMPLES / "auditors_report_sample.pdf"),
            uploaded=True,
        ),
    ]


def valid_context():
    return AOC4Context(
        company=CompanyDetails(
            cin="U12345KA2020PTC123456",
            company_name="ABC Private Limited",
            company_type="PRIVATE",
            financial_year=FinancialYear(
                start_date="2025-04-01",
                end_date="2026-03-31",
            ),
            number_of_directors=2,
            managing_director_appointed=False,
            chief_executive_officer_appointed=False,
            chief_financial_officer_appointed=False,
            company_secretary_appointed=False,
        ),
        filing=FilingDetails(statement_nature="ADOPTED"),
        agm=AGMDetails(
            held=True,
            actual_date="2026-09-20",
            statutory_due_date="2026-09-30",
        ),
        financial_statement_signatories=[
            Signatory(
                name="Rahul Sharma",
                designation="CHAIRPERSON",
                authorized_by_board_as_chairperson=True,
            ),
        ],
        board_report_signatories=[
            Signatory(
                name="Rahul Sharma",
                designation="CHAIRPERSON",
                authorized_by_board_as_chairperson=True,
            ),
        ],
        auditor=AuditorDetails(
            auditor_type="FIRM",
            name="XYZ & Associates",
            firm_registration_number="123456W",
        ),
        reporting=ReportingDetails(
            auditor_has_qualification=False,
            cash_flow_statement_required=False,
            statement_of_changes_in_equity_required=False,
        ),
        documents=core_documents(),
        evaluation_date="2026-10-10",
    )


def evaluate_without_pipeline(context):
    findings = validate_aoc4(context)
    complete, _, _ = evaluate_mandatory_rule_completeness(
        findings
    )
    return build_compliance_result(
        "AOC-4",
        findings,
        all_mandatory_rules_evaluated=complete,
    )


def prepare_extracted_context():
    context = valid_context()
    process_document_intake(context)
    extract_all_aoc4_documents(context)
    return context


def finding(result, rule_id):
    return next(
        item
        for item in result.findings
        if item.rule_id == rule_id
    )


def test_all_valid_filing_is_ready_and_pipeline_is_ordered():
    context = valid_context()
    result = run_aoc4_pipeline(context)

    assert result.readiness == "READY_FOR_FILING"
    assert result.metadata["mandatory_rules_complete"] is True
    assert result.metadata["pipeline_phases"] == [
        "DOCUMENT_INTAKE",
        "EVIDENCE_EXTRACTION",
        "COMPLIANCE_VALIDATION",
        "READINESS_AGGREGATION",
    ]
    assert all(
        document.metadata["intake_status"] == "ACCEPTED"
        for document in context.documents
    )


def test_missing_core_document_is_not_ready():
    context = valid_context()
    context.documents = [
        document
        for document in context.documents
        if document.document_type != "BOARD_REPORT"
    ]

    result = run_aoc4_pipeline(context)

    assert result.readiness == "NOT_READY_FOR_FILING"
    assert finding(
        result,
        "AOC4-DOC-BOARD_REPORT",
    ).status == "FAIL"


def test_wrong_document_type_is_not_ready():
    context = valid_context()
    board = next(
        document
        for document in context.documents
        if document.document_type == "BOARD_REPORT"
    )
    board.file_path = str(SAMPLES / "auditors_report_sample.pdf")

    result = run_aoc4_pipeline(context)

    assert result.readiness == "NOT_READY_FOR_FILING"
    assert finding(
        result,
        "AOC4-DOC-BOARD_REPORT",
    ).status == "FAIL"


@pytest.mark.parametrize("mode", ["missing", "unreadable"])
def test_missing_or_unreadable_file_is_not_ready(
    mode,
    tmp_path,
):
    context = valid_context()
    financials = context.documents[0]
    if mode == "missing":
        financials.file_path = str(tmp_path / "missing.pdf")
    else:
        unreadable = tmp_path / "unreadable.pdf"
        unreadable.write_bytes(b"not a valid PDF")
        financials.file_path = str(unreadable)

    result = run_aoc4_pipeline(context)

    assert result.readiness == "NOT_READY_FOR_FILING"
    assert finding(
        result,
        "AOC4-DOC-FINANCIAL_STATEMENTS",
    ).status == "FAIL"


def test_ocr_required_results_in_review(monkeypatch):
    monkeypatch.setattr(
        "services.document_intake.pdf_has_extractable_text",
        lambda *args, **kwargs: False,
    )

    result = run_aoc4_pipeline(valid_context())

    assert result.readiness == "REVIEW_REQUIRED"
    assert all(
        finding(result, rule_id).status == "REVIEW"
        for rule_id in (
            "AOC4-DOC-FINANCIAL_STATEMENTS",
            "AOC4-DOC-BOARD_REPORT",
            "AOC4-DOC-AUDITORS_REPORT",
        )
    )


@pytest.mark.parametrize(
    ("value", "confidence", "expected"),
    [
        ("Possible Company Limited", 0.60, "REVIEW_REQUIRED"),
        ("Wrong Company Limited", 0.95, "NOT_READY_FOR_FILING"),
    ],
)
def test_company_identity_confidence_controls_readiness(
    monkeypatch,
    value,
    confidence,
    expected,
):
    monkeypatch.setattr(
        "agents.evidence_extraction_agent.extract_company_name",
        lambda pages, source: field(
            "company_name",
            value,
            confidence,
        ),
    )

    result = run_aoc4_pipeline(valid_context())

    assert result.readiness == expected


def test_deadline_exceeded_uses_current_blocking_policy():
    context = valid_context()
    context.evaluation_date = "2026-10-25"

    result = run_aoc4_pipeline(context)

    deadline = finding(result, "AOC4-DATE-AGM-001")
    assert deadline.status == "FAIL"
    assert deadline.severity == "ERROR"
    assert result.readiness == "NOT_READY_FOR_FILING"


def test_group_relationship_without_exemption_requires_aoc1():
    context = prepare_extracted_context()
    context.group_structure = GroupStructure(
        has_subsidiaries=True,
        subsidiaries=[
            SubsidiaryDetails(
                name="ABC Technologies Private Limited"
            )
        ],
        cfs_required=None,
        aoc1_required=None,
    )

    result = evaluate_without_pipeline(context)

    # Section 129(3) and Rule 5 resolve AOC-1 as required when a group
    # relationship exists and no Rule 6 exemption is claimed.
    assert result.readiness == "NOT_READY_FOR_FILING"
    assert finding(
        result,
        "AOC4-APP-GROUP-001",
    ).status == "PASS"
    assert finding(
        result,
        "AOC4-DOC-AOC1-001",
    ).status == "FAIL"


def test_required_aoc1_missing_is_not_ready():
    context = prepare_extracted_context()
    context.group_structure = GroupStructure(
        has_subsidiaries=True,
        subsidiaries=[
            SubsidiaryDetails(
                name="ABC Technologies Private Limited"
            )
        ],
        cfs_required=True,
        aoc1_required=True,
    )

    result = evaluate_without_pipeline(context)

    assert result.readiness == "NOT_READY_FOR_FILING"
    assert finding(
        result,
        "AOC4-DOC-AOC1-001",
    ).status == "FAIL"


def add_aoc1(context, entity_name):
    context.group_structure = GroupStructure(
        has_subsidiaries=True,
        subsidiaries=[
            SubsidiaryDetails(
                name="ABC Technologies Private Limited",
                relationship_type="SUBSIDIARY",
            )
        ],
        cfs_required=True,
        aoc1_required=True,
    )
    context.documents.append(DocumentRecord(
        document_id="AOC1-1",
        document_type="AOC_1",
        uploaded=True,
        metadata={"intake_status": "ACCEPTED"},
        extracted_fields={
            "parent_company_name": field(
                "parent_company_name",
                "ABC Private Limited",
            ),
            "financial_year_end": field(
                "financial_year_end",
                "2026-03-31",
            ),
            "group_entity_names": ExtractedField(
                field_name="group_entity_names",
                value=[entity_name],
                source_document="aoc1.pdf",
                confidence=0.95,
                page_number=2,
                raw_text=f"Subsidiary: {entity_name}",
                extraction_method="fixture",
                candidate_values=[{
                    "value": entity_name,
                    "relationship_type": "SUBSIDIARY",
                    "confidence": 0.95,
                    "page_number": 2,
                }],
            ),
        },
    ))


def test_aoc1_entity_mismatch_is_not_ready():
    context = prepare_extracted_context()
    add_aoc1(context, "Wrong Subsidiary Private Limited")

    result = evaluate_without_pipeline(context)

    assert result.readiness == "NOT_READY_FOR_FILING"
    assert finding(
        result,
        "AOC4-XVAL-AOC1-001",
    ).status == "FAIL"


def configure_modified_opinion(context, response_mode):
    auditor = next(
        document
        for document in context.documents
        if document.document_type == "AUDITORS_REPORT"
    )
    board = next(
        document
        for document in context.documents
        if document.document_type == "BOARD_REPORT"
    )
    context.reporting.auditor_has_qualification = True
    auditor.extracted_fields.update({
        "auditor_opinion": field(
            "auditor_opinion",
            "QUALIFIED",
        ),
        "qualification_present": field(
            "qualification_present",
            True,
        ),
        "modified_opinion_issues": ExtractedField(
            field_name="modified_opinion_issues",
            value=[
                "Inventory records were not physically verified."
            ],
            source_document="auditor.pdf",
            confidence=0.90,
            page_number=2,
            raw_text=(
                "Inventory records were not physically verified."
            ),
            extraction_method="fixture",
            candidate_values=[],
        ),
    })
    if response_mode == "valid":
        board.extracted_fields.update({
            "auditor_qualification_response_present": field(
                "auditor_qualification_response_present",
                True,
                0.92,
                3,
            ),
            "board_issue_responses": ExtractedField(
                field_name="board_issue_responses",
                value=[
                    "Inventory records have now been physically verified."
                ],
                source_document="board.pdf",
                confidence=0.90,
                page_number=3,
                raw_text=(
                    "Inventory records have now been physically verified."
                ),
                extraction_method="fixture",
            ),
        })
    elif response_mode == "missing":
        board.extracted_fields.update({
            "auditor_qualification_response_present": field(
                "auditor_qualification_response_present",
                False,
                0.94,
                3,
            ),
            "board_issue_responses": ExtractedField(
                field_name="board_issue_responses",
                value=[],
                source_document="board.pdf",
                confidence=0.94,
                page_number=3,
                raw_text="No response has been provided.",
                extraction_method=(
                    "explicit_missing_board_issue_response"
                ),
            ),
        })
    else:
        board.extracted_fields.update({
            "auditor_qualification_response_present": field(
                "auditor_qualification_response_present",
                True,
                0.92,
                3,
            ),
            "board_issue_responses": ExtractedField(
                field_name="board_issue_responses",
                value=[
                    "Bank reconciliations are reviewed monthly."
                ],
                source_document="board.pdf",
                confidence=0.90,
                page_number=3,
                raw_text=(
                    "Bank reconciliations are reviewed monthly."
                ),
                extraction_method="fixture",
            ),
        })


@pytest.mark.parametrize(
    ("response_mode", "rule_status", "readiness"),
    [
        ("valid", "PASS", "READY_FOR_FILING"),
        ("missing", "FAIL", "NOT_READY_FOR_FILING"),
        ("ambiguous", "REVIEW", "REVIEW_REQUIRED"),
    ],
)
def test_modified_opinion_board_response_matrix(
    response_mode,
    rule_status,
    readiness,
):
    context = prepare_extracted_context()
    configure_modified_opinion(context, response_mode)

    result = evaluate_without_pipeline(context)

    assert finding(
        result,
        "AOC4-XVAL-AUD-BR-ISSUE-001",
    ).status == rule_status
    assert result.readiness == readiness


def test_multiple_failures_have_deterministic_not_ready_status():
    context = valid_context()
    context.documents = [context.documents[2]]
    context.evaluation_date = "2026-10-25"

    result = run_aoc4_pipeline(context)

    failed_rules = {
        item.rule_id
        for item in result.findings
        if item.status == "FAIL"
    }
    assert {
        "AOC4-DOC-FINANCIAL_STATEMENTS",
        "AOC4-DOC-BOARD_REPORT",
        "AOC4-DATE-AGM-001",
    }.issubset(failed_rules)
    assert result.readiness == "NOT_READY_FOR_FILING"


def test_random_readable_pdf_requires_identity_review():
    context = valid_context()
    context.documents[0].file_path = str(
        SAMPLES / "random_document.pdf"
    )

    result = run_aoc4_pipeline(context)

    assert finding(
        result,
        "AOC4-DOC-FINANCIAL_STATEMENTS",
    ).status == "REVIEW"
    assert result.readiness == "REVIEW_REQUIRED"


def test_mislabeled_auditor_report_as_board_is_blocking():
    context = valid_context()
    context.documents[1].file_path = str(
        SAMPLES / "auditors_report_sample.pdf"
    )

    result = run_aoc4_pipeline(context)

    assert finding(
        result,
        "AOC4-DOC-BOARD_REPORT",
    ).status == "FAIL"
    assert result.readiness == "NOT_READY_FOR_FILING"


def test_multiple_company_names_are_low_confidence():
    extracted = extract_company_name(
        [{
            "page_number": 1,
            "text": (
                "Alpha Private Limited\n"
                "Beta Private Limited\n"
                "Financial Statements"
            ),
        }],
        "fixture.pdf",
    )

    assert extracted.confidence < 0.70
    assert len(extracted.candidate_values) == 2


def test_multiple_plausible_financial_years_are_low_confidence():
    extracted = extract_financial_year_end(
        [{
            "page_number": 1,
            "text": (
                "Financial year ended 31 March 2026\n"
                "Financial year ended 31 March 2025"
            ),
        }],
        "fixture.pdf",
    )

    assert extracted.confidence < 0.70
    assert len(extracted.candidate_values) == 2


def test_duplicate_signatories_are_deduplicated():
    extracted = extract_signatories(
        [{
            "page_number": 1,
            "text": (
                "Rahul Sharma\nDirector\n"
                "Rahul Sharma\nDirector"
            ),
        }],
        "fixture.pdf",
    )

    assert extracted.value == ["Rahul Sharma"]
    assert len(extracted.candidate_values) == 1


def test_conflicting_opinion_phrases_remain_unknown():
    extracted = classify_auditor_opinion(
        [{
            "page_number": 1,
            "text": (
                "Qualified Opinion\nAdverse Opinion"
            ),
        }],
        "fixture.pdf",
    )

    assert extracted.value == "UNKNOWN"
    assert extracted.confidence < 0.70


def test_malformed_aoc1_rows_do_not_create_confident_entities():
    extracted = extract_aoc1_evidence(
        [{
            "page_number": 1,
            "text": (
                "FORM AOC-1\nSubsidiary -\n"
                "Associate: \nJoint Venture ???"
            ),
        }],
        "fixture.pdf",
    )

    entities = extracted["group_entity_names"]
    assert entities.value == []
    assert entities.confidence < 0.70


def test_duplicate_aoc1_entities_are_deduplicated():
    extracted = extract_aoc1_evidence(
        [{
            "page_number": 1,
            "text": (
                "Subsidiary: ABC Technologies Private Limited\n"
                "Subsidiary: ABC Technologies Private Limited"
            ),
        }],
        "fixture.pdf",
    )

    entities = extracted["group_entity_names"]
    assert entities.value == ["ABC Technologies Private Limited"]
    assert len(entities.candidate_values) == 1


def test_stronger_evidence_survives_pipeline_extraction():
    context = valid_context()
    strong = field(
        "company_name",
        "ABC Private Limited",
        confidence=0.99,
        page=4,
        method="human_verified",
    )
    context.documents[0].extracted_fields["company_name"] = strong

    result = run_aoc4_pipeline(context)
    retained = context.documents[0].extracted_fields["company_name"]

    assert result.readiness == "READY_FOR_FILING"
    assert retained is strong
    assert retained.page_number == 4
    assert retained.raw_text == "ABC Private Limited"
    assert retained.extraction_method == "human_verified"
    assert retained.confidence == 0.99


def test_findings_have_consistent_status_severity_and_unique_ids():
    result = run_aoc4_pipeline(valid_context())
    expected_severity = {
        "PASS": "INFO",
        "FAIL": "ERROR",
        "REVIEW": "REVIEW",
        "NOT_APPLICABLE": "INFO",
    }
    rule_ids = [
        item.rule_id
        for item in result.findings
    ]

    assert len(rule_ids) == len(set(rule_ids))
    assert all(
        item.severity == expected_severity[item.status]
        for item in result.findings
    )


def test_mandatory_completeness_detects_missing_and_duplicate_rules():
    result = run_aoc4_pipeline(valid_context())
    complete, missing, duplicates = (
        evaluate_mandatory_rule_completeness(result.findings)
    )
    assert complete is True
    assert missing == []
    assert duplicates == []

    incomplete = result.findings[:-1]
    complete, missing, duplicates = (
        evaluate_mandatory_rule_completeness(incomplete)
    )
    assert complete is False
    assert missing
    assert duplicates == []

    duplicated = result.findings + [result.findings[0]]
    complete, missing, duplicates = (
        evaluate_mandatory_rule_completeness(duplicated)
    )
    assert complete is False
    assert duplicates == [
        result.findings[0].rule_id
    ]


def test_rule_inventory_covers_all_mandatory_slots_with_sources():
    inventory_path = (
        ROOT / "compliances" / "aoc4" / "rule_inventory.json"
    )
    inventory = json.loads(
        inventory_path.read_text(encoding="utf-8")
    )
    inventory_ids = {
        rule["rule_id"]
        for rule in inventory["rules"]
    }
    required_ids = set().union(*_MANDATORY_RULE_SLOTS)

    assert required_ids == inventory_ids
    assert inventory["legal_sources_populated"] is True
    assert inventory["legal_review_required"] is True
    assert all(rule.get("provenance_category") for rule in inventory["rules"])
