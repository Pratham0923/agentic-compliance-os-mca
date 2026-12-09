"""Structured deterministic report generation; no free-form legal rewriting."""

from __future__ import annotations

from dataclasses import fields, is_dataclass
from datetime import date, datetime
from enum import Enum
from hashlib import sha256
import json
from typing import Mapping

from core.decision_support_models import (
    AgenticReport, CriticResult, HumanApprovalState, RemediationPlan, WorkflowAuditEvent,
)
from core.orchestration_models import ConsolidatedAssessment


DISCLAIMER = (
    "This prototype supports pre-filing assessment only. It does not submit MCA forms "
    "or other government filings or payments, does not execute DSC, and does not replace "
    "CA, CS, or legal professional judgment."
)


def _plain(value):
    if is_dataclass(value):
        return {f.name: _plain(getattr(value, f.name)) for f in fields(value)}
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in sorted(value.items(), key=lambda pair: str(pair[0]))}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _finding(finding):
    return {
        "finding_id": finding.finding_id, "module": finding.compliance,
        "rule_id": finding.rule_id, "status": finding.status,
        "severity": finding.severity, "message": finding.message,
        "evidence": _plain(finding.evidence), "source": _plain(finding.source),
    }


def generate_report(company_summary, assessment: ConsolidatedAssessment, critic: CriticResult,
                    remediation: RemediationPlan, approval: HumanApprovalState, *, audit_trail=()) -> AgenticReport:
    if approval.machine_assessment != assessment:
        raise ValueError("Human approval state does not belong to this machine assessment")
    events = tuple(audit_trail) or approval.audit_trail
    if not events or events[-1].event_type != "REPORT_GENERATED":
        events += (WorkflowAuditEvent(len(events) + 1, "REPORT_GENERATED", None, "REPORT_AGENT", {
            "machine_readiness": assessment.overall_readiness,
            "human_state": approval.workflow_status.value,
        }),)
    modules = tuple({
        "module": item.module_id, "applicability": item.plan.applicability_status.value,
        "execution_action": item.plan.action.value, "readiness": item.readiness,
        "execution_error": _plain(item.execution_error),
        "finding_count": len(item.compliance_result.findings) if item.compliance_result else 0,
    } for item in assessment.module_results)
    evidence = tuple({
        "document_id": ref.document_id, "document_type": ref.document_type,
        "source": ref.source, "file_name": ref.file_name, "sha256": ref.sha256,
        "provenance": _plain(ref.provenance),
    } for ref in assessment.evidence_references)
    payload = {
        "company_summary": _plain(company_summary),
        "scope_assessed": tuple(plan.module_id for plan in assessment.execution_plan),
        "module_results": modules,
        "overall_readiness": assessment.overall_readiness,
        "blocking_findings": tuple(_finding(item) for item in assessment.blocking_findings),
        "review_findings": tuple(_finding(item) for item in assessment.review_findings),
        "evidence_summary": evidence,
        "cross_module_issues": tuple(_plain(item) for item in assessment.cross_module_findings),
        "critic_result": _plain(critic),
        "remediation_plan": tuple(_plain(item) for item in remediation.actions),
        "human_decision": _plain(approval.decisions[-1]) if approval.decisions else None,
        "audit_trail": tuple(_plain(item) for item in events),
        "limitations_disclaimer": DISCLAIMER,
    }
    if any(plan.module_id.startswith("EPFO_") for plan in assessment.execution_plan):
        from domains.epfo.privacy import redact
        from domains.epfo.assessment_guard import LIMITATION
        payload = redact(payload)
        payload["limitations_disclaimer"] = LIMITATION + " No filing or payment is performed."
    digest = sha256(json.dumps(_plain(payload), sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return AgenticReport(digest, **payload)


def report_to_dict(report: AgenticReport):
    return _plain(report)


def report_to_json(report: AgenticReport, *, indent=2):
    return json.dumps(report_to_dict(report), sort_keys=True, indent=indent)


def report_to_markdown(report: AgenticReport):
    lines = ["# Agentic Compliance Assessment", "", "## Company Summary", ""]
    lines.extend(f"- {key}: {value}" for key, value in report.company_summary.items())
    lines.extend(["", "## Scope Assessed", "", ", ".join(report.scope_assessed) or "None",
                  "", "## Module Results", ""])
    lines.extend(f"- {item['module']}: {item['applicability']} / {item['readiness']}"
                 for item in report.module_results)
    lines.extend(["", "## Overall Readiness", "", report.overall_readiness,
                  "", "## Blocking Findings", ""])
    lines.extend(f"- {item['module']} / {item['rule_id']}: {item['message']}"
                 for item in report.blocking_findings)
    if not report.blocking_findings:
        lines.append("- None")
    lines.extend(["", "## Review Findings", ""])
    lines.extend(f"- {item['module']} / {item['rule_id']}: {item['message']}"
                 for item in report.review_findings)
    if not report.review_findings:
        lines.append("- None")
    lines.extend(["", "## Evidence Summary", ""])
    lines.extend(f"- {item['document_id']}: {item['document_type']} ({item['source']})"
                 for item in report.evidence_summary)
    if not report.evidence_summary:
        lines.append("- None")
    lines.extend(["", "## Cross-Module Issues", ""])
    lines.extend(f"- {item['code']}: {item['message']}" for item in report.cross_module_issues)
    if not report.cross_module_issues:
        lines.append("- None")
    lines.extend([
                  "", "## Critic Result", "", str(report.critic_result.get("verdict")),
                  "", "## Remediation Plan", ""])
    lines.extend(f"- {item['priority']} - {item['module']}: {item['required_action']}"
                 for item in report.remediation_plan)
    if not report.remediation_plan:
        lines.append("- No remediation actions.")
    human = report.human_decision.get("action") if report.human_decision else "AWAITING_HUMAN_REVIEW"
    lines.extend(["", "## Human Decision", "", str(human),
                  "", "## Audit Trail", ""])
    lines.extend(f"- {item['sequence']}: {item['event_type']}" for item in report.audit_trail)
    lines.extend([
                  "", "## Limitations / Disclaimer", "", report.limitations_disclaimer])
    return "\n".join(lines)


run_report_agent = generate_report
