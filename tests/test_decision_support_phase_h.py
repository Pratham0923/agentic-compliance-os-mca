from dataclasses import replace
from datetime import datetime, timezone
import json

import pytest

from agents.critic_agent import review_assessment
from agents.remediation_agent import generate_remediation
from agents.report_agent import DISCLAIMER, generate_report, report_to_dict, report_to_json, report_to_markdown
from core.decision_support_models import (
    CriticVerdict, ReviewerAction, WorkflowStatus,
)
from core.models import ComplianceResult, Finding
from core.orchestration_models import (
    ApplicabilityStatus, ConsolidatedAssessment, EvidenceReference, ModuleExecutionError,
    ModuleExecutionPlan, ModuleExecutionResult, OrchestrationWarning, PlanAction,
)
from services.human_approval_service import record_human_action, request_human_review


NOW = datetime(2026, 9, 14, 10, 0, tzinfo=timezone.utc)


def finding(rule="TEST-001", status="PASS", severity="INFO", message="Supported result", **evidence):
    return Finding(rule, "TEST", rule, "TEST", status, severity, rule, message, evidence,
                   source={"layer": "DETERMINISTIC_PIPELINE"})


def assessment(*, overall="READY_FOR_FILING", module="TEST", readiness=None, findings=(),
               applicability=ApplicabilityStatus.REQUIRED, error=None, cross=(), metadata=None,
               evidence=()):
    action = PlanAction.SKIP if applicability is ApplicabilityStatus.NOT_REQUIRED else PlanAction.EXECUTE
    plan = ModuleExecutionPlan(module, module, applicability, "test applicability",
                               tuple(evidence), (), action)
    readiness = readiness or overall
    result = None if error else ComplianceResult(module, readiness, list(findings),
        len(findings), sum(x.status == "PASS" for x in findings),
        sum(x.status == "FAIL" for x in findings), sum(x.status == "REVIEW" for x in findings), 0,
        metadata={"mandatory_rules_complete": True, **(metadata or {})})
    execution = ModuleExecutionResult(module, plan, readiness, result, error)
    blocking = tuple(x for x in findings if x.status == "FAIL" and x.severity == "ERROR")
    reviews = tuple(x for x in findings if x.status == "REVIEW" or x.severity == "REVIEW")
    return ConsolidatedAssessment(overall, (plan,), (execution,), blocking, reviews,
                                  tuple(cross), tuple(cross), tuple(evidence), (), "fixture-fingerprint")


def test_critic_verifies_clean_supported_ready():
    result = review_assessment(assessment(findings=(finding(),)))
    assert result.verdict is CriticVerdict.VERIFIED
    assert result.effective_readiness == "READY_FOR_FILING" and result.issues == ()


def test_critic_blocks_hidden_fail_and_ready_aggregation_invariant():
    bad = finding("MGT7-ID-CIN-001", "FAIL", "ERROR", "Declared and extracted CIN differ")
    result = review_assessment(assessment(overall="READY_FOR_FILING", findings=(bad,)))
    assert result.verdict is CriticVerdict.BLOCKED
    assert result.effective_readiness == "NOT_READY_FOR_FILING"
    assert {x.code for x in result.issues} >= {"BLOCKING_FAIL_PRESENT", "OVERALL_READY_IGNORED_BLOCKER"}


def test_critic_retains_unresolved_review():
    review = finding("ADT1-APP-002", "REVIEW", "REVIEW", "Legal branch unresolved")
    result = review_assessment(assessment(overall="REVIEW_REQUIRED", findings=(review,)))
    assert result.verdict is CriticVerdict.REVIEW_REQUIRED
    assert result.effective_readiness == "REVIEW_REQUIRED"


def test_critic_required_execution_failure_blocks():
    error = ModuleExecutionError("RuntimeError", "synthetic failure")
    result = review_assessment(assessment(overall="REVIEW_REQUIRED", error=error))
    assert result.verdict is CriticVerdict.BLOCKED
    assert result.effective_readiness == "NOT_READY_FOR_FILING"


