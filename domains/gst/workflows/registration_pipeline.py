"""
domains/gst/workflows/registration_pipeline.py

Taxpayer profile intake, GSTIN verification, and registration applicability pipeline.
Validates taxpayer legal structure, turnover eligibility, filing frequency
(Monthly vs QRMP Quarterly), and establishes execution contexts for downstream
reconciliation modules (GSTR2B_RECON and GSTR1_3B_RECON).
"""

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from core.models import Finding
from core.orchestration_models import ApplicabilityResult, ApplicabilityStatus
from domains.gst.context import (
    GSTFilingFrequency,
    GSTPeriod,
    GSTRegistrationProfile,
    GSTTaxpayerType,
)
from domains.gst.evidence.normalization import (
    extract_state_code_from_gstin,
    normalize_gstin,
    parse_gst_period,
)

# Standard aggregate turnover thresholds under GST law (Section 22 / QRMP eligibility)
QRMP_MAX_TURNOVER_THRESHOLD = Decimal("50000000.00")  # ₹5 Crore
COMPOSITION_MAX_TURNOVER_THRESHOLD = Decimal("15000000.00")  # ₹1.5 Crore


@dataclass
class RegistrationIntakePayload:
    """Raw taxpayer registration and return scope data submitted to the pipeline."""

    gstin: str
    legal_name: str
    trade_name: Optional[str] = None
    taxpayer_type_raw: str = "REGULAR"
    filing_frequency_raw: str = "MONTHLY"
    raw_period: Optional[str] = None
    annual_aggregate_turnover: Optional[Decimal] = None
    is_e_invoicing_applicable: bool = False
    is_sez: bool = False
    opted_in_qrmp: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TaxpayerContextInitResult:
    """Outcome of registration intake validation and context instantiation."""

    is_valid: bool
    profile: Optional[GSTRegistrationProfile] = None
    period: Optional[GSTPeriod] = None
    validation_findings: List[Finding] = field(default_factory=list)
    applicability_summary: Dict[str, ApplicabilityResult] = field(default_factory=dict)


def _resolve_taxpayer_type(raw_type: str, is_sez: bool) -> GSTTaxpayerType:
    """Maps raw type string to canonical GSTTaxpayerType enum."""
    val = (raw_type or "").strip().upper().replace(" ", "_")
    if is_sez or "SEZ" in val:
        return GSTTaxpayerType.SEZ
    if "COMP" in val:
        return GSTTaxpayerType.COMPOSITION
    if "ISD" in val:
        return GSTTaxpayerType.ISD
    if "TDS" in val:
        return GSTTaxpayerType.TDS_DEDUCTOR
    if "TCS" in val:
        return GSTTaxpayerType.TCS_COLLECTOR
    if "UNREG" in val:
        return GSTTaxpayerType.UNREGISTERED
    return GSTTaxpayerType.REGULAR


def _resolve_filing_frequency(
    raw_freq: str, taxpayer_type: GSTTaxpayerType, opted_in_qrmp: bool
) -> GSTFilingFrequency:
    """Determines filing frequency taking QRMP status and taxpayer category into account."""
    if taxpayer_type in (
        GSTTaxpayerType.COMPOSITION,
        GSTTaxpayerType.UNREGISTERED,
    ):
        return GSTFilingFrequency.NOT_APPLICABLE

    if opted_in_qrmp or "QUART" in (raw_freq or "").upper() or "QRMP" in (raw_freq or "").upper():
        return GSTFilingFrequency.QUARTERLY

    return GSTFilingFrequency.MONTHLY


