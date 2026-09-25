"""
tests/test_gst_schema.py

Deterministic schema and model validation test suite for the Agentic Compliance OS GST subsystem.
Verifies:
1. GSTR-2B inward items, purchase register line items, and match statuses.
2. GSTR-1 and GSTR-3B outward table representations, tax aggregations, and net outward computations.
3. Registration profiles, filing frequency types, and period abstractions.
4. Decimal quantization and non-floating-point arithmetic precision across all schema structures.
"""

from decimal import Decimal
import pytest

from domains.gst.context import (
    GSTFilingFrequency,
    GSTPeriod,
    GSTRegistrationProfile,
    GSTTaxpayerType,
)
from domains.gst.compliance.gstr2b_recon.schema import (
    DocumentNature,
    GSTR2BItem,
    GSTR2BReconFacts,
    GSTR2BReconSummary,
    MatchStatus,
    PurchaseRegisterItem,
    ReconciledItemPair,
)
from domains.gst.compliance.gstr1_3b_recon.schema import (
    GSTR1OutwardDetails,
    GSTR1To3BReconFacts,
    GSTR1To3BVarianceSummary,
    GSTR3BOutwardDetails,
    TaxBreakupValues,
    TaxHeadVariance,
)


class TestGSTContextSchemas:
    """Validates registration profiles, filing parameters, and period representations."""

    def test_registration_profile_instantiation(self):
        profile = GSTRegistrationProfile(
            gstin="29ABCDE1234F1Z5",
            legal_name="Nexis Industrial Robotics Private Limited",
            trade_name="Nexis Robotics",
            state_code="29",
            taxpayer_type=GSTTaxpayerType.REGULAR,
            filing_frequency=GSTFilingFrequency.MONTHLY,
            is_e_invoicing_applicable=True,
        )
        assert profile.gstin == "29ABCDE1234F1Z5"
        assert profile.state_code == "29"
        assert profile.taxpayer_type == GSTTaxpayerType.REGULAR
        assert profile.filing_frequency == GSTFilingFrequency.MONTHLY
        assert profile.is_e_invoicing_applicable is True

    def test_gst_period_validation(self):
        period = GSTPeriod(
            period_code="082026",
            financial_year="2026-27",
            month=8,
            year=2026,
        )
        assert period.period_code == "082026"
        assert period.financial_year == "2026-27"
        assert period.month == 8
        assert period.year == 2026


class TestGSTR2BReconSchemas:
    """Validates inward supply domain entities and reconciliation fact graphs."""

    def test_purchase_register_item_creation(self):
        pr_item = PurchaseRegisterItem(
            entry_id="PR-001",
            supplier_gstin="27AAACB2234C1Z8",
            supplier_name="Krupp Hydraulics Pvt Ltd",
            document_number="INV/2026/0891",
            document_type=DocumentNature.INVOICE,
            taxable_value=Decimal("15000000.00"),
            igst_amount=Decimal("2700000.00"),
            cgst_amount=Decimal("0.00"),
            sgst_amount=Decimal("0.00"),
            cess_amount=Decimal("0.00"),
            total_value=Decimal("17700000.00"),
            is_itc_eligible=True,
        )
        assert pr_item.supplier_gstin == "27AAACB2234C1Z8"
        assert pr_item.document_type == DocumentNature.INVOICE
        assert isinstance(pr_item.taxable_value, Decimal)
        assert pr_item.igst_amount == Decimal("2700000.00")

    def test_gstr2b_item_creation_and_defaults(self):
        item_2b = GSTR2BItem(
            supplier_gstin="27AAACB2234C1Z8",
            supplier_name="Krupp Hydraulics Pvt Ltd",
            document_number="INV20260891",
            document_type=DocumentNature.INVOICE,
            taxable_value=Decimal("15000000.00"),
            igst_amount=Decimal("2700000.00"),
            cgst_amount=Decimal("0.00"),
            sgst_amount=Decimal("0.00"),
            cess_amount=Decimal("0.00"),
            total_value=Decimal("17700000.00"),
            itc_availability="Y",
            supplier_filing_status="Y",
        )
        assert item_2b.itc_availability == "Y"
        assert item_2b.supplier_filing_status == "Y"
        assert item_2b.itc_ineligibility_reason is None

    def test_reconciled_item_pair_structure(self):
        pr = PurchaseRegisterItem(
            entry_id="PR-001",
            supplier_gstin="27AAACB2234C1Z8",
            document_number="INV01",
            document_type=DocumentNature.INVOICE,
            taxable_value=Decimal("10000.00"),
            igst_amount=Decimal("1800.00"),
        )
        b2 = GSTR2BItem(
            supplier_gstin="27AAACB2234C1Z8",
            document_number="INV01",
            document_type=DocumentNature.INVOICE,
            taxable_value=Decimal("10000.00"),
            igst_amount=Decimal("1800.00"),
        )
        pair = ReconciledItemPair(
            pair_id="REC-0001",
            match_status=MatchStatus.EXACT_MATCH,
            purchase_item=pr,
            gstr2b_item=b2,
            taxable_variance=Decimal("0.00"),
            tax_variance=Decimal("0.00"),
        )
        assert pair.match_status == MatchStatus.EXACT_MATCH
        assert pair.tax_variance == Decimal("0.00")
        assert pair.purchase_item.document_number == "INV01"

    def test_gstr2b_recon_summary_aggregation(self):
        summary = GSTR2BReconSummary(
            total_pr_invoices=10,
            total_gstr2b_invoices=10,
            matched_invoices_count=8,
            missing_in_2b_count=2,
            unclaimed_in_pr_count=0,
            total_pr_tax_claimed=Decimal("500000.00"),
            total_gstr2b_tax_available=Decimal("400000.00"),
            eligible_matched_itc=Decimal("400000.00"),
            itc_at_risk_missing_in_2b=Decimal("100000.00"),
        )
        assert summary.matched_invoices_count == 8
        assert summary.itc_at_risk_missing_in_2b == Decimal("100000.00")


