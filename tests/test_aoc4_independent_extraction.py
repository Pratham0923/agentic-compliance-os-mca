import subprocess
import sys
from pathlib import Path

import pytest

from core.models import DocumentRecord, ExtractedField
from domains.mca.compliance.aoc4.cross_validators import (
    validate_auditor_qualification,
    validate_financial_statement_company_name,
    validate_financial_statement_year,
)
from domains.mca.compliance.aoc4.evidence_extraction import (
    OPINION_ADVERSE,
    OPINION_DISCLAIMER,
    OPINION_QUALIFIED,
    OPINION_UNKNOWN,
    OPINION_UNMODIFIED,
    classify_auditor_opinion,
    extract_auditor_identity,
    extract_company_name,
    extract_financial_year_end,
    extract_signatories,
)
from domains.mca.compliance.aoc4.schema import (
    AGMDetails,
    AOC4Context,
    CompanyDetails,
    FilingDetails,
    FinancialYear,
    ReportingDetails,
)
from domains.mca.evidence.evidence_extraction_agent import (
    _merge_extracted_fields,
)


def pages(*texts):
    return [
        {"page_number": index, "text": text}
        for index, text in enumerate(texts, start=1)
    ]


def context_with(document, company_name="ABC Private Limited"):
    return AOC4Context(
        company=CompanyDetails(
            cin="U12345KA2020PTC123456",
            company_name=company_name,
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
        reporting=ReportingDetails(
            auditor_has_qualification=False,
        ),
        documents=[document],
        evaluation_date="2026-10-10",
    )


def test_company_name_is_extracted_independently_with_provenance():
    field = extract_company_name(
        pages(
            "ACME Manufacturing Private Limited\n"
            "Financial Statements\n"
            "for the year ended 31 March 2026"
        ),
        "financials.pdf",
    )

    assert field.value == "ACME Manufacturing Private Limited"
    assert field.page_number == 1
    assert field.raw_text == "ACME Manufacturing Private Limited"
    assert field.extraction_method == "title_region_company_candidate"
    assert field.confidence >= 0.70
    assert field.candidate_values


def test_wrong_company_is_extracted_then_failed_by_cross_validation():
    document = DocumentRecord(
        document_id="FS-1",
        document_type="FINANCIAL_STATEMENTS",
        uploaded=True,
    )
    document.extracted_fields["company_name"] = extract_company_name(
        pages(
            "Wrong Company Private Limited\n"
            "Financial Statements\n"
            "year ended 31 March 2026"
        ),
        "wrong.pdf",
    )

    finding = validate_financial_statement_company_name(
        context_with(document)
    )

    assert document.extracted_fields["company_name"].value == (
        "Wrong Company Private Limited"
    )
    assert finding.status == "FAIL"
    assert finding.severity == "ERROR"


@pytest.mark.parametrize(
    "date_text",
    [
        "31 March 2026",
        "31st March 2026",
        "31/03/2026",
        "31-03-2026",
        "March 31, 2026",
    ],
)
def test_financial_year_formats_are_normalized(date_text):
    field = extract_financial_year_end(
        pages(f"Financial year ended {date_text}"),
        "financials.pdf",
    )

    assert field.value == "2026-03-31"
    assert field.page_number == 1
    assert date_text in field.raw_text
    assert field.confidence >= 0.70


def test_signatories_are_extracted_near_designations():
    field = extract_signatories(
        pages(
            "For and on behalf of the Board\n"
            "Rahul Sharma\n"
            "Managing Director\n"
            "Priya Nair\n"
            "Company Secretary"
        ),
        "financials.pdf",
    )

    assert field.value == ["Rahul Sharma", "Priya Nair"]
    assert field.page_number == 1
    assert {
        candidate["designation"].lower()
        for candidate in field.candidate_values
    } == {"managing director", "company secretary"}


def test_auditor_firm_frn_and_membership_are_extracted():
    fields = extract_auditor_identity(
        pages(
            "For XYZ & Associates\n"
            "Chartered Accountants\n"
            "Firm Registration Number: 123456W\n"
            "Membership No.: 987654"
        ),
        "auditor.pdf",
    )

    assert fields["auditor_name"].value == "XYZ & Associates"
    assert fields["firm_registration_number"].value == "123456W"
    assert fields["membership_number"].value == "987654"
    assert all(
        fields[name].page_number == 1
        for name in fields
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Our opinion is an unmodified opinion.", OPINION_UNMODIFIED),
        ("Basis for Qualified Opinion", OPINION_QUALIFIED),
        ("We express an adverse opinion.", OPINION_ADVERSE),
        ("Disclaimer of Opinion", OPINION_DISCLAIMER),
        ("We reviewed the accompanying statements.", OPINION_UNKNOWN),
    ],
)
def test_each_auditor_opinion_type(text, expected):
    field = classify_auditor_opinion(
        pages(text),
        "auditor.pdf",
    )

    assert field.value == expected
    if expected == OPINION_UNKNOWN:
        assert field.confidence < 0.70
    else:
        assert field.confidence >= 0.70
        assert field.page_number == 1
        assert field.raw_text == text


