"""Audit trail and phase-boundary checks for the ADT-1 foundation."""

import ast
import hashlib
import json
from pathlib import Path
from urllib.parse import urlparse

from domains.mca.compliance.adt1.schema import LegalGateID


ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "domains/mca/compliance/adt1"
LEGAL = ROOT / "domains/mca/legal/adt1"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_approved_rule_ids_have_bounded_implementation_and_four_way_contracts():
    expected = {
        f"ADT1-{group}-{i:03}"
        for group, count in {"APP": 2, "AUTH": 3, "DEAD": 3, "DOC": 4, "AUD": 4,
                             "DATE": 3, "TEN": 1, "CONS": 1, "ELIG": 2, "PREV": 3,
                             "FORM": 3, "XDOC": 2, "STRUCT": 3}.items()
        for i in range(1, count + 1)
    }
    rules = read(MODULE / "rule_inventory.json")["rules"]
    assert {r["rule_id"] for r in rules} == expected
    assert len(rules) == len(expected) == 34
    for r in rules:
        assert r["implementation_status"] == ("REVIEW_GATED" if r["rule_id"] in {
            "ADT1-AUTH-002", "ADT1-AUTH-003", "ADT1-DOC-004", "ADT1-TEN-001",
            "ADT1-ELIG-002", "ADT1-PREV-002", "ADT1-PREV-003"} else "IMPLEMENTED")
        assert r["implemented_behavior"]
        assert r["legal_review_required"] == bool(r["legal_review_gate_ids"])
        assert r["consistency_status"] in {"LEGAL_MATCH", "LEGAL_AMBIGUITY", "INTERNAL_POLICY_ONLY"}
        assert set(r["outcomes"]) == {"PASS", "FAIL", "REVIEW", "NOT_APPLICABLE"}
        assert all(r["outcomes"].values())
        assert r["future_outcome_if_material_unresolved"] == "REVIEW"
        if r["legal_review_gate_ids"]:
            assert r["legal_review_status"] == "NEEDS_LEGAL_REVIEW"


def test_all_eleven_gates_agree_across_schema_manifest_and_registry():
    manifest = read(LEGAL / "source_manifest.json")
    sources = read(MODULE / "sources.json")
    assert sources["sources"] == manifest["sources"]
    assert sources["legal_review_gates"] == manifest["legal_review_gates"]
    gates = manifest["legal_review_gates"]
    expected = {g.value for g in LegalGateID}
    assert expected == {f"ADT-LR-{i:02}" for i in range(1, 12)}
    assert len(gates) == 11 and {g["gate_id"] for g in gates} == expected
    assert all(g["status"] == "NEEDS_LEGAL_REVIEW" and g["future_outcome_if_material"] == "REVIEW"
               for g in gates)
    for name, key in [("rule_inventory.json", "rules"), ("document_profiles.json", "profiles")]:
        for record in read(MODULE / name)[key]:
            assert set(record["legal_review_gate_ids"]) <= expected


def test_citations_reference_verified_official_sources_not_rejected_artifacts():
    sources = {s["source_id"]: s for s in read(MODULE / "sources.json")["sources"]}
    allowed = {"www.indiacode.nic.in", "indiacode.gov.in", "www.mca.gov.in", "egazette.gov.in"}
    assert all(urlparse(s["source_url"]).hostname in allowed for s in sources.values())
    for name, key in [("rule_inventory.json", "rules"), ("document_profiles.json", "profiles")]:
        for record in read(MODULE / name)[key]:
            for sid in record["source_ids"]:
                assert sources[sid]["status"] == "VERIFIED_WITH_LIMITS"
                assert sources[sid]["local_file"].endswith(".pdf")
    rules = read(MODULE / "rule_inventory.json")["rules"]
    for r in rules:
        if r["provenance_category"] in {"DIRECT_STATUTORY", "DIRECT_RULE", "FORM_REQUIREMENT"}:
            assert r["source_ids"]


