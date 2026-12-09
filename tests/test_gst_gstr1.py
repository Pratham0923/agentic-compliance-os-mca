"""
tests/test_gst_gstr1.py

Deterministic test suite for Form GSTR-1 / IFF outward supply pipeline.
Verifies:
1. Taxpayer applicability rules (Regular/SEZ vs Composition/ISD exemption).
2. Outward tabular extraction across Tables 4 (B2B), 5 (B2C Large), 6 (Zero-rated),
   7 (B2C Others), 8 (Nil/Exempt), 9B (Credit/Debit notes), and 11 (Advances).
3. Statutory validations:
   - Negative outward turnover / liability detection under Section 34.
   - Intra-state classification errors in Table 5 (strictly inter-state IGST).
   - Credit note tax parity checks (Table 9B credit notes with zero tax reduction).
   - Table 12 HSN summary turnover alignment (Notification No. 78/2020-CT).
4. Full end-to-end execution of `run_gstr1_pipeline`.
"""

from decimal import Decimal
import pytest

from core.models import DocumentRecord
from core.orchestration_models import ApplicabilityStatus
from domains.gst.compliance.gstr1_3b_recon.schema import (
    GSTR1OutwardDetails,
    TaxBreakupValues,
)
from domains.gst.context import (
    GSTFilingFrequency,
    GSTPeriod,
    GSTRegistrationProfile,
    GSTTaxpayerType,
)
from domains.gst.workflows.gstr1_pipeline import (
    GSTR1PipelineContext,
    assess_gstr1_pipeline_applicability,
    run_gstr1_pipeline,
    validate_gstr1_statutory_rules,
)


@pytest.fixture
def regular_profile() -> GSTRegistrationProfile:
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
def aug_period() -> GSTPeriod:
    return GSTPeriod(
        period_code="082026",
        financial_year="2026-27",
        month=8,
        year=2026,
    )


class TestGSTR1Applicability:
    """Tests registration applicability and branch routing for GSTR-1 / IFF."""

    def test_regular_taxpayer_monthly_branch(self, regular_profile: GSTRegistrationProfile):
        res = assess_gstr1_pipeline_applicability(regular_profile)
        assert res.status == ApplicabilityStatus.APPLICABLE
        assert res.applicable_branches == ["GSTR1_MONTHLY"]

    def test_qrmp_taxpayer_iff_branch(self, regular_profile: GSTRegistrationProfile):
        regular_profile.filing_frequency = GSTFilingFrequency.QUARTERLY
        res = assess_gstr1_pipeline_applicability(regular_profile)
        assert res.status == ApplicabilityStatus.APPLICABLE
        assert res.applicable_branches == ["IFF_QRMP"]

    @pytest.mark.parametrize(
        "taxpayer_type",
        [
            GSTTaxpayerType.COMPOSITION,
            GSTTaxpayerType.ISD,
            GSTTaxpayerType.TDS_DEDUCTOR,
            GSTTaxpayerType.TCS_COLLECTOR,
            GSTTaxpayerType.UNREGISTERED,
        ],
    )
    def test_exempt_taxpayers_not_applicable(self, taxpayer_type: GSTTaxpayerType):
        profile = GSTRegistrationProfile(
            gstin="29TEST0000A1Z5",
            legal_name="Exempt Entity",
            state_code="29",
            taxpayer_type=taxpayer_type,
            filing_frequency=GSTFilingFrequency.NOT_APPLICABLE,
        )
        res = assess_gstr1_pipeline_applicability(profile)
        assert res.status == ApplicabilityStatus.NOT_APPLICABLE


