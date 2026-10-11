from core.orchestration_models import ApplicabilityStatus
from .context import EPFOAssessmentContext


def assess_applicability(context, **_):
    if not isinstance(context, EPFOAssessmentContext):
        return ApplicabilityStatus.UNRESOLVED, "Structured EPFO context and evidence are required"
    return ApplicabilityStatus.REQUIRED, (
        "Explicit structured evidence assessment only; statutory applicability requires review")
