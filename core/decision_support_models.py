"""Typed contracts for deterministic Phase H decision support."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Mapping

from core.orchestration_models import ConsolidatedAssessment


class CriticVerdict(str, Enum):
    VERIFIED = "VERIFIED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    BLOCKED = "BLOCKED"


class IssueSeverity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


@dataclass(frozen=True)
class CriticIssue:
    issue_id: str
    code: str
    message: str
    severity: IssueSeverity
    recommended_action: str
    affected_modules: tuple[str, ...] = ()
    evidence_refs: tuple[str, ...] = ()
    source_rule_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class CriticResult:
    verdict: CriticVerdict
    original_readiness: str
    effective_readiness: str
    issues: tuple[CriticIssue, ...] = ()
    severity: IssueSeverity | None = None
    recommended_action: str = "No critic action required."
    affected_modules: tuple[str, ...] = ()
    evidence_refs: tuple[str, ...] = ()
    assessment_fingerprint: str = ""


class RemediationPriority(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


@dataclass(frozen=True)
class RemediationAction:
    action_id: str
    module: str
    priority: RemediationPriority
    issue: str
    required_action: str
    evidence_needed: tuple[str, ...] = ()
    human_role: str = "Compliance reviewer"
    blocking: bool = False
    source_rule_ids: tuple[str, ...] = ()
    evidence_refs: tuple[str, ...] = ()


@dataclass(frozen=True)
class RemediationPlan:
    actions: tuple[RemediationAction, ...] = ()
    has_blocking_actions: bool = False
    assessment_fingerprint: str = ""


class ReviewerAction(str, Enum):
    APPROVE_REPORT = "APPROVE_REPORT"
    REQUEST_MORE_EVIDENCE = "REQUEST_MORE_EVIDENCE"
    ESCALATE_LEGAL_REVIEW = "ESCALATE_LEGAL_REVIEW"
    REJECT_ASSESSMENT = "REJECT_ASSESSMENT"
    ACKNOWLEDGE_BLOCKER = "ACKNOWLEDGE_BLOCKER"


class WorkflowStatus(str, Enum):
    ASSESSED = "ASSESSED"
    CRITIC_REVIEWED = "CRITIC_REVIEWED"
    REMEDIATION_REQUIRED = "REMEDIATION_REQUIRED"
    AWAITING_HUMAN_REVIEW = "AWAITING_HUMAN_REVIEW"
    APPROVED_FOR_REPORT = "APPROVED_FOR_REPORT"
    ESCALATED = "ESCALATED"
    CLOSED = "CLOSED"


@dataclass(frozen=True)
class WorkflowAuditEvent:
    sequence: int
    event_type: str
    timestamp: datetime | None = None
    actor: str = "SYSTEM"
    details: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class HumanDecision:
    action: ReviewerAction
    reviewer_id: str
    recorded_at: datetime
    reason: str
    affected_modules: tuple[str, ...] = ()
    requested_evidence: tuple[str, ...] = ()
    previous_state: WorkflowStatus = WorkflowStatus.AWAITING_HUMAN_REVIEW
    resulting_state: WorkflowStatus = WorkflowStatus.AWAITING_HUMAN_REVIEW
    machine_readiness: str = ""


@dataclass(frozen=True)
class HumanApprovalState:
    machine_assessment: ConsolidatedAssessment
    critic_result: CriticResult
    workflow_status: WorkflowStatus
    decisions: tuple[HumanDecision, ...] = ()
    audit_trail: tuple[WorkflowAuditEvent, ...] = ()


@dataclass(frozen=True)
class AgenticReport:
    report_id: str
    company_summary: Mapping[str, Any]
    scope_assessed: tuple[str, ...]
    module_results: tuple[Mapping[str, Any], ...]
    overall_readiness: str
    blocking_findings: tuple[Mapping[str, Any], ...]
    review_findings: tuple[Mapping[str, Any], ...]
    evidence_summary: tuple[Mapping[str, Any], ...]
    cross_module_issues: tuple[Mapping[str, Any], ...]
    critic_result: Mapping[str, Any]
    remediation_plan: tuple[Mapping[str, Any], ...]
    human_decision: Mapping[str, Any] | None
    audit_trail: tuple[Mapping[str, Any], ...]
    limitations_disclaimer: str


@dataclass(frozen=True)
class AgenticWorkflow:
    assessment: ConsolidatedAssessment
    critic_result: CriticResult
    remediation_plan: RemediationPlan
    approval_state: HumanApprovalState
    audit_trail: tuple[WorkflowAuditEvent, ...]
    report: AgenticReport | None = None
    company_summary: Mapping[str, Any] | None = None
    outdated_document_ids: tuple[str, ...] = ()