@pytest.mark.parametrize("code, expected", [
    ("CROSS_MODULE_COMPANY_IDENTITY_MISMATCH", "MATERIAL_IDENTITY_MISMATCH"),
    ("CROSS_MODULE_FINANCIAL_YEAR_MISMATCH", "FINANCIAL_YEAR_MISMATCH"),
    ("CROSS_MODULE_AGM_DATE_MISMATCH", "AGM_DATE_CONTRADICTION"),
])
def test_critic_flags_material_cross_module_conflicts(code, expected):
    warning = OrchestrationWarning(code, "conflict", "REVIEW", ("AOC4", "MGT7"), ("doc-a", "doc-b"))
    result = review_assessment(assessment(overall="REVIEW_REQUIRED", cross=(warning,)))
    assert result.verdict is CriticVerdict.REVIEW_REQUIRED
    assert expected in {x.code for x in result.issues}


def test_critic_flags_missing_expected_provenance():
    backed = finding("DOC-001", evidence_backed=True, requires_provenance=True)
    result = review_assessment(assessment(findings=(backed,)))
    assert result.verdict is CriticVerdict.REVIEW_REQUIRED
    assert "EXPECTED_PROVENANCE_MISSING" in {x.code for x in result.issues}


def test_identity_conflict_generates_reconciliation_remediation():
    warning = OrchestrationWarning("CROSS_MODULE_COMPANY_IDENTITY_MISMATCH", "conflict", "REVIEW",
                                   ("AOC4", "MGT7"), ("doc-a", "doc-b"))
    source = assessment(overall="REVIEW_REQUIRED", cross=(warning,))
    critic = review_assessment(source)
    plan = generate_remediation(source, critic)
    assert critic.verdict is CriticVerdict.REVIEW_REQUIRED
    assert any("company identity" in action.required_action.lower() for action in plan.actions)


def test_critic_flags_ready_with_missing_mandatory_evidence():
    result = review_assessment(assessment(findings=(finding(),),
        metadata={"missing_required_evidence": ["AUDITOR_CONSENT"]}))
    assert result.verdict is CriticVerdict.BLOCKED


def test_critic_never_upgrades_and_is_deterministic():
    source = assessment(overall="NOT_READY_FOR_FILING", readiness="NOT_READY_FOR_FILING")
    first, second = review_assessment(source), review_assessment(source)
    assert first == second and first.effective_readiness == "NOT_READY_FOR_FILING"


@pytest.mark.parametrize("rule,message,fragment", [
    ("AOC4-DOC-FINANCIAL", "Mandatory attachment not supplied", "source document"),
    ("MGT7-ID-CIN", "Company identity mismatch", "company identity"),
    ("AOC4-DEADLINE", "Statutory due date failed", "controlling date"),
    ("ADT1-LEGAL-GATE", "Legal branch unresolved", "qualified Company Secretary"),
    ("DOC-OCR", "Extraction confidence uncertain", "page-level provenance"),
])
def test_remediation_categories(rule, message, fragment):
    item = finding(rule, "REVIEW", "REVIEW", message)
    source = assessment(overall="REVIEW_REQUIRED", findings=(item,))
    plan = generate_remediation(source, review_assessment(source))
    assert plan.actions and fragment.lower() in plan.actions[0].required_action.lower()


def test_remediation_execution_error_is_critical_and_blocking():
    source = assessment(overall="REVIEW_REQUIRED",
                        error=ModuleExecutionError("RuntimeError", "boom"))
    plan = generate_remediation(source, review_assessment(source))
    assert plan.actions[0].priority.value == "CRITICAL" and plan.has_blocking_actions


