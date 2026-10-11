"""Acceptance gates for opt-in EPFO; legacy domain expectations remain untouched."""
from copy import deepcopy
from dataclasses import asdict
from decimal import Decimal
import json
from pathlib import Path

import pytest

from core.orchestration_models import OrchestrationRequest
from domains.epfo.context import EPFOAssessmentContext
from domains.epfo.registry import get_assessor, build_epfo_registry
from domains.epfo.orchestration import assess_epfo
from domains.epfo.evidence.normalizer import normalize_evidence, normalize_records
from domains.epfo.rules.common import parse_non_negative_number
from domains.epfo.legal.sources import RULE_SOURCE_MAP, validate_source_manifest
from services.orchestration_service import OrchestrationService
from services.platform_registry import build_platform_registry

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def case():
    return json.loads((ROOT / "domains/epfo/sample_cases/compliant_case.json").read_text(encoding="utf-8"))


def envelope(case):
    return {"context": case["context"], "evidence": case["evidence"]}


def request(case, modules=None):
    modules = modules or list(build_epfo_registry().canonical_ids)
    return OrchestrationRequest(domain="EPFO", requested_compliances=modules,
        module_contexts={m: EPFOAssessmentContext.from_mapping(envelope(case)) for m in modules})


def test_flag_and_collisions(monkeypatch):
    monkeypatch.delenv("ACOS_ENABLE_EPFO", raising=False)
    disabled = build_platform_registry()
    assert disabled.for_domain("EPFO") == ()
    enabled = build_platform_registry(enable_epfo=True)
    assert enabled.get("REGISTRATION").canonical_id == "GST.REGISTRATION"
    assert enabled.get("CONTRIBUTION").canonical_id == "ESIC.CONTRIBUTION"
    assert enabled.get("EPFO.REGISTRATION").compliance_id == "EPFO_REGISTRATION"
    assert enabled.get("EPFO.CONTRIBUTION").compliance_id == "EPFO_CONTRIBUTION"
    for domain in ("MCA", "GST", "ESIC"):
        assert enabled.for_domain(domain) == disabled.for_domain(domain)
    monkeypatch.setenv("ACOS_ENABLE_EPFO", "true")
    assert len(build_platform_registry().for_domain("EPFO")) == 5
    with pytest.raises(ValueError):
        OrchestrationService(disabled).orchestrate(OrchestrationRequest(domain="EPFO"))


@pytest.mark.parametrize("bad", ["NaN", "sNaN", "Infinity", "-Infinity", float("nan"), float("inf"), True, -1, "bad", "1e999"])
def test_invalid_numeric_inputs_are_finite_safe_failures(case, bad):
    assert parse_non_negative_number(bad) is None
    case["evidence"]["ecr"]["rows"][0]["wages"] = bad
    result = get_assessor("EPFO.ECR")(**envelope(case))
    assert result["readiness"] == "NOT_READY_FOR_FILING"
    assert any(f["rule_id"].endswith("INVALID_NUMBER") for f in result["findings"])
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("section,bad", [("form5a", None), ("uan_records", None), ("uan_records", ["bad"]),
    ("ecr", {"rows": None}), ("ecr", {"rows": [None]}), ("contribution", []), ("payment", "bad")])
def test_malformed_sections_do_not_crash_or_disappear(case, section, bad):
    case["evidence"][section] = bad
    result = assess_epfo(**envelope(case))
    assert result["overall_readiness"] == "NOT_READY_FOR_FILING"
    assert all(any(f["rule_id"].endswith("INPUT_SCHEMA") for f in r["findings"]) for r in result["results"])


def test_missing_is_review_invalid_is_fail(case):
    case["evidence"]["ecr"]["rows"][0]["wages"] = None
    result = get_assessor("EPFO.ECR")(**envelope(case))
    assert result["readiness"] == "REVIEW_REQUIRED"
    assert any(f["rule_id"].endswith("WAGES_MISSING") for f in result["findings"])
    case["evidence"]["ecr"]["rows"][0]["wages"] = "invalid"
    assert get_assessor("EPFO.ECR")(**envelope(case))["readiness"] == "NOT_READY_FOR_FILING"


