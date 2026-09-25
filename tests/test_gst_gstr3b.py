"""
tests/test_gst_gstr3b.py

Deterministic test suite for Form GSTR-3B summary return pipeline.
Verifies:
1. Taxpayer applicability rules under Rule 61 (Regular/SEZ vs Composition/ISD exemption).
2. Outward tabular extraction across:
   - Table 3.1: Outward taxable supplies & inward reverse charge (RCM).
   - Table 3.2: Inter-state supplies to unregistered persons, composition dealers, and UIN holders.
   - Table 6.1: Payment of tax (Cash vs Credit ledger set-off).
3. Statutory validations:
   - Negative outward turnover and liability checks under the CGST Act.
   - Table 3.2 subset consistency with Table 3.1(a).
   - Section 49(4) mandatory cash payment for inward reverse charge supplies.
   - Section 49 / Rule 88A Compensation Cess set-off restriction.
4. Full end-to-end execution of `run_gstr3b_pipeline`.
"""

from decimal import Decimal
import pytest

from core.models import DocumentRecord
from core.orchestration_models import ApplicabilityStatus
from domains.gst.compliance.gstr1_3b_recon.schema import (
    GSTR3BOutwardDetails,
    TaxBreakupValues,
)
from domains.gst.context import (
    GSTFilingFrequency,
    GSTPeriod,
    GSTRegistrationProfile,
    GSTTaxpayerType,
)
from domains.gst.workflows.gstr3b_pipeline import (
    GSTR3BInwardRCMDetails,
    GSTR3BInterStateSuppliesDetails,
    GSTR3BPipelineContext,
    GSTR3BTaxPaymentDetails,
    assess_gstr3b_pipeline_applicability,
    extract_gstr3b_payment_table,
    extract_gstr3b_table_3_2,
    run_gstr3b_pipeline,
    validate_gstr3b_statutory_rules,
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


class TestGSTR3BApplicability:
    """Tests registration applicability and branch routing for GSTR-3B."""

    def test_regular_taxpayer_monthly_branch(self, regular_profile: GSTRegistrationProfile):
        res = assess_gstr3b_pipeline_applicability(regular_profile)
        assert res.status == ApplicabilityStatus.APPLICABLE
        assert res.applicable_branches == ["MONTHLY_GSTR3B"]

    def test_qrmp_taxpayer_quarterly_branch(self, regular_profile: GSTRegistrationProfile):
        regular_profile.filing_frequency = GSTFilingFrequency.QUARTERLY
        res = assess_gstr3b_pipeline_applicability(regular_profile)
        assert res.status == ApplicabilityStatus.APPLICABLE
        assert res.applicable_branches == ["QRMP_QUARTERLY_GSTR3B"]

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
        res = assess_gstr3b_pipeline_applicability(profile)
        assert res.status == ApplicabilityStatus.NOT_APPLICABLE


class TestGSTR3BTableParsers:
    """Validates Table 3.2 and Table 6.1 raw data extractors."""

    def test_table_3_2_extraction(self):
        raw_tables = [
            {
                "table_id": "3.2",
                "rows": [
                    {
                        "nature_of_supplies": "Supplies made to Unregistered Persons",
                        "txval": "500000.00",
                        "iamt": "90000.00",
                    },
                    {
                        "nature_of_supplies": "Supplies made to Composition Taxable Persons",
                        "txval": "200000.00",
                        "iamt": "36000.00",
                    },
                    {
                        "nature_of_supplies": "Supplies made to UIN holders",
                        "txval": "100000.00",
                        "iamt": "18000.00",
                    },
                ],
            }
        ]
        res = extract_gstr3b_table_3_2(raw_tables)
        assert res.unregistered_taxable == Decimal("500000.00")
        assert res.unregistered_igst == Decimal("90000.00")
        assert res.composition_taxable == Decimal("200000.00")
        assert res.composition_igst == Decimal("36000.00")
        assert res.uin_taxable == Decimal("100000.00")
        assert res.uin_igst == Decimal("18000.00")
        assert res.total_taxable == Decimal("800000.00")
        assert res.total_igst == Decimal("144000.00")

    def test_table_6_1_payment_extraction(self):
        raw_tables = [
            {
                "table_id": "6.1",
                "rows": [
                    {
                        "tax_head": "Integrated Tax",
                        "tax_payable": "5200000.00",
                        "paid_itc": "5200000.00",
                        "paid_cash": "0.00",
                        "interest": "0.00",
                        "late_fee": "0.00",
                    },
                    {
                        "tax_head": "Central Tax",
                        "tax_payable": "1900000.00",
                        "paid_itc": "1500000.00",
                        "paid_cash": "400000.00",
                        "interest": "0.00",
                        "late_fee": "0.00",
                    },
                ],
            }
        ]
        payment = extract_gstr3b_payment_table(raw_tables)
        assert payment.tax_payable.igst == Decimal("5200000.00")
        assert payment.paid_via_itc.igst == Decimal("5200000.00")
        assert payment.paid_in_cash.igst == Decimal("0.00")
        assert payment.tax_payable.cgst == Decimal("1900000.00")
        assert payment.paid_via_itc.cgst == Decimal("1500000.00")
        assert payment.paid_in_cash.cgst == Decimal("400000.00")


class TestGSTR3BStatutoryValidators:
    """Tests statutory rule enforcement on Form GSTR-3B filings."""

    def test_compliant_return_passes(
        self, regular_profile: GSTRegistrationProfile, aug_period: GSTPeriod
    ):
        outward = GSTR3BOutwardDetails(
            table_3_1_a=TaxBreakupValues(
                taxable_value=Decimal("50000000.00"),
                igst=Decimal("5200000.00"),
                cgst=Decimal("1900000.00"),
                sgst=Decimal("1900000.00"),
            ),
            table_3_1_b=TaxBreakupValues(taxable_value=Decimal("10000000.00")),
        )
        table_3_2 = GSTR3BInterStateSuppliesDetails(
            unregistered_taxable=Decimal("2000000.00"),
            unregistered_igst=Decimal("360000.00"),
        )
        rcm = GSTR3BInwardRCMDetails(
            rcm_supplies=TaxBreakupValues(
                taxable_value=Decimal("200000.00"),
                cgst=Decimal("18000.00"),
                sgst=Decimal("18000.00"),
            )
        )
        payment = GSTR3BTaxPaymentDetails(
            paid_in_cash=TaxBreakupValues(
                cgst=Decimal("418000.00"),
                sgst=Decimal("418000.00"),
            )
        )
        context = GSTR3BPipelineContext(
            profile=regular_profile,
            period=aug_period,
            outward_details=outward,
            inter_state_3_2=table_3_2,
            rcm_details=rcm,
            payment_details=payment,
        )

        findings = validate_gstr3b_statutory_rules(context)
        assert not any(f.outcome == "FAIL" for f in findings)
        assert any(f.rule_id == "GST.GSTR3B.NEGATIVE_LIABILITY" and f.outcome == "PASS" for f in findings)

    def test_negative_outward_tax_liability_failure(
        self, regular_profile: GSTRegistrationProfile, aug_period: GSTPeriod
    ):
        outward = GSTR3BOutwardDetails(
            table_3_1_a=TaxBreakupValues(
                taxable_value=Decimal("1000000.00"),
                igst=Decimal("-50000.00"),  # Negative liability entered
            )
        )
        context = GSTR3BPipelineContext(
            profile=regular_profile,
            period=aug_period,
            outward_details=outward,
        )

        findings = validate_gstr3b_statutory_rules(context)
        fail = next(f for f in findings if f.rule_id == "GST.GSTR3B.NEGATIVE_LIABILITY")
        assert fail.outcome == "FAIL"
        assert fail.severity == "HIGH"
        assert "negative" in fail.message.lower()

    def test_table_3_2_exceeds_parent_3_1_a_failure(
        self, regular_profile: GSTRegistrationProfile, aug_period: GSTPeriod
    ):
        # Table 3.2 declared IGST exceeds Table 3.1(a) total IGST
        outward = GSTR3BOutwardDetails(
            table_3_1_a=TaxBreakupValues(
                taxable_value=Decimal("5000000.00"),
                igst=Decimal("500000.00"),
            )
        )
        table_3_2 = GSTR3BInterStateSuppliesDetails(
            unregistered_taxable=Decimal("6000000.00"),
            unregistered_igst=Decimal("700000.00"),
        )
        context = GSTR3BPipelineContext(
            profile=regular_profile,
            period=aug_period,
            outward_details=outward,
            inter_state_3_2=table_3_2,
        )

        findings = validate_gstr3b_statutory_rules(context)
        fail = next(f for f in findings if f.rule_id == "GST.GSTR3B.TABLE_3_2_EXCEEDS_3_1")
        assert fail.outcome == "FAIL"
        assert fail.severity == "HIGH"

    def test_rcm_liability_paid_via_itc_violation(
        self, regular_profile: GSTRegistrationProfile, aug_period: GSTPeriod
    ):
        # Inward reverse charge liability must be paid strictly in cash under Section 49(4)
        outward = GSTR3BOutwardDetails(
            table_3_1_a=TaxBreakupValues(taxable_value=Decimal("1000000.00"), igst=Decimal("180000.00"))
        )
        rcm = GSTR3BInwardRCMDetails(
            rcm_supplies=TaxBreakupValues(
                taxable_value=Decimal("100000.00"),
                igst=Decimal("18000.00"),
            )
        )
        payment = GSTR3BTaxPaymentDetails(
            tax_payable=TaxBreakupValues(igst=Decimal("198000.00")),
            paid_via_itc=TaxBreakupValues(igst=Decimal("198000.00")),
            paid_in_cash=TaxBreakupValues(igst=Decimal("0.00")),  # Failed to pay RCM in cash
        )
        context = GSTR3BPipelineContext(
            profile=regular_profile,
            period=aug_period,
            outward_details=outward,
            rcm_details=rcm,
            payment_details=payment,
        )

        findings = validate_gstr3b_statutory_rules(context)
        fail = next(f for f in findings if f.rule_id == "GST.GSTR3B.RCM_NOT_PAID_IN_CASH")
        assert fail.outcome == "FAIL"
        assert fail.severity == "HIGH"
        assert "Electronic Cash Ledger" in fail.remediation_hint

    def test_invalid_cess_credit_utilization_failure(
        self, regular_profile: GSTRegistrationProfile, aug_period: GSTPeriod
    ):
        # Cess credit claimed exceeds Cess payable
        payment = GSTR3BTaxPaymentDetails(
            tax_payable=TaxBreakupValues(cess=Decimal("10000.00")),
            paid_via_itc=TaxBreakupValues(cess=Decimal("25000.00")),
        )
        context = GSTR3BPipelineContext(
            profile=regular_profile,
            period=aug_period,
            payment_details=payment,
        )

        findings = validate_gstr3b_statutory_rules(context)
        fail = next(f for f in findings if f.rule_id == "GST.GSTR3B.INVALID_CESS_UTILIZATION")
        assert fail.outcome == "FAIL"
        assert fail.severity == "HIGH"


class TestGSTR3BPipelineEndToEnd:
    """Tests orchestrator execution of run_gstr3b_pipeline."""

    def test_pipeline_execution_success(
        self, regular_profile: GSTRegistrationProfile, aug_period: GSTPeriod
    ):
        raw_tables = [
            {
                "table_id": "3.1",
                "rows": [
                    {
                        "nature_of_supplies": "(a) Outward taxable supplies (other than zero rated, nil rated and exempted)",
                        "txval": "50000000.00",
                        "iamt": "5200000.00",
                        "camt": "1900000.00",
                        "samt": "1900000.00",
                        "csamt": "0.00",
                    },
                    {
                        "nature_of_supplies": "(b) Outward taxable supplies (zero rated)",
                        "txval": "10000000.00",
                        "iamt": "0.00",
                        "camt": "0.00",
                        "samt": "0.00",
                        "csamt": "0.00",
                    },
                ],
            }
        ]

        doc = DocumentRecord(
            document_id="DOC-GSTR3B-01",
            file_name="GSTR3B_AUG2026.pdf",
            document_role="gst_gstr3b_filing",
        )

        res = run_gstr3b_pipeline(
            profile=regular_profile,
            period=aug_period,
            documents=[doc],
            raw_tables=raw_tables,
        )

        assert res.is_success is True
        assert res.net_taxable_turnover == Decimal("60000000.00")
        assert res.total_tax_liability == Decimal("9000000.00")
        assert not any(f.outcome == "FAIL" for f in res.findings)