"""Structured EPFO intake through existing ACOS request routes."""
import json
from pathlib import Path
from core.orchestration_models import OrchestrationRequest
from .context import EPFOAssessmentContext
from .privacy import redact


def build_request(payload, workspace, registry):
    entries = registry.for_domain("EPFO")
    if not entries:
        raise ValueError("EPFO is disabled; enable ACOS_ENABLE_EPFO and restart to assess")
    if payload.requested_compliances == []:
        raise ValueError("Select at least one EPFO module")
    selected = payload.requested_compliances or [m.canonical_id for m in entries]
    contexts = {}
    if payload.use_demo_data:
        case = json.loads((Path(__file__).parent / "sample_cases/compliant_case.json").read_text(encoding="utf-8"))
        values = {identifier: {"context": case["context"], "evidence": case["evidence"]} for identifier in selected}
    else:
        values = payload.module_contexts
    for identifier in selected:
        module = registry.get(identifier)
        if str(getattr(module.domain, "value", module.domain)) != "EPFO":
            raise ValueError("Only EPFO modules may be selected in an EPFO request")
    for identifier, value in values.items():
        module = registry.get(identifier)
        if str(getattr(module.domain, "value", module.domain)) != "EPFO":
            raise ValueError("Only EPFO module contexts are accepted")
        if module.compliance_id in contexts:
            raise ValueError("Duplicate EPFO module context")
        contexts[module.compliance_id] = EPFOAssessmentContext.from_mapping(value)
    # Uploaded PDFs are deliberately not represented as extracted EPFO evidence.
    return OrchestrationRequest(company_context=redact(workspace.company), module_contexts=contexts,
                                requested_compliances=selected, domain="EPFO")