def test_preserved_artifacts_have_valid_hashes_sizes_and_safe_relative_paths():
    manifest = read(LEGAL / "source_manifest.json")
    artifacts = [s for s in manifest["sources"] if s["local_file"]] + manifest["supporting_artifacts"]
    for artifact in artifacts:
        p = (LEGAL / artifact["local_file"]).resolve()
        assert p.is_relative_to((LEGAL / "sources").resolve())
        data = p.read_bytes()
        assert len(data) == artifact["bytes"]
        assert hashlib.sha256(data).hexdigest() == artifact["sha256"]
        if p.suffix == ".pdf":
            assert data.startswith(b"%PDF-") and artifact["pages"] > 0
    copied = LEGAL / "sources/companies_act_consolidated.pdf"
    assert copied.read_bytes() == (ROOT / "domains/mca/legal/mgt7/sources/companies_act_consolidated.pdf").read_bytes()


def test_wrong_2018_attachment_and_inaccessible_kit_cannot_be_claimed_verified():
    m = read(LEGAL / "source_manifest.json")
    s = {r["source_id"]: r for r in m["sources"]}
    assert s["ADT-S10"]["status"] == "REJECTED_METADATA_CONTENT_MISMATCH"
    assert s["ADT-S10"]["verified_propositions"] == []
    assert s["ADT-S03"]["status"] == "NEEDS_LEGAL_REVIEW"
    assert s["ADT-S05"]["local_file"] is None
    assert s["ADT-S05"]["status"] == "NEEDS_LEGAL_REVIEW"
    assert s["ADT-S06"]["status"] == "NOT_OPERATIVE_AUTHORITY"
    assert m["legal_clearance"] == "PARTIAL"
    assert not m["live_mca_form_package_verified"]
    assert not m["subsequent_amendment_search_exhaustive"]


def test_profiles_do_not_invent_universal_resolution_or_certificate_uploads():
    data = read(MODULE / "document_profiles.json")
    p = {r["profile_id"]: r for r in data["profiles"]}
    assert {r["profile_id"] for r in p.values()
            if r["form_attachment_requirement"] == "MANDATORY_IN_VERIFIED_2025_FORM"} == {
                "COMPANY_INTIMATION", "AUDITOR_CONSENT"}
    for key in ["BOARD_RESOLUTION", "MEMBER_AGM_RESOLUTION", "ELIGIBILITY_CERTIFICATE"]:
        assert p[key]["form_attachment_requirement"].startswith("NOT_ASSERTED")
    for key in ["RESIGNATION_LETTER", "CG_APPOINTMENT_ORDER"]:
        assert p[key]["form_attachment_requirement"] == "UNRESOLVED_CONDITIONAL"
        assert "ADT-LR-06" in p[key]["legal_review_gate_ids"]
    supported = {"ADT1_DRAFT", "COMPANY_INTIMATION", "AUDITOR_CONSENT", "ELIGIBILITY_CERTIFICATE", "BOARD_RESOLUTION", "MEMBER_AGM_RESOLUTION"}
    assert all(r["implementation_status"] == ("IMPLEMENTED" if r["profile_id"] in supported else "REVIEW_GATED") for r in p.values())


def test_phase_five_six_modules_leave_schema_and_shared_architecture_intact():
    assert {p.name for p in MODULE.glob("*.py")} == {"__init__.py", "schema.py", "applicability.py", "deadlines.py", "document_intake.py", "evidence_extraction.py", "assessment.py", "validators.py", "cross_validators.py", "document_validators.py", "mandatory.py"}
    assert (ROOT / "domains/mca/workflows/adt1_pipeline.py").exists()
    tree = ast.parse((MODULE / "schema.py").read_text(encoding="utf-8"))
    assert not any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) for n in ast.walk(tree))
    imports = [n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
    assert not any(m and (m.startswith("domains.mca.compliance.aoc4") or m.startswith("domains.mca.compliance.mgt7")) for m in imports)
