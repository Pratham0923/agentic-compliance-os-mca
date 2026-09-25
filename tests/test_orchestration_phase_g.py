from dataclasses import dataclass, field, replace

import pytest

from core.models import ComplianceResult, DocumentRecord, Finding
from core.orchestration_models import (
    ApplicabilityStatus, ModuleExecutionPlan, ModuleExecutionResult,
    OrchestrationRequest, PlanAction,
)
from domains.mca.registry import DEFAULT_REGISTRY
from services.compliance_registry import (
    ComplianceModule, ComplianceRegistry, DuplicateComplianceError, UnknownComplianceError,
)
from services.consolidated_assessment import consolidate
from services.orchestration_service import OrchestrationService


@dataclass
class StubContext:
    applicability: ApplicabilityStatus = ApplicabilityStatus.REQUIRED
    documents: list = field(default_factory=list)


def result(module, readiness="READY_FOR_FILING", status="PASS"):
    severity = "ERROR" if status == "FAIL" else "REVIEW" if status == "REVIEW" else "INFO"
    finding = Finding(f"{module}-1", module, f"{module}-1", "TEST", status, severity,
                      "Synthetic", "Synthetic orchestration fixture")
    return ComplianceResult(module, readiness, [finding], 1,
                            int(status == "PASS"), int(status == "FAIL"), int(status == "REVIEW"), 0)


def module(module_id, *, evidence=("FINANCIAL_STATEMENTS",), crash=False):
    def applicability(context, **_):
        if context is None:
            return ApplicabilityStatus.UNRESOLVED, "context missing"
        return context.applicability, f"fixture {context.applicability.value.lower()}"

    def pipeline(context, **_):
        if crash:
            raise RuntimeError("synthetic isolated failure")
        readiness = getattr(context, "readiness", "READY_FOR_FILING")
        status = {"NOT_READY_FOR_FILING": "FAIL", "REVIEW_REQUIRED": "REVIEW"}.get(readiness, "PASS")
        return result(module_id, readiness, status)

    return ComplianceModule(module_id, module_id, pipeline, applicability, (module_id,), tuple(evidence))


def registry(*modules):
    return ComplianceRegistry(modules)


def test_default_registry_has_six_pipeline_modules_and_mgt7a_branch():
    assert set(DEFAULT_REGISTRY.supported_ids) == {"AOC4", "MGT7", "ADT1", "AGM", "MOA", "AOA"}
    assert DEFAULT_REGISTRY.get("MGT-7A") is DEFAULT_REGISTRY.get("MGT7")


def test_registry_rejects_duplicate_registration_and_alias_collision():
    r = registry(module("A"))
    with pytest.raises(DuplicateComplianceError):
        r.register(module("A"))
    with pytest.raises(DuplicateComplianceError):
        r.register(replace(module("B"), aliases=("A",)))


def test_registry_unknown_is_a_safe_domain_error():
    with pytest.raises(UnknownComplianceError, match="Unsupported compliance"):
        DEFAULT_REGISTRY.get("UNKNOWN")


def test_registry_resolves_exact_existing_pipeline_and_stable_metadata():
    entry = DEFAULT_REGISTRY.get("AOC-4")
    assert DEFAULT_REGISTRY.resolve_pipeline("AOC4") is entry.pipeline
    assert entry == DEFAULT_REGISTRY.get("AOC4")
    assert entry.display_name == "AOC-4" and "FINANCIAL_STATEMENTS" in entry.accepted_evidence_types


def test_explicit_single_and_multiple_module_runs():
    r = registry(module("A"), module("B"))
    service = OrchestrationService(r)
    one = service.orchestrate(OrchestrationRequest(module_contexts={"A": StubContext()}, requested_compliances=["A"]))
    many = service.orchestrate(OrchestrationRequest(module_contexts={"A": StubContext(), "B": StubContext()},
                                                     requested_compliances=["A", "B"]))
    assert [x.module_id for x in one.module_results] == ["A"]
    assert [x.module_id for x in many.module_results] == ["A", "B"]


def test_automatic_scope_considers_every_registered_module_conservatively():
    r = registry(module("A"), module("B"))
    assessment = OrchestrationService(r).orchestrate(
        OrchestrationRequest(module_contexts={"A": StubContext()}))
    assert {p.module_id for p in assessment.execution_plan} == {"A", "B"}
    assert next(p for p in assessment.execution_plan if p.module_id == "B").action is PlanAction.REVIEW
    assert assessment.overall_readiness == "REVIEW_REQUIRED"


