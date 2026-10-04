"""Deterministic validators for ESIC contribution compliance."""

from dataclasses import dataclass
from decimal import Decimal
from calendar import monthrange

from domains.esic.compliance.contribution.calculator import (
    calculate_contribution,
    rule_set_for_month,
)
from domains.esic.compliance.contribution.schema import (
    ContributionContext,
    ESICEmployee,
)


@dataclass(frozen=True)
class ValidationFinding:
    """A deterministic ESIC finding with remediation and legal provenance."""

    rule_id: str
    status: str
    message: str
    ip_number: str | None = None
    source_ids: tuple[str, ...] = ()
    remediation: str | None = None
    evidence: dict[str, str] | None = None


def _valid_money(value) -> bool:
    return isinstance(value, Decimal) and value.is_finite()


def _month_days(contribution_month: str | None) -> int | None:
    if not contribution_month:
        return None
    try:
        year, month = map(int, contribution_month.split("-"))
        return monthrange(year, month)[1]
    except (ValueError, TypeError):
        return None


def _invalid_money_finding(
    rule_id: str,
    label: str,
    ip_number: str,
) -> ValidationFinding:
    return ValidationFinding(
        rule_id,
        "FAIL",
        f"{label} must be a finite numeric amount.",
        ip_number,
        remediation="Correct the source amount and re-run the assessment.",
    )


def validate_employee(
    employee: ESICEmployee,
    contribution_month: str | None = None,
) -> list[ValidationFinding]:
    """Validate one employee contribution row without trusting its input type."""

    findings: list[ValidationFinding] = []
    ip_number = employee.ip_number.strip() if isinstance(employee.ip_number, str) else ""

    if not ip_number:
        findings.append(
            ValidationFinding(
                "ESIC-CONT-EMP-001",
                "FAIL",
                "ESIC IP number is missing.",
                remediation="Supply the employee's ESIC IP number from the source register.",
            )
        )
        return findings

    wage = employee.wage
    if wage is None:
        findings.append(
            ValidationFinding(
                "ESIC-CONT-WAGE-001",
                "REVIEW",
                "Employee wage is missing.",
                ip_number,
                remediation="Provide a verified contribution wage for this employee.",
            )
        )
    elif not _valid_money(wage):
        findings.append(_invalid_money_finding("ESIC-CONT-WAGE-001", "Wage", ip_number))
    elif wage < 0:
        findings.append(
            ValidationFinding(
                "ESIC-CONT-WAGE-001",
                "FAIL",
                "Employee wage cannot be negative.",
                ip_number,
                remediation="Correct the wage amount in the contribution source.",
            )
        )

    days = employee.days_worked
    if days is None:
        findings.append(
            ValidationFinding(
                "ESIC-CONT-WAGE-002",
                "REVIEW",
                "Days worked is missing.",
                ip_number,
                remediation="Provide verified days worked for the contribution period.",
            )
        )
    elif not isinstance(days, int) or isinstance(days, bool):
        findings.append(
            ValidationFinding(
                "ESIC-CONT-WAGE-002",
                "FAIL",
                "Days worked must be a whole number.",
                ip_number,
                remediation="Correct days worked using the attendance source.",
            )
        )
    elif days <= 0 or (
        (days_in_month := _month_days(contribution_month)) is not None
        and days > days_in_month
    ):
        findings.append(
            ValidationFinding(
                "ESIC-CONT-WAGE-002",
                "FAIL",
                "Days worked must be between 1 and the number of days in the contribution month.",
                ip_number,
                remediation="Correct days worked using the attendance source.",
            )
        )

    contribution_values = (
        ("Employee contribution", employee.employee_contribution),
        ("Employer contribution", employee.employer_contribution),
    )
    amounts_valid = True
    for label, amount in contribution_values:
        if amount is None:
            amounts_valid = False
            findings.append(
                ValidationFinding(
                    "ESIC-CONT-CALC-001",
                    "REVIEW",
                    f"{label} is missing.",
                    ip_number,
                    remediation="Provide the declared contribution amount from the monthly statement.",
                )
            )
        elif not _valid_money(amount):
            amounts_valid = False
            findings.append(
                _invalid_money_finding("ESIC-CONT-CALC-001", label, ip_number)
            )
        elif amount < 0:
            amounts_valid = False
            findings.append(
                ValidationFinding(
                    "ESIC-CONT-CALC-001",
                    "FAIL",
                    f"{label} cannot be negative.",
                    ip_number,
                    remediation="Correct the declared contribution amount.",
                )
            )

    if employee.total_contribution is not None:
        if not _valid_money(employee.total_contribution):
            findings.append(
                _invalid_money_finding(
                    "ESIC-CONT-TOTAL-001", "Total contribution", ip_number
                )
            )
        elif employee.total_contribution < 0:
            findings.append(
                ValidationFinding(
                    "ESIC-CONT-TOTAL-001",
                    "FAIL",
                    "Total contribution cannot be negative.",
                    ip_number,
                    remediation="Correct the declared total contribution.",
                )
            )
        elif amounts_valid and (
            employee.employee_contribution + employee.employer_contribution
            != employee.total_contribution
        ):
            findings.append(
                ValidationFinding(
                    "ESIC-CONT-TOTAL-001",
                    "FAIL",
                    "Declared employee and employer contributions do not add up to the declared total.",
                    ip_number,
                    remediation="Reconcile the employee share, employer share, and row total.",
                )
            )

    if (
        not _valid_money(wage)
        or wage < 0
        or not isinstance(days, int)
        or isinstance(days, bool)
        or days <= 0
        or not amounts_valid
    ):
        return findings

    try:
        calculation = calculate_contribution(employee, contribution_month)
    except ValueError as exc:
        findings.append(
            ValidationFinding(
                "ESIC-CONT-CALC-001",
                "REVIEW",
                f"Contribution calculation could not be applied: {exc}.",
                ip_number,
                source_ids=("ESIC-CONTRIBUTION-RATES",),
                remediation="Verify the applicable rate and employee-share rule for this period.",
            )
        )
        return findings

    findings.extend(
        (
            ValidationFinding(
                "ESIC-CONT-EMP-002",
                "PASS" if calculation.employee_match else "FAIL",
                (
                    "Employee contribution matches the deterministic calculation."
                    if calculation.employee_match
                    else "Employee contribution does not match the deterministic calculation."
                ),
                ip_number,
                source_ids=("ESIC-CONTRIBUTION-RATES",),
                remediation=(
                    None
                    if calculation.employee_match
                    else "Verify contribution wage, exemption applicability, and the declared employee share."
                ),
            ),
            ValidationFinding(
                "ESIC-CONT-EMP-003",
                "PASS" if calculation.employer_match else "FAIL",
                (
                    "Employer contribution matches the deterministic calculation."
                    if calculation.employer_match
                    else "Employer contribution does not match the deterministic calculation."
                ),
                ip_number,
                source_ids=("ESIC-CONTRIBUTION-RATES",),
                remediation=(
                    None
                    if calculation.employer_match
                    else "Verify contribution wage, applicable rate, and the declared employer share."
                ),
            ),
        )
    )
    return findings