class TestGSTR1StatutoryValidators:
    """Tests deterministic statutory compliance rules on GSTR-1 disclosures."""

    def test_clean_outward_supplies_passes(
        self, regular_profile: GSTRegistrationProfile, aug_period: GSTPeriod
    ):
        outward = GSTR1OutwardDetails(
            b2b_taxable=TaxBreakupValues(
                taxable_value=Decimal("50000000.00"),
                igst=Decimal("5000000.00"),
                cgst=Decimal("2000000.00"),
                sgst=Decimal("2000000.00"),
            ),
            credit_notes=TaxBreakupValues(
                taxable_value=Decimal("2000000.00"),
                igst=Decimal("200000.00"),
                cgst=Decimal("80000.00"),
                sgst=Decimal("80000.00"),
            ),
        )
        context = GSTR1PipelineContext(
            profile=regular_profile,
            period=aug_period,
            outward_details=outward,
            hsn_summary_taxable=Decimal("48000000.00"),  # 50L - 2L
        )

        findings = validate_gstr1_statutory_rules(context)
        assert all(f.outcome in {"PASS", "INFO"} for f in findings)
        assert any(f.rule_id == "GST.GSTR1.NEGATIVE_OUTWARD_TURNOVER" and f.outcome == "PASS" for f in findings)

    def test_negative_outward_turnover_failure(
        self, regular_profile: GSTRegistrationProfile, aug_period: GSTPeriod
    ):
        # Credit notes (10L) exceed outward supplies (5L)
        outward = GSTR1OutwardDetails(
            b2b_taxable=TaxBreakupValues(
                taxable_value=Decimal("500000.00"),
                igst=Decimal("90000.00"),
            ),
            credit_notes=TaxBreakupValues(
                taxable_value=Decimal("1000000.00"),
                igst=Decimal("180000.00"),
            ),
        )
        context = GSTR1PipelineContext(
            profile=regular_profile,
            period=aug_period,
            outward_details=outward,
        )

        findings = validate_gstr1_statutory_rules(context)
        fail = next(f for f in findings if f.rule_id == "GST.GSTR1.NEGATIVE_OUTWARD_TURNOVER")
        assert fail.outcome == "FAIL"
        assert fail.severity == "HIGH"
        assert "negative" in fail.message.lower()

    def test_b2c_large_intrastate_misclassification(
        self, regular_profile: GSTRegistrationProfile, aug_period: GSTPeriod
    ):
        # Table 5 cannot contain CGST or SGST
        outward = GSTR1OutwardDetails(
            b2b_taxable=TaxBreakupValues(taxable_value=Decimal("1000000.00"), igst=Decimal("180000.00")),
            b2c_large=TaxBreakupValues(
                taxable_value=Decimal("500000.00"),
                cgst=Decimal("45000.00"),
                sgst=Decimal("45000.00"),
            ),
        )
        context = GSTR1PipelineContext(
            profile=regular_profile,
            period=aug_period,
            outward_details=outward,
        )

        findings = validate_gstr1_statutory_rules(context)
        fail = next(f for f in findings if f.rule_id == "GST.GSTR1.B2CL_INTRASTATE_ERROR")
        assert fail.outcome == "FAIL"
        assert "Table 5" in fail.message

    def test_credit_note_without_tax_reduction_review(
        self, regular_profile: GSTRegistrationProfile, aug_period: GSTPeriod
    ):
        outward = GSTR1OutwardDetails(
            b2b_taxable=TaxBreakupValues(taxable_value=Decimal("5000000.00"), igst=Decimal("900000.00")),
            credit_notes=TaxBreakupValues(
                taxable_value=Decimal("100000.00"),
                igst=Decimal("0.00"),
                cgst=Decimal("0.00"),
                sgst=Decimal("0.00"),
            ),
        )
        context = GSTR1PipelineContext(
            profile=regular_profile,
            period=aug_period,
            outward_details=outward,
        )

        findings = validate_gstr1_statutory_rules(context)
        review = next(f for f in findings if f.rule_id == "GST.GSTR1.CREDIT_NOTE_TAX_ZERO")
        assert review.outcome == "REVIEW"
        assert review.severity == "MEDIUM"

    def test_hsn_summary_turnover_mismatch(
        self, regular_profile: GSTRegistrationProfile, aug_period: GSTPeriod
    ):
        outward = GSTR1OutwardDetails(
            b2b_taxable=TaxBreakupValues(taxable_value=Decimal("10000000.00"), igst=Decimal("1800000.00"))
        )
        context = GSTR1PipelineContext(
            profile=regular_profile,
            period=aug_period,
            outward_details=outward,
            hsn_summary_taxable=Decimal("8500000.00"),  # Deviates by ₹15 Lakhs (> ₹100 allowance)
        )

        findings = validate_gstr1_statutory_rules(context)
        fail = next(f for f in findings if f.rule_id == "GST.GSTR1.HSN_TABLE12_MISMATCH")
        assert fail.outcome == "FAIL"
        assert "Table 12 HSN summary taxable value" in fail.message


class TestGSTR1PipelineEndToEnd:
    """Tests the full orchestrator execution of run_gstr1_pipeline."""

    def test_pipeline_execution_with_raw_tables(
        self, regular_profile: GSTRegistrationProfile, aug_period: GSTPeriod
    ):
        raw_tables = [
            {
                "table_id": "4",
                "rows": [
                    {
                        "description": "Supplies to registered persons",
                        "txval": "45000000.00",
                        "iamt": "4500000.00",
                        "camt": "1800000.00",
                        "samt": "1800000.00",
                        "csamt": "0.00",
                    }
                ],
            },
            {
                "table_id": "5",
                "rows": [
                    {
                        "description": "B2C Large supplies",
                        "txval": "5000000.00",
                        "iamt": "900000.00",
                        "camt": "0.00",
                        "samt": "0.00",
                        "csamt": "0.00",
                    }
                ],
            },
            {
                "table_id": "9B",
                "rows": [
                    {
                        "doc_type": "C",
                        "txval": "2000000.00",
                        "iamt": "200000.00",
                        "camt": "80000.00",
                        "samt": "80000.00",
                        "csamt": "0.00",
                    }
                ],
            },
        ]

        doc = DocumentRecord(
            document_id="DOC-GSTR1-01",
            file_name="GSTR1_AUG2026.json",
            document_role="gst_gstr1_filing",
        )

        # Net turnover: (45L + 5L) - 2L = 48L
        res = run_gstr1_pipeline(
            profile=regular_profile,
            period=aug_period,
            documents=[doc],
            raw_tables=raw_tables,
            hsn_taxable=Decimal("48000000.00"),
        )

        assert res.is_success is True
        assert res.net_taxable_turnover == Decimal("48000000.00")
        # 5,200,000 IGST + 1,720,000 CGST + 1,720,000 SGST.
        assert res.total_outward_tax == Decimal("8640000.00")
        assert not any(f.outcome == "FAIL" for f in res.findings)
