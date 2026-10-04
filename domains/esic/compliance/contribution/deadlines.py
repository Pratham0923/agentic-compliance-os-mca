"""ESIC contribution deadline and payment-timing validation."""

import re
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Optional

from domains.esic.compliance.contribution.validators import ValidationFinding


@dataclass(frozen=True)
class ContributionTimingRule:
    version: str
    days_after_month_end: int
    source_ids: tuple[str, ...]


CURRENT_TIMING_RULE = ContributionTimingRule(
    version="ESIC-CONTRIBUTION-DUE-DATE-REG-29-31",
    days_after_month_end=15,
    source_ids=("ESIC-CONTRIBUTION-RATES",),
)
PAYMENT_DAYS_AFTER_MONTH_END = CURRENT_TIMING_RULE.days_after_month_end
CONTRIBUTION_MONTH_PATTERN = re.compile(r"\d{4}-(0[1-9]|1[0-2])")


def calculate_contribution_due_date(
    contribution_month: str,
) -> date:
    """
    Calculate the ESIC contribution payment due date.

    contribution_month must be in YYYY-MM format.
    """

    if (
        not isinstance(contribution_month, str)
        or not CONTRIBUTION_MONTH_PATTERN.fullmatch(contribution_month)
    ):
        raise ValueError(
            "Contribution month must be a valid YYYY-MM value"
        )

    try:
        year, month = map(int, contribution_month.split("-"))
        last_day = monthrange(year, month)[1]
    except (ValueError, TypeError, OverflowError):
        raise ValueError(
            "Contribution month must be a valid YYYY-MM value"
        )

    month_end = date(year, month, last_day)

    try:
        return month_end + timedelta(
            days=CURRENT_TIMING_RULE.days_after_month_end
        )
    except OverflowError:
        raise ValueError("Contribution month is outside the supported date range") from None


def validate_payment_timing(
    contribution_month: str,
    payment_date: Optional[date | datetime],
    evaluation_date: Optional[date | str] = None,
    payment_evidence_present: bool = False,
    payment_status: str | None = None,
) -> ValidationFinding:
    """Validate payment timing and identify overdue missing payment evidence."""

    try:
        due_date = calculate_contribution_due_date(contribution_month)
    except ValueError:
        return ValidationFinding(
            rule_id="ESIC-CONT-TIMING-001",
            status="REVIEW",
            message=(
                "Contribution month is invalid; the payment deadline "
                "could not be established."
            ),
        )

    if evaluation_date is None:
        assessed_on = date.today()
    elif isinstance(evaluation_date, datetime):
        assessed_on = evaluation_date.date()
    elif isinstance(evaluation_date, date):
        assessed_on = evaluation_date
    else:
        try:
            assessed_on = date.fromisoformat(evaluation_date)
        except (TypeError, ValueError):
            return ValidationFinding(
                rule_id="ESIC-CONT-TIMING-001",
                status="REVIEW",
                message=(
                    "Assessment date is invalid; payment timing could not "
                    "be established."
                ),
            )

    normalized_status = (payment_status or "").strip().upper()
    if normalized_status in {"FAILED", "UNPAID", "DECLINED", "CANCELLED"}:
        status = "FAIL" if assessed_on > due_date else "REVIEW"
        return ValidationFinding(
            rule_id="ESIC-CONT-TIMING-001",
            status=status,
            message=(
                f"Payment status is {normalized_status}; successful payment is not established. "
                f"Due date: {due_date.isoformat()}, assessed on: {assessed_on.isoformat()}."
            ),
            source_ids=CURRENT_TIMING_RULE.source_ids,
            remediation="Verify payment status and retain successful official payment evidence.",
        )

    if payment_date is None:
        if not payment_evidence_present and assessed_on > due_date:
            return ValidationFinding(
                rule_id="ESIC-CONT-TIMING-001",
                status="FAIL",
                message=(
                    f"Payment evidence is missing after the contribution "
                    f"deadline. Due date: {due_date.isoformat()}, "
                    f"assessed on: {assessed_on.isoformat()}."
                ),
            )

        return ValidationFinding(
            rule_id="ESIC-CONT-TIMING-001",
            status="REVIEW",
            message=(
                f"Payment date is unavailable. Due date: "
                f"{due_date.isoformat()}, assessed on: "
                f"{assessed_on.isoformat()}."
            ),
            source_ids=CURRENT_TIMING_RULE.source_ids,
            remediation="Provide verified payment evidence and date.",
        )

    if isinstance(payment_date, datetime):
        payment_date = payment_date.date()
    if not isinstance(payment_date, date):
        return ValidationFinding(
            rule_id="ESIC-CONT-TIMING-001",
            status="REVIEW",
            message="Payment date is invalid; payment timing could not be established.",
            source_ids=CURRENT_TIMING_RULE.source_ids,
            remediation="Verify the payment date from the official payment receipt.",
        )

    if payment_date <= due_date:
        return ValidationFinding(
            rule_id="ESIC-CONT-TIMING-001",
            status="PASS",
            message=(
                f"Payment was made within the contribution deadline. "
                f"Due date: {due_date.isoformat()}, "
                f"Payment date: {payment_date.isoformat()}."
            ),
            source_ids=CURRENT_TIMING_RULE.source_ids,
        )

    return ValidationFinding(
        rule_id="ESIC-CONT-TIMING-001",
        status="FAIL",
        message=(
            f"Payment was made after the contribution deadline. "
            f"Due date: {due_date.isoformat()}, "
            f"Payment date: {payment_date.isoformat()}. "
            "Potential additional statutory exposure requires review; no interest or damages amount is calculated."
        ),
        source_ids=CURRENT_TIMING_RULE.source_ids,
        remediation="Verify the late payment and obtain legal review of any additional statutory exposure.",
    )