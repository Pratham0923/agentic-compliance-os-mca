from datetime import datetime, timedelta
from typing import Optional

from core.models import Finding
from domains.mca.compliance.aoc4.schema import AOC4Context


PASS = "PASS"
FAIL = "FAIL"
REVIEW = "REVIEW"
NOT_APPLICABLE = "NOT_APPLICABLE"

ERROR = "ERROR"
INFO = "INFO"
REVIEW_SEVERITY = "REVIEW"


def parse_date(date_string: Optional[str]):
    """
    Convert YYYY-MM-DD into a date object.
    """

    if not date_string:
        return None

    try:
        return datetime.strptime(
            date_string,
            "%Y-%m-%d"
        ).date()

    except ValueError:
        return None


def create_deadline_finding(
    rule_id: str,
    status: str,
    severity: str,
    title: str,
    message: str,
    evidence=None,
    remediation=None
):
    return Finding(
        finding_id=f"FIND-{rule_id}",
        compliance="AOC-4",
        rule_id=rule_id,
        rule_type="DATE_RULE",
        status=status,
        severity=severity,
        title=title,
        message=message,
        evidence=evidence or {},
        remediation=remediation,
        confidence=1.0
    )


# ---------------------------------------------------------
# DEADLINE CALCULATION
# ---------------------------------------------------------

def calculate_aoc4_due_date(
    context: AOC4Context
):
    """
    Determine the applicable AOC-4 filing due date.

    Returns:
        due_date
        rule_id
        deadline_basis
    """

    company_type = context.company.company_type.upper()

    statement_nature = context.filing.statement_nature.upper()

    # -----------------------------------------------------
    # 1. OPC
    # -----------------------------------------------------

    if company_type == "OPC" and statement_nature not in {
        "REVISED_130",
        "REVISED_131",
    }:

        if not context.company.financial_year:
            return None, "AOC4-DATE-OPC-001", "MISSING_FINANCIAL_YEAR"

        fy_end = parse_date(
            context.company.financial_year.end_date
        )

        if fy_end is None:
            return None, "AOC4-DATE-OPC-001", "INVALID_FINANCIAL_YEAR_END"

        due_date = fy_end + timedelta(days=180)

        return (
            due_date,
            "AOC4-DATE-OPC-001",
            "FINANCIAL_YEAR_END"
        )

    # -----------------------------------------------------
    # 2. REVISED FINANCIAL STATEMENTS - SECTION 130 / 131
    # -----------------------------------------------------

    if statement_nature in {
        "REVISED_130",
        "REVISED_131"
    }:

        return (
            None,
            "AOC4-DATE-REVISION-001",
            (
                "SECTION_130_DEADLINE_NOT_VERIFIED"
                if statement_nature == "REVISED_130"
                else "SECTION_131_DEADLINE_NOT_VERIFIED"
            )
        )

    # -----------------------------------------------------
    # 3. ADOPTION AT ADJOURNED AGM
    # -----------------------------------------------------

    if context.agm.adopted_at_adjourned_agm:

        adjourned_date = parse_date(
            context.agm.adjourned_agm_date
        )

        if adjourned_date is None:
            return (
                None,
                "AOC4-DATE-ADJOURNED-002",
                "MISSING_ADJOURNED_AGM_DATE"
            )

        due_date = adjourned_date + timedelta(days=30)

        return (
            due_date,
            "AOC4-DATE-ADJOURNED-002",
            "ADJOURNED_AGM_DATE"
        )

    # -----------------------------------------------------
    # 4. AGM HELD
    # -----------------------------------------------------

    if context.agm.held:

        agm_date = parse_date(
            context.agm.actual_date
        )

        if agm_date is None:
            return (
                None,
                "AOC4-DATE-AGM-001",
                "MISSING_AGM_DATE"
            )

        due_date = agm_date + timedelta(days=30)

        return (
            due_date,
            "AOC4-DATE-AGM-001",
            "ACTUAL_AGM_DATE"
        )

    # -----------------------------------------------------
    # 5. AGM NOT HELD
    # -----------------------------------------------------

    if not context.agm.held:

        if context.agm.extension_granted:

            reference_date = parse_date(
                context.agm.extended_due_date
            )

            basis = "EXTENDED_AGM_DUE_DATE"

        else:

            reference_date = parse_date(
                context.agm.statutory_due_date
            )

            basis = "STATUTORY_AGM_DUE_DATE"

        if reference_date is None:
            return (
                None,
                "AOC4-DATE-NO-AGM-001",
                "MISSING_AGM_DUE_DATE"
            )

        due_date = reference_date + timedelta(days=30)

        return (
            due_date,
            "AOC4-DATE-NO-AGM-001",
            basis
        )

    return (
        None,
        "AOC4-DATE-UNKNOWN",
        "UNABLE_TO_DETERMINE"
    )


