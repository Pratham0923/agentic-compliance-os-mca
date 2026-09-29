"""
tests/test_gst_legal_provenance.py

Deterministic statutory legal provenance and citation verification test suite.
Verifies:
1. Authority & Legal Hierarchy:
   - All citations in `source_manifest.json` map to recognized statutory acts,
     rules, notifications, or internal precedence policies (CGST Act, IGST Act, CGST Rules).
2. Bi-directional Traceability:
   - Every rule in `gst_rules.json` references valid, active `legal_source_ids`.
   - No orphan citations exist without active references in master or module inventories.
3. Provenance Integrity in Runtime Findings:
   - Findings emitted by validators populate statutory legal source references accurately.
   - Diagnostic remediation hints align with statutory remedies (Section 34, 49(4), 75(12), Rule 88C).
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Set
import pytest

from core.models import Finding
from domains.gst.compliance.gstr1_3b_recon.schema import (
    GSTR1To3BReconContext,
    GSTR1To3BReconFacts,
    GSTR1To3BVarianceSummary,
    TaxHeadVariance,
)
from domains.gst.compliance.gstr1_3b_recon.validators import (
    validate_individual_tax_head_variances,
    validate_rule_88c_drc_01b_variance,
)
from domains.gst.compliance.gstr2b_recon.schema import (
    DocumentNature,
    GSTR2BItem,
    GSTR2BReconContext,
    GSTR2BReconFacts,
    GSTR2BReconSummary,
    MatchStatus,
    PurchaseRegisterItem,
    ReconciledItemPair,
)
from domains.gst.compliance.gstr2b_recon.validators import (
    validate_ineligible_itc_flags,
    validate_missing_in_2b_itc_risk,
)
from domains.gst.context import (
    GSTFilingFrequency,
    GSTPeriod,
    GSTRegistrationProfile,
    GSTTaxpayerType,
)

ROOT_DIR = Path(__file__).resolve().parents[1]
RULES_PATH = ROOT_DIR / "domains" / "gst" / "rules" / "gst_rules.json"
MANIFEST_PATH = ROOT_DIR / "domains" / "gst" / "legal" / "source_manifest.json"


@pytest.fixture(scope="module")
def gst_rules() -> Dict[str, Any]:
    with open(RULES_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def source_manifest() -> Dict[str, Any]:
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture
def mock_profile() -> GSTRegistrationProfile:
    return GSTRegistrationProfile(
        gstin="29ABCDE1234F1Z5",
        legal_name="Provenance Audit Ltd",
        trade_name="Provenance Audit",
        state_code="29",
        taxpayer_type=GSTTaxpayerType.REGULAR,
        filing_frequency=GSTFilingFrequency.MONTHLY,
    )


@pytest.fixture
def mock_period() -> GSTPeriod:
    return GSTPeriod(
        period_code="082026",
        financial_year="2026-27",
        month=8,
        year=2026,
    )


class TestSourceManifestHierarchy:
    """Verifies statutory metadata, citation formatting, and source classification."""

    VALID_AUTHORITY_TYPES = {
        "CENTRAL_ACT",
        "INTER_STATE_ACT",
        "CENTRAL_RULES",
        "NOTIFICATION",
        "CIRCULAR",
        "INTERNAL_PRECEDENCE",
    }

    def test_manifest_structure(self, source_manifest: Dict[str, Any]):
        assert source_manifest.get("domain") == "GST"
        assert "sources" in source_manifest
        assert len(source_manifest["sources"]) > 0

    def test_statutory_sources_schema_and_authorities(self, source_manifest: Dict[str, Any]):
        sources = source_manifest.get("sources", {})
        for src_id, meta in sources.items():
            assert "authority_type" in meta, f"Source '{src_id}' missing 'authority_type'"
            assert meta["authority_type"] in self.VALID_AUTHORITY_TYPES, (
                f"Source '{src_id}' has unrecognized authority_type: {meta['authority_type']}"
            )
            assert "citation" in meta, f"Source '{src_id}' missing formal citation string"
            assert "title" in meta, f"Source '{src_id}' missing title"
            assert "statutory_body" in meta, f"Source '{src_id}' missing statutory body"


class TestRuleToSourceCitationTraceability:
    """Verifies that all registered compliance rules resolve to authoritative legal sources."""

    def test_rules_have_registered_sources(
        self, gst_rules: Dict[str, Any], source_manifest: Dict[str, Any]
    ):
        known_sources = set(source_manifest.get("sources", {}).keys())
        for rule in gst_rules.get("rules", []):
            rule_id = rule["rule_id"]
            citations = rule.get("legal_source_ids", [])
            assert len(citations) > 0, f"Rule '{rule_id}' has no legal sources defined"
            for cite in citations:
                assert cite in known_sources, (
                    f"Rule '{rule_id}' references unknown legal citation ID '{cite}'"
                )

    def test_no_orphan_legal_sources(
        self, gst_rules: Dict[str, Any], source_manifest: Dict[str, Any]
    ):
        """Ensures every citation in the manifest is actively exercised by at least one rule."""
        all_cited_sources: Set[str] = set()
        for rule in gst_rules.get("rules", []):
            all_cited_sources.update(rule.get("legal_source_ids", []))

        all_manifest_sources = set(source_manifest.get("sources", {}).keys())
        orphans = all_manifest_sources - all_cited_sources
        assert not orphans, (
            f"The following legal sources in source_manifest.json are unreferenced: {orphans}"
        )


class TestRuntimeFindingProvenance:
    """Verifies that runtime validator outputs embed correct legal basis and remediation provenance."""

    def test_rule_88c_finding_legal_provenance(
        self,
        mock_profile: GSTRegistrationProfile,
        mock_period: GSTPeriod,
        source_manifest: Dict[str, Any],
    ):
        from decimal import Decimal

        summary = GSTR1To3BVarianceSummary(
            total_gstr1_tax=Decimal("18000000.00"),
            total_gstr3b_tax=Decimal("11500000.00"),
            net_tax_variance=Decimal("6500000.00"),
            variance_percentage=Decimal("36.11"),
            drc_01b_triggered=True,
        )
        facts = GSTR1To3BReconFacts(
            gstin=mock_profile.gstin,
            tax_period=mock_period,
            summary=summary,
        )
        ctx = GSTR1To3BReconContext(profile=mock_profile, current_period=mock_period, facts=facts)

        findings = validate_rule_88c_drc_01b_variance(ctx)
        assert len(findings) == 1
        f = findings[0]
        assert f.rule_id == "GST.GSTR1_3B_RECON.RULE88C.DRC01B_THRESHOLD"
        assert "DRC-01B" in f.message
        assert "Rule 88C" in f.remediation_hint or "Rule 59(6)" in f.remediation_hint

        # Legal citations in manifest
        assert "GST-SRC-CGST-RULES-RULE88C" in source_manifest["sources"]
        assert "GST-SRC-CGST-RULES-RULE59-6" in source_manifest["sources"]

    def test_section_75_12_head_variance_provenance(
        self,
        mock_profile: GSTRegistrationProfile,
        mock_period: GSTPeriod,
        source_manifest: Dict[str, Any],
    ):
        from decimal import Decimal

        summary = GSTR1To3BVarianceSummary(
            igst_variance=TaxHeadVariance(
                head="IGST",
                gstr1_amount=Decimal("5000000.00"),
                gstr3b_amount=Decimal("4000000.00"),
                variance=Decimal("1000000.00"),
                is_excess_liability_in_gstr1=True,
            )
        )
        facts = GSTR1To3BReconFacts(
            gstin=mock_profile.gstin,
            tax_period=mock_period,
            summary=summary,
        )
        ctx = GSTR1To3BReconContext(profile=mock_profile, current_period=mock_period, facts=facts)

        findings = validate_individual_tax_head_variances(ctx)
        assert len(findings) == 1
        f = findings[0]
        assert f.rule_id == "GST.GSTR1_3B_RECON.HEAD_VARIANCE"
        assert "Section 75(12)" in f.remediation_hint
        assert "GST-SRC-CGST-ACT-SEC75-12" in source_manifest["sources"]

    def test_sec16_2_aa_and_16_4_inward_provenance(
        self,
        mock_profile: GSTRegistrationProfile,
        mock_period: GSTPeriod,
        source_manifest: Dict[str, Any],
    ):
        from decimal import Decimal

        pr_item = PurchaseRegisterItem(
            entry_id="PR-01",
            supplier_gstin="27AAACB2234C1Z8",
            document_number="INV-01",
            document_type=DocumentNature.INVOICE,
            taxable_value=Decimal("1000000.00"),
            igst_amount=Decimal("180000.00"),
        )
        pair_missing = ReconciledItemPair(
            pair_id="P-01",
            match_status=MatchStatus.IN_PR_NOT_IN_2B,
            purchase_item=pr_item,
            tax_variance=Decimal("180000.00"),
        )
        b2_ineligible = GSTR2BItem(
            supplier_gstin="27AAACB2234C1Z8",
            document_number="INV-02",
            document_type=DocumentNature.INVOICE,
            taxable_value=Decimal("500000.00"),
            igst_amount=Decimal("90000.00"),
            itc_availability="N",
            itc_ineligibility_reason="Section 16(4) time-bar",
        )
        pair_ineligible = ReconciledItemPair(
            pair_id="P-02",
            match_status=MatchStatus.ITC_INELIGIBLE_IN_2B,
            purchase_item=pr_item,
            gstr2b_item=b2_ineligible,
        )

        facts = GSTR2BReconFacts(
            gstin=mock_profile.gstin,
            tax_period=mock_period,
            reconciled_items=[pair_missing, pair_ineligible],
            summary=GSTR2BReconSummary(
                itc_at_risk_missing_in_2b=Decimal("180000.00"),
                ineligible_itc_in_2b=Decimal("90000.00"),
            ),
        )
        ctx = GSTR2BReconContext(profile=mock_profile, current_period=mock_period, facts=facts)

        f_missing = validate_missing_in_2b_itc_risk(ctx)
        f_ineligible = validate_ineligible_itc_flags(ctx)

        assert len(f_missing) == 1
        assert "Section 16(2)(aa)" in f_missing[0].remediation_hint
        assert "GST-SRC-CGST-ACT-SEC16-2-AA" in source_manifest["sources"]

        assert len(f_ineligible) == 1
        assert "Section 16(4)" in f_ineligible[0].message
        assert "GST-SRC-CGST-ACT-SEC16-4" in source_manifest["sources"]