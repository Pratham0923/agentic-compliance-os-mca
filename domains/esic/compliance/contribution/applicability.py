"""Applicability assessment for ESIC contribution compliance."""

from dataclasses import dataclass
from enum import Enum
import re

from domains.esic.compliance.contribution.schema import ContributionContext


class ApplicabilityDecision(str, Enum):
    SUPPORTED = "SUPPORTED"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    UNRESOLVED = "UNRESOLVED"


@dataclass(frozen=True)
class ApplicabilityResult:
    decision: ApplicabilityDecision
    reason: str


_CONTRIBUTION_MONTH = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_ESIC_DOCUMENT_TYPES = {
    "ESIC_EMPLOYEE_REGISTER",
    "ESIC_MONTHLY_CONTRIBUTION",
    "ESIC_CHALLAN",
    "ESIC_PAYMENT_PROOF",
}


def assess_applicability(context: ContributionContext) -> ApplicabilityResult:
    """Determine whether ESIC contribution compliance applies."""

    if not isinstance(context, ContributionContext):
        return ApplicabilityResult(
            ApplicabilityDecision.UNRESOLVED,
            "ContributionContext is required",
        )

    documents = [
        document
        for document in (context.documents or ())
        if getattr(document, "document_type", None) in _ESIC_DOCUMENT_TYPES
    ]

    if not context.employer_code and not documents:
        return ApplicabilityResult(
            ApplicabilityDecision.UNRESOLVED,
            "ESIC employer code is missing",
        )

    if not context.contribution_month and not documents:
        return ApplicabilityResult(
            ApplicabilityDecision.UNRESOLVED,
            "Contribution month is missing",
        )

    if not context.employer_code or not context.contribution_month:
        return ApplicabilityResult(
            ApplicabilityDecision.SUPPORTED,
            "ESIC evidence was supplied; missing employer and period values will be assessed as findings",
        )

    if not _CONTRIBUTION_MONTH.fullmatch(context.contribution_month):
        return ApplicabilityResult(
            ApplicabilityDecision.SUPPORTED,
            "ESIC contribution assessment applies; the supplied period requires validation",
        )

    return ApplicabilityResult(
        ApplicabilityDecision.SUPPORTED,
        "ESIC contribution assessment is applicable",
    )