def validate_registration_payload(payload: RegistrationIntakePayload) -> Tuple[bool, List[Finding]]:
    """Performs structural and statutory sanity checks on registration intake."""
    findings: List[Finding] = []
    clean_gstin = normalize_gstin(payload.gstin)

    # 1. GSTIN Structural Validation
    if not clean_gstin:
        findings.append(
            Finding(
                finding_id="GST-REG-VAL-001",
                domain="GST",
                compliance_id="GST.REGISTRATION",
                rule_id="GST.REGISTRATION.INVALID_GSTIN_FORMAT",
                severity="HIGH",
                outcome="FAIL",
                message=f"Provided GSTIN '{payload.gstin}' does not conform to the 15-digit statutory GSTIN structure.",
                remediation_hint="Provide a valid 15-character Indian Goods and Services Tax Identification Number.",
            )
        )
    elif len(clean_gstin) != 15 or clean_gstin[13] != "Z" or not clean_gstin[-1].isdigit():
        findings.append(
            Finding(
                finding_id="GST-REG-VAL-001",
                domain="GST",
                compliance_id="GST.REGISTRATION",
                rule_id="GST.REGISTRATION.INVALID_GSTIN_FORMAT",
                severity="HIGH",
                outcome="FAIL",
                message=f"Provided GSTIN '{payload.gstin}' does not conform to the 15-digit statutory GSTIN structure.",
                remediation_hint="Provide a valid 15-character Indian Goods and Services Tax Identification Number.",
            )
        )
    else:
        state_code = extract_state_code_from_gstin(clean_gstin)
        if not state_code or int(state_code) < 1 or int(state_code) > 38:
            findings.append(
                Finding(
                    finding_id="GST-REG-VAL-002",
                    domain="GST",
                    compliance_id="GST.REGISTRATION",
                    rule_id="GST.REGISTRATION.INVALID_STATE_CODE",
                    severity="HIGH",
                    outcome="FAIL",
                    message=f"GSTIN '{clean_gstin}' contains an invalid state/UT code '{state_code}'.",
                    remediation_hint="Verify state digits (01 to 38) against the Census State Code directory.",
                )
            )

    # 2. QRMP Turnover Ceiling Verification
    if payload.opted_in_qrmp and payload.annual_aggregate_turnover:
        if payload.annual_aggregate_turnover > QRMP_MAX_TURNOVER_THRESHOLD:
            findings.append(
                Finding(
                    finding_id="GST-REG-VAL-003",
                    domain="GST",
                    compliance_id="GST.REGISTRATION",
                    rule_id="GST.REGISTRATION.QRMP_TURNOVER_EXCEEDED",
                    severity="HIGH",
                    outcome="FAIL",
                    message=(
                        f"Taxpayer with aggregate turnover ₹{payload.annual_aggregate_turnover:,.2f} "
                        f"exceeds the ₹5 Crore threshold for QRMP scheme eligibility."
                    ),
                    remediation_hint="Switch filing frequency from QRMP Quarterly to Monthly GSTR-1 and GSTR-3B.",
                )
            )

    # 3. Composition Turnover Verification
    if "COMP" in payload.taxpayer_type_raw.upper() and payload.annual_aggregate_turnover:
        if payload.annual_aggregate_turnover > COMPOSITION_MAX_TURNOVER_THRESHOLD:
            findings.append(
                Finding(
                    finding_id="GST-REG-VAL-004",
                    domain="GST",
                    compliance_id="GST.REGISTRATION",
                    rule_id="GST.REGISTRATION.COMPOSITION_TURNOVER_EXCEEDED",
                    severity="HIGH",
                    outcome="FAIL",
                    message=(
                        f"Taxpayer turnover ₹{payload.annual_aggregate_turnover:,.2f} exceeds "
                        f"₹1.5 Crore ceiling for composition scheme under Section 10 of the CGST Act."
                    ),
                    remediation_hint="Transition registration to Regular taxpayer status and file monthly returns.",
                )
            )

    has_failures = any(f.outcome == "FAIL" for f in findings)
    return not has_failures, findings


def initialize_taxpayer_context(
    payload: RegistrationIntakePayload,
) -> TaxpayerContextInitResult:
    """
    Validates registration intake payload, constructs the normalized GSTRegistrationProfile,
    resolves the GSTPeriod, and determines baseline reconciliation module eligibility.
    """
    is_valid, validation_findings = validate_registration_payload(payload)
    if not is_valid:
        return TaxpayerContextInitResult(
            is_valid=False,
            validation_findings=validation_findings,
        )

    clean_gstin = normalize_gstin(payload.gstin) or payload.gstin.strip().upper()
    state_code = extract_state_code_from_gstin(clean_gstin) or clean_gstin[:2]
    taxpayer_type = _resolve_taxpayer_type(payload.taxpayer_type_raw, payload.is_sez)
    filing_frequency = _resolve_filing_frequency(
        payload.filing_frequency_raw, taxpayer_type, payload.opted_in_qrmp
    )

    # Instantiate registration profile
    profile = GSTRegistrationProfile(
        gstin=clean_gstin,
        legal_name=payload.legal_name,
        trade_name=payload.trade_name or payload.legal_name,
        state_code=state_code,
        taxpayer_type=taxpayer_type,
        filing_frequency=filing_frequency,
        is_e_invoicing_applicable=payload.is_e_invoicing_applicable,
    )

    # Resolve period
    period_code, fy = parse_gst_period(payload.raw_period)
    if not period_code:
        validation_findings.append(Finding(
            finding_id="GST-REG-PERIOD-001", domain="GST", compliance_id="GST.REGISTRATION",
            rule_id="GST.REGISTRATION.PERIOD_REQUIRED", severity="REVIEW", outcome="REVIEW",
            message="A valid, explicit tax period is required; no period has been inferred."))
        return TaxpayerContextInitResult(
            is_valid=False, profile=profile, validation_findings=validation_findings)

    period = GSTPeriod(
        period_code=period_code,
        financial_year=fy,
        month=int(period_code[:2]),
        year=int(period_code[2:]),
    )

    # Initial module applicability sanity checks
    applicability_summary: Dict[str, ApplicabilityResult] = {}

    if taxpayer_type in (GSTTaxpayerType.COMPOSITION, GSTTaxpayerType.ISD):
        applicability_summary["GST.GSTR2B_RECON"] = ApplicabilityResult(
            status=ApplicabilityStatus.NOT_APPLICABLE,
            reason=f"Taxpayer is {taxpayer_type.value}; exempt from GSTR-2B ITC reconciliation.",
            applicable_branches=[],
        )
        applicability_summary["GST.GSTR1_3B_RECON"] = ApplicabilityResult(
            status=ApplicabilityStatus.NOT_APPLICABLE,
            reason=f"Taxpayer is {taxpayer_type.value}; does not file dual GSTR-1 and GSTR-3B.",
            applicable_branches=[],
        )
    else:
        applicability_summary["GST.GSTR2B_RECON"] = ApplicabilityResult(
            status=ApplicabilityStatus.APPLICABLE,
            reason="Regular/SEZ taxpayer subject to Section 16(2)(aa) auto-drafted ITC reconciliation.",
            applicable_branches=["INWARD_ITC_RECON"],
        )
        applicability_summary["GST.GSTR1_3B_RECON"] = ApplicabilityResult(
            status=ApplicabilityStatus.APPLICABLE,
            reason="Regular/SEZ taxpayer subject to Rule 88C outward liability reconciliation.",
            applicable_branches=[
                "QRMP_QUARTERLY_OUTWARD_RECON"
                if filing_frequency == GSTFilingFrequency.QUARTERLY
                else "MONTHLY_OUTWARD_RECON"
            ],
        )

    return TaxpayerContextInitResult(
        is_valid=True,
        profile=profile,
        period=period,
        validation_findings=validation_findings,
        applicability_summary=applicability_summary,
    )


def run_registration_pipeline(payload: RegistrationIntakePayload) -> TaxpayerContextInitResult:
    """Registry-compatible entry point for GST registration intake."""
    return initialize_taxpayer_context(payload)