def test_normalization_preserves_unknown_types_invalidity_and_metadata():
    data = {"unknown": False, "count": 4, "wages": "bad", "payment_date": "impossible",
            "period": "April 2025", "_provenance": [{"page": 1, "verified": False}],
            "nested": {"custom": 9}}
    original = deepcopy(data)
    normalized = normalize_evidence(data)
    assert normalized["wages"] == "bad"
    assert normalized["payment_date"] == "impossible"
    assert normalized["unknown"] is False and normalized["count"] == 4
    assert normalized["period"] == "2025-04"
    assert normalized["_provenance"] == data["_provenance"]
    assert normalized["nested"]["custom"] == 9
    assert data == original
    assert normalize_records([{"wages": "bad"}, "bad row"])[1] == "bad row"


def test_document_presence_and_provenance_are_real_gates(case):
    module = "EPFO.REGISTRATION"
    assessor = get_assessor(module)
    result = assessor(**envelope(case))
    assert any(f["rule_id"].endswith("DOCUMENT_MISSING") for f in result["findings"])
    case["evidence"]["_document_types"] = ["REGISTRATION_CERTIFICATE", "ESTABLISHMENT_RECORD"]
    result = assessor(**envelope(case))
    assert any(f["rule_id"].endswith("PROVENANCE_MISSING") for f in result["findings"])
    case["evidence"]["_documents"] = [{"document_id": role, "document_type": role, "sha256": "a"*64}
                                    for role in case["evidence"]["_document_types"]]
    case["evidence"]["_provenance"] = [{"document_id": role, "page": 1}
                                     for role in case["evidence"]["_document_types"]]
    result = assessor(**envelope(case))
    assert len(result["evidence_references"]) == 2
    assert not any(f["rule_id"].endswith("PROVENANCE_MISSING") for f in result["findings"])
    assert result["readiness"] == "REVIEW_REQUIRED"  # Declared provenance is not verified authority.
    service = OrchestrationService(build_platform_registry(enable_epfo=True))
    assessment = service.orchestrate(request(case, [module]))
    assert len(assessment.evidence_references) == 2
    assert all(ref.document_type.startswith("EPFO_") for ref in assessment.evidence_references)


def test_reconcile_rows_instead_of_trusting_declared_total(case):
    case["evidence"]["contribution"].update(ecr_total=1, challan_amount=1, paid_amount=1)
    result = get_assessor("EPFO.CONTRIBUTION")(**envelope(case))
    assert any(f["rule_id"].endswith("ECR_TOTAL_MISMATCH") for f in result["findings"])
    assert result["readiness"] == "NOT_READY_FOR_FILING"


def test_members_and_payment_linkage(case):
    contribution = case["evidence"]["contribution"]
    case["evidence"]["challan"] = deepcopy(contribution)
    case["evidence"]["payment"] = deepcopy(contribution)
    case["evidence"]["payment"]["trrn"] = "DIFFERENT"
    case["evidence"]["uan_records"][0]["employee_name"] = "Different person"
    result = get_assessor("EPFO.CONTRIBUTION")(**envelope(case))
    codes = {f["rule_id"].split(".")[-1] for f in result["findings"]}
    assert {"PAYMENT_LINK_MISMATCH", "MEMBER_IDENTITY"} <= codes


def test_duplicate_uan_whitespace_and_pii(case):
    first = case["evidence"]["uan_records"][0]
    duplicate = deepcopy(first)
    duplicate["uan"] = "1000 0000 0001"
    case["evidence"]["uan_records"].append(duplicate)
    result = get_assessor("EPFO.UAN")(**envelope(case))
    assert any(f["rule_id"].endswith("DUPLICATE") for f in result["findings"])
    serialized = json.dumps(result)
    for secret in (first["uan"], first["employee_name"], case["context"]["pan"], first["member_id"]):
        assert secret not in serialized


def test_independent_context_conflicts_and_deterministic_replay(case):
    service = OrchestrationService(build_platform_registry(enable_epfo=True))
    req = request(case)
    req.module_contexts["EPFO.FORM5A"].context["pan"] = "ZZZZZ1234Z"
    original = deepcopy(req)
    a, b = service.orchestrate(req), service.orchestrate(req)
    assert asdict(a) == asdict(b)
    assert req == original
    assert a.cross_module_findings
    assert "ZZZZZ1234Z" not in json.dumps(asdict(a), default=str)