class TestGSTR1And3BOutwardSchemas:
    """Validates outward return structures, tax breakup math, and variance objects."""

    def test_tax_breakup_values_property_sum(self):
        tb = TaxBreakupValues(
            taxable_value=Decimal("100000.00"),
            igst=Decimal("18000.00"),
            cgst=Decimal("0.00"),
            sgst=Decimal("0.00"),
            cess=Decimal("1500.00"),
        )
        assert tb.total_tax == Decimal("19500.00")

    def test_gstr1_outward_net_taxable_computation(self):
        g1 = GSTR1OutwardDetails(
            b2b_taxable=TaxBreakupValues(
                taxable_value=Decimal("5000000.00"),
                igst=Decimal("900000.00"),
            ),
            b2c_large=TaxBreakupValues(
                taxable_value=Decimal("1000000.00"),
                igst=Decimal("180000.00"),
            ),
            zero_rated_exports=TaxBreakupValues(
                taxable_value=Decimal("2000000.00"),
                igst=Decimal("0.00"),
            ),
            credit_notes=TaxBreakupValues(
                taxable_value=Decimal("500000.00"),
                igst=Decimal("90000.00"),
            ),
        )
        net = g1.net_taxable_outward()
        # (50L + 10L + 20L) - 5L = 75L
        assert net.taxable_value == Decimal("7500000.00")
        # (900K + 180K + 0) - 90K = 990K
        assert net.igst == Decimal("990000.00")
        assert net.total_tax == Decimal("990000.00")

    def test_gstr3b_outward_total_taxable_computation(self):
        g3b = GSTR3BOutwardDetails(
            table_3_1_a=TaxBreakupValues(
                taxable_value=Decimal("6000000.00"),
                igst=Decimal("1080000.00"),
            ),
            table_3_1_b=TaxBreakupValues(
                taxable_value=Decimal("2000000.00"),
                igst=Decimal("0.00"),
            ),
        )
        total = g3b.total_taxable_outward()
        assert total.taxable_value == Decimal("8000000.00")
        assert total.igst == Decimal("1080000.00")
        assert total.total_tax == Decimal("1080000.00")

    def test_tax_head_variance_flags(self):
        variance = TaxHeadVariance(
            head="IGST",
            gstr1_amount=Decimal("100000.00"),
            gstr3b_amount=Decimal("80000.00"),
            variance=Decimal("20000.00"),
            is_excess_liability_in_gstr1=True,
        )
        assert variance.head == "IGST"
        assert variance.variance == Decimal("20000.00")
        assert variance.is_excess_liability_in_gstr1 is True

    def test_gstr1_3b_variance_summary_threshold_flag(self):
        summary = GSTR1To3BVarianceSummary(
            total_gstr1_taxable=Decimal("105000000.00"),
            total_gstr3b_taxable=Decimal("75000000.00"),
            net_taxable_variance=Decimal("30000000.00"),
            total_gstr1_tax=Decimal("18000000.00"),
            total_gstr3b_tax=Decimal("11500000.00"),
            net_tax_variance=Decimal("6500000.00"),
            variance_percentage=Decimal("36.11"),
            drc_01b_triggered=True,
        )
        assert summary.net_tax_variance == Decimal("6500000.00")
        assert summary.variance_percentage == Decimal("36.11")
        assert summary.drc_01b_triggered is True


class TestPrecisionAndImmutability:
    """Verifies that floats and improper types cannot compromise financial calculations."""

    def test_decimal_preservation_in_models(self):
        val = Decimal("1234567.89")
        item = TaxBreakupValues(taxable_value=val)
        assert type(item.taxable_value) is Decimal
        assert item.taxable_value == Decimal("1234567.89")

    def test_zero_decimal_defaults(self):
        tb = TaxBreakupValues()
        assert tb.taxable_value == Decimal("0.00")
        assert tb.igst == Decimal("0.00")
        assert tb.cgst == Decimal("0.00")
        assert tb.sgst == Decimal("0.00")
        assert tb.cess == Decimal("0.00")
        assert tb.total_tax == Decimal("0.00")