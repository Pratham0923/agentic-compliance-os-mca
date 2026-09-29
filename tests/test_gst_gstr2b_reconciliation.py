"""
tests/test_gst_gstr2b_reconciliation.py

Deterministic test suite for the GSTR-2B vs Purchase Register inward reconciliation pipeline.
Verifies:
1. Multi-tier matching engine execution:
   - Tier 1: Exact matching (GSTIN, document number, document nature).
   - Tier 2: Normalized document number matching (stripping prefixes, separators, leading zeros).
   - Tier 3: Fuzzy Levenshtein matching within acceptable edit distance and date proximity.
2. Statutory credit eligibility checks:
   - Section 16(2)(aa) & Rule 36(4): Reflection in GSTR-2B requirement.
   - Value mismatches exceeding statutory tolerances.
   - Section 16(4) time-barred credit flags (30th November cutoff).
   - Section 17(5) blocked credit flags and ineligible POS restrictions.
   - Supplier filing compliance (GSTR-1/IFF submission verification).
   - Unavailed eligible ITC discovery in Form GSTR-2B.
3. Precedence constraints and mandatory evaluation slot coverage.
"""

from decimal import Decimal
import pytest

from core.models import DocumentRecord
from core.orchestration_models import ApplicabilityStatus
from domains.gst.compliance.gstr2b_recon.applicability import (
    assess_gstr2b_recon_applicability,
)
from domains.gst.compliance.gstr2b_recon.schema import (
    DocumentNature,
    GSTR2BItem,
    GSTR2BReconContext,
    GSTR2BReconEvidence,
    GSTR2BReconFacts,
    GSTR2BReconSummary,
    MatchStatus,
    PurchaseRegisterItem,
    ReconciledItemPair,
)
from domains.gst.compliance.gstr2b_recon.validators import (
    run_gstr2b_recon_validators,
    validate_ineligible_itc_flags,
    validate_itc_value_mismatches,
    validate_missing_in_2b_itc_risk,
    validate_supplier_filing_status,
    validate_unclaimed_gstr2b_supplies,
)
from domains.gst.context import (
    GSTFilingFrequency,
    GSTPeriod,
    GSTRegistrationProfile,
    GSTTaxpayerType,
)
from domains.gst.evidence.adapters import build_inward_reconciliation_pipeline
from domains.gst.evidence.reconciliation import MatchTier, ReconciliationOutcome
from domains.gst.workflows.gstr2b_recon_pipeline import (
    GSTR2BReconPipelinePayload,
    run_gstr2b_recon_pipeline,
)


@pytest.fixture
def sample_profile() -> GSTRegistrationProfile:
    return GSTRegistrationProfile(
        gstin="29ABCDE1234F1Z5",
        legal_name="Nexis Industrial Robotics Private Limited",
        trade_name="Nexis Robotics",
        state_code="29",
        taxpayer_type=GSTTaxpayerType.REGULAR,
        filing_frequency=GSTFilingFrequency.MONTHLY,
        is_e_invoicing_applicable=True,
    )


@pytest.fixture
def sample_period() -> GSTPeriod:
    return GSTPeriod(
        period_code="082026",
        financial_year="2026-27",
        month=8,
        year=2026,
    )


class TestGSTR2BApplicability:
    """Verifies taxpayer eligibility for Section 16(2)(aa) auto-drafted ITC reconciliation."""

    def test_regular_taxpayer_applicable(self, sample_profile: GSTRegistrationProfile):
        res = assess_gstr2b_recon_applicability(sample_profile)
        assert res.status == ApplicabilityStatus.APPLICABLE
        assert "INWARD_ITC_RECON" in res.applicable_branches

    def test_composition_taxpayer_exempt(self, sample_profile: GSTRegistrationProfile):
        sample_profile.taxpayer_type = GSTTaxpayerType.COMPOSITION
        res = assess_gstr2b_recon_applicability(sample_profile)
        assert res.status == ApplicabilityStatus.NOT_APPLICABLE