def test_empty_scope_missing_context_and_isolation(case, monkeypatch):
    service = OrchestrationService(build_platform_registry(enable_epfo=True))
    with pytest.raises(ValueError):
        service.orchestrate(OrchestrationRequest(domain="EPFO", requested_compliances=[]))
    assert service.orchestrate(OrchestrationRequest(domain="EPFO")).overall_readiness == "REVIEW_REQUIRED"
    from domains.epfo.registry import EPFO_COMPLIANCE_REGISTRY
    def broken(*args, **kwargs):
        raise RuntimeError("private UAN 100000000001")
    monkeypatch.setitem(EPFO_COMPLIANCE_REGISTRY["EPFO.ECR"], "assessor", broken)
    assessment = service.orchestrate(request(case))
    assert len(assessment.module_results) == 5
    assert sum(r.execution_error is not None for r in assessment.module_results) == 1
    assert "100000000001" not in json.dumps(asdict(assessment), default=str)


def test_legal_inventory_matches_emitted_ids_and_never_claims_verification(case):
    assert validate_source_manifest()["valid"]
    for name in ("compliant_case.json", "non_compliant_case.json", "review_required_case.json"):
        sample = json.loads((ROOT / "domains/epfo/sample_cases" / name).read_text())
        result = assess_epfo(**envelope(sample))
        for module in result["results"]:
            assert module["readiness"] != "READY_FOR_FILING"
            for item in module["findings"]:
                assert item["rule_id"] in RULE_SOURCE_MAP, item["rule_id"]
                assert set(item["legal_sources"]) == set(RULE_SOURCE_MAP[item["rule_id"]])
    from domains.epfo.schemas.contribution import ContributionData
    assert ContributionData().calculate_reconciliation()["fully_reconciled"] is False
    from legal_rag.retrieval import LegalRetriever
    from legal_rag.corpus import LegalCorpus
    from legal_rag.models import RetrievalQuery
    corpus = LegalCorpus((), (), {}, {}, ())
    result = LegalRetriever(corpus).retrieve(RetrievalQuery("EPFO contribution", domain="EPFO"))
    assert result.status.value == "INSUFFICIENT_LEGAL_SOURCE"


def test_api_persistence_reports_and_disable_rollback(case, tmp_path, monkeypatch):
    from api import main
    from api.product_service import ProductService
    from fastapi.testclient import TestClient
    service = ProductService(tmp_path, enable_epfo=True)
    monkeypatch.setattr(main, "product", service)
    client = TestClient(main.app)
    assert len(client.get("/compliances?domain=EPFO").json()["compliances"]) == 5
    workspace = client.post("/company", json={"name": "Synthetic employer", "context": {"pan": "ABCDE1234F"}}).json()["workspace_id"]
    payload = {"workspace_id": workspace, "domain": "EPFO", "requested_compliances": ["EPFO.ECR"],
               "module_contexts": {"EPFO.ECR": envelope(case)}}
    result = client.post("/assessment", json=payload)
    assert result.status_code == 200, result.text
    body = result.json()
    identifier = body["assessment_id"]
    assert body["modules"][0]["canonical_id"] == "EPFO.ECR"
    assert body["overall_readiness"] == "REVIEW_REQUIRED"
    assert client.post("/orchestration", json=payload).json()["input_fingerprint"] == body["input_fingerprint"]
    for endpoint in ("findings", "critic", "remediation", "approval"):
        assert client.get(f"/{endpoint}/{identifier}").status_code == 200
    report = client.post(f"/report/{identifier}").json()["report"]
    assert "ABCDE1234F" not in json.dumps(report)
    assert "not verified" in report["limitations_disclaimer"]
    assert client.get(f"/report/{identifier}/export/pdf").content.startswith(b"%PDF")
    assert client.get(f"/report/{identifier}/export/docx").content.startswith(b"PK")
    invalid = deepcopy(payload)
    invalid["module_contexts"] = "ABCDE1234F"
    response = client.post("/assessment", json=invalid)
    assert response.status_code == 422 and "ABCDE1234F" not in response.text
    restored = ProductService(tmp_path, enable_epfo=False)
    monkeypatch.setattr(main, "product", restored)
    assert client.get("/compliances?domain=EPFO").json()["compliances"] == []
    assert client.get(f"/assessment/{identifier}").status_code == 200
    assert client.get(f"/report/{identifier}/export/pdf").status_code == 200
    assert client.post("/assessment", json=payload).status_code == 400
    assert restored.workflow(identifier).assessment.overall_readiness == "REVIEW_REQUIRED"


