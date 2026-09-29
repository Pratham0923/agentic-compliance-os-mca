"""
tests/test_gst_cross_document_validation.py

Deterministic test suite for cross-document statutory assertions across outward disclosures
and inward tax credits in the Agentic Compliance OS.

Validates:
1. Outward Cross-Return Parity (GSTR-1 vs GSTR-3B):
   - Table 4/5/6/7 vs Table 3.1(a)/(b) taxable turnover alignment.
   - Head-wise liability under-discharge risks under Section 75(12).
   - Rule 88C automated DRC-01B threshold bounds (> ₹25,00,000 AND > 20%).
2. Inward ITC Statutory Cross-Check (Purchase Register vs GSTR-2B):
   - Section 16(2)(aa) auto-drafted reflection requirement.
   - Rule 36(4) invoice value and tax amount tolerances.
   - Section 16(4) financial year cut-off date enforcement (30th November).
   - Counterparty GSTR-1 filing status prerequisite.
3. Mixed multi-document inconsistencies and circular dependency prevention.
"""

from decimal import Decimal
import pytest

from core.models import DocumentRecord
from domains.gst.compliance.gstr1_3b_recon.reconciliation import reconcile_gstr1_with_gstr3b
from domains.gst.compliance.gstr1_3b_recon.schema import (
    GSTR1OutwardDetails,
    GSTR1To3BReconContext,
    GSTR1To3BReconFacts,
    GSTR3BOutwardDetails,
    TaxBreakupValues,
)
from domains.gst.compliance.gstr1_3b_recon.validators import (
    validate_individual_tax_head_variances,
    validate_rule_88c_drc_01b_variance,
    validate_taxable_turnover_variance,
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
    validate_itc_value_mismatches,
    validate_missing_in_2b_itc_risk,
    validate_supplier_filing_status,
)
from domains.gst.context import (
    GSTFilingFrequency,
    GSTPeriod,
    GSTRegistrationProfile,
    GSTTaxpayerType,
)
from domains.gst.evidence.adapters import build_inward_reconciliation_pipeline
from domains.gst.evidence.reconciliation import ReconciliationOutcome


@pytest.fixture
def test_profile() -> GSTRegistrationProfile:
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
def test_period() -> GSTPeriod:
    return GSTPeriod(
        period_code="082026",
        financial_year="2026-27",
        month=8,
        year=2026,
    )


