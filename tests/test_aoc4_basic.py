from core.readiness_engine import build_compliance_result
from core.models import DocumentRecord, ExtractedField

from domains.mca.compliance.aoc4.schema import (
    AOC4Context,
    CompanyDetails,
    FinancialYear,
    FilingDetails,
    AGMDetails,
    AuditorDetails,
    ReportingDetails,
    SubsidiaryDetails,
    GroupStructure,
    Signatory
)

from domains.mca.compliance.aoc4.validators import validate_aoc4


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

        group_structure=GroupStructure(
            has_subsidiaries=True,

            subsidiaries=[
                SubsidiaryDetails(
                    cin="U98765KA2022PTC987654",
                    name="ABC Technologies Private Limited",
                    relationship_type="SUBSIDIARY",
                    relationship_basis="SECTION_2_87_I"
                )
            ],

            cfs_required=True,
            aoc1_required=True
        ),

        auditor=AuditorDetails(
            auditor_type="FIRM",
            name="XYZ & Associates",
            firm_registration_number="123456W"
        ),

        financial_statement_signatories=[
            Signatory(
                name="Rahul Sharma",
                designation="DIRECTOR",
                din="01234567",
                signing_date="2026-08-30"
            )
        ],

        board_report_signatories=[
            Signatory(
                name="Rahul Sharma",
                designation="DIRECTOR",
                din="01234567",
                signing_date="2026-08-30"
            )
        ],

        reporting=ReportingDetails(
            auditor_has_qualification=True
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

        documents=[
            DocumentRecord(
                document_id="DOC-001",
                document_type="FINANCIAL_STATEMENTS",
                file_name="financial_statements.pdf",
                uploaded=True,

                extracted_fields={
                    "company_name": ExtractedField(
                        field_name="company_name",
                        value="ABC Private Limited",#pass case
                        # value="Xyz industries Limited",#fail_case
                        source_document="financial_statements.pdf",
                        confidence=0.98
                    ),

                    "financial_year_end": ExtractedField(
                        field_name="financial_year_end",
                        value="2026-03-31",
                        source_document="financial_statements.pdf",
                        confidence=0.99
                    ),

                    "signatory_names": ExtractedField(
                        field_name="signatory_names",
                        value=["Rahul Sharma"],
                        source_document="financial_statements.pdf",
                        confidence=0.94
                    ),
                    "detected_sections": ExtractedField(
                        field_name="detected_sections",
                        value=[
                            "Balance Sheet",
                            "Statement of Profit and Loss"
                        ],
                        source_document="financial_statements.pdf",
                        confidence=0.97
                    )

                }
            ),
            DocumentRecord(
                document_id="DOC-002",
                document_type="BOARD_REPORT",
                file_name="board_report.pdf",
                uploaded=True,



                extracted_fields={
                    "signatory_names": ExtractedField(
                        field_name="signatory_names",
                        value=["Rahul Sharma"],
                        source_document="board_report.pdf",
                        confidence=0.93
                    ),
                    "auditor_qualification_response_present": ExtractedField(
                        field_name="auditor_qualification_response_present",
                        value=True,
                        source_document="board_report.pdf",
                        confidence=0.91
                    ),
                    "document_identity": ExtractedField(
                        field_name="document_identity",
                        value="Board's Report",
                        # value="Shareholders Agreement",
                        source_document="board_report.pdf",
                        confidence=0.95
                    )
                }
            ),

            DocumentRecord(
                document_id="DOC-003",
                document_type="AUDITORS_REPORT",
                file_name="auditors_report.pdf",
                uploaded=True,

                extracted_fields={
                    "auditor_name": ExtractedField(
                        field_name="auditor_name",
                        value="XYZ & Associates",
                        source_document="auditors_report.pdf",
                        confidence=0.96
                    ),

                    "qualification_present": ExtractedField(
                        field_name="qualification_present",
                        value=True,
                        source_document="auditors_report.pdf",
                        confidence=0.95
                    ),
                    "detected_sections": ExtractedField(
                        field_name="detected_sections",
                        value=[
                            "Independent Auditor's Report",
                            "Opinion"
                        ],
                        source_document="auditors_report.pdf",
                        confidence=0.94
                    )
                }
            ),

            DocumentRecord(
                document_id="DOC-004",
                document_type="AOC_1",
                file_name="aoc1.pdf",
                uploaded=True,

                extracted_fields={
                    "group_entity_names": ExtractedField(
                        field_name="group_entity_names",
                        value=[
                            "ABC Technologies Private Limited"
                        ],
                        source_document="aoc1.pdf",
                        confidence=0.96
                    )
                }
            )
        ],
        evaluation_date="2026-10-10"#pass case
        # evaluation_date="2026-10-25"#fail case
    )

    findings = validate_aoc4(context)

    result = build_compliance_result(
        compliance="AOC-4",
        findings=findings,
        all_mandatory_rules_evaluated=True
    )

    print("\n===== AOC-4 TEST RESULT =====")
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