def test_remediation_stable_priority_order_and_clean_case_has_none():
    critical = finding("MGT-ID", "FAIL", "ERROR", "CIN identity mismatch")
    review = finding("ADT-LEGAL", "REVIEW", "REVIEW", "Legal gate unresolved")
    a = assessment(overall="NOT_READY_FOR_FILING", findings=(review, critical))
    first = generate_remediation(a, review_assessment(a))
    assert first == generate_remediation(a, review_assessment(a))
    assert [x.priority.value for x in first.actions] == sorted(
        [x.priority.value for x in first.actions], key={"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}.get)
    clean = assessment(findings=(finding(),))
    assert generate_remediation(clean, review_assessment(clean)).actions == ()


def approval_state(source=None):
    source = source or assessment(findings=(finding(),))
    return request_human_review(source, review_assessment(source))


def test_human_approves_only_clean_ready_report_and_machine_readiness_is_preserved():
    state = approval_state()
    updated = record_human_action(state, action=ReviewerAction.APPROVE_REPORT,
        reviewer_id="reviewer-1", recorded_at=NOW, reason="Reviewed deterministic result")
    assert updated.workflow_status is WorkflowStatus.APPROVED_FOR_REPORT
    assert updated.machine_assessment == state.machine_assessment
    assert updated.decisions[-1].machine_readiness == "READY_FOR_FILING"


def test_human_can_request_evidence_escalate_or_reject():
    state = approval_state()
    requested = record_human_action(state, action="REQUEST_MORE_EVIDENCE", reviewer_id="r",
        recorded_at=NOW, reason="Need source", requested_evidence=("AGM minutes",))
    escalated = record_human_action(state, action="ESCALATE_LEGAL_REVIEW", reviewer_id="r",
        recorded_at=NOW, reason="Legal branch", affected_modules=("ADT1",))
    rejected = record_human_action(state, action="REJECT_ASSESSMENT", reviewer_id="r",
        recorded_at=NOW, reason="Incorrect case input")
    assert requested.workflow_status is WorkflowStatus.REMEDIATION_REQUIRED
    assert escalated.workflow_status is WorkflowStatus.ESCALATED
    assert rejected.workflow_status is WorkflowStatus.CLOSED


def test_human_acknowledges_blocker_and_audit_is_recorded_without_mutation():
    blocked = finding("MGT-ID", "FAIL", "ERROR", "CIN mismatch")
    source = assessment(overall="NOT_READY_FOR_FILING", findings=(blocked,))
    state = approval_state(source)
    updated = record_human_action(state, action="ACKNOWLEDGE_BLOCKER", reviewer_id="cs-1",
        recorded_at=NOW, reason="Will correct annual return", affected_modules=("MGT7",))
    assert updated.workflow_status is WorkflowStatus.CLOSED
    assert updated.machine_assessment.overall_readiness == "NOT_READY_FOR_FILING"
    assert updated.audit_trail[-1].event_type == "HUMAN_ACTION_RECORDED"
    assert source.blocking_findings == (blocked,)


def test_invalid_human_approval_cannot_override_review():
    item = finding("ADT-LEGAL", "REVIEW", "REVIEW", "Legal gate unresolved")
    state = approval_state(assessment(overall="REVIEW_REQUIRED", findings=(item,)))
    with pytest.raises(ValueError, match="critic-verified READY"):
        record_human_action(state, action="APPROVE_REPORT", reviewer_id="r",
                            recorded_at=NOW, reason="Override")


def test_report_contains_separated_sections_and_serializes_deterministically():
    ref = EvidenceReference("doc-1", "MGT7", "REQUEST", "annual-return.pdf", "abc", {"page": 1})
    source = assessment(findings=(finding(),), evidence=(ref,))
    critic = review_assessment(source)
    remediation = generate_remediation(source, critic)
    approval = record_human_action(request_human_review(source, critic), action="APPROVE_REPORT",
        reviewer_id="reviewer-1", recorded_at=NOW, reason="Reviewed")
    report = generate_report({"name": "Synthetic Company", "cin": "U000"}, source,
                             critic, remediation, approval)
    data = report_to_dict(report)
    assert {"company_summary", "scope_assessed", "module_results", "overall_readiness",
            "blocking_findings", "review_findings", "evidence_summary", "cross_module_issues",
            "critic_result", "remediation_plan", "human_decision", "audit_trail",
            "limitations_disclaimer"} <= data.keys()
    assert data["evidence_summary"][0]["document_id"] == "doc-1"
    assert "does not submit MCA forms" in data["limitations_disclaimer"]
    assert report_to_json(report) == report_to_json(report)
    assert json.loads(report_to_json(report))["report_id"] == report.report_id
    assert "## Critic Result" in report_to_markdown(report)
