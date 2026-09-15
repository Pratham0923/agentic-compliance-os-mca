from core.models import DocumentRecord
from core.readiness_engine import build_compliance_result

from domains.mca.compliance.aoc4.schema import (
    AOC4Context,
    CompanyDetails,
    FinancialYear,
    FilingDetails,
    AGMDetails,
    AuditorDetails,
    ReportingDetails,
    Signatory
)

from domains.mca.compliance.aoc4.validators import validate_aoc4

from domains.mca.evidence.evidence_extraction_agent import (
    extract_all_aoc4_documents
)

from domains.mca.evidence.document_intake_agent import (
    process_document_intake
)


def run_test():

    # -----------------------------------------------------
    # CREATE AOC-4 CONTEXT
    # -----------------------------------------------------

    context = AOC4Context(

        company=CompanyDetails(
            cin="U12345KA2020PTC123456",
            company_name="ABC Private Limited",
            company_type="PRIVATE",

            financial_year=FinancialYear(
                start_date="2025-04-01",
                end_date="2026-03-31"
            ),
            number_of_directors=2,
            managing_director_appointed=False,
            chief_executive_officer_appointed=False,
            chief_financial_officer_appointed=False,
            company_secretary_appointed=False,
        ),

        filing=FilingDetails(
            statement_nature="ADOPTED"
        ),

        agm=AGMDetails(
            held=True,
            actual_date="2026-09-20",
            statutory_due_date="2026-09-30",
            extension_granted=False,
            adopted_at_adjourned_agm=False
        ),

        financial_statement_signatories=[
            Signatory(
                name="Rahul Sharma",
                designation="CHAIRPERSON",
                din="01234567",
                authorized_by_board_as_chairperson=True
            )
        ],

        board_report_signatories=[
            Signatory(
                name="Rahul Sharma",
                designation="CHAIRPERSON",
                din="01234567",
                authorized_by_board_as_chairperson=True
            )
        ],

        auditor=AuditorDetails(
            auditor_type="FIRM",
            name="XYZ & Associates",
            firm_registration_number="123456W"
        ),

        reporting=ReportingDetails(
            auditor_has_qualification=False,
            cash_flow_statement_required=False,
            statement_of_changes_in_equity_required=False
        ),

        documents=[

            # -------------------------------------------------
            # REAL FINANCIAL STATEMENTS
            # -------------------------------------------------

            DocumentRecord(
                document_id="DOC-REAL-001",
                document_type="FINANCIAL_STATEMENTS",
                file_name="financial_statements_multipage.pdf",
                file_path="data/sample_inputs/financial_statements_multipage.pdf",
                uploaded=True
            ),

            # -------------------------------------------------
            # REAL BOARD'S REPORT
            # -------------------------------------------------

            DocumentRecord(
                document_id="DOC-REAL-002",
                document_type="BOARD_REPORT",
                file_name="board_report_sample.pdf",
                file_path=(
                    "data/sample_inputs/"
                    "board_report_sample.pdf"
                    # "auditors_report_sample.pdf"
                ),
                # file_path="data/sample_inputs/missing.pdf",
                uploaded=True
            ),

            # DocumentRecord(
            #     document_id="DOC-REAL-002",
            #     document_type="BOARD_REPORT",
            #     file_name="random_document.pdf",
            #     file_path="data/sample_inputs/random_document.pdf",
            #     uploaded=True
            # ),

            # -------------------------------------------------
            # REAL AUDITOR'S REPORT
            # -------------------------------------------------

            DocumentRecord(
                document_id="DOC-REAL-003",
                document_type="AUDITORS_REPORT",
                file_name="auditors_report_sample.pdf",
                file_path=(
                    "data/sample_inputs/"
                    "auditors_report_sample.pdf"
                ),
                uploaded=True
            )
        ],

        evaluation_date="2026-10-10"
    )

    # -----------------------------------------------------
    # PHASE 1 — READ PDFs + EXTRACT EVIDENCE
    # -----------------------------------------------------

    # PHASE 0 — DOCUMENT INTAKE
    process_document_intake(context)

    # PHASE 1 — EVIDENCE EXTRACTION
    extract_all_aoc4_documents(context)

    print(
        "\n=========================================="
    )
    print(
        "       REAL DOCUMENT EXTRACTION"
    )
    print(
        "=========================================="
    )

    for document in context.documents:

        print(
            f"\nDOCUMENT: {document.document_type}"
        )

        print(
            f"FILE: {document.file_name}"
        )

        print(
            f"IDENTIFIED: {document.identified}"
        )

        print(
            "INTAKE STATUS:",
            document.metadata.get(
                "intake_status"
            )
        )

        print(
            "FILE EXISTS:",
            document.metadata.get(
                "file_exists"
            )
        )

        print(
            "FILE READABLE:",
            document.metadata.get(
                "file_readable"
            )
        )

        print(
            "HAS TEXT:",
            document.metadata.get(
                "has_extractable_text"
            )
        )

        print(
            "PAGE COUNT:",
            document.metadata.get(
                "page_count"
            )
        )

        if document.metadata.get(
                "section_pages"
        ):
            print(
                "SECTION PAGES:",
                document.metadata.get(
                    "section_pages"
                )
            )

        if document.metadata.get(
            "extraction_error"
        ):
            print(
                "EXTRACTION ERROR:",
                document.metadata[
                    "extraction_error"
                ]
            )

        print(
            "RAW TEXT LENGTH:",
            document.metadata.get(
                "raw_text_length"
            )
        )

        print(
            "DETECTED TYPE:",
            document.metadata.get(
                "detected_document_type"
            )
        )

        print(
            "IDENTITY CONFIDENCE:",
            document.metadata.get(
                "identity_confidence"
            )
        )

        print("\nExtracted fields:")

        for (
            field_name,
            field
        ) in document.extracted_fields.items():
            print(
                f"  {field_name}"
                f" = {field.value}"
                f" | confidence={field.confidence}"
                f" | page={field.page_number}"
            )

    # -----------------------------------------------------
    # PHASE 2 — RUN COMPLIANCE VALIDATORS
    # -----------------------------------------------------

    findings = validate_aoc4(
        context
    )

    # -----------------------------------------------------
    # PHASE 3 — CALCULATE READINESS
    # -----------------------------------------------------

    result = build_compliance_result(
        compliance="AOC-4",
        findings=findings,
        all_mandatory_rules_evaluated=True
    )

    # -----------------------------------------------------
    # OUTPUT
    # -----------------------------------------------------

    print(
        "\n=========================================="
    )
    print(
        "             AOC-4 RESULT"
    )
    print(
        "=========================================="
    )

    print(
        "\nReadiness:",
        result.readiness
    )

    print(
        "\nRules evaluated:",
        result.rules_evaluated
    )

    print(
        "Passed:",
        result.rules_passed
    )

    print(
        "Failed:",
        result.rules_failed
    )

    print(
        "Review:",
        result.rules_review
    )

    print(
        "Not applicable:",
        result.rules_not_applicable
    )


    print("\nFindings:")

    for finding in result.findings:

        print(
            f"{finding.rule_id} | "
            f"{finding.status} | "
            f"{finding.severity} | "
            f"{finding.title}"
        )


if __name__ == "__main__":
    run_test()
