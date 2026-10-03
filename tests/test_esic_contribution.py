from datetime import date
from decimal import Decimal

import pytest

from domains.esic.compliance.contribution.deadlines import (
    calculate_contribution_due_date,
    validate_payment_timing,
)
from domains.esic.compliance.contribution.schema import (
    ContributionContext,
    ESICEmployee,
    ESICEmployeeRegisterRecord,
)
from domains.esic.compliance.contribution.evidence_extraction import (
    extract_monthly_contribution_pages,
)
from domains.esic.compliance.contribution.calculator import rule_set_for_month
from domains.esic.compliance.contribution.calculator import (
    calculate_employee_contribution,
    calculate_employer_contribution,
)
from domains.esic.compliance.contribution.validators import (
    validate_employee,
    validate_monthly_totals,
)
from core.models import DocumentRecord
from core.models import ExtractedField
from domains.esic.workflows.contribution_pipeline import (
    run_contribution_pipeline,
)
from legal_rag.models import RetrievalQuery, RetrievalStatus
from legal_rag.service import get_default_legal_rag_service


def _complete_context(employee_contribution: Decimal) -> ContributionContext:
    employee = ESICEmployee(
        ip_number="IP-SYNTH-001",
        employee_name="Synthetic Employee",
        wage=Decimal("10000.00"),
        days_worked=26,
        employee_contribution=employee_contribution,
        employer_contribution=Decimal("325.00"),
        total_contribution=employee_contribution + Decimal("325.00"),
    )
    register_record = ESICEmployeeRegisterRecord(
        ip_number=employee.ip_number,
        employee_name=employee.employee_name,
        wage=employee.wage,
        days_worked=employee.days_worked,
        employer_code="EMP-SYNTH-001",
        contribution_month="2024-03",
    )

    return ContributionContext(
        employer_code="EMP-SYNTH-001",
        contribution_month="2024-03",
        employees=[employee],
        employee_register=[register_record],
        employee_register_employer_code="EMP-SYNTH-001",
        challan_employer_code="EMP-SYNTH-001",
        payment_employer_code="EMP-SYNTH-001",
        challan_contribution_month="2024-03",
        payment_contribution_month="2024-03",
        challan_number="CHALLAN-SYNTH-001",
        challan_amount=Decimal("400.00"),
        payment_challan_number="CHALLAN-SYNTH-001",
        payment_reference="PAY-SYNTH-001",
        payment_amount=Decimal("400.00"),
        payment_date=date(2024, 4, 10),
        evaluation_date=date(2024, 4, 12),
    )


def test_deterministic_failure_blocks_shared_readiness():
    result = run_contribution_pipeline(
        _complete_context(Decimal("76.00"))
    )

    mismatch = next(
        finding
        for finding in result.findings
        if finding.rule_id == "ESIC-CONT-EMP-002"
        and finding.status == "FAIL"
    )

    assert mismatch.severity == "ERROR"
    assert result.readiness == "NOT_READY_FOR_FILING"
    assert result.metadata["deterministic_ready"] is False


def test_complete_consistent_context_is_ready():
    result = run_contribution_pipeline(
        _complete_context(Decimal("75.00"))
    )

    assert result.readiness == "READY_FOR_FILING"
    assert result.metadata["deterministic_ready"] is True


def test_missing_payment_evidence_after_due_date_fails():
    finding = validate_payment_timing(
        "2024-03",
        None,
        evaluation_date=date(2024, 4, 16),
    )

    assert finding.status == "FAIL"
    assert "Payment evidence is missing" in finding.message


def test_overdue_missing_payment_evidence_blocks_pipeline_readiness():
    context = _complete_context(Decimal("75.00"))
    context.payment_reference = None
    context.payment_amount = None
    context.payment_date = None
    context.evaluation_date = date(2024, 4, 16)

    result = run_contribution_pipeline(context)

    assert result.readiness == "NOT_READY_FOR_FILING"
    assert any(
        finding.rule_id == "ESIC-CONT-TIMING-001"
        and finding.status == "FAIL"
        and finding.severity == "ERROR"
        for finding in result.findings
    )


def test_missing_payment_evidence_before_due_date_requires_review():
    finding = validate_payment_timing(
        "2024-03",
        None,
        evaluation_date=date(2024, 4, 10),
    )

    assert finding.status == "REVIEW"


def test_invalid_contribution_month_requires_review_in_pipeline():
    finding = validate_payment_timing(
        "2024-13",
        None,
        evaluation_date=date(2024, 4, 16),
    )

    assert finding.status == "REVIEW"
    assert "deadline could not be established" in finding.message


def test_incomplete_payment_evidence_after_due_date_requires_review():
    finding = validate_payment_timing(
        "2024-03",
        None,
        evaluation_date=date(2024, 4, 16),
        payment_evidence_present=True,
    )

    assert finding.status == "REVIEW"


def test_due_date_uses_calendar_month_end():
    assert calculate_contribution_due_date("2024-02") == date(2024, 3, 15)