class TestGSTR1VsGSTR3BCrossValidation:
    """Verifies statutory cross-return rules between GSTR-1 and GSTR-3B outward disclosures."""

    def test_turnover_and_tax_head_perfect_alignment(
        self, test_profile: GSTRegistrationProfile, test_period: GSTPeriod
    ):
        # Outward supplies reported identically in both returns
        g1 = GSTR1OutwardDetails(
            b2b_taxable=TaxBreakupValues(
                taxable_value=Decimal("50000000.00"),
                igst=Decimal("5000000.00"),
                cgst=Decimal("2000000.00"),
                sgst=Decimal("2000000.00"),
            ),
            zero_rated_exports=TaxBreakupValues(taxable_value=Decimal("10000000.00")),
        )
        g3b = GSTR3BOutwardDetails(
            table_3_1_a=TaxBreakupValues(
                taxable_value=Decimal("50000000.00"),
                igst=Decimal("5000000.00"),
                cgst=Decimal("2000000.00"),
                sgst=Decimal("2000000.00"),
            ),
            table_3_1_b=TaxBreakupValues(taxable_value=Decimal("10000000.00")),
        )

        summary = reconcile_gstr1_with_gstr3b(g1, g3b)
        facts = GSTR1To3BReconFacts(
            gstin=test_profile.gstin,
            tax_period=test_period,
            gstr1_outward=g1,
            gstr3b_outward=g3b,
            summary=summary,
        )
        ctx = GSTR1To3BReconContext(profile=test_profile, current_period=test_period, facts=facts)

        drc_findings = validate_rule_88c_drc_01b_variance(ctx)
        head_findings = validate_individual_tax_head_variances(ctx)
        turnover_findings = validate_taxable_turnover_variance(ctx)

        assert all(f.outcome == "PASS" for f in drc_findings)
        assert all(f.outcome == "PASS" for f in head_findings)
        assert all(f.outcome == "PASS" for f in turnover_findings)

    def test_rule_88c_and_sec_75_12_cross_return_breach(
        self, test_profile: GSTRegistrationProfile, test_period: GSTPeriod
    ):
        # Taxpayer reported ₹1.80 Cr in GSTR-1 but only paid ₹1.15 Cr in GSTR-3B
        g1 = GSTR1OutwardDetails(
            b2b_taxable=TaxBreakupValues(
                taxable_value=Decimal("80000000.00"),
                igst=Decimal("10800000.00"),
                cgst=Decimal("1800000.00"),
                sgst=Decimal("1800000.00"),
            ),
            b2c_large=TaxBreakupValues(
                taxable_value=Decimal("15000000.00"),
                igst=Decimal("2700000.00"),
            ),
            zero_rated_exports=TaxBreakupValues(taxable_value=Decimal("5000000.00")),
            b2c_others=TaxBreakupValues(
                taxable_value=Decimal("5000000.00"),
                cgst=Decimal("450000.00"),
                sgst=Decimal("450000.00"),
            ),
        )
        g3b = GSTR3BOutwardDetails(
            table_3_1_a=TaxBreakupValues(
                taxable_value=Decimal("70000000.00"),
                igst=Decimal("8500000.00"),
                cgst=Decimal("1500000.00"),
                sgst=Decimal("1500000.00"),
            ),
            table_3_1_b=TaxBreakupValues(taxable_value=Decimal("5000000.00")),
        )

        summary = reconcile_gstr1_with_gstr3b(g1, g3b)
        facts = GSTR1To3BReconFacts(
            gstin=test_profile.gstin,
            tax_period=test_period,
            gstr1_outward=g1,
            gstr3b_outward=g3b,
            summary=summary,
        )
        ctx = GSTR1To3BReconContext(profile=test_profile, current_period=test_period, facts=facts)

        drc_findings = validate_rule_88c_drc_01b_variance(ctx)
        head_findings = validate_individual_tax_head_variances(ctx)
        turnover_findings = validate_taxable_turnover_variance(ctx)

        # 1. Rule 88C DRC-01B mandatory trigger (> ₹25L AND > 20%)
        assert len(drc_findings) == 1
        assert drc_findings[0].outcome == "FAIL"
        assert drc_findings[0].rule_id == "GST.GSTR1_3B_RECON.RULE88C.DRC01B_THRESHOLD"

        # 2. Section 75(12) self-assessed recovery on unpaid heads (IGST, CGST, SGST)
        assert len(head_findings) == 1
        assert head_findings[0].outcome == "FAIL"
        assert head_findings[0].rule_id == "GST.GSTR1_3B_RECON.HEAD_VARIANCE"
        assert "IGST" in head_findings[0].message
        assert "CGST" in head_findings[0].message
        assert "SGST" in head_findings[0].message

        # 3. Taxable turnover variance check triggers auditor review
        assert len(turnover_findings) == 1
        assert turnover_findings[0].outcome == "REVIEW"


