from core.models import DocumentRecord
from core.orchestration_models import ApplicabilityStatus, OrchestrationRequest
from services.orchestration_service import OrchestrationService


def test_platform_registry_keeps_mca_and_gst_separate():
    service = OrchestrationService()

    assert {item.compliance_id for item in service.registry.for_domain("MCA")} == {
        "ADT1", "AGM", "AOA", "AOC4", "MGT7", "MOA",
    }
    assert {item.compliance_id for item in service.registry.for_domain("GST")} == {
        "REGISTRATION", "GSTR1", "GSTR3B", "GSTR2B_RECON", "GSTR1_3B_RECON",
    }


def test_shared_planner_routes_gst_evidence_without_running_mca_rules():
    service = OrchestrationService()
    request = OrchestrationRequest(
        domain="GST",
        requested_compliances=["GST.GSTR1"],
        documents=[DocumentRecord("gst-doc", document_role="gst_gstr1_filing")],
    )

    context = service.validate_request(request)
    plan = service.build_execution_plan(context)[0]

    assert plan.module_id == "GSTR1"
    assert plan.applicability_status is ApplicabilityStatus.UNRESOLVED
    assert tuple(ref.document_type for ref in plan.evidence_routed) == ("GSTR1_RETURN",)
    assert not any(item.startswith("MCA.") for item in context.requested_aliases.values())
