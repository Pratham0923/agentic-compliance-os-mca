"""Complete Phase L product journey through the public HTTP API."""

from datetime import datetime, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient
from api.main import app


def main():
    client = TestClient(app)
    company = client.post("/company", json={
        "name": "Synthetic Phase L Demonstration Company",
        "cin": "U62000MH2018PLC123456",
        "financial_year_start": "2024-04-01", "financial_year_end": "2025-03-31",
    }).json()
    workspace_id = company["workspace_id"]
    sample = ROOT / "data" / "sample_inputs" / "random_document.pdf"
    with sample.open("rb") as handle:
        upload = client.post("/documents", data={
            "workspace_id": workspace_id, "document_type": "SUPPORTING_DOCUMENT",
        }, files={"file": (sample.name, handle, "application/pdf")})
    upload.raise_for_status()
    assessment_response = client.post("/assessment", json={
        "workspace_id": workspace_id, "domain": "MCA", "use_demo_data": True,
    })
    assessment_response.raise_for_status()
    assessment = assessment_response.json()
    assessment_id = assessment["assessment_id"]
    findings = client.get(f"/findings/{assessment_id}").json()
    remediation = client.get(f"/remediation/{assessment_id}").json()["remediation"]
    legal = client.post("/legal-search", json={
        "question": "What is the legal basis for the MGT-7 CIN field?", "module": "MGT7",
    }).json()
    approval = client.post(f"/approval/{assessment_id}", json={
        "action": "ACKNOWLEDGE_BLOCKER", "reviewer_id": "phase-l-reviewer",
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "reason": "Reviewed the deterministic blocking finding and remediation plan.",
    })
    approval.raise_for_status()
    report = client.post(f"/report/{assessment_id}")
    report.raise_for_status()
    pdf = client.get(f"/report/{assessment_id}/export/pdf")
    docx = client.get(f"/report/{assessment_id}/export/docx")
    pdf.raise_for_status(); docx.raise_for_status()

    print("PHASE L FINAL MCA PRODUCT DEMO")
    print(f"Company: {company['company']['name']}")
    print(f"Documents: {len(client.get(f'/documents/{workspace_id}').json()['documents'])}")
    print(f"Readiness: {assessment['overall_readiness']}")
    print(f"Findings: {len(findings['findings'])}; remediation actions: {len(remediation['actions'])}")
    print(f"Legal basis: {legal['status']} ({len(legal['citations'])} citations)")
    print(f"Human review: {approval.json()['approval']['workflow_status']}")
    print(f"Final report: {report.json()['status']}")
    print(f"Exports: PDF {len(pdf.content)} bytes; DOCX {len(docx.content)} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
