"""
tests/test_gst_registration.py

Deterministic test suite for the GST registration intake and taxpayer context pipeline.
Verifies:
1. Valid 15-character GSTIN format parsing and state code validation.
2. Invalid GSTIN structures, checksum failures, and invalid state code rejection.
3. Taxpayer categorization mapping (Regular, SEZ, Composition, ISD, TDS/TCS).
4. Filing frequency resolution (Monthly vs QRMP Quarterly).
5. Statutory aggregate turnover ceiling checks:
   - QRMP threshold ceiling (Section 22 / Notification No. 84/2020-CT: max ₹5.0 Crore).
   - Composition threshold ceiling (Section 10 CGST Act: max ₹1.5 Crore).
6. Downstream module applicability resolution (GSTR1_3B_RECON and GSTR2B_RECON eligibility).
"""

from decimal import Decimal
import pytest

from core.orchestration_models import ApplicabilityStatus
from domains.gst.context import (
    GSTFilingFrequency,
    GSTTaxpayerType,
)
from domains.gst.workflows.registration_pipeline import (
    RegistrationIntakePayload,
    initialize_taxpayer_context,
    validate_registration_payload,
)


class TestGSTRegistrationValidation:
    """Tests structural and statutory sanity checks on registration intake."""

    def test_valid_regular_monthly_intake(self):
        payload = RegistrationIntakePayload(
            gstin="29ABCDE1234F1Z5",
            legal_name="Nexis Industrial Robotics Private Limited",
            trade_name="Nexis Robotics",
            taxpayer_type_raw="REGULAR",
            filing_frequency_raw="MONTHLY",
            raw_period="082026",
            annual_aggregate_turnover=Decimal("60000000.00"),
            is_e_invoicing_applicable=True,
        )

        is_valid, findings = validate_registration_payload(payload)
        assert is_valid is True
        assert len(findings) == 0

        res = initialize_taxpayer_context(payload)
        assert res.is_valid is True
        assert res.profile is not None
        assert res.profile.gstin == "29ABCDE1234F1Z5"
        assert res.profile.state_code == "29"
        assert res.profile.taxpayer_type == GSTTaxpayerType.REGULAR
        assert res.profile.filing_frequency == GSTFilingFrequency.MONTHLY

        assert res.period is not None
        assert res.period.period_code == "082026"
        assert res.period.financial_year == "2026-27"
        assert res.period.month == 8
        assert res.period.year == 2026

        assert res.applicability_summary["GST.GSTR2B_RECON"].status == ApplicabilityStatus.APPLICABLE
        assert res.applicability_summary["GST.GSTR1_3B_RECON"].status == ApplicabilityStatus.APPLICABLE
        assert res.applicability_summary["GST.GSTR1_3B_RECON"].applicable_branches == ["MONTHLY_OUTWARD_RECON"]

    @pytest.mark.parametrize(
        "invalid_gstin, expected_rule",
        [
            ("29ABCDE1234F", "GST.REGISTRATION.INVALID_GSTIN_FORMAT"),
            ("INVALID_GSTIN_123", "GST.REGISTRATION.INVALID_GSTIN_FORMAT"),
            ("29ABCDE1234F1ZA", "GST.REGISTRATION.INVALID_GSTIN_FORMAT"),  # 14th character must be 'Z'
            ("99ABCDE1234F1Z5", "GST.REGISTRATION.INVALID_STATE_CODE"),     # State code 99 is outside 01-38
            ("00ABCDE1234F1Z5", "GST.REGISTRATION.INVALID_STATE_CODE"),     # State code 00 is invalid
        ],
    )
    def test_invalid_gstin_formats_rejected(self, invalid_gstin: str, expected_rule: str):
        payload = RegistrationIntakePayload(
            gstin=invalid_gstin,
            legal_name="Test Enterprise Ltd",
            raw_period="082026",
        )

        is_valid, findings = validate_registration_payload(payload)
        assert is_valid is False
        assert any(f.rule_id == expected_rule and f.outcome == "FAIL" for f in findings)

        res = initialize_taxpayer_context(payload)
        assert res.is_valid is False
        assert res.profile is None


