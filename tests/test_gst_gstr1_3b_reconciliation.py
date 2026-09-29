"""
tests/test_gst_gstr1_3b_reconciliation.py

Deterministic test suite for Outward Supply & Liability Reconciliation (GSTR-1 / IFF vs GSTR-3B).
Verifies:
1. Taxpayer applicability checks (Regular/SEZ vs Composition exemption, Monthly vs QRMP routing).
2. Outward supply aggregation across GSTR-1 (Tables 4, 5, 6, 7, 9B) and GSTR-3B (Table 3.1).
3. Statutory validations:
   - Rule 88C DRC-01B trigger conditions (> ₹25,00,000 AND > 20% variance).
   - Borderline variances where relative difference > 20% but absolute difference <= ₹25,00,000.
   - Head-wise parity (IGST, CGST, SGST, Cess) under Section 75(12) self-assessed tax recovery.
   - Taxable turnover alignment between GSTR-1 and GSTR-3B Tables 3.1(a) & 3.1(b).
   - Form GSTR-3B excess tax payment detection.
4. Mandatory evaluation slot coverage under pipeline precedence invariants.
5. Full end-to-end execution of `run_gstr1_3b_recon_pipeline`.
"""

from decimal import Decimal
import pytest

from core.models import DocumentRecord
from core.orchestration_models import ApplicabilityStatus
from domains.gst.compliance.gstr1_3b_recon.applicability import (
    assess_gstr1_3b_recon_applicability,
)
from domains.gst.compliance.gstr1_3b_recon.reconciliation import (
    reconcile_gstr1_with_gstr3b,
)
from domains.gst.compliance.gstr1_3b_recon.schema import (
    GSTR1OutwardDetails,
    GSTR1To3BReconContext,
    GSTR1To3BReconEvidence,
    GSTR1To3BReconFacts,
    GSTR1To3BVarianceSummary,
    GSTR3BOutwardDetails,
    TaxBreakupValues,
    TaxHeadVariance,
)
from domains.gst.compliance.gstr1_3b_recon.validators import (
    run_gstr1_3b_recon_validators,
    validate_excess_tax_paid_in_3b,
    validate_individual_tax_head_variances,
    validate_rule_88c_drc_01b_variance,
    validate_taxable_turnover_variance,
)
from domains.gst.context import (
    GSTFilingFrequency,
    GSTPeriod,
    GSTRegistrationProfile,
    GSTTaxpayerType,
)
from domains.gst.workflows.gstr1_3b_recon_pipeline import (
    GSTR1To3BReconPipelinePayload,
    run_gstr1_3b_recon_pipeline,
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


class TestGSTR1To3BApplicability:
    """Verifies statutory applicability guards and filing frequency branches."""

    def test_regular_taxpayer_monthly_applicable(self, sample_profile: GSTRegistrationProfile):
        res = assess_gstr1_3b_recon_applicability(sample_profile)
        assert res.status == ApplicabilityStatus.APPLICABLE
        assert "MONTHLY_OUTWARD_RECON" in res.applicable_branches

    def test_qrmp_taxpayer_quarterly_applicable(self, sample_profile: GSTRegistrationProfile):
        sample_profile.filing_frequency = GSTFilingFrequency.QUARTERLY
        res = assess_gstr1_3b_recon_applicability(sample_profile)
        assert res.status == ApplicabilityStatus.APPLICABLE
        assert "QRMP_QUARTERLY_OUTWARD_RECON" in res.applicable_branches

    def test_composition_taxpayer_exempt(self, sample_profile: GSTRegistrationProfile):
        sample_profile.taxpayer_type = GSTTaxpayerType.COMPOSITION
        res = assess_gstr1_3b_recon_applicability(sample_profile)
        assert res.status == ApplicabilityStatus.NOT_APPLICABLE


class TestReconciliationMathAndRule88CThreshold:
    """Verifies variance math, percentage quantization, and Rule 88C dual-condition thresholding."""

    def test_exact_parity_no_trigger(self):
        g1 = GSTR1OutwardDetails(
            b2b_taxable=TaxBreakupValues(taxable_value=Decimal("50000000.00"), igst=Decimal("9000000.00"))
        )
        g3b = GSTR3BOutwardDetails(
            table_3_1_a=TaxBreakupValues(taxable_value=Decimal("50000000.00"), igst=Decimal("9000000.00"))
        )

        summary = reconcile_gstr1_with_gstr3b(g1, g3b)
        assert summary.net_tax_variance == Decimal("0.00")
        assert summary.variance_percentage == Decimal("0.00")
        assert summary.drc_01b_triggered is False

    def test_rule_88c_both_thresholds_exceeded_triggers_drc01b(self):
        # GSTR-1: ₹1.80 Cr Tax | GSTR-3B: ₹1.15 Cr Tax
        # Net diff: ₹65 Lakhs (> ₹25L) | Variance: 36.11% (> 20%)
        g1 = GSTR1OutwardDetails(
            b2b_taxable=TaxBreakupValues(taxable_value=Decimal("80000000.00"), igst=Decimal("14400000.00")),
            b2c_large=TaxBreakupValues(taxable_value=Decimal("20000000.00"), igst=Decimal("3600000.00")),
        )
        g3b = GSTR3BOutwardDetails(
            table_3_1_a=TaxBreakupValues(taxable_value=Decimal("70000000.00"), igst=Decimal("11500000.00"))
        )

        summary = reconcile_gstr1_with_gstr3b(g1, g3b)
        assert summary.net_tax_variance == Decimal("6500000.00")
        assert summary.variance_percentage == Decimal("36.11")
        assert summary.drc_01b_triggered is True

    def test_rule_88c_borderline_percentage_over_20_but_value_under_25L_no_trigger(self):
        # GSTR-1: ₹25.20 Lakhs Tax | GSTR-3B: ₹18.00 Lakhs Tax
        # Net diff: ₹7.20 Lakhs (<= ₹25L) | Variance: 28.57% (> 20%)
        g1 = GSTR1OutwardDetails(
            b2b_taxable=TaxBreakupValues(taxable_value=Decimal("14000000.00"), igst=Decimal("2520000.00"))
        )
        g3b = GSTR3BOutwardDetails(
            table_3_1_a=TaxBreakupValues(taxable_value=Decimal("10000000.00"), igst=Decimal("1800000.00"))
        )

        summary = reconcile_gstr1_with_gstr3b(g1, g3b)
        assert summary.net_tax_variance == Decimal("720000.00")
        assert summary.variance_percentage == Decimal("28.57")
        assert summary.drc_01b_triggered is False


class TestStatutoryOutwardValidators:
    """Verifies individual deterministic validator behaviors."""

    def test_validate_rule_88c_drc_01b_failure(
        self, sample_profile: GSTRegistrationProfile, sample_period: GSTPeriod
    ):
        summary = GSTR1To3BVarianceSummary(
            total_gstr1_tax=Decimal("18000000.00"),
            total_gstr3b_tax=Decimal("11500000.00"),
            net_tax_variance=Decimal("6500000.00"),
            variance_percentage=Decimal("36.11"),
            drc_01b_triggered=True,
        )
        facts = GSTR1To3BReconFacts(
            gstin=sample_profile.gstin,
            tax_period=sample_period,
            summary=summary,
        )
        context = GSTR1To3BReconContext(profile=sample_profile, current_period=sample_period, facts=facts)

        findings = validate_rule_88c_drc_01b_variance(context)
        assert len(findings) == 1
        assert findings[0].rule_id == "GST.GSTR1_3B_RECON.RULE88C.DRC01B_THRESHOLD"
        assert findings[0].outcome == "FAIL"
        assert findings[0].severity == "HIGH"
        assert "DRC-01B" in findings[0].message
        assert "Rule 59(6)" in findings[0].remediation_hint

    def test_validate_individual_tax_head_variances_failure(
        self, sample_profile: GSTRegistrationProfile, sample_period: GSTPeriod
    ):
        summary = GSTR1To3BVarianceSummary(
            igst_variance=TaxHeadVariance(
                head="IGST",
                gstr1_amount=Decimal("13500000.00"),
                gstr3b_amount=Decimal("8500000.00"),
                variance=Decimal("5000000.00"),
                is_excess_liability_in_gstr1=True,
            ),
            cgst_variance=TaxHeadVariance(
                head="CGST",
                gstr1_amount=Decimal("2250000.00"),
                gstr3b_amount=Decimal("1500000.00"),
                variance=Decimal("750000.00"),
                is_excess_liability_in_gstr1=True,
            ),
        )
        facts = GSTR1To3BReconFacts(
            gstin=sample_profile.gstin,
            tax_period=sample_period,
            summary=summary,
        )
        context = GSTR1To3BReconContext(profile=sample_profile, current_period=sample_period, facts=facts)

        findings = validate_individual_tax_head_variances(context)
        assert len(findings) == 1
        assert findings[0].rule_id == "GST.GSTR1_3B_RECON.HEAD_VARIANCE"
        assert findings[0].outcome == "FAIL"
        assert "Section 75(12)" in findings[0].remediation_hint
        assert "IGST" in findings[0].message
        assert "CGST" in findings[0].message

    def test_validate_taxable_turnover_variance_review(
        self, sample_profile: GSTRegistrationProfile, sample_period: GSTPeriod
    ):
        summary = GSTR1To3BVarianceSummary(
            total_gstr1_taxable=Decimal("105000000.00"),
            total_gstr3b_taxable=Decimal("75000000.00"),
            net_taxable_variance=Decimal("30000000.00"),
        )
        facts = GSTR1To3BReconFacts(
            gstin=sample_profile.gstin,
            tax_period=sample_period,
            summary=summary,
        )
        context = GSTR1To3BReconContext(profile=sample_profile, current_period=sample_period, facts=facts)

        findings = validate_taxable_turnover_variance(context)
        assert len(findings) == 1
        assert findings[0].rule_id == "GST.GSTR1_3B_RECON.TURNOVER_VARIANCE"
        assert findings[0].outcome == "REVIEW"
        assert findings[0].severity == "MEDIUM"

    def test_validate_excess_tax_paid_in_3b_info(
        self, sample_profile: GSTRegistrationProfile, sample_period: GSTPeriod
    ):
        # Tax paid in 3B exceeds GSTR-1 liability
        summary = GSTR1To3BVarianceSummary(
            total_gstr1_tax=Decimal("1000000.00"),
            total_gstr3b_tax=Decimal("1200000.00"),
            net_tax_variance=Decimal("-200000.00"),
        )
        facts = GSTR1To3BReconFacts(
            gstin=sample_profile.gstin,
            tax_period=sample_period,
            summary=summary,
        )
        context = GSTR1To3BReconContext(profile=sample_profile, current_period=sample_period, facts=facts)

        findings = validate_excess_tax_paid_in_3b(context)
        assert len(findings) == 1
        assert findings[0].rule_id == "GST.GSTR1_3B_RECON.EXCFCSS_TAX_PAID_3B" or "EXCESS" in findings[0].rule_id
        assert findings[0].outcome == "INFO"
        assert findings[0].severity == "LOW"


class TestGSTR1To3BReconPipelineEndToEnd:
    """Verifies orchestrator pipeline execution across documents and pre-parsed structures."""

    def test_fully_compliant_case_execution(
        self, sample_profile: GSTRegistrationProfile, sample_period: GSTPeriod
    ):
        g1 = GSTR1OutwardDetails(
            b2b_taxable=TaxBreakupValues(
                taxable_value=Decimal("50000000.00"),
                igst=Decimal("5200000.00"),
                cgst=Decimal("1900000.00"),
                sgst=Decimal("1900000.00"),
            ),
            zero_rated_exports=TaxBreakupValues(taxable_value=Decimal("10000000.00")),
        )
        g3b = GSTR3BOutwardDetails(
            table_3_1_a=TaxBreakupValues(
                taxable_value=Decimal("50000000.00"),
                igst=Decimal("5200000.00"),
                cgst=Decimal("1900000.00"),
                sgst=Decimal("1900000.00"),
            ),
            table_3_1_b=TaxBreakupValues(taxable_value=Decimal("10000000.00")),
        )
        docs = [
            DocumentRecord(
                document_id="DOC-G1-01",
                file_name="GSTR1_AUG2026.json",
                document_role="gst_gstr1_filing",
            ),
            DocumentRecord(
                document_id="DOC-G3B-01",
                file_name="GSTR3B_AUG2026.pdf",
                document_role="gst_gstr3b_filing",
            ),
        ]

        payload = GSTR1To3BReconPipelinePayload(
            profile=sample_profile,
            period=sample_period,
            documents=docs,
            gstr1_outward=g1,
            gstr3b_outward=g3b,
            arn_gstr1="AA2908260012341",
            arn_gstr3b="AA2908260098762",
        )

        res = run_gstr1_3b_recon_pipeline(payload)

        assert res.is_success is True
        assert res.coverage_complete is True
        assert res.drc_01b_mandated is False
        assert res.summary is not None
        assert res.summary.net_tax_variance == Decimal("0.00")
        assert not any(f.outcome == "FAIL" for f in res.findings)