class TestMultiTierMatchingEngine:
    """Verifies exact, normalized, and fuzzy matching tiers across inward supplies."""

    def test_tier_1_exact_match(self):
        pr = [
            PurchaseRegisterItem(
                entry_id="PR-01",
                supplier_gstin="27AAACB2234C1Z8",
                document_number="INV101",
                document_type=DocumentNature.INVOICE,
                document_date="2026-08-05",
                taxable_value=Decimal("10000.00"),
                igst_amount=Decimal("1800.00"),
            )
        ]
        b2 = [
            GSTR2BItem(
                supplier_gstin="27AAACB2234C1Z8",
                document_number="INV101",
                document_type=DocumentNature.INVOICE,
                document_date="2026-08-05",
                taxable_value=Decimal("10000.00"),
                igst_amount=Decimal("1800.00"),
                itc_availability="Y",
                supplier_filing_status="Y",
            )
        ]

        engine = build_inward_reconciliation_pipeline(pr, b2)
        pairs, metrics = engine.execute()

        assert len(pairs) == 1
        assert pairs[0].outcome == ReconciliationOutcome.EXACT_MATCH
        assert pairs[0].tier == MatchTier.TIER_1_EXACT
        assert metrics.exact_matches_count == 1

    def test_tier_2_normalized_document_number_match(self):
        pr = [
            PurchaseRegisterItem(
                entry_id="PR-02",
                supplier_gstin="27AAACB2234C1Z8",
                document_number="INV/2026/0891",  # ERP formatted
                document_type=DocumentNature.INVOICE,
                document_date="2026-08-05",
                taxable_value=Decimal("10000.00"),
                igst_amount=Decimal("1800.00"),
            )
        ]
        b2 = [
            GSTR2BItem(
                supplier_gstin="27AAACB2234C1Z8",
                document_number="INV20260891",  # Portal stripped
                document_type=DocumentNature.INVOICE,
                document_date="2026-08-05",
                taxable_value=Decimal("10000.00"),
                igst_amount=Decimal("1800.00"),
                itc_availability="Y",
                supplier_filing_status="Y",
            )
        ]

        engine = build_inward_reconciliation_pipeline(pr, b2)
        pairs, metrics = engine.execute()

        assert len(pairs) == 1
        assert pairs[0].outcome == ReconciliationOutcome.NORMALIZED_MATCH
        assert pairs[0].tier == MatchTier.TIER_2_NORMALIZED
        assert metrics.normalized_matches_count == 1

    def test_tier_3_fuzzy_levenshtein_match(self):
        pr = [
            PurchaseRegisterItem(
                entry_id="PR-03",
                supplier_gstin="27AAACB2234C1Z8",
                document_number="BP-26-4402",
                document_type=DocumentNature.INVOICE,
                document_date="2026-08-11",
                taxable_value=Decimal("10000.00"),
                igst_amount=Decimal("1800.00"),
            )
        ]
        b2 = [
            GSTR2BItem(
                supplier_gstin="27AAACB2234C1Z8",
                document_number="BP26442",  # Single transposition/deletion (Levenshtein distance = 1)
                document_type=DocumentNature.INVOICE,
                document_date="2026-08-12",  # Within 30-day proximity window
                taxable_value=Decimal("10000.00"),
                igst_amount=Decimal("1800.00"),
                itc_availability="Y",
                supplier_filing_status="Y",
            )
        ]

        engine = build_inward_reconciliation_pipeline(pr, b2)
        pairs, metrics = engine.execute()

        assert len(pairs) == 1
        assert pairs[0].outcome == ReconciliationOutcome.FUZZY_MATCH
        assert pairs[0].tier == MatchTier.TIER_3_FUZZY
        assert metrics.fuzzy_matches_count == 1


