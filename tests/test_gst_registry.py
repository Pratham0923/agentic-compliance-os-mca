"""
tests/test_gst_registry.py

Deterministic test suite verifying the integrity and statutory traceability of the
GST Rule Registry, Legal Source Manifest, Document Profiles, and Rule Inventories.

Checks enforced:
1. Master registry (`gst_rules.json`) completeness and schema compliance.
2. Citation validity: Every rule's `legal_source_ids` must resolve to an authoritative entry in `source_manifest.json`.
3. Import resolution: Every `evaluator` string path must resolve to a callable Python function.
4. Bidirectional mapping: Module-specific `rule_inventory.json` files must remain in exact sync with `gst_rules.json`.
5. Document profiles: Accepted document schemas and aliases must map to recognized `GSTDocumentRole` enums.
"""

import importlib
import json
from pathlib import Path
from typing import Any, Callable, Dict, List, Set

import pytest

from domains.gst.evidence.document_roles import GSTDocumentRole, normalize_role_name

ROOT_DIR = Path(__file__).resolve().parents[1]
RULES_PATH = ROOT_DIR / "domains" / "gst" / "rules" / "gst_rules.json"
MANIFEST_PATH = ROOT_DIR / "domains" / "gst" / "legal" / "source_manifest.json"

MODULE_DIRS = {
    "GST.GSTR2B_RECON": ROOT_DIR / "domains" / "gst" / "compliance" / "gstr2b_recon",
    "GST.GSTR1_3B_RECON": ROOT_DIR / "domains" / "gst" / "compliance" / "gstr1_3b_recon",
}


