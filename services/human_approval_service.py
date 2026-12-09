"""Auditable human workflow decisions kept separate from machine readiness."""

from __future__ import annotations

from datetime import datetime

from core.decision_support_models import (
    CriticResult, CriticVerdict, HumanApprovalState, HumanDecision, ReviewerAction,
    WorkflowAuditEvent, WorkflowStatus,
)
from core.orchestration_models import ConsolidatedAssessment


def request_human_review(assessment: ConsolidatedAssessment, critic: CriticResult,
                         audit_trail=()) -> HumanApprovalState:
    event = WorkflowAuditEvent(len(audit_trail) + 1, "HUMAN_REVIEW_REQUESTED", None, "SYSTEM", {
        "machine_readiness": assessment.overall_readiness,
        "critic_verdict": critic.verdict.value,
    })
    return HumanApprovalState(assessment, critic, WorkflowStatus.AWAITING_HUMAN_REVIEW,
                              (), tuple(audit_trail) + (event,))


def _resulting_state(action):
    return {
        ReviewerAction.APPROVE_REPORT: WorkflowStatus.APPROVED_FOR_REPORT,
        ReviewerAction.REQUEST_MORE_EVIDENCE: WorkflowStatus.REMEDIATION_REQUIRED,
        ReviewerAction.ESCALATE_LEGAL_REVIEW: WorkflowStatus.ESCALATED,
        ReviewerAction.REJECT_ASSESSMENT: WorkflowStatus.CLOSED,
        ReviewerAction.ACKNOWLEDGE_BLOCKER: WorkflowStatus.CLOSED,
    }[action]


def record_human_action(state: HumanApprovalState, *, action: ReviewerAction | str,
                        reviewer_id: str, recorded_at: datetime, reason: str,
                        affected_modules=(), requested_evidence=()) -> HumanApprovalState:
    if not isinstance(state, HumanApprovalState):
        raise TypeError("state must be a HumanApprovalState")
    action = ReviewerAction(action)
    if not reviewer_id or not reviewer_id.strip() or not reason or not reason.strip():
        raise ValueError("reviewer_id and reason are required")
    if not isinstance(recorded_at, datetime):
        raise TypeError("recorded_at must be an explicit datetime")
    if action is ReviewerAction.APPROVE_REPORT and not (
        state.machine_assessment.overall_readiness == "READY_FOR_FILING"
        and state.critic_result.verdict is CriticVerdict.VERIFIED
    ):
        raise ValueError("Only a critic-verified READY assessment may be approved for report")
    if action is ReviewerAction.ACKNOWLEDGE_BLOCKER and state.machine_assessment.overall_readiness != "NOT_READY_FOR_FILING":
        raise ValueError("ACKNOWLEDGE_BLOCKER requires a NOT_READY machine assessment")
    requested_evidence = tuple(requested_evidence)
    if action is ReviewerAction.REQUEST_MORE_EVIDENCE and not requested_evidence:
        raise ValueError("REQUEST_MORE_EVIDENCE requires requested_evidence")
    if state.decisions:
        last = state.decisions[-1]
        if (last.action == action and last.reviewer_id == reviewer_id.strip()
                and last.recorded_at == recorded_at and last.reason == reason.strip()
                and last.affected_modules == tuple(sorted(set(affected_modules)))
                and last.requested_evidence == tuple(sorted(set(requested_evidence)))):
            return state
    previous, resulting = state.workflow_status, _resulting_state(action)
    decision = HumanDecision(action, reviewer_id.strip(), recorded_at, reason.strip(),
                             tuple(sorted(set(affected_modules))), tuple(sorted(set(requested_evidence))),
                             previous, resulting, state.machine_assessment.overall_readiness)
    event = WorkflowAuditEvent(len(state.audit_trail) + 1, "HUMAN_ACTION_RECORDED",
                               recorded_at, reviewer_id.strip(), {
        "action": action.value, "reason": reason.strip(),
        "affected_modules": decision.affected_modules,
        "requested_evidence": decision.requested_evidence,
        "previous_state": previous.value, "resulting_state": resulting.value,
        "machine_readiness": state.machine_assessment.overall_readiness,
    })
    return HumanApprovalState(state.machine_assessment, state.critic_result, resulting,
                              state.decisions + (decision,), state.audit_trail + (event,))


class HumanApprovalService:
    request_review = staticmethod(request_human_review)
    record_action = staticmethod(record_human_action)
