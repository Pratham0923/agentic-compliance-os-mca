"""Document lifecycle regressions using isolated storage and the real API."""
from copy import deepcopy
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.product_service import ProductService
from core.models import ExtractedField
from services.conversation_tools import OutdatedAssessmentError, ToolContext


SAMPLE = Path(__file__).resolve().parents[1] / "data/sample_inputs/random_document.pdf"


@pytest.fixture
def setup(tmp_path, monkeypatch):
    from api import main
    service = ProductService(tmp_path, enable_epfo=True)
    monkeypatch.setattr(main, "product", service)
    with TestClient(main.app) as http:
        workspace_id = http.post("/company", json={"name": "Removal test"}).json()["workspace_id"]
        yield http, service, workspace_id


def upload(http, workspace_id, name="evidence.pdf", document_type="SUPPORTING_DOCUMENT"):
    response = http.post("/documents", data={"workspace_id": workspace_id,
                         "document_type": document_type},
                         files={"file": (name, SAMPLE.read_bytes(), "application/pdf")})
    assert response.status_code == 200, response.text
    return response.json()["document"]


def remove(http, workspace_id, document):
    return http.delete(f"/documents/{workspace_id}/{document['document_id']}")


def assess(http, workspace_id, domain="ESIC", demo=True):
    response = http.post("/assessment", json={"workspace_id": workspace_id,
                         "domain": domain, "use_demo_data": demo})
    assert response.status_code == 200, response.text
    return response.json()["assessment_id"]


def test_remove_one_replace_and_persist(setup, tmp_path):
    http, service, wid = setup
    first = upload(http, wid)
    kept = upload(http, wid, "keep.pdf")
    # Facts on retained records are untouched, including shared values.
    retained = service.workspace(wid).documents[1]
    retained.extracted_fields["name"] = ExtractedField("name", "Shared", "keep.pdf")
    before = deepcopy(retained)
    response = remove(http, wid, first)
    assert response.status_code == 200, response.text
    assert [d["document_id"] for d in response.json()["documents"]] == [kept["document_id"]]
    assert service.workspace(wid).documents == [before]
    assert not Path(first["file_path"]).exists()
    assert Path(kept["file_path"]).exists()
    assert remove(http, wid, first).status_code == 404
    replacement = upload(http, wid)  # The same filename can be uploaded again.
    assert replacement["document_id"] != first["document_id"]
    restored = ProductService(tmp_path, enable_epfo=True)
    assert [d.document_id for d in restored.workspace(wid).documents] == [
        kept["document_id"], replacement["document_id"]]
    audit = restored.workspace(wid).session.document_audit_trail
    assert len(audit) == 1
    assert audit[0].event_type == "DOCUMENT_REMOVED"
    assert audit[0].details["document_id"] == first["document_id"]


def test_workspace_isolation_and_unknown_documents(setup):
    http, service, wid = setup
    other = http.post("/company", json={"name": "Other company"}).json()["workspace_id"]
    first, second = upload(http, wid), upload(http, other)
    other_id = assess(http, other)
    other_workflow = deepcopy(service.workflow(other_id))
    assert remove(http, other, first).status_code == 404
    assert remove(http, "unknown-workspace", first).status_code == 404
    assert remove(http, wid, first).status_code == 200
    assert service.workflow(other_id) == other_workflow
    assert Path(second["file_path"]).exists()
    assert len(service.workspace(other).documents) == 1


@pytest.mark.parametrize("domain", ["MCA", "ESIC", "GST"])
def test_processed_evidence_blocks_old_results_and_preserves_history(setup, tmp_path, domain):
    http, service, wid = setup
    document = upload(http, wid)
    first = assess(http, wid, domain)
    second = assess(http, wid, domain)
    service.generate_report(first)
    old = deepcopy(service.workflow(first))
    http.post("/chat", json={"workspace_id": wid, "message": "Show assessment status", "provider": "local"})
    report_row = service.persistence.report_record(first)
    workspace = service.workspace(wid)
    conversation_audit = service.local_agent.audit_trail(workspace.session)
    assert workspace.session.session_id in service.local_agent._histories
    result = remove(http, wid, document)
    assert result.status_code == 200, result.text
    assert {first, second} <= set(result.json()["outdated_assessment_ids"])
    assert workspace.current_assessment_id is None
    assert workspace.session.current_assessment_id is None
    assert workspace.session.recent_tool_results == []
    assert workspace.session.session_id not in service.local_agent._histories
    assert service.local_agent.audit_trail(workspace.session) == conversation_audit
    historical = service.assessments.workflows[first]
    assert historical.assessment == old.assessment
    assert historical.audit_trail[:-1] == old.audit_trail
    assert historical.audit_trail[-1].event_type == "DOCUMENT_REMOVED"
    assert service.persistence.report_record(first) == report_row
    for route in ("assessment", "findings", "critic", "remediation", "approval", "report"):
        response = http.get(f"/{route}/{first}")
        assert response.status_code == 409, response.text
        assert "outdated" in response.json()["detail"]
    assert http.post(f"/report/{first}").status_code == 409
    assert http.get(f"/report/{first}/export/pdf").status_code == 409
    assert http.post(f"/approval/{first}", json={
        "action": "ACKNOWLEDGE_BLOCKER", "reviewer_id": "tester",
        "recorded_at": "2026-12-09T10:00:00Z", "reason": "old evidence"}).status_code == 409
    context = ToolContext(workspace.session, service.assessments, service.workflow_service)
    for tool in ("get_assessment_summary", "get_findings", "get_report"):
        output = service.local_agent.tools.execute(tool, {"assessment_id": first}, context)
        assert not output.ok
        assert "outdated" in output.error
    restored = ProductService(tmp_path, enable_epfo=True)
    with pytest.raises(OutdatedAssessmentError):
        restored.workflow(first)
    assert http.get(f"/documents/{wid}").json()["requires_reassessment"]
    replacement = upload(http, wid)
    fresh = assess(http, wid, domain)
    refs = service.workflow(fresh).assessment.evidence_references
    assert document["document_id"] not in {r.document_id for r in refs}
    assert replacement["document_id"] in {r.document_id for r in refs}
    assert not http.get(f"/documents/{wid}").json()["requires_reassessment"]