class TestStatutoryITCValidators:
    """Verifies deterministic statutory checks under Section 16 and Rule 36(4)."""

    def test_missing_in_2b_itc_risk_failure(
        self, sample_profile: GSTRegistrationProfile, sample_period: GSTPeriod
    ):
        pr_item = PurchaseRegisterItem(
            entry_id="PR-101",
            supplier_gstin="06CCCCD1122E1Z4",
            document_number="DC-INV-104",
            document_type=DocumentNature.INVOICE,
            taxable_value=Decimal("10000000.00"),
            igst_amount=Decimal("2800000.00"),
        )
        pair = ReconciledItemPair(
            pair_id="REC-01",
            match_status=MatchStatus.IN_PR_NOT_IN_2B,
            purchase_item=pr_item,
            gstr2b_item=None,
            tax_variance=Decimal("2800000.00"),
        )
        facts = GSTR2BReconFacts(
            gstin=sample_profile.gstin,
            tax_period=sample_period,
            reconciled_items=[pair],
            summary=GSTR2BReconSummary(itc_at_risk_missing_in_2b=Decimal("2800000.00")),
        )
        context = GSTR2BReconContext(profile=sample_profile, current_period=sample_period, facts=facts)

        findings = validate_missing_in_2b_itc_risk(context)
        assert len(findings) == 1
        assert findings[0].rule_id == "GST.GSTR2B_RECON.SEC16_2_AA.MISSING_IN_2B"
        assert findings[0].outcome == "FAIL"
        assert findings[0].severity == "HIGH"
        assert "DC-INV-104" in findings[0].message

    def test_value_mismatch_exceeding_tolerance_failure(
        self, sample_profile: GSTRegistrationProfile, sample_period: GSTPeriod
    ):
        pr = PurchaseRegisterItem(
            entry_id="PR-102",
            supplier_gstin="29BBBCB7788D1Z9",
            document_number="TE-26-8801",
            document_type=DocumentNature.INVOICE,
            taxable_value=Decimal("15000000.00"),
            cgst_amount=Decimal("1350000.00"),
            sgst_amount=Decimal("1350000.00"),
        )
        b2 = GSTR2BItem(
            supplier_gstin="29BBBCB7788D1Z9",
            document_number="TE268801",
            document_type=DocumentNature.INVOICE,
            taxable_value=Decimal("10000000.00"),
            cgst_amount=Decimal("900000.00"),
            sgst_amount=Decimal("900000.00"),
            itc_availability="Y",
            supplier_filing_status="Y",
        )
        pair = ReconciledItemPair(
            pair_id="REC-02",
            match_status=MatchStatus.TAX_VALUE_MISMATCH,
            purchase_item=pr,
            gstr2b_item=b2,
            tax_variance=Decimal("900000.00"),  # Excess claim: 27L PR vs 18L 2B
        )
        facts = GSTR2BReconFacts(
            gstin=sample_profile.gstin,
            tax_period=sample_period,
            reconciled_items=[pair],
            summary=GSTR2BReconSummary(),
        )
        context = GSTR2BReconContext(profile=sample_profile, current_period=sample_period, facts=facts)

        findings = validate_itc_value_mismatches(context)
        assert len(findings) == 1
        assert findings[0].rule_id == "GST.GSTR2B_RECON.VALUE_MISMATCH"
        assert findings[0].outcome == "FAIL"
        assert "exceeds" in findings[0].message

    def test_ineligible_itc_flag_failure(
        self, sample_profile: GSTRegistrationProfile, sample_period: GSTPeriod
    ):
        pr = PurchaseRegisterItem(
            entry_id="PR-103",
            supplier_gstin="24EEEFE3344F1Z8",
            document_number="VE/2024/099",
            document_type=DocumentNature.INVOICE,
            document_date="2024-11-10",
            taxable_value=Decimal("5000000.00"),
            igst_amount=Decimal("900000.00"),
        )
        b2 = GSTR2BItem(
            supplier_gstin="24EEEFE3344F1Z8",
            document_number="VE2024099",
            document_type=DocumentNature.INVOICE,
            document_date="2024-11-10",
            taxable_value=Decimal("5000000.00"),
            igst_amount=Decimal("900000.00"),
            itc_availability="N",
            itc_ineligibility_reason="ITC time-barred under Section 16(4)",
            supplier_filing_status="Y",
        )
        pair = ReconciledItemPair(
            pair_id="REC-03",
            match_status=MatchStatus.ITC_INELIGIBLE_IN_2B,
            purchase_item=pr,
            gstr2b_item=b2,
        )
        facts = GSTR2BReconFacts(
            gstin=sample_profile.gstin,
            tax_period=sample_period,
            reconciled_items=[pair],
            summary=GSTR2BReconSummary(ineligible_itc_in_2b=Decimal("900000.00")),
        )
        context = GSTR2BReconContext(profile=sample_profile, current_period=sample_period, facts=facts)

        findings = validate_ineligible_itc_flags(context)
        assert len(findings) == 1
        assert findings[0].rule_id == "GST.GSTR2B_RECON.INELIGIBLE_ITC"
        assert findings[0].outcome == "FAIL"
        assert "Section 16(4)" in findings[0].message

    def test_supplier_gstr1_not_filed_failure(
        self, sample_profile: GSTRegistrationProfile, sample_period: GSTPeriod
    ):
        pr = PurchaseRegisterItem(
            entry_id="PR-104",
            supplier_gstin="29BBBCB7788D1Z9",
            document_number="TE-26-8801",
            document_type=DocumentNature.INVOICE,
            taxable_value=Decimal("10000000.00"),
            igst_amount=Decimal("1800000.00"),
        )
        b2 = GSTR2BItem(
            supplier_gstin="29BBBCB7788D1Z9",
            document_number="TE268801",
            document_type=DocumentNature.INVOICE,
            taxable_value=Decimal("10000000.00"),
            igst_amount=Decimal("1800000.00"),
            itc_availability="Y",
            supplier_filing_status="N",  # Supplier has not submitted Form GSTR-1
        )
        pair = ReconciledItemPair(
            pair_id="REC-04",
            match_status=MatchStatus.SUPPLIER_GSTR1_NOT_FILED,
            purchase_item=pr,
            gstr2b_item=b2,
        )
        facts = GSTR2BReconFacts(
            gstin=sample_profile.gstin,
            tax_period=sample_period,
            reconciled_items=[pair],
            summary=GSTR2BReconSummary(supplier_unfiled_itc=Decimal("1800000.00")),
        )
        context = GSTR2BReconContext(profile=sample_profile, current_period=sample_period, facts=facts)

        findings = validate_supplier_filing_status(context)
        assert len(findings) == 1
        assert findings[0].rule_id == "GST.GSTR2B_RECON.SUPPLIER_GSTR1_UNFILED"
        assert findings[0].outcome == "FAIL"

    def test_unclaimed_gstr2b_supplies_info(
        self, sample_profile: GSTRegistrationProfile, sample_period: GSTPeriod
    ):
        b2 = GSTR2BItem(
            supplier_gstin="33AACCE9988D1Z2",
            document_number="CFT/AUG/012",
            document_type=DocumentNature.INVOICE,
            taxable_value=Decimal("800000.00"),
            igst_amount=Decimal("144000.00"),
            itc_availability="Y",
            supplier_filing_status="Y",
        )
        pair = ReconciledItemPair(
            pair_id="REC-05",
            match_status=MatchStatus.IN_2B_NOT_IN_PR,
            purchase_item=None,
            gstr2b_item=b2,
        )
        facts = GSTR2BReconFacts(
            gstin=sample_profile.gstin,
            tax_period=sample_period,
            reconciled_items=[pair],
            summary=GSTR2BReconSummary(unclaimed_itc_in_2b_not_in_pr=Decimal("144000.00")),
        )
        context = GSTR2BReconContext(profile=sample_profile, current_period=sample_period, facts=facts)

        findings = validate_unclaimed_gstr2b_supplies(context)
        assert len(findings) == 1
        assert findings[0].rule_id == "GST.GSTR2B_RECON.UNCLAIMED_IN_PR"
        assert findings[0].outcome == "INFO"
        assert "144,000.00" in findings[0].message