def validate_employees(
    employees: list[ESICEmployee],
    contribution_month: str | None = None,
) -> list[ValidationFinding]:
    """Validate all employee contribution rows."""

    return [
        finding
        for employee in employees
        for finding in validate_employee(employee, contribution_month)
    ]


def _sum_amount(employees, name: str) -> Decimal | None:
    amounts = [getattr(employee, name) for employee in employees]
    if not amounts or any(not _valid_money(amount) for amount in amounts):
        return None
    return sum(amounts, Decimal("0.00")).quantize(Decimal("0.01"))


def _compare_totals(
    rule_id: str,
    label: str,
    actual: Decimal | None,
    expected: Decimal | None,
) -> ValidationFinding:
    if actual is None:
        return ValidationFinding(
            rule_id,
            "REVIEW",
            f"{label} cannot be reconciled because one or more row amounts are missing or invalid.",
            remediation="Resolve incomplete or invalid contribution rows and re-run the assessment.",
        )
    if expected is None:
        return ValidationFinding(
            rule_id,
            "REVIEW",
            f"{label} cannot be checked because no effective calculation rule is available.",
            source_ids=("ESIC-CONTRIBUTION-RATES",),
            remediation="Obtain legal review of the applicable contribution rule for this period.",
        )
    return ValidationFinding(
        rule_id,
        "PASS" if actual == expected else "FAIL",
        (
            f"{label} matches: ₹{expected}."
            if actual == expected
            else f"{label} mismatch. Reported: ₹{actual}, expected: ₹{expected}."
        ),
        source_ids=("ESIC-CONTRIBUTION-RATES",),
        remediation=None if actual == expected else "Reconcile source rows and reported monthly totals.",
    )


