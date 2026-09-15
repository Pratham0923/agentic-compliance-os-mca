from core.models import DocumentRecord
from core.readiness_engine import build_compliance_result

from domains.mca.compliance.aoc4.schema import (
    AOC4Context,
    CompanyDetails,
    FinancialYear,
    FilingDetails,
    AGMDetails,
    Signatory
)

from domains.mca.compliance.aoc4.validators import validate_aoc4

from domains.mca.evidence.evidence_extraction_agent import (
    extract_all_aoc4_documents
)


def run_test():

    context = AOC4Context(
        company=CompanyDetails(
            cin="U12345KA2020PTC123456",
            company_name="ABC Private Limited",
            company_type="PRIVATE",
            financial_year=FinancialYear(
                start_date="2025-04-01",
                end_date="2026-03-31"
            )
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
                designation="DIRECTOR"
            )
        ],

        documents=[
            DocumentRecord(
                document_id="DOC-REAL-001",
                document_type="FINANCIAL_STATEMENTS",
                file_name="financial_statements_sample.pdf",
                file_path="data/sample_inputs/financial_statements_sample.pdf",
                uploaded=True
            )
        ],

        evaluation_date="2026-10-10"
    )

    # -----------------------------------
    # STEP 1: EXTRACT REAL PDF EVIDENCE
    # -----------------------------------

    extract_all_aoc4_documents(
        context
    )

    document = context.documents[0]

    print("\n===== EXTRACTED FIELDS =====")

    for field_name, field in document.extracted_fields.items():
        print(
            f"  {field_name}"
            f" = {field.value}"
            f" | confidence={field.confidence}"
            f" | page={field.page_number}"
        )

    print("\nMetadata:")
    print(document.metadata)

    # -----------------------------------
    # STEP 2: RUN AOC-4 VALIDATORS
    # -----------------------------------

    findings = validate_aoc4(
        context
    )

    result = build_compliance_result(
        compliance="AOC-4",
        findings=findings,
        all_mandatory_rules_evaluated=True
    )

    print("\n===== AOC-4 RESULT =====")
    print("Readiness:", result.readiness)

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