@pytest.fixture(scope="module")
def gst_rules() -> Dict[str, Any]:
    """Loads the master compiled GST rules registry."""
    assert RULES_PATH.exists(), f"Missing master rules registry at {RULES_PATH}"
    with open(RULES_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def source_manifest() -> Dict[str, Any]:
    """Loads the master legal source manifest."""
    assert MANIFEST_PATH.exists(), f"Missing legal source manifest at {MANIFEST_PATH}"
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


class TestGSTRulesIntegrity:
    """Validates structural correctness and legal integrity of `gst_rules.json`."""

    def test_manifest_metadata(self, gst_rules: Dict[str, Any]):
        assert gst_rules.get("system_id") == "AGENTIC-COMPLIANCE-OS"
        assert gst_rules.get("domain") == "GST"
        assert isinstance(gst_rules.get("modules"), list)
        assert len(gst_rules.get("modules", [])) >= 2

    def test_rule_uniqueness_and_keys(self, gst_rules: Dict[str, Any]):
        rules: List[Dict[str, Any]] = gst_rules.get("rules", [])
        assert len(rules) > 0, "No rules registered in master registry"

        seen_rule_ids: Set[str] = set()
        required_keys = {
            "rule_id",
            "module_id",
            "category",
            "name",
            "description",
            "inputs",
            "condition",
            "outcome",
            "severity",
            "legal_source_ids",
            "evaluator",
        }

        for rule in rules:
            rule_id = rule.get("rule_id")
            assert rule_id, "Encountered rule without rule_id"
            assert rule_id not in seen_rule_ids, f"Duplicate rule_id detected: {rule_id}"
            seen_rule_ids.add(rule_id)

            missing_keys = required_keys - set(rule.keys())
            assert not missing_keys, f"Rule '{rule_id}' missing required schema keys: {missing_keys}"

            assert rule["category"] in {"INWARD_ITC", "OUTWARD_LIABILITY", "META_COVERAGE"}
            assert rule["outcome"] in {"PASS", "FAIL", "REVIEW", "INFO"}
            assert rule["severity"] in {"HIGH", "MEDIUM", "LOW", "INFO"}
            assert isinstance(rule["inputs"], list)
            assert isinstance(rule["legal_source_ids"], list)
            assert len(rule["legal_source_ids"]) > 0, f"Rule '{rule_id}' has no legal sources mapped"

    def test_legal_source_citations_exist(
        self, gst_rules: Dict[str, Any], source_manifest: Dict[str, Any]
    ):
        """Ensures every rule cites authoritative IDs defined in source_manifest.json."""
        known_sources: Set[str] = set(source_manifest.get("sources", {}).keys())
        assert len(known_sources) > 0, "Source manifest contains no registered legal sources"

        for rule in gst_rules.get("rules", []):
            rule_id = rule["rule_id"]
            for src_id in rule["legal_source_ids"]:
                assert src_id in known_sources, (
                    f"Rule '{rule_id}' cites unmanifested legal source ID: '{src_id}'. "
                    f"Ensure it is defined in {MANIFEST_PATH}"
                )

    def test_evaluator_functions_resolvable(self, gst_rules: Dict[str, Any]):
        """Verifies that all Python evaluator paths can be dynamically imported and are callable."""
        for rule in gst_rules.get("rules", []):
            rule_id = rule["rule_id"]
            evaluator_path: str = rule["evaluator"]

            module_name, func_name = evaluator_path.rsplit(".", 1)
            try:
                mod = importlib.import_module(module_name)
            except ImportError as exc:
                pytest.fail(
                    f"Rule '{rule_id}' specifies unresolvable evaluator module: '{module_name}'. Error: {exc}"
                )

            assert hasattr(mod, func_name), (
                f"Evaluator function '{func_name}' not found in module '{module_name}' for rule '{rule_id}'"
            )
            func: Callable = getattr(mod, func_name)
            assert callable(func), f"Evaluator attribute '{func_name}' in '{module_name}' is not callable"


class TestModuleInventoryParity:
    """Ensures module-specific rule inventories align symmetrically with the master rule catalog."""

    @pytest.mark.parametrize("module_id, mod_dir", MODULE_DIRS.items())
    def test_module_inventory_sync(
        self, gst_rules: Dict[str, Any], module_id: str, mod_dir: Path
    ):
        inventory_file = mod_dir / "rule_inventory.json"
        assert inventory_file.exists(), f"Rule inventory missing for {module_id} at {inventory_file}"

        with open(inventory_file, "r", encoding="utf-8") as f:
            mod_data = json.load(f)

        mod_rules = mod_data.get("rules", [])
        master_rules = [r for r in gst_rules.get("rules", []) if r.get("module_id") == module_id]

        mod_rule_ids = {r["rule_id"] for r in mod_rules}
        master_rule_ids = {r["rule_id"] for r in master_rules}

        assert mod_rule_ids == master_rule_ids, (
            f"Rule mismatch between {module_id}/rule_inventory.json and master gst_rules.json.\n"
            f"In inventory only: {mod_rule_ids - master_rule_ids}\n"
            f"In master only: {master_rule_ids - mod_rule_ids}"
        )


class TestDocumentProfilesValidation:
    """Verifies document profiles and alias declarations across compliance modules."""

    @pytest.mark.parametrize("module_id, mod_dir", MODULE_DIRS.items())
    def test_document_profiles_valid(self, module_id: str, mod_dir: Path):
        profile_file = mod_dir / "document_profiles.json"
        if not profile_file.exists():
            pytest.skip(f"Document profiles file not present in {mod_dir}")

        with open(profile_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        profiles = data.get("profiles", {})
        assert len(profiles) > 0, f"No document profiles declared for {module_id}"

        for profile_key, profile_info in profiles.items():
            canonical_role = normalize_role_name(profile_key)
            assert canonical_role != GSTDocumentRole.UNKNOWN, (
                f"Profile key '{profile_key}' in {module_id}/document_profiles.json "
                f"could not be resolved to a canonical GSTDocumentRole."
            )

            aliases = profile_info.get("aliases", [])
            assert isinstance(aliases, list)
            for alias in aliases:
                normalized = normalize_role_name(alias)
                assert normalized != GSTDocumentRole.UNKNOWN, (
                    f"Alias '{alias}' under profile '{profile_key}' in {module_id} "
                    f"resolves to GSTDocumentRole.UNKNOWN"
                )