# ---------------------------------------------------------
# DEADLINE VALIDATION
# ---------------------------------------------------------

def validate_aoc4_deadline(
    context: AOC4Context
) -> Finding:

    due_date, rule_id, deadline_basis = (
        calculate_aoc4_due_date(context)
    )

    if due_date is None:

        revision_evidence = {}
        if rule_id == "AOC4-DATE-REVISION-001":
            revision_evidence = {
                "revision_section": (
                    "130"
                    if context.filing.statement_nature.upper()
                    == "REVISED_130"
                    else "131"
                ),
                "revision_type": context.filing.revision_type,
                "competent_authority_order_date": (
                    context.filing.competent_authority_order_date
                ),
                "inc28_srn": context.filing.inc28_srn,
                "previous_aoc4_srn": context.filing.previous_aoc4_srn,
            }

        return create_deadline_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Unable to determine AOC-4 filing deadline",
            message=(
                "No filing deadline is asserted because the verified "
                "authority does not establish a determinable deadline "
                "for this filing context."
            ),
            evidence={
                "deadline_basis": deadline_basis,
                "deadline_status": "UNRESOLVED",
                "late": None,
                "days_late": None,
                "filing_still_possible": None,
                "readiness_policy_effect": "REVIEW_REQUIRED",
                **revision_evidence,
            },
            remediation=(
                "Provide or correct the date information "
                "required for deadline calculation."
            )
        )

    evaluation_date = parse_date(
        context.evaluation_date
    )

    if evaluation_date is None:

        return create_deadline_finding(
            rule_id=rule_id,
            status=REVIEW,
            severity=REVIEW_SEVERITY,
            title="Evaluation date missing",
            message=(
                "The AOC-4 due date was calculated, but "
                "no valid evaluation date was supplied."
            ),
            evidence={
                "due_date": str(due_date),
                "deadline_basis": deadline_basis
            }
        )

    if evaluation_date > due_date:

        days_late = (evaluation_date - due_date).days

        return create_deadline_finding(
            rule_id=rule_id,
            status=FAIL,
            severity=ERROR,
            title="AOC-4 filing deadline exceeded",
            message=(
                "The evaluation date falls after the "
                "calculated AOC-4 filing due date. This finding does "
                "not mean that MCA filing is legally impossible."
            ),
            evidence={
                "evaluation_date": str(evaluation_date),
                "due_date": str(due_date),
                "deadline_basis": deadline_basis,
                "deadline_status": "OVERDUE",
                "late": True,
                "days_late": days_late,
                "filing_still_possible": True,
                "readiness_policy_effect": "NOT_READY_FOR_FILING"
            },
            remediation=(
                "Review the delayed filing position and "
                "applicable consequences before proceeding."
            )
        )

    return create_deadline_finding(
        rule_id=rule_id,
        status=PASS,
        severity=INFO,
        title="AOC-4 filing deadline valid",
        message=(
            "The filing is within the calculated "
            "AOC-4 statutory filing period."
        ),
        evidence={
            "evaluation_date": str(evaluation_date),
            "due_date": str(due_date),
            "deadline_basis": deadline_basis,
            "deadline_status": "WITHIN_DEADLINE",
            "late": False,
            "days_late": 0,
            "filing_still_possible": True,
            "readiness_policy_effect": "NO_ADVERSE_EFFECT"
        }
    )