def test_six_supported_required_modules_can_consolidate_ready():
    ids = ("AOC4", "MGT7", "ADT1", "AGM", "MOA", "AOA")
    assessment = OrchestrationService(registry(*(module(item) for item in ids))).orchestrate(
        OrchestrationRequest(module_contexts={item: StubContext() for item in ids}))
    assert all(item.readiness == "READY_FOR_FILING" for item in assessment.module_results)
    assert assessment.overall_readiness == "READY_FOR_FILING"


def test_not_required_skips_and_does_not_block_ready_modules():
    r = registry(module("A"), module("B"))
    assessment = OrchestrationService(r).orchestrate(OrchestrationRequest(
        module_contexts={"A": StubContext(), "B": StubContext(ApplicabilityStatus.NOT_REQUIRED)},
        requested_compliances=["A", "B"]))
    skipped = next(x for x in assessment.module_results if x.module_id == "B")
    assert skipped.plan.action is PlanAction.SKIP and skipped.readiness == "NOT_REQUIRED"
    assert assessment.overall_readiness == "READY_FOR_FILING"


def test_unresolved_applicability_and_missing_context_remain_review():
    r = registry(module("A"))
    assessment = OrchestrationService(r).orchestrate(
        OrchestrationRequest(module_contexts={}, requested_compliances=["A"]))
    assert assessment.execution_plan[0].missing_required_context == ("module_contexts.A",)
    assert assessment.module_results[0].compliance_result is None
    assert assessment.overall_readiness == "REVIEW_REQUIRED"


def test_module_failure_is_isolated_and_never_ready():
    r = registry(module("A", crash=True), module("B"))
    assessment = OrchestrationService(r).orchestrate(OrchestrationRequest(
        module_contexts={"A": StubContext(), "B": StubContext()}, requested_compliances=["A", "B"]))
    assert assessment.module_results[0].execution_error.error_type == "RuntimeError"
    assert assessment.module_results[1].readiness == "READY_FOR_FILING"
    assert assessment.overall_readiness == "REVIEW_REQUIRED"
    assert "MODULE_EXECUTION_ERROR" in [event.event_type for event in assessment.audit_trail]


def test_evidence_routes_by_type_and_shared_document_is_not_consumed():
    doc = DocumentRecord("fs", "FINANCIAL_STATEMENTS", file_name="synthetic.pdf")
    request = OrchestrationRequest(module_contexts={"A": StubContext(), "B": StubContext()},
        documents=[doc], requested_compliances=["A", "B"])
    assessment = OrchestrationService(registry(module("A"), module("B"))).orchestrate(request)
    assert [p.evidence_routed[0].document_id for p in assessment.execution_plan] == ["fs", "fs"]
    assert request.documents == [doc]


def test_irrelevant_evidence_is_not_routed_and_missing_evidence_reaches_pipeline():
    seen = []
    m = module("A", evidence=("A_ONLY",))
    original = m.pipeline
    def pipeline(context):
        seen.extend(context.documents)
        return original(context)
    r = registry(replace(m, pipeline=pipeline))
    assessment = OrchestrationService(r).orchestrate(OrchestrationRequest(
        module_contexts={"A": StubContext()},
        documents=[DocumentRecord("other", "OTHER")], requested_compliances=["A"]))
    assert assessment.execution_plan[0].evidence_routed == () and seen == []


def test_repeated_execution_is_equal_and_does_not_mutate_input():
    context = StubContext(documents=[DocumentRecord("fs", "FINANCIAL_STATEMENTS")])
    request = OrchestrationRequest(module_contexts={"A": context}, requested_compliances=["A"])
    service = OrchestrationService(registry(module("A")))
    assert service.orchestrate(request) == service.orchestrate(request)
    assert len(context.documents) == 1


def execution(module_id, applicability, readiness=None, status="PASS", error=False):
    action = PlanAction.SKIP if applicability is ApplicabilityStatus.NOT_REQUIRED else PlanAction.EXECUTE
    plan = ModuleExecutionPlan(module_id, module_id, applicability, "fixture", action=action)
    err = __import__("core.orchestration_models", fromlist=["ModuleExecutionError"]).ModuleExecutionError(
        "RuntimeError", "boom") if error else None
    compliance = result(module_id, readiness, status) if readiness else None
    return ModuleExecutionResult(module_id, plan, readiness or "REVIEW_REQUIRED", compliance, err)