def validate_monthly_totals(
    employees: list[ESICEmployee],
    contribution_month: str | None = None,
    *,
    declared_employee_total: Decimal | None = None,
    declared_employer_total: Decimal | None = None,
    declared_grand_total: Decimal | None = None,
) -> list[ValidationFinding]:
    """Reconcile employee rows, duplicates, calculated amounts, and document totals."""

    if not employees:
        return [
            ValidationFinding(
                "ESIC-CONT-TOTAL-001",
                "REVIEW",
                "No employee contribution records were provided.",
                remediation="Provide the monthly contribution evidence for the selected period.",
            )
        ]

    findings: list[ValidationFinding] = []
    grouped: dict[str, list[ESICEmployee]] = {}
    for employee in employees:
        ip_number = employee.ip_number.strip().upper()
        if ip_number:
            grouped.setdefault(ip_number, []).append(employee)

    for duplicate_rows in grouped.values():
        if len(duplicate_rows) < 2:
            continue
        comparable = {
            (
                row.wage,
                row.days_worked,
                row.employee_contribution,
                row.employer_contribution,
                row.total_contribution,
            )
            for row in duplicate_rows
        }
        same_values = len(comparable) == 1
        findings.append(
            ValidationFinding(
                "ESIC-CONT-EMP-004",
                "REVIEW" if same_values else "FAIL",
                (
                    "Duplicate IP rows contain identical contribution data and require source-semantics review."
                    if same_values
                    else "Duplicate IP rows contain conflicting contribution data."
                ),
                duplicate_rows[0].ip_number,
                remediation="Confirm whether the duplicate rows are explainable source records; do not count duplicate contributions without verification.",
            )
        )

    reported_employee_total = _sum_amount(employees, "employee_contribution")
    reported_employer_total = _sum_amount(employees, "employer_contribution")
    reported_total = (
        reported_employee_total + reported_employer_total
        if reported_employee_total is not None and reported_employer_total is not None
        else None
    )

    expected_employee_total = Decimal("0.00")
    expected_employer_total = Decimal("0.00")
    expected_values_available = True
    for employee in employees:
        try:
            calculation = calculate_contribution(employee, contribution_month)
        except ValueError:
            expected_values_available = False
            continue
        expected_employee_total += calculation.employee_contribution_expected
        expected_employer_total += calculation.employer_contribution_expected

    expected_employee = (
        expected_employee_total.quantize(Decimal("0.01"))
        if expected_values_available
        else None
    )
    expected_employer = (
        expected_employer_total.quantize(Decimal("0.01"))
        if expected_values_available
        else None
    )
    expected_grand = (
        (expected_employee + expected_employer).quantize(Decimal("0.01"))
        if expected_employee is not None and expected_employer is not None
        else None
    )

    findings.extend(
        (
            _compare_totals(
                "ESIC-CONT-TOTAL-002",
                "Monthly employee contribution total",
                reported_employee_total,
                expected_employee,
            ),
            _compare_totals(
                "ESIC-CONT-TOTAL-003",
                "Monthly employer contribution total",
                reported_employer_total,
                expected_employer,
            ),
            _compare_totals(
                "ESIC-CONT-TOTAL-004",
                "Monthly total contribution",
                reported_total,
                expected_grand,
            ),
        )
    )

    for rule_id, label, declared, row_total in (
        (
            "ESIC-CONT-TOTAL-005",
            "Declared monthly employee contribution total",
            declared_employee_total,
            reported_employee_total,
        ),
        (
            "ESIC-CONT-TOTAL-006",
            "Declared monthly employer contribution total",
            declared_employer_total,
            reported_employer_total,
        ),
        (
            "ESIC-CONT-TOTAL-007",
            "Declared monthly grand total",
            declared_grand_total,
            reported_total,
        ),
    ):
        if declared is None:
            continue
        if not _valid_money(declared):
            findings.append(_invalid_money_finding(rule_id, label, ""))
            continue
        findings.append(_compare_totals(rule_id, label, declared, row_total))

    return findings