def test_monthly_document_extraction_preserves_contribution_totals():
    document = DocumentRecord(
        "doc-1",
        "ESIC_MONTHLY_CONTRIBUTION",
        "monthly.pdf",
        "monthly.pdf",
    )
    fields = extract_monthly_contribution_pages(
        document,
        [
            {
                "page_number": 1,
                "text": (
                    "Wage: INR 10000.00\n"
                    "Employee Contribution: INR 75.00\n"
                    "Employer Contribution: INR 325.00\n"
                    "Total Employee Contribution: INR 75.00\n"
                    "Total Employer Contribution: INR 325.00\n"
                    "Grand Total: INR 400.00"
                ),
            }
        ],
    )

    assert fields["wage"].value == Decimal("10000.00")
    assert fields["employee_contribution"].value == Decimal("75.00")
    assert fields["employer_contribution"].value == Decimal("325.00")
    assert fields["employee_contribution_total"].value == Decimal("75.00")
    assert fields["employer_contribution_total"].value == Decimal("325.00")
    assert fields["grand_total"].value == Decimal("400.00")


def test_rate_rules_fail_closed_for_unconfigured_historical_months():
    assert rule_set_for_month("2019-07").version == "ESIC-CONTRIBUTION-2019-07"
    with pytest.raises(ValueError, match="No verified ESIC contribution rule set"):
        rule_set_for_month("2019-06")


def test_employee_share_exemption_does_not_exempt_employer_share():
    assert calculate_employee_contribution(
        Decimal("4500.00"),
        26,
        rule_set_for_month("2024-03"),
    ) == Decimal("0.00")
    assert calculate_employer_contribution(
        Decimal("4500.00"),
        rule_set_for_month("2024-03"),
    ) == Decimal("146.25")


def test_non_finite_and_negative_values_do_not_reach_calculation():
    employee = ESICEmployee(
        ip_number="IP-SYNTH-002",
        wage=Decimal("NaN"),
        days_worked=26,
        employee_contribution=Decimal("75.00"),
        employer_contribution=Decimal("-1.00"),
    )

    findings = validate_employee(employee, "2024-03")

    assert {finding.rule_id for finding in findings} >= {
        "ESIC-CONT-WAGE-001",
        "ESIC-CONT-CALC-001",
    }
    assert all(finding.status == "FAIL" for finding in findings)


def test_conflicting_duplicate_ip_rows_fail_monthly_reconciliation():
    first = _complete_context(Decimal("75.00")).employees[0]
    second = ESICEmployee(
        ip_number=first.ip_number,
        wage=first.wage,
        days_worked=first.days_worked,
        employee_contribution=Decimal("74.00"),
        employer_contribution=first.employer_contribution,
        total_contribution=Decimal("399.00"),
    )

    findings = validate_monthly_totals([first, second], "2024-03")

    duplicate = next(
        finding
        for finding in findings
        if finding.rule_id == "ESIC-CONT-EMP-004"
    )
    assert duplicate.status == "FAIL"


def test_low_confidence_critical_extraction_requires_review():
    context = _complete_context(Decimal("75.00"))
    context.documents.append(
        DocumentRecord(
            "doc-low-confidence",
            "ESIC_MONTHLY_CONTRIBUTION",
            "monthly.pdf",
            "monthly.pdf",
            extracted_fields={
                "employer_code": ExtractedField(
                    "employer_code",
                    "EMP-SYNTH-001",
                    "monthly.pdf",
                    confidence=0.5,
                    page_number=1,
                )
            },
        )
    )

    result = run_contribution_pipeline(context)

    assert any(
        finding.rule_id == "ESIC-CONT-DOC-006"
        and finding.status == "REVIEW"
        for finding in result.findings
    )


def test_esic_legal_rag_retrieves_official_rates_and_rule_source():
    service = get_default_legal_rag_service()
    result = service.search(
        RetrievalQuery(
            "What are the ESIC contribution rates and the employee-share exemption?",
            compliance_id="ESIC.CONTRIBUTION",
        )
    )
    assert result.status is RetrievalStatus.GROUNDED
    assert result.citations[0].source_id == "ESIC-CONTRIBUTION-RATES"
    assert "0.75%" in result.citations[0].quoted_passage
    assert "3.25%" in result.citations[0].quoted_passage

    rule_result = service.get_rule_source(
        "ESIC-CONT-TIMING-001",
        compliance_id="ESIC.CONTRIBUTION",
    )
    assert rule_result.status is RetrievalStatus.GROUNDED
    assert rule_result.citations[0].source_id == "ESIC-CONTRIBUTION-RATES"
    assert "15 days" in rule_result.citations[0].quoted_passage


@pytest.mark.parametrize(
    "contribution_month",
    ["2024-2", "2024-13", "2024-00", "2024/02", "2024-02-01"],
)
def test_due_date_rejects_invalid_month_format(contribution_month):
    with pytest.raises(ValueError, match="valid YYYY-MM"):
        calculate_contribution_due_date(contribution_month)