def test_epfo_llm_inputs_and_provider_errors_are_redacted(case):
    from agents.conversational_agent import ConversationalAgent
    from core.conversation_models import ConversationSession
    from llm.base import LLMProviderError
    seen = []
    class Provider:
        def generate(self, messages, *args):
            text = json.dumps([asdict(m) for m in messages])
            seen.append(text)
            raise LLMProviderError("provider echoed ABCDE1234F")
    agent = ConversationalAgent(Provider())
    session = ConversationSession(selected_domain="EPFO", module_contexts={"EPFO.UAN": EPFOAssessmentContext.from_mapping(envelope(case))})
    reply = agent.chat("Explain EPFO UAN 100000000001 PAN ABCDE1234F for Rahul Sharma", session)
    assert seen and all(secret not in seen[0] for secret in ("100000000001", "ABCDE1234F", "Rahul Sharma"))
    assert "ABCDE1234F" not in json.dumps(asdict(reply))
    assert "ABCDE1234F" not in json.dumps([asdict(a) for a in agent.audit_trail(session)], default=str)


@pytest.mark.parametrize("field,value", [("payment_date", "2026-02-30"), ("period", "2026-13"),
    ("paid_amount", False), ("paid_amount", "not money")])
def test_invalid_contribution_values_are_not_missing(case, field, value):
    case["evidence"]["contribution"][field] = value
    result = get_assessor("EPFO.CONTRIBUTION")(**envelope(case))
    assert result["readiness"] == "NOT_READY_FOR_FILING"
    assert not any(f["rule_id"].endswith("ASSESSMENT_ERROR") for f in result["findings"])


def test_wrong_native_context_and_duplicate_selection_fail_safely(case):
    service = OrchestrationService(build_platform_registry(enable_epfo=True))
    result = service.orchestrate(OrchestrationRequest(domain="EPFO", module_contexts={"EPFO.ECR": "bad"}))
    assert result.overall_readiness == "REVIEW_REQUIRED"
    with pytest.raises(ValueError):
        service.orchestrate(request(case, ["EPFO.ECR", "EPFO_ECR"]))
    with pytest.raises(ValueError):
        assess_epfo(**envelope(case), compliance_ids=["EPFO.ECR", "EPFO.ECR"])
    with pytest.raises(ValueError, match="override options"):
        req = request(case)
        req.module_options = {"EPFO.ECR": {"compliance_id": "EPFO.REGISTRATION"}}
        service.orchestrate(req)
    with pytest.raises(ValueError) as error:
        service.orchestrate(OrchestrationRequest(domain="EPFO", requested_compliances=["ABCDE1234F"]))
    assert "ABCDE1234F" not in str(error.value)


def test_member_population_and_period_conflicts_require_attention(case):
    case["evidence"]["uan_records"].pop()
    case["evidence"]["contribution"]["period"] = "2026-08"
    result = get_assessor("EPFO.CONTRIBUTION")(**envelope(case))
    codes = {f["rule_id"].split(".")[-1] for f in result["findings"]}
    assert {"CROSS_PERIOD", "MEMBER_SET_MISMATCH"} <= codes


def test_empty_schema_totals_remain_unknown():
    from domains.epfo.schemas.ecr import ECRData
    assert ECRData().calculate_totals()["total_contribution"] is None


def test_epfo_catalog_tracks_active_registry(case):
    from services.conversation_tools import ToolContext, AssessmentStore, build_tool_registry
    from services.agentic_workflow_service import AgenticWorkflowService
    from core.conversation_models import ConversationSession
    registry = build_platform_registry(enable_epfo=True)
    ctx = ToolContext(ConversationSession(), AssessmentStore(), AgenticWorkflowService(OrchestrationService(registry)), registry)
    result = build_tool_registry().execute("list_supported_domains", {}, ctx)
    assert result.ok
    assert any(row.get("domain") == "EPFO" and row.get("status") == "IMPLEMENTED"
               for row in result.data["entries"])
