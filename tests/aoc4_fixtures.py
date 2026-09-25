"""Shared synthetic AOC-4 context and retained PDF fixtures."""
from pathlib import Path
from core.models import DocumentRecord, ExtractedField
from domains.mca.compliance.aoc4.schema import (
    AGMDetails, AOC4Context, AuditorDetails, CompanyDetails, FilingDetails,
    FinancialYear, ReportingDetails, Signatory,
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


