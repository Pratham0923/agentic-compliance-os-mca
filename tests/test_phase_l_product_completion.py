from pathlib import Path
from types import SimpleNamespace

from core.conversation_models import ConversationSession
from core.decision_support_models import AgenticReport
from core.models import DocumentRecord
from services.local_persistence import LocalPersistence
from services.report_export_service import export_report_docx, export_report_pdf


def sample_report():
    return AgenticReport(
        "report-123", {"name": "Example & Company", "cin": "U123"}, ("AOC4",),
        ({"module": "AOC4", "applicability": "REQUIRED", "execution_action": "EXECUTE",
          "readiness": "NOT_READY_FOR_FILING", "execution_error": None, "finding_count": 1},),
        "NOT_READY_FOR_FILING",
        ({"finding_id": "F-1", "module": "AOC4", "rule_id": "AOC4-X",
          "status": "FAIL", "severity": "ERROR", "message": "Evidence <missing>",
          "evidence": {}, "source": {}},), (), (), (), {"verdict": "BLOCKED"},
        ({"priority": "HIGH", "module": "AOC4", "required_action": "Supply evidence"},),
        {"action": "ACKNOWLEDGE_BLOCKER"}, (), "Deterministic prototype limitation.")


def test_pdf_and_docx_export_are_real_documents(tmp_path):
    report = sample_report()
    pdf = export_report_pdf(report, tmp_path / "report.pdf")
    docx = export_report_docx(report, tmp_path / "report.docx")
    assert pdf.read_bytes().startswith(b"%PDF-")
    assert docx.read_bytes().startswith(b"PK")
    assert pdf.stat().st_size > 1000
    assert docx.stat().st_size > 1000


def test_local_persistence_restores_workspace_session_review_and_report(tmp_path):
    store = LocalPersistence(tmp_path)
    session = ConversationSession(company_context={"name": "Persisted Company"})
    session.current_assessment_id = "assessment-1"
    workspace = SimpleNamespace(
        workspace_id="workspace-1", company={"name": "Persisted Company"},
        documents=[DocumentRecord("doc-1", "AOC4", "aoc4.pdf", "uploads/aoc4.pdf", uploaded=True)],
        current_assessment_id="assessment-1", session=session)
    report = sample_report()
    workflow = SimpleNamespace(
        report=report,
        approval_state=SimpleNamespace(workflow_status="CLOSED", decisions=("reviewed",)),
        assessment=SimpleNamespace(overall_readiness="NOT_READY_FOR_FILING"))
    store.save_workspace(workspace)
    store.save_workflow("assessment-1", workflow)

    reopened = LocalPersistence(tmp_path)
    loaded_workspace = reopened.load_workspaces()[0]
    loaded_workflow = reopened.load_workflows()["assessment-1"]
    assert loaded_workspace["session"].session_id == session.session_id
    assert loaded_workspace["documents"][0]["document_id"] == "doc-1"
    assert loaded_workflow.assessment.overall_readiness == "NOT_READY_FOR_FILING"
    assert loaded_workflow.approval_state.workflow_status == "CLOSED"
    assert reopened.report_record("assessment-1")["report_id"] == report.report_id

