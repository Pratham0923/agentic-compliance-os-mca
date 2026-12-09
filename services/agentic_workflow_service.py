"""Composable Phase H workflow over the Phase G orchestrator."""

from __future__ import annotations

from dataclasses import replace
from copy import deepcopy

from agents.critic_agent import review_assessment
from agents.remediation_agent import generate_remediation
from agents.report_agent import generate_report
from core.decision_support_models import AgenticWorkflow, WorkflowAuditEvent
from core.orchestration_models import OrchestrationRequest
from services.human_approval_service import record_human_action, request_human_review
from services.orchestration_service import OrchestrationService


class AgenticWorkflowService:
    def __init__(self, orchestrator: OrchestrationService | None = None):
        self.orchestrator = orchestrator or OrchestrationService()

    @staticmethod
    def _event(events, event_type, **details):
        return tuple(events) + (WorkflowAuditEvent(len(events) + 1, event_type, None, "SYSTEM", details),)

    def assess(self, request: OrchestrationRequest) -> AgenticWorkflow:
        assessment = self.orchestrator.orchestrate(request)
        events = tuple(WorkflowAuditEvent(event.sequence, event.event_type, None, "ORCHESTRATOR", event.details)
                       for event in assessment.audit_trail)
        events = self._event(events, "CRITIC_STARTED",
                             machine_readiness=assessment.overall_readiness)
        critic = review_assessment(assessment)
        events = self._event(events, "CRITIC_COMPLETED", verdict=critic.verdict.value,
                             effective_readiness=critic.effective_readiness,
                             issue_count=len(critic.issues))
        remediation = generate_remediation(assessment, critic)
        events = self._event(events, "REMEDIATION_GENERATED",
                             action_count=len(remediation.actions),
                             blocking=remediation.has_blocking_actions)
        approval = request_human_review(assessment, critic, events)
        return AgenticWorkflow(assessment, critic, remediation, approval,
                               approval.audit_trail, company_summary=deepcopy(request.company_context))

    def record_human_action(self, workflow: AgenticWorkflow, **decision) -> AgenticWorkflow:
        if any(plan.module_id.startswith("EPFO_") for plan in workflow.assessment.execution_plan):
            from domains.epfo.privacy import redact
            decision = redact(decision)
        approval = record_human_action(workflow.approval_state, **decision)
        if approval is workflow.approval_state:
            return workflow
        return replace(workflow, approval_state=approval, audit_trail=approval.audit_trail, report=None)

    def generate_report(self, workflow: AgenticWorkflow, company_summary=None) -> AgenticWorkflow:
        events = self._event(workflow.audit_trail, "REPORT_GENERATED",
                             machine_readiness=workflow.assessment.overall_readiness,
                             human_state=workflow.approval_state.workflow_status.value)
        report = generate_report(
            company_summary or {}, workflow.assessment, workflow.critic_result,
            workflow.remediation_plan, workflow.approval_state, audit_trail=events)
        return replace(workflow, audit_trail=events, report=report,
                       approval_state=replace(workflow.approval_state, audit_trail=events))


def run_agentic_assessment(request: OrchestrationRequest):
    return AgenticWorkflowService().assess(request)