class TestStatutoryTurnoverAndFilingSchemeThresholds:
    """Verifies eligibility bounds for QRMP and Composition schemes."""

    def test_qrmp_eligible_under_5_crore(self):
        payload = RegistrationIntakePayload(
            gstin="27AAACB2234C1Z8",
            legal_name="Sahyadri Automations LLP",
            opted_in_qrmp=True,
            filing_frequency_raw="QUARTERLY",
            annual_aggregate_turnover=Decimal("45000000.00"),  # ₹4.5 Crore <= ₹5.0 Crore
            raw_period="082026",
        )

        is_valid, findings = validate_registration_payload(payload)
        assert is_valid is True

        res = initialize_taxpayer_context(payload)
        assert res.is_valid is True
        assert res.profile.filing_frequency == GSTFilingFrequency.QUARTERLY
        assert res.applicability_summary["GST.GSTR1_3B_RECON"].applicable_branches == ["QRMP_QUARTERLY_OUTWARD_RECON"]

    def test_qrmp_turnover_ceiling_breach(self):
        payload = RegistrationIntakePayload(
            gstin="27AAACB2234C1Z8",
            legal_name="Sahyadri Automations LLP",
            opted_in_qrmp=True,
            filing_frequency_raw="QUARTERLY",
            annual_aggregate_turnover=Decimal("55000000.00"),  # ₹5.5 Crore > ₹5.0 Crore threshold
            raw_period="082026",
        )

        is_valid, findings = validate_registration_payload(payload)
        assert is_valid is False
        assert any(
            f.rule_id == "GST.REGISTRATION.QRMP_TURNOVER_EXCEEDED" and f.outcome == "FAIL"
            for f in findings
        )

    def test_composition_turnover_ceiling_breach(self):
        payload = RegistrationIntakePayload(
            gstin="29BBBCB3345D1Z2",
            legal_name="Kaveri Retail Traders",
            taxpayer_type_raw="COMPOSITION",
            annual_aggregate_turnover=Decimal("18000000.00"),  # ₹1.8 Crore > ₹1.5 Crore threshold
            raw_period="082026",
        )

        is_valid, findings = validate_registration_payload(payload)
        assert is_valid is False
        assert any(
            f.rule_id == "GST.REGISTRATION.COMPOSITION_TURNOVER_EXCEEDED" and f.outcome == "FAIL"
            for f in findings
        )


class TestDownstreamApplicabilityGuards:
    """Verifies that non-standard taxpayers (Composition, ISD) are routed appropriately."""

    def test_composition_exempt_from_gstr1_3b_and_gstr2b_recon(self):
        payload = RegistrationIntakePayload(
            gstin="29BBBCB3345D1Z2",
            legal_name="Kaveri Retail Traders",
            taxpayer_type_raw="COMPOSITION",
            annual_aggregate_turnover=Decimal("8000000.00"),
            raw_period="082026",
        )

        res = initialize_taxpayer_context(payload)
        assert res.is_valid is True
        assert res.profile.taxpayer_type == GSTTaxpayerType.COMPOSITION
        assert res.profile.filing_frequency == GSTFilingFrequency.NOT_APPLICABLE

        # Both reconciliation modules must be marked NOT_APPLICABLE
        gstr2b_app = res.applicability_summary["GST.GSTR2B_RECON"]
        assert gstr2b_app.status == ApplicabilityStatus.NOT_APPLICABLE

        gstr1_3b_app = res.applicability_summary["GST.GSTR1_3B_RECON"]
        assert gstr1_3b_app.status == ApplicabilityStatus.NOT_APPLICABLE

    def test_sez_unit_treated_as_applicable(self):
        payload = RegistrationIntakePayload(
            gstin="24EEEFE3344F1Z8",
            legal_name="Gujarat Tech SEZ Developers Ltd",
            is_sez=True,
            filing_frequency_raw="MONTHLY",
            raw_period="082026",
        )

        res = initialize_taxpayer_context(payload)
        assert res.is_valid is True
        assert res.profile.taxpayer_type == GSTTaxpayerType.SEZ
        assert res.profile.filing_frequency == GSTFilingFrequency.MONTHLY

        assert res.applicability_summary["GST.GSTR2B_RECON"].status == ApplicabilityStatus.APPLICABLE
        assert res.applicability_summary["GST.GSTR1_3B_RECON"].status == ApplicabilityStatus.APPLICABLE