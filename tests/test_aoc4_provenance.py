import json
from pathlib import Path
from urllib.parse import urlparse


ROOT = Path(__file__).resolve().parents[1]
INVENTORY_PATH = ROOT / "domains" / "mca" / "compliance" / "aoc4" / "rule_inventory.json"
SOURCES_PATH = ROOT / "domains" / "mca" / "compliance" / "aoc4" / "sources.json"

ALLOWED_CATEGORIES = {
    "DIRECT_STATUTORY",
    "DIRECT_RULE",
    "FORM_REQUIREMENT",
    "DERIVED_VALIDATION",
    "INTERNAL_CONTROL",
    "NEEDS_LEGAL_REVIEW",
}
SOURCE_REQUIRED_CATEGORIES = {
    "DIRECT_STATUTORY",
    "DIRECT_RULE",
    "FORM_REQUIREMENT",
}
ALLOWED_CONSISTENCY_STATUSES = {
    "LEGAL_MATCH",
    "IMPLEMENTATION_TOO_STRICT",
    "IMPLEMENTATION_TOO_LENIENT",
    "LEGAL_AMBIGUITY",
    "OUTDATED_SOURCE",
    "INTERNAL_POLICY_ONLY",
}
REQUIRED_RULE_FIELDS = {
    "rule_id",
    "title",
    "implemented_behavior",
    "provenance_category",
    "primary_law",
    "section_or_rule",
    "legal_requirement_summary",
    "source_authority",
    "source_url",
    "effective_from",
    "effective_to",
    "source_version_or_notification",
    "legal_review_required",
    "notes",
    "source_ids",
    "consistency_status",
}
REQUIRED_SOURCE_FIELDS = {
    "source_id",
    "title",
    "source_authority",
    "source_url",
    "source_version_or_notification",
    "effective_from",
    "effective_to",
    "status",
}
OFFICIAL_HOSTS = {
    "www.indiacode.nic.in",
    "upload.indiacode.nic.in",
    "www.mca.gov.in",
}


def load_metadata():
    inventory = json.loads(INVENTORY_PATH.read_text(encoding="utf-8"))
    sources = json.loads(SOURCES_PATH.read_text(encoding="utf-8"))
    return inventory, sources


def test_all_32_rules_have_complete_provenance_classification():
    inventory, _ = load_metadata()
    rules = inventory["rules"]
    assert len(rules) == 32
    assert len({rule["rule_id"] for rule in rules}) == 32
    for rule in rules:
        assert REQUIRED_RULE_FIELDS <= rule.keys()
        assert rule["provenance_category"] in ALLOWED_CATEGORIES
        assert rule["consistency_status"] in ALLOWED_CONSISTENCY_STATUSES
        for field in REQUIRED_RULE_FIELDS - {
            "source_url",
            "effective_to",
            "source_ids",
        }:
            assert rule[field] not in (None, "", [])


def test_direct_law_rule_and_form_requirements_reference_sources():
    inventory, _ = load_metadata()
    for rule in inventory["rules"]:
        if rule["provenance_category"] in SOURCE_REQUIRED_CATEGORIES:
            assert rule["source_ids"]


def test_rule_source_references_exist_and_source_ids_are_unique():
    inventory, registry = load_metadata()
    source_ids = [source["source_id"] for source in registry["sources"]]
    assert len(source_ids) == len(set(source_ids))
    known = set(source_ids)
    for rule in inventory["rules"]:
        assert set(rule["source_ids"]) <= known


def test_sources_are_complete_official_and_have_no_placeholder_urls():
    _, registry = load_metadata()
    for source in registry["sources"]:
        assert REQUIRED_SOURCE_FIELDS <= source.keys()
        for field in REQUIRED_SOURCE_FIELDS - {"effective_to"}:
            assert source[field] not in (None, "", [])
        url = source["source_url"]
        parsed = urlparse(url)
        assert parsed.scheme == "https"
        assert parsed.hostname in OFFICIAL_HOSTS
        assert not any(
            placeholder in url.lower()
            for placeholder in ("example.com", "placeholder", "todo", "tbd")
        )


def test_needs_legal_review_is_explicitly_flagged():
    inventory, _ = load_metadata()
    review_rules = [
        rule
        for rule in inventory["rules"]
        if rule["provenance_category"] == "NEEDS_LEGAL_REVIEW"
    ]
    assert review_rules
    assert all(rule["legal_review_required"] is True for rule in review_rules)
