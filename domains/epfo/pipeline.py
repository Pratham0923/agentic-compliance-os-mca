"""ACOS pipeline adapter; the shared orchestrator remains the execution authority."""
from .context import EPFOAssessmentContext
from .result_adapter import adapt_result


def run_pipeline(context: EPFOAssessmentContext, *, compliance_id):
    from .registry import get_assessor
    if not isinstance(context, EPFOAssessmentContext):
        raise ValueError("Structured EPFO context required")
    return adapt_result(get_assessor(compliance_id)(context.context, context.evidence))
