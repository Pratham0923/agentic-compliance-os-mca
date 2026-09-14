"""Mentor-friendly deterministic Phase H workflow demo."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.run_orchestration_demo import build_demo_request
from services.agentic_workflow_service import AgenticWorkflowService


def format_workflow(workflow):
    assessment, critic, remediation = (
        workflow.assessment, workflow.critic_result, workflow.remediation_plan)
    lines = ["AGENTIC COMPLIANCE ASSESSMENT", "",
             "Overall readiness:", assessment.overall_readiness, "",
             "Critic:", critic.verdict.value, "", "Blocking issues:"]
    blockers = [issue for issue in critic.issues if issue.severity.value == "CRITICAL"]
    lines.extend([f"- {issue.message}" for issue in blockers] or ["- None"])
    lines.extend(["", "Remediation:"])
    lines.extend([f"- {action.priority.value} - {action.module}: {action.required_action}"
                  for action in remediation.actions] or ["- None"])
    lines.extend(["", "Human review:", workflow.approval_state.workflow_status.value,
                  "", f"Machine readiness remains: {assessment.overall_readiness}",
                  f"Audit events recorded: {len(workflow.audit_trail)}"])
    return "\n".join(lines)


def main():
    with TemporaryDirectory(prefix="agentic_demo_") as directory:
        workflow = AgenticWorkflowService().assess(build_demo_request(directory))
        print(format_workflow(workflow))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