def test_conflicting_opinion_evidence_is_unknown():
    field = classify_auditor_opinion(
        pages(
            "Qualified Opinion",
            "Adverse Opinion",
        ),
        "auditor.pdf",
    )

    assert field.value == OPINION_UNKNOWN
    assert field.confidence < 0.70


def test_low_confidence_company_and_year_produce_review_not_fail():
    document = DocumentRecord(
        document_id="FS-1",
        document_type="FINANCIAL_STATEMENTS",
        uploaded=True,
        extracted_fields={
            "company_name": ExtractedField(
                field_name="company_name",
                value="Wrong Company Limited",
                source_document="financials.pdf",
                confidence=0.60,
            ),
            "financial_year_end": ExtractedField(
                field_name="financial_year_end",
                value="2024-03-31",
                source_document="financials.pdf",
                confidence=0.60,
            ),
        },
    )
    context = context_with(document)

    company_finding = validate_financial_statement_company_name(context)
    year_finding = validate_financial_statement_year(context)

    assert company_finding.status == "REVIEW"
    assert year_finding.status == "REVIEW"


def test_unknown_opinion_produces_review():
    document = DocumentRecord(
        document_id="AUD-1",
        document_type="AUDITORS_REPORT",
        uploaded=True,
        extracted_fields={
            "auditor_opinion": ExtractedField(
                field_name="auditor_opinion",
                value=OPINION_UNKNOWN,
                source_document="auditor.pdf",
                confidence=0.45,
            ),
        },
    )

    finding = validate_auditor_qualification(
        context_with(document)
    )

    assert finding.status == "REVIEW"
    assert finding.severity == "REVIEW"


def test_multi_page_provenance_is_preserved():
    page_data = pages(
        "ABC Private Limited\nFinancial Statements",
        "Balance Sheet\nas at 31 March 2026",
        "Rahul Sharma\nWhole-time Director",
    )

    company = extract_company_name(page_data, "financials.pdf")
    year = extract_financial_year_end(page_data, "financials.pdf")
    signatories = extract_signatories(page_data, "financials.pdf")

    assert company.page_number == 1
    assert year.page_number == 2
    assert signatories.page_number == 3


def test_weaker_extraction_does_not_overwrite_stronger_evidence():
    stronger = ExtractedField(
        field_name="company_name",
        value="Trusted Company Limited",
        source_document="manual",
        confidence=0.99,
    )
    weaker = ExtractedField(
        field_name="company_name",
        value="Weak Candidate Limited",
        source_document="heuristic",
        confidence=0.60,
    )
    document = DocumentRecord(
        document_id="FS-1",
        document_type="FINANCIAL_STATEMENTS",
        extracted_fields={"company_name": stronger},
    )

    _merge_extracted_fields(document, {"company_name": weaker})

    assert document.extracted_fields["company_name"] is stronger


def test_full_real_pdf_scenario_remains_ready():
    repository_root = Path(__file__).resolve().parents[1]
    completed = subprocess.run(
        [
            sys.executable,
            "-B",
            str(repository_root / "tests" / "test_aoc4_full_real_pdf.py"),
        ],
        cwd=repository_root,
        env={
            **__import__("os").environ,
            "PYTHONPATH": str(repository_root),
            "PYTHONDONTWRITEBYTECODE": "1",
        },
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    # The real sample has no Notes to Accounts section. The aligned minimum
    # structure control must no longer certify that incomplete sample as ready.
    assert "Readiness: NOT_READY_FOR_FILING" in completed.stdout