class TestGSTR2BReconPipelineEndToEnd:
    """Verifies complete execution of run_gstr2b_recon_pipeline."""

    def test_fully_reconciled_case_execution(
        self, sample_profile: GSTRegistrationProfile, sample_period: GSTPeriod
    ):
        pr_items = [
            PurchaseRegisterItem(
                entry_id="PR-01",
                supplier_gstin="27AAACB2234C1Z8",
                document_number="INV/2026/0891",
                document_type=DocumentNature.INVOICE,
                document_date="2026-08-04",
                taxable_value=Decimal("15000000.00"),
                igst_amount=Decimal("2700000.00"),
                total_value=Decimal("17700000.00"),
            )
        ]
        gstr2b_items = [
            GSTR2BItem(
                supplier_gstin="27AAACB2234C1Z8",
                document_number="INV20260891",
                document_type=DocumentNature.INVOICE,
                document_date="2026-08-04",
                taxable_value=Decimal("15000000.00"),
                igst_amount=Decimal("2700000.00"),
                total_value=Decimal("17700000.00"),
                itc_availability="Y",
                supplier_filing_status="Y",
            )
        ]
        docs = [
            DocumentRecord(
                document_id="DOC-PR-01",
                file_name="PurchaseRegister_AUG2026.xlsx",
                document_role="gst_purchase_register",
            ),
            DocumentRecord(
                document_id="DOC-2B-01",
                file_name="GSTR2B_AUG2026.json",
                document_role="gst_gstr2b_portal_json",
            ),
        ]

        payload = GSTR2BReconPipelinePayload(
            profile=sample_profile,
            period=sample_period,
            documents=docs,
            purchase_register_items=pr_items,
            gstr2b_items=gstr2b_items,
        )

        res = run_gstr2b_recon_pipeline(payload)

        assert res.is_success is True
        assert res.coverage_complete is True
        assert res.summary is not None
        assert res.summary.matched_invoices_count == 1
        assert res.summary.missing_in_2b_count == 0
        assert res.summary.itc_at_risk_missing_in_2b == Decimal("0.00")
        assert not any(f.outcome == "FAIL" for f in res.findings)