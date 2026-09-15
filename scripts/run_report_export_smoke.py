"""Generate and validate both Phase L report export formats."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.run_orchestration_demo import build_demo_request
from services.agentic_workflow_service import AgenticWorkflowService
from services.report_export_service import export_report_docx, export_report_pdf


def main():
    with TemporaryDirectory(prefix="report_export_smoke_") as directory:
        service = AgenticWorkflowService()
        workflow = service.assess(build_demo_request(Path(directory) / "case"))
        workflow = service.generate_report(workflow, {"name": "Synthetic Phase L Company"})
        pdf = export_report_pdf(workflow.report, Path(directory) / "assessment.pdf")
        docx = export_report_docx(workflow.report, Path(directory) / "assessment.docx")
        assert pdf.read_bytes().startswith(b"%PDF-")
        assert docx.read_bytes().startswith(b"PK")
        print("PHASE L REPORT EXPORT SMOKE")
        print(f"PDF: valid ({pdf.stat().st_size} bytes)")
        print(f"DOCX: valid ({docx.stat().st_size} bytes)")
        print(f"Readiness preserved: {workflow.report.overall_readiness}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

