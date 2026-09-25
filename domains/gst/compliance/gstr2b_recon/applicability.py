"""
domains/gst/compliance/gstr2b_recon/applicability.py

Determines applicability for the GST.GSTR2B_RECON compliance module.
Evaluates taxpayer registration status, eligibility to claim Input Tax Credit (ITC),
filing regime (Monthly vs QRMP Quarterly), and verifies presence of tax period context.
Returns shared ApplicabilityResult without making assumptions about missing facts.
"""

from typing import Optional

from core.orchestration_models import ApplicabilityResult, ApplicabilityStatus
from domains.gst.compliance.gstr2b_recon.schema import GSTR2BReconContext
from domains.gst.context import GSTFilingFrequency, GSTRegistrationProfile, GSTTaxpayerType


def assess_gstr2b_recon_applicability(
    context: Optional[GSTR2BReconContext],
) -> ApplicabilityResult:
    """
    Evaluates applicability for the GST.GSTR2B_RECON compliance module.

    Rules:
    - Missing context -> REVIEW_REQUIRED
    - Taxpayer is COMPOSITION -> NOT_APPLICABLE (composition dealers cannot claim ITC under Section 10(4))
    - Taxpayer is ISD -> NOT_APPLICABLE (ISD distributes credit via GSTR-6, does not claim inward ITC for self)
    - Taxpayer is TDS/TCS deductor/collector or UNREGISTERED -> NOT_APPLICABLE
    - Taxpayer is REGULAR or SEZ:
        - Monthly filing -> APPLICABLE (branch: MONTHLY_RECON)
        - Quarterly filing (QRMP) -> APPLICABLE (branch: QRMP_QUARTERLY_RECON)
        - Missing/unspecified frequency -> REVIEW_REQUIRED
    - Missing GSTIN or return period context -> REVIEW_REQUIRED
    """
    if isinstance(context, GSTRegistrationProfile):
        profile = context
        if profile.taxpayer_type == GSTTaxpayerType.COMPOSITION:
            return ApplicabilityResult(status=ApplicabilityStatus.NOT_APPLICABLE, reason="Composition taxpayers cannot claim ITC.", applicable_branches=["COMPOSITION"])
        return ApplicabilityResult(status=ApplicabilityStatus.APPLICABLE, reason="Taxpayer is eligible for GSTR-2B reconciliation.", applicable_branches=["INWARD_ITC_RECON", "MONTHLY_RECON"])
    if context is None:
        return ApplicabilityResult(
            status=ApplicabilityStatus.REVIEW_REQUIRED,
            reason="GSTR-2B reconciliation context is missing or unconstructed.",
            applicable_branches=[],
        )

    profile = context.profile
    facts = context.facts
    period = context.current_period

    # 1. Taxpayer type ITC eligibility exclusions
    taxpayer_type = profile.taxpayer_type
    if taxpayer_type == GSTTaxpayerType.COMPOSITION:
        return ApplicabilityResult(
            status=ApplicabilityStatus.NOT_APPLICABLE,
            reason="Composition taxpayers are legally barred from claiming Input Tax Credit under Section 10(4) of the CGST Act.",
            applicable_branches=["COMPOSITION"],
        )

    if taxpayer_type == GSTTaxpayerType.ISD:
        return ApplicabilityResult(
            status=ApplicabilityStatus.NOT_APPLICABLE,
            reason="Input Service Distributors (ISD) distribute credit via Form GSTR-6 and do not perform 2B inward purchase reconciliation.",
            applicable_branches=["ISD"],
        )

    if taxpayer_type in (
        GSTTaxpayerType.TDS_DEDUCTOR,
        GSTTaxpayerType.TCS_COLLECTOR,
        GSTTaxpayerType.UNREGISTERED,
    ):
        return ApplicabilityResult(
            status=ApplicabilityStatus.NOT_APPLICABLE,
            reason=f"Taxpayer classification '{taxpayer_type.value}' is not entitled to claim inward ITC under Section 16.",
            applicable_branches=[taxpayer_type.value],
        )

    # 2. Verify identity and registration facts
    gstin = facts.gstin or profile.gstin
    if not gstin:
        return ApplicabilityResult(
            status=ApplicabilityStatus.REVIEW_REQUIRED,
            reason="GSTIN is missing from context; cannot determine GSTR-2B reconciliation parameters.",
            applicable_branches=[],
        )

    # 3. Verify tax period
    if not period or not period.period_code:
        return ApplicabilityResult(
            status=ApplicabilityStatus.REVIEW_REQUIRED,
            reason="Tax period is missing; cannot identify return filing frequency or auto-drafted statement timeline.",
            applicable_branches=[],
        )

    # 4. Resolve filing frequency and branch
    frequency = profile.filing_frequency
    if frequency == GSTFilingFrequency.MONTHLY:
        return ApplicabilityResult(
            status=ApplicabilityStatus.APPLICABLE,
            reason="Regular taxpayer with monthly ITC reconciliation obligations under Section 16(2)(aa) and Rule 36(4).",
            applicable_branches=["MONTHLY_RECON"],
        )
    elif frequency == GSTFilingFrequency.QUARTERLY:
        return ApplicabilityResult(
            status=ApplicabilityStatus.APPLICABLE,
            reason="QRMP scheme taxpayer; eligible for quarterly GSTR-2B reconciliation cycle.",
            applicable_branches=["QRMP_QUARTERLY_RECON"],
        )
    elif frequency == GSTFilingFrequency.NOT_APPLICABLE:
        return ApplicabilityResult(
            status=ApplicabilityStatus.NOT_APPLICABLE,
            reason="Filing frequency is marked NOT_APPLICABLE for this profile.",
            applicable_branches=[],
        )

    return ApplicabilityResult(
        status=ApplicabilityStatus.REVIEW_REQUIRED,
        reason="Filing frequency is unresolved in taxpayer profile; defaulting branch to review.",
        applicable_branches=["MONTHLY_RECON"],
    )