"""Behavioral regressions reproduced during the October 2026 project audit."""
from datetime import datetime, timezone
from decimal import Decimal
from io import BytesIO

import fitz
from fastapi.testclient import TestClient
from pypdf import PdfReader
import pytest

from api.models import AssessmentRequest
from api.product_service import ProductService
from core.orchestration_models import OrchestrationRequest
from domains.gst.context import GSTPeriod, GSTRegistrationProfile
from domains.gst.workflows.gstr1_pipeline import run_gstr1_pipeline
from services.orchestration_service import OrchestrationService
from services.platform_registry import build_platform_registry


@pytest.fixture
def client(tmp_path, monkeypatch):
    from api import main
    service = ProductService(tmp_path, enable_epfo=True)
    monkeypatch.setattr(main, "product", service)
    with TestClient(main.app) as client:
        yield client, service


def company(client, name="Snapshot Entity"):
    return client.post("/company", json={
        "name": name, "financial_year_start": "2024-04-01",
        "financial_year_end": "2025-03-31"}).json()["workspace_id"]


def assess(client, workspace, domain="ESIC"):
    response = client.post("/assessment", json={
        "workspace_id": workspace, "domain": domain, "use_demo_data": True})
    assert response.status_code == 200, response.text
    return response.json()["assessment_id"]


@pytest.mark.parametrize("domain", ["MCA", "GST", "ESIC", "EPFO"])
def test_empty_scope_is_rejected_before_readiness_and_approval(domain):
    service = OrchestrationService(build_platform_registry(enable_epfo=True))
    with pytest.raises(ValueError, match="at least one"):
        service.orchestrate(OrchestrationRequest(domain=domain, requested_compliances=[]))


def test_historical_company_snapshot_survives_reassessment_edit_and_restart(client, tmp_path):
    http, service = client
    workspace = company(http)
    first = assess(http, workspace)
    http.post("/company", json={"workspace_id": workspace, "name": "Renamed Entity"})
    second = assess(http, workspace)
    assert first != second
    restored = ProductService(tmp_path, enable_epfo=True)
    report = restored.generate_report(first).report
    assert report.company_summary["name"] == "Snapshot Entity"
    assert report.company_summary["financial_year_end"] == "2025-03-31"


def test_identical_entities_have_independent_assessments(client):
    http, _ = client
    first = assess(http, company(http))
    second = assess(http, company(http))
    assert first != second


def test_review_invalidates_report_preserves_audit_and_deduplicates_retry(client):
    http, _ = client
    identifier = assess(http, company(http))
    initial_report = http.post(f"/report/{identifier}").json()["report"]
    decision = {"action": "ESCALATE_LEGAL_REVIEW", "reviewer_id": "reviewer",
                "recorded_at": datetime.now(timezone.utc).isoformat(), "reason": "Review evidence"}
    first = http.post(f"/approval/{identifier}", json=decision)
    second = http.post(f"/approval/{identifier}", json=decision)
    assert first.status_code == second.status_code == 200
    assert len(second.json()["approval"]["decisions"]) == 1
    assert any(event["event_type"] == "REPORT_GENERATED"
               for event in second.json()["approval"]["audit_trail"])
    assert http.get(f"/report/{identifier}").json()["status"] == "NOT_GENERATED"
    regenerated = http.post(f"/report/{identifier}").json()["report"]
    assert regenerated["human_decision"]["action"] == "ESCALATE_LEGAL_REVIEW"
    assert regenerated["report_id"] != initial_report["report_id"]


def test_invalid_pdf_rejected_without_record_or_file(client):
    http, service = client
    workspace = company(http)
    response = http.post("/documents", data={"workspace_id": workspace, "document_type": "OTHER"},
                         files={"file": ("fake.pdf", b"not a pdf", "application/pdf")})
    assert response.status_code == 400
    assert service.workspace(workspace).documents == []
    assert list(service.workspace(workspace).upload_dir.iterdir()) == []


def test_exports_identify_domain_evidence_and_audit(client):
    http, _ = client
    workspace = company(http)
    pdf = fitz.open()
    pdf.new_page().insert_text((72, 72), "Synthetic evidence")
    upload = http.post("/documents", data={"workspace_id": workspace, "document_type": "SUPPORTING_DOCUMENT"},
                       files={"file": ("evidence.pdf", pdf.tobytes(), "application/pdf")})
    identifier = assess(http, workspace)
    export = http.get(f"/report/{identifier}/export/pdf")
    text = "\n".join(page.extract_text() for page in PdfReader(BytesIO(export.content)).pages)
    assert "ESIC Compliance Assessment" in text
    assert "esic-compliance-" in export.headers["content-disposition"]
    assert upload.json()["document"]["document_id"] in text
    assert "REPORT_GENERATED" in text
    assert "Snapshot Entity" in text


def test_gstr1_tax_total_is_sum_of_components_at_hsn_boundary():
    profile = GSTRegistrationProfile(gstin="29ABCDE1234F1Z5", legal_name="Synthetic")
    tables = [{"table_id": "4", "rows": [{"txval": "48000000", "iamt": "12", "camt": "3", "samt": "3"}]}]
    result = run_gstr1_pipeline(profile=profile, period=GSTPeriod("082026", "2026-27"),
                               documents=[], raw_tables=tables, hsn_taxable=Decimal("48000000"))
    assert result.total_outward_tax == Decimal("18")


def test_company_dates_are_validated(client):
    http, _ = client
    for start, end in (("bad-date", "2025-03-31"), ("2025-04-01", "2024-03-31")):
        response = http.post("/company", json={
            "name": "Invalid period", "financial_year_start": start, "financial_year_end": end})
        assert response.status_code == 422


def test_chat_assessment_survives_restart(client, tmp_path):
    http, _ = client
    workspace = company(http)
    initial = assess(http, workspace)
    response = http.post("/chat", json={
        "workspace_id": workspace, "message": "Run the ESIC contribution assessment", "provider": "local"})
    assert response.status_code == 200
    identifier = response.json()["reply"]["assessment_id"]
    assert identifier, response.json()
    restored = ProductService(tmp_path, enable_epfo=True)
    assert restored.workflow(identifier).assessment.module_results
    assert restored.workspace(workspace).current_assessment_id == identifier


@pytest.mark.parametrize("period", [None, "not-a-period", "132026", "082026"])
def test_standalone_gst_audit_never_compliant_without_evidence(period):
    from domains.gst.workflows.registration_pipeline import RegistrationIntakePayload
    from domains.gst.workflows.runner import GSTComplianceAuditPayload, run_gst_compliance_audit
    result = run_gst_compliance_audit(GSTComplianceAuditPayload(
        RegistrationIntakePayload("29ABCDE1234F1Z5", "Synthetic", raw_period=period)))
    assert result.overall_status.value == "REVIEW_REQUIRED"
    assert any(f.outcome == "REVIEW" for f in result.findings)
    if period != "082026":
        assert result.registration_result.period is None