@pytest.mark.parametrize("executions, expected", [
    ([execution("A", ApplicabilityStatus.REQUIRED, "READY_FOR_FILING")], "READY_FOR_FILING"),
    ([execution("A", ApplicabilityStatus.REQUIRED, "NOT_READY_FOR_FILING", "FAIL")], "NOT_READY_FOR_FILING"),
    ([execution("A", ApplicabilityStatus.REQUIRED, "REVIEW_REQUIRED", "REVIEW")], "REVIEW_REQUIRED"),
    ([execution("A", ApplicabilityStatus.REQUIRED, "READY_FOR_FILING"),
      execution("B", ApplicabilityStatus.NOT_REQUIRED)], "READY_FOR_FILING"),
    ([execution("A", ApplicabilityStatus.UNRESOLVED)], "REVIEW_REQUIRED"),
    ([execution("A", ApplicabilityStatus.REQUIRED, error=True)], "REVIEW_REQUIRED"),
])
def test_consolidated_readiness_precedence(executions, expected):
    assert consolidate(executions)[0] == expected


def test_existing_aoc4_pipeline_runs_end_to_end_ready_and_missing_evidence_not_ready():
    from tests.aoc4_fixtures import valid_context
    ready = valid_context()
    failed = valid_context(); failed.documents = failed.documents[1:]
    service = OrchestrationService()
    good = service.orchestrate(OrchestrationRequest(module_contexts={"AOC4": ready},
                                                     requested_compliances=["AOC4"]))
    bad = service.orchestrate(OrchestrationRequest(module_contexts={"AOC4": failed},
                                                    requested_compliances=["AOC4"]))
    assert good.overall_readiness == "READY_FOR_FILING"
    assert bad.overall_readiness == "NOT_READY_FOR_FILING"


def test_existing_adt1_unresolved_branch_is_review(tmp_path):
    from tests.adt1_pipeline_fixtures import ready_case
    context, _, _, _ = ready_case(tmp_path)
    assessment = OrchestrationService().orchestrate(OrchestrationRequest(
        module_contexts={"ADT1": context}, requested_compliances=["ADT1"]))
    assert assessment.execution_plan[0].applicability_status is ApplicabilityStatus.UNRESOLVED
    assert assessment.overall_readiness == "REVIEW_REQUIRED"


def test_existing_uuid_using_moa_pipeline_is_deterministic_at_orchestration_boundary():
    from tests.moa_fixtures import valid_private
    request = OrchestrationRequest(module_contexts={"MOA": valid_private()},
                                   requested_compliances=["MOA"])
    service = OrchestrationService()
    assert service.orchestrate(request) == service.orchestrate(request)


def test_cross_module_identity_and_financial_period_conflicts_are_review_findings():
    from tests.aoc4_fixtures import valid_context
    from tests.mgt7_fixtures import ready_context
    aoc, mgt = valid_context(), ready_context()
    mgt.declared.company.cin = "U00000ZZ2020PLC000000"
    assessment = OrchestrationService().orchestrate(OrchestrationRequest(
        module_contexts={"AOC4": aoc, "MGT7": mgt}, requested_compliances=["AOC4", "MGT7"]))
    codes = {warning.code for warning in assessment.cross_module_findings}
    assert "CROSS_MODULE_COMPANY_IDENTITY_MISMATCH" in codes
    assert assessment.overall_readiness in {"REVIEW_REQUIRED", "NOT_READY_FOR_FILING"}


def test_all_six_existing_pipelines_execute_or_review_safely_end_to_end(tmp_path):
    from scripts.run_orchestration_demo import build_demo_request
    assessment = OrchestrationService().orchestrate(build_demo_request(tmp_path))
    assert [item.module_id for item in assessment.module_results] == [
        "AGM", "AOC4", "MGT7", "ADT1", "MOA", "AOA"]
    assert {item.module_id for item in assessment.module_results if item.compliance_result} == {
        "AGM", "AOC4", "MGT7", "MOA", "AOA"}
    assert next(item for item in assessment.module_results if item.module_id == "ADT1").plan.action is PlanAction.REVIEW
    assert assessment.overall_readiness == "NOT_READY_FOR_FILING"
    assert all(item.execution_error is None for item in assessment.module_results)
