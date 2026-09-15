from dataclasses import dataclass
from datetime import datetime, timezone

from core.decision_support_models import CriticVerdict, ReviewerAction, WorkflowStatus
from core.models import ComplianceResult, Finding
from core.orchestration_models import ApplicabilityStatus, OrchestrationRequest
from services.agentic_workflow_service import AgenticWorkflowService
from services.compliance_registry import ComplianceModule, ComplianceRegistry
from services.orchestration_service import OrchestrationService


NOW = datetime(2026, 9, 14, 12, 0, tzinfo=timezone.utc)


@dataclass
class Context:
    readiness: str = "READY_FOR_FILING"
    issue: str = ""
    documents: tuple = ()


def registry():
    def applicability(context, **_):
        return ApplicabilityStatus.REQUIRED, "synthetic supported scope"

    def pipeline(context):
        findings = []
        if context.readiness == "NOT_READY_FOR_FILING":
            findings.append(Finding("MGT-CIN", "MGT7", "MGT7-ID-CIN-001", "TEST",
                "FAIL", "ERROR", "Identity mismatch", context.issue or "Declared and extracted CIN differ."))
        elif context.readiness == "REVIEW_REQUIRED":
            findings.append(Finding("ADT-LEGAL", "ADT1", "ADT1-APP-002", "TEST",
                "REVIEW", "REVIEW", "Legal review", context.issue or "Legal branch unresolved."))
        return ComplianceResult("TEST", context.readiness, findings, len(findings), 0,
            sum(x.status == "FAIL" for x in findings), sum(x.status == "REVIEW" for x in findings), 0,
            {"mandatory_rules_complete": True})

    return ComplianceRegistry((ComplianceModule("TEST", "Test", pipeline, applicability,
                                                  ("TEST",), ()),))


def service():
    return AgenticWorkflowService(OrchestrationService(registry()))


def request(readiness):
    return OrchestrationRequest(company_context={"name": "Synthetic Company"},
        module_contexts={"TEST": Context(readiness)}, requested_compliances=["TEST"])


def test_ready_end_to_end_verified_approved_and_reported():
    workflow_service = service()
    workflow = workflow_service.assess(request("READY_FOR_FILING"))
    assert workflow.critic_result.verdict is CriticVerdict.VERIFIED
    assert not workflow.remediation_plan.has_blocking_actions
    assert workflow.approval_state.workflow_status is WorkflowStatus.AWAITING_HUMAN_REVIEW
    workflow = workflow_service.record_human_action(workflow, action=ReviewerAction.APPROVE_REPORT,
        reviewer_id="reviewer", recorded_at=NOW, reason="Clean deterministic assessment")
    workflow = workflow_service.generate_report(workflow, {"name": "Synthetic Company"})
    assert workflow.report.overall_readiness == "READY_FOR_FILING"
    assert workflow.report.human_decision["action"] == "APPROVE_REPORT"
    assert workflow.audit_trail[-1].event_type == "REPORT_GENERATED"


def test_not_ready_end_to_end_blocked_acknowledged_and_preserved():
    workflow_service = service()
    workflow = workflow_service.assess(request("NOT_READY_FOR_FILING"))
    assert workflow.critic_result.verdict is CriticVerdict.BLOCKED
    assert workflow.remediation_plan.has_blocking_actions
    workflow = workflow_service.record_human_action(workflow, action="ACKNOWLEDGE_BLOCKER",
        reviewer_id="reviewer", recorded_at=NOW, reason="Correction required")
    workflow = workflow_service.generate_report(workflow, {"name": "Synthetic Company"})
    assert workflow.report.overall_readiness == "NOT_READY_FOR_FILING"
    assert workflow.report.human_decision["action"] == "ACKNOWLEDGE_BLOCKER"


def test_review_end_to_end_escalates_legal_review_and_preserves_readiness():
    workflow_service = service()
    workflow = workflow_service.assess(request("REVIEW_REQUIRED"))
    assert workflow.critic_result.verdict is CriticVerdict.REVIEW_REQUIRED
    assert any("Company Secretary" in action.human_role for action in workflow.remediation_plan.actions)
    workflow = workflow_service.record_human_action(workflow, action="ESCALATE_LEGAL_REVIEW",
        reviewer_id="reviewer", recorded_at=NOW, reason="Professional review required",
        affected_modules=("ADT1",))
    workflow = workflow_service.generate_report(workflow, {"name": "Synthetic Company"})
    assert workflow.report.overall_readiness == "REVIEW_REQUIRED"
    assert workflow.approval_state.workflow_status is WorkflowStatus.ESCALATED


def test_workflow_audit_contains_every_phase_h_event_without_document_text():
    workflow = service().assess(request("NOT_READY_FOR_FILING"))
    kinds = [event.event_type for event in workflow.audit_trail]
    assert {"CRITIC_STARTED", "CRITIC_COMPLETED", "REMEDIATION_GENERATED",
            "HUMAN_REVIEW_REQUESTED"} <= set(kinds)
    assert "Declared and extracted CIN differ" not in repr(workflow.audit_trail)


def test_existing_six_pipeline_assessment_flows_through_critic_and_remediation(tmp_path):
    from scripts.run_orchestration_demo import build_demo_request
    workflow = AgenticWorkflowService().assess(build_demo_request(tmp_path))
    assert workflow.assessment.overall_readiness == "NOT_READY_FOR_FILING"
    assert workflow.critic_result.verdict is CriticVerdict.BLOCKED
    assert workflow.remediation_plan.actions
    assert workflow.approval_state.workflow_status is WorkflowStatus.AWAITING_HUMAN_REVIEW
