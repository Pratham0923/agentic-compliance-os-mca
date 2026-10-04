"""Deterministic ESIC contribution calculations with effective-dated rules."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import re

from domains.esic.compliance.contribution.schema import ESICEmployee


@dataclass(frozen=True)
class ContributionRuleSet:
    """Versioned contribution rates and employee-share exemption."""

    version: str
    effective_from: date
    effective_to: date | None
    employee_rate: Decimal
    employer_rate: Decimal
    employee_share_daily_wage_limit: Decimal
    source_ids: tuple[str, ...]


CURRENT_RULE_SET = ContributionRuleSet(
    version="ESIC-CONTRIBUTION-2019-07",
    effective_from=date(2019, 7, 1),
    effective_to=None,
    employee_rate=Decimal("0.0075"),
    employer_rate=Decimal("0.0325"),
    employee_share_daily_wage_limit=Decimal("176"),
    source_ids=("ESIC-CONTRIBUTION-RATES", "ESIC-ACT-1948"),
)
CONTRIBUTION_RULE_SETS = (CURRENT_RULE_SET,)

# Backward-compatible names for clients that imported the original constants.
EMPLOYEE_RATE = CURRENT_RULE_SET.employee_rate
EMPLOYER_RATE = CURRENT_RULE_SET.employer_rate
EMPLOYEE_SHARE_DAILY_WAGE_LIMIT = CURRENT_RULE_SET.employee_share_daily_wage_limit
_MONTH_PATTERN = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


@dataclass(frozen=True)
class ContributionCalculation:
    ip_number: str
    wage: Decimal

    employee_contribution_reported: Decimal
    employer_contribution_reported: Decimal

    employee_contribution_expected: Decimal
    employer_contribution_expected: Decimal

    employee_match: bool
    employer_match: bool

    total_contribution_expected: Decimal


def rule_set_for_month(contribution_month: str) -> ContributionRuleSet:
    """Return the rule set effective for YYYY-MM or fail closed."""

    if not isinstance(contribution_month, str) or not _MONTH_PATTERN.fullmatch(
        contribution_month
    ):
        raise ValueError("Contribution month must be a valid YYYY-MM value")
    year, month = map(int, contribution_month.split("-"))
    effective_date = date(year, month, 1)
    for rule_set in CONTRIBUTION_RULE_SETS:
        if (
            effective_date >= rule_set.effective_from
            and (rule_set.effective_to is None or effective_date <= rule_set.effective_to)
        ):
            return rule_set
    raise ValueError(
        f"No verified ESIC contribution rule set for {contribution_month}"
    )


def _money(value: Decimal) -> Decimal:
    """Round monetary values to two decimal places."""
    return value.quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


def calculate_employee_contribution(
    wage: Decimal,
    days_worked: int,
    rule_set: ContributionRuleSet = CURRENT_RULE_SET,
) -> Decimal:
    """
    Calculate the employee's ESIC contribution.

    Employees whose average daily wage is within the applicable
    exemption threshold do not pay the employee share.
    """

    if not isinstance(wage, Decimal) or not wage.is_finite() or wage < 0:
        raise ValueError("Wage cannot be negative")

    if not isinstance(days_worked, int) or isinstance(days_worked, bool) or days_worked <= 0:
        raise ValueError("Days worked must be greater than zero")

    average_daily_wage = wage / Decimal(days_worked)

    if average_daily_wage <= rule_set.employee_share_daily_wage_limit:
        return Decimal("0.00")

    return _money(wage * rule_set.employee_rate)


def calculate_employer_contribution(
    wage: Decimal,
    rule_set: ContributionRuleSet = CURRENT_RULE_SET,
) -> Decimal:
    """Calculate employer contribution at 3.25%."""

    if not isinstance(wage, Decimal) or not wage.is_finite() or wage < 0:
        raise ValueError("Wage cannot be negative")

    return _money(wage * rule_set.employer_rate)


def calculate_contribution(
    employee: ESICEmployee,
    contribution_month: str | None = None,
) -> ContributionCalculation:
    """Calculate expected contributions and compare them with reported values."""

    rule_set = (
        rule_set_for_month(contribution_month)
        if contribution_month is not None
        else CURRENT_RULE_SET
    )
    if employee.wage is None or employee.days_worked is None:
        raise ValueError("Wage and days worked are required")

    expected_employee = calculate_employee_contribution(
        employee.wage,
        employee.days_worked,
        rule_set,
    )

    expected_employer = calculate_employer_contribution(
        employee.wage,
        rule_set,
    )

    total_expected = _money(
        expected_employee + expected_employer
    )

    return ContributionCalculation(
        ip_number=employee.ip_number,
        wage=employee.wage,

        employee_contribution_reported=employee.employee_contribution,
        employer_contribution_reported=employee.employer_contribution,

        employee_contribution_expected=expected_employee,
        employer_contribution_expected=expected_employer,

        employee_match=employee.employee_contribution == expected_employee,

        employer_match=employee.employer_contribution == expected_employer,

        total_contribution_expected=total_expected,
    )