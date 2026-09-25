"""Prove Phase L workspace, workflow, human state, and report restoration."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from api.product_service import ProductService


def main():
    with TemporaryDirectory(prefix="persistence_smoke_") as directory:
        first = ProductService(directory)
        workspace = first.save_company({"name": "Synthetic Persistent MCA Company"})
        assessment_id, workflow = first.assess(SimpleNamespace(
            workspace_id=workspace.workspace_id, domain="MCA", use_demo_data=True,
            requested_compliances=None, module_contexts={}))
        workflow = first.workflow_service.record_human_action(
            workflow, action="ACKNOWLEDGE_BLOCKER", reviewer_id="phase-l-reviewer",
            recorded_at=datetime.now(timezone.utc), reason="Reviewed deterministic blocker.")
        first.persist_workflow(assessment_id, workflow)
        first.generate_report(assessment_id)

        second = ProductService(directory)
        restored = second.workflow(assessment_id)
        assert second.workspace(workspace.workspace_id).session.current_assessment_id == assessment_id
        assert restored.approval_state.workflow_status.value == "CLOSED"
        assert restored.report is not None
        print("PHASE L PERSISTENCE SMOKE")
        print(f"Workspace restored: {workspace.workspace_id[:12]}...")
        print(f"Assessment restored: {assessment_id}")
        print(f"Human state restored: {restored.approval_state.workflow_status.value}")
        print(f"Report restored: {restored.report.report_id[:16]}...")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