def test_esic_embedded_documents_are_removed_before_chat_reassessment(setup):
    http, service, wid = setup
    removed = upload(http, wid, "monthly.pdf", "ESIC_MONTHLY_CONTRIBUTION")
    kept = upload(http, wid, "keep.pdf", "ESIC_PAYMENT_RECEIPT")
    assess(http, wid, demo=False)
    workspace = service.workspace(wid)
    assert len(workspace.session.module_contexts["CONTRIBUTION"].documents) == 2
    assert remove(http, wid, removed).status_code == 200
    native = workspace.session.module_contexts["CONTRIBUTION"]
    assert [d.document_id for d in native.documents] == [kept["document_id"]]
    output = service.local_agent.tools.execute("assess_compliance", {"domain": "ESIC"},
        ToolContext(workspace.session, service.assessments, service.workflow_service))
    assert output.ok, output.error
    fresh = service.workflow(workspace.session.current_assessment_id)
    assert {r.document_id for r in fresh.assessment.evidence_references} == {kept["document_id"]}


def test_epfo_independent_structured_evidence_is_preserved(setup):
    http, service, wid = setup
    document = upload(http, wid)
    aid = assess(http, wid, "EPFO")
    original = deepcopy(service.workflow(aid))
    native = deepcopy(service.workspace(wid).session.module_contexts)
    response = remove(http, wid, document)
    assert response.status_code == 200
    assert not response.json()["requires_reassessment"]
    assert service.workflow(aid) == original
    assert service.workspace(wid).session.module_contexts == native
    upload(http, wid)
    assert http.get(f"/assessment/{assess(http, wid, 'EPFO')}").status_code == 200


def test_database_failure_rolls_back_file_and_memory(setup, monkeypatch):
    http, service, wid = setup
    document = upload(http, wid)
    save = service.persistence.save_workspace
    def fail(*args, **kwargs):
        save(*args, **kwargs)
        raise RuntimeError("Simulated database failure")
    monkeypatch.setattr(service.persistence, "save_workspace", fail)
    with pytest.raises(RuntimeError, match="Simulated"):
        service.remove_document(wid, document["document_id"])
    assert Path(document["file_path"]).exists()
    assert len(service.workspace(wid).documents) == 1
    assert service.workspace(wid).session.document_audit_trail == ()
    assert len(service.persistence.load_workspaces()[0]["documents"]) == 1


def test_storage_boundary_rejects_foreign_path(setup):
    http, service, wid = setup
    first = upload(http, wid)
    other = http.post("/company", json={"name": "Other"}).json()["workspace_id"]
    foreign = upload(http, other)
    service.workspace(wid).documents[0].file_path = foreign["file_path"]
    assert remove(http, wid, first).status_code == 400
    assert Path(foreign["file_path"]).exists()


def test_real_extracted_fact_disappears_but_other_document_still_supports_it(setup):
    import fitz

    http, service, wid = setup
    with fitz.open() as pdf:
        pdf.new_page().insert_text((72, 72),
            "ESIC Challan\nEmployer Code: EMP123\nContribution Month: 2024-03\n"
            "Challan Number: CH123\nChallan Amount: INR 400.00")
        content = pdf.tobytes()

    def challan(name):
        response = http.post("/documents", data={"workspace_id": wid, "document_type": "ESIC_CHALLAN"},
            files={"file": (name, content, "application/pdf")})
        assert response.status_code == 200
        return response.json()["document"]

    def rules():
        aid = assess(http, wid, demo=False)
        workflow = service.workflow(aid)
        result = workflow.assessment.module_results[0].compliance_result
        assert result.metadata["document_workflow"]
        return {f.rule_id for f in result.findings}

    # Keep another evidence type so the document workflow still runs after both
    # challans are gone, and can explicitly report the missing extracted fact.
    upload(http, wid, "payment.pdf", "ESIC_PAYMENT_PROOF")
    first, second = challan("first.pdf"), challan("second.pdf")
    assert "ESIC-CONT-CHALLAN-001" not in rules()
    assert remove(http, wid, first).status_code == 200
    assert "ESIC-CONT-CHALLAN-001" not in rules()  # Still supported by second.pdf.
    assert remove(http, wid, second).status_code == 200
    assert "ESIC-CONT-CHALLAN-001" in rules()  # No stale extracted challan number.
