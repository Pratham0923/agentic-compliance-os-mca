"""Synthetic ESIC contribution cases for demos and regression tests."""

from datetime import date
from decimal import Decimal

from domains.esic.compliance.contribution.schema import (
    ContributionContext,
    ESICEmployee,
    ESICEmployeeRegisterRecord,
)


_EMPLOYER = "EMP-SYNTH-001"
_PERIOD = "2024-03"
_CHALLAN = "CHALLAN-SYNTH-001"


def build_sample_case(case_name: str = "compliant") -> ContributionContext:
    """Return one of the three deterministic, synthetic prompt-defined cases."""

    if case_name not in {
        "compliant",
        "contribution_mismatch",
        "payment_challan_mismatch",
    }:
        raise ValueError(f"Unknown ESIC sample case: {case_name}")

    employee_amount = (
        Decimal("76.00")
        if case_name == "contribution_mismatch"
        else Decimal("75.00")
    )
    payment_amount = (
        Decimal("399.00")
        if case_name == "payment_challan_mismatch"
        else Decimal("400.00")
    )
    employee = ESICEmployee(
        ip_number="IP-SYNTH-001",
        employee_name="Synthetic Employee",
        wage=Decimal("10000.00"),
        days_worked=26,
        employee_contribution=employee_amount,
        employer_contribution=Decimal("325.00"),
        total_contribution=employee_amount + Decimal("325.00"),
        employer_code=_EMPLOYER,
        contribution_month=_PERIOD,
    )
    register_record = ESICEmployeeRegisterRecord(
        ip_number=employee.ip_number,
        employee_name=employee.employee_name,
        wage=employee.wage,
        days_worked=employee.days_worked,
        employer_code=_EMPLOYER,
        contribution_month=_PERIOD,
    )
    return ContributionContext(
        employer_code=_EMPLOYER,
        contribution_month=_PERIOD,
        employees=[employee],
        employee_register=[register_record],
        employee_register_employer_code=_EMPLOYER,
        challan_employer_code=_EMPLOYER,
        payment_employer_code=_EMPLOYER,
        challan_contribution_month=_PERIOD,
        payment_contribution_month=_PERIOD,
        challan_number=_CHALLAN,
        challan_amount=Decimal("400.00"),
        payment_reference="PAY-SYNTH-001",
        payment_amount=payment_amount,
        payment_date=date(2024, 4, 10),
        payment_challan_number=_CHALLAN,
        payment_status="PAID",
        evaluation_date=date(2024, 4, 12),
        declared_employee_contribution_total=employee_amount,
        declared_employer_contribution_total=Decimal("325.00"),
        declared_total_contribution=employee_amount + Decimal("325.00"),
    )