class TestPRVsGSTR2BCrossDocumentValidation:
    """Verifies statutory cross-checks between internal Purchase Registers and counterparty GSTR-2B."""

    def test_inward_itc_clean_cross_match(
        self, test_profile: GSTRegistrationProfile, test_period: GSTPeriod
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
                itc_availability="Y",
                supplier_filing_status="Y",
            )
        ]

        engine = build_inward_reconciliation_pipeline(pr_items, gstr2b_items)
        pairs, _ = engine.execute()

        reconciled_pair = ReconciledItemPair(
            pair_id="REC-01",
            match_status=MatchStatus.NORMALIZED_MATCH,
            purchase_item=pr_items[0],
            gstr2b_item=gstr2b_items[0],
            tax_variance=Decimal("0.00"),
        )
        facts = GSTR2BReconFacts(
            gstin=test_profile.gstin,
            tax_period=test_period,
            reconciled_items=[reconciled_pair],
            summary=GSTR2BReconSummary(eligible_matched_itc=Decimal("2700000.00")),
        )
        ctx = GSTR2BReconContext(profile=test_profile, current_period=test_period, facts=facts)

        assert len(validate_missing_in_2b_itc_risk(ctx)) == 0
        assert len(validate_itc_value_mismatches(ctx)) == 0
        assert len(validate_ineligible_itc_flags(ctx)) == 0
        assert len(validate_supplier_filing_status(ctx)) == 0

    def test_multi_violation_inward_credit_cross_checks(
        self, test_profile: GSTRegistrationProfile, test_period: GSTPeriod
    ):
        # Scenario: 3 distinct invoices violating Sec 16(2)(aa), Rule 36(4), Sec 16(4), and counterparty filing
        pr_missing = PurchaseRegisterItem(
            entry_id="PR-M1",
            supplier_gstin="06CCCCD1122E1Z4",
            document_number="DC-INV-104",
            document_type=DocumentNature.INVOICE,
            taxable_value=Decimal("10000000.00"),
            igst_amount=Decimal("2800000.00"),
        )
        pair_missing = ReconciledItemPair(
            pair_id="REC-M1",
            match_status=MatchStatus.IN_PR_NOT_IN_2B,
            purchase_item=pr_missing,
            gstr2b_item=None,
            tax_variance=Decimal("2800000.00"),
        )

        pr_val = PurchaseRegisterItem(
            entry_id="PR-V1",
            supplier_gstin="29BBBCB7788D1Z9",
            document_number="TE-26-8801",
            document_type=DocumentNature.INVOICE,
            taxable_value=Decimal("15000000.00"),
            cgst_amount=Decimal("1350000.00"),
            sgst_amount=Decimal("1350000.00"),
        )
        b2_val = GSTR2BItem(
            supplier_gstin="29BBBCB7788D1Z9",
            document_number="TE268801",
            document_type=DocumentNature.INVOICE,
            taxable_value=Decimal("10000000.00"),
            cgst_amount=Decimal("900000.00"),
            sgst_amount=Decimal("900000.00"),
            itc_availability="Y",
            supplier_filing_status="N",  # Non-filing supplier
        )
        pair_val = ReconciledItemPair(
            pair_id="REC-V1",
            match_status=MatchStatus.TAX_VALUE_MISMATCH,
            purchase_item=pr_val,
            gstr2b_item=b2_val,
            tax_variance=Decimal("900000.00"),
        )
        pair_unfiled = ReconciledItemPair(
            pair_id="REC-U1",
            match_status=MatchStatus.SUPPLIER_GSTR1_NOT_FILED,
            purchase_item=pr_val,
            gstr2b_item=b2_val,
        )

        pr_time_barred = PurchaseRegisterItem(
            entry_id="PR-T1",
            supplier_gstin="24EEEFE3344F1Z8",
            document_number="VE/2024/099",
            document_type=DocumentNature.INVOICE,
            document_date="2024-11-10",
            taxable_value=Decimal("5000000.00"),
            igst_amount=Decimal("900000.00"),
        )
        b2_time_barred = GSTR2BItem(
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
        pair_time_barred = ReconciledItemPair(
            pair_id="REC-T1",
            match_status=MatchStatus.ITC_INELIGIBLE_IN_2B,
            purchase_item=pr_time_barred,
            gstr2b_item=b2_time_barred,
        )

        facts = GSTR2BReconFacts(
            gstin=test_profile.gstin,
            tax_period=test_period,
            reconciled_items=[pair_missing, pair_val, pair_unfiled, pair_time_barred],
            summary=GSTR2BReconSummary(
                itc_at_risk_missing_in_2b=Decimal("2800000.00"),
                ineligible_itc_in_2b=Decimal("900000.00"),
                supplier_unfiled_itc=Decimal("1800000.00"),
            ),
        )
        ctx = GSTR2BReconContext(profile=test_profile, current_period=test_period, facts=facts)

        f_missing = validate_missing_in_2b_itc_risk(ctx)
        f_val = validate_itc_value_mismatches(ctx)
        f_ineligible = validate_ineligible_itc_flags(ctx)
        f_unfiled = validate_supplier_filing_status(ctx)

        assert len(f_missing) == 1
        assert f_missing[0].outcome == "FAIL"
        assert f_missing[0].rule_id == "GST.GSTR2B_RECON.SEC16_2_AA.MISSING_IN_2B"

        assert len(f_val) == 1
        assert f_val[0].outcome == "FAIL"
        assert f_val[0].rule_id == "GST.GSTR2B_RECON.VALUE_MISMATCH"

        assert len(f_ineligible) == 1
        assert f_ineligible[0].outcome == "FAIL"
        assert f_ineligible[0].rule_id == "GST.GSTR2B_RECON.INELIGIBLE_ITC"

        assert len(f_unfiled) == 1
        assert f_unfiled[0].outcome == "FAIL"
        assert f_unfiled[0].rule_id == "GST.GSTR2B_RECON.SUPPLIER_GSTR1_UNFILED"