from pathlib import Path

from fastapi.testclient import TestClient

from api.main import app


ROOT = Path(__file__).resolve().parents[1]


def test_phase_k_end_to_end_product_flow():
    client = TestClient(app)
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["deterministic_engine"] == "authoritative"
    assert "Compliance OS" in client.get("/").text
    assert client.get("/assets/styles.css").status_code == 200

    company = client.post("/company", json={
        "name": "Phase K Test Company",
        "cin": "U62000MH2018PLC123456",
        "financial_year_start": "2024-04-01",
        "financial_year_end": "2025-03-31",
    })
    assert company.status_code == 200
    workspace_id = company.json()["workspace_id"]

    sample = ROOT / "data" / "sample_inputs" / "random_document.pdf"
    with sample.open("rb") as handle:
        uploaded = client.post("/documents", data={
            "workspace_id": workspace_id,
            "document_type": "SUPPORTING_DOCUMENT",
            "compliance_id": "AOC4",
        }, files={"file": (sample.name, handle, "application/pdf")})
    assert uploaded.status_code == 200
    assert uploaded.json()["document"]["uploaded"] is True
    assert len(client.get(f"/documents/{workspace_id}").json()["documents"]) == 1

    catalog = client.get("/compliances", params={"domain": "MCA"}).json()
    assert catalog["implementation_status"] == "IMPLEMENTED"
    assert {row["canonical_id"] for row in catalog["compliances"]} == {
        "MCA.AOC4", "MCA.MGT7", "MCA.ADT1", "MCA.AGM", "MCA.MOA", "MCA.AOA"}
    assert client.get("/compliances", params={"domain": "EPFO"}).json()["compliances"] == []
    esic_catalog = client.get("/compliances", params={"domain": "ESIC"}).json()
    assert esic_catalog["implementation_status"] == "IMPLEMENTED"
    assert [row["canonical_id"] for row in esic_catalog["compliances"]] == [
        "ESIC.CONTRIBUTION"
    ]

    assessed = client.post("/assessment", json={
        "workspace_id": workspace_id,
        "domain": "MCA",
        "use_demo_data": True,
    })
    assert assessed.status_code == 200, assessed.text
    result = assessed.json()
    assessment_id = result["assessment_id"]
    assert result["overall_readiness"] == "NOT_READY_FOR_FILING"
    assert len(result["modules"]) == 6
    assert {item["outcome"] for item in result["modules"]} <= {
        "PASS", "FAIL", "REVIEW", "NOT_APPLICABLE"}

    findings = client.get(f"/findings/{assessment_id}").json()
    assert findings["blocking"]
    assert "missing_evidence" in findings
    assert client.get(f"/critic/{assessment_id}").json()["critic"]["verdict"]
    assert "actions" in client.get(f"/remediation/{assessment_id}").json()["remediation"]

    approval = client.post(f"/approval/{assessment_id}", json={
        "action": "ACKNOWLEDGE_BLOCKER",
        "reviewer_id": "phase-k-reviewer",
        "recorded_at": "2026-09-15T10:00:00+05:30",
        "reason": "Reviewed the deterministic blocker.",
    })
    assert approval.status_code == 200, approval.text
    assert approval.json()["machine_readiness_unchanged"] == "NOT_READY_FOR_FILING"

    chat = client.post("/chat", json={
        "workspace_id": workspace_id,
        "message": "Show my current assessment status",
        "provider": "local",
    })
    assert chat.status_code == 200
    assert "get_assessment_summary" in chat.json()["reply"]["tool_calls"]
    assert chat.json()["deterministic_engine"] == "authoritative"

    legal_chat = client.post("/chat", json={
        "workspace_id": workspace_id,
        "message": "What is the legal basis for the current blocking finding?",
        "provider": "local",
    })
    assert legal_chat.status_code == 200
    assert "get_legal_basis" in legal_chat.json()["reply"]["tool_calls"]

    legal = client.post("/legal-search", json={
        "question": "What is the legal basis for AOC-4 filing timing?",
        "module": "AOC4",
    })
    assert legal.status_code == 200, legal.text
    assert legal.json()["status"] == "GROUNDED"
    assert legal.json()["citations"]
    assert legal.json()["deterministic_result_unchanged"] is True

    report = client.post(f"/report/{assessment_id}")
    assert report.status_code == 200
    assert report.json()["report"]["overall_readiness"] == "NOT_READY_FOR_FILING"
    assert client.get(f"/report/{assessment_id}").json()["status"] == "AVAILABLE"
    pdf = client.get(f"/report/{assessment_id}/export/pdf")
    docx = client.get(f"/report/{assessment_id}/export/docx")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")
    assert docx.status_code == 200 and docx.content.startswith(b"PK")


def test_phase_k_safe_errors_and_optional_provider():
    client = TestClient(app)
    bad_upload = client.post("/documents", data={
        "workspace_id": "missing", "document_type": "OTHER",
    }, files={"file": ("unsafe.txt", b"not pdf", "text/plain")})
    assert bad_upload.status_code == 404
    assert client.get("/compliances", params={"domain": "NOPE"}).status_code == 400


def test_esic_demo_cases_are_available_through_assessment_api():
    client = TestClient(app)
    company = client.post("/company", json={"name": "Synthetic ESIC Test"})
    assert company.status_code == 200
    workspace_id = company.json()["workspace_id"]

    for case, readiness in (
        ("compliant", "READY_FOR_FILING"),
        ("contribution_mismatch", "NOT_READY_FOR_FILING"),
        ("payment_challan_mismatch", "NOT_READY_FOR_FILING"),
    ):
        response = client.post(
            "/assessment",
            json={
                "workspace_id": workspace_id,
                "domain": "ESIC",
                "requested_compliances": ["ESIC.CONTRIBUTION"],
                "use_demo_data": True,
                "demo_case": case,
            },
        )
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["overall_readiness"] == readiness
        assert [module["canonical_id"] for module in result["modules"]] == [
            "ESIC.CONTRIBUTION"
        ]


def test_frontend_exposes_required_product_screens():
    html = TestClient(app).get("/").text
    for label in (
        "Dashboard", "Company Profile", "Document Upload", "Compliance Assessment",
        "Compliance Detail", "Findings & Evidence Gaps", "Remediation", "Human Review",
        "Legal Sources", "Chat Assistant", "Report",
    ):
        assert label in html
    assert 'id="assessment-domain"' in html
    assert "ESIC" in html
