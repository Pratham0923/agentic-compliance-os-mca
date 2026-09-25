"""
domains/gst/compliance/gstr1_3b_recon/applicability.py

Determines applicability for the GST.GSTR1_3B_RECON compliance module.
Evaluates taxpayer registration type, outward supply reporting obligations,
filing frequency (Monthly vs QRMP Quarterly), and verifies presence of tax period context.
Returns shared ApplicabilityResult without assuming missing facts.
"""

from typing import Optional

from core.orchestration_models import ApplicabilityResult, ApplicabilityStatus
from domains.gst.compliance.gstr1_3b_recon.schema import GSTR1To3BReconContext
from domains.gst.context import GSTFilingFrequency, GSTRegistrationProfile, GSTTaxpayerType


def assess_gstr1_3b_recon_applicability(
    context: Optional[GSTR1To3BReconContext],
) -> ApplicabilityResult:
    """
    Evaluates applicability for the GST.GSTR1_3B_RECON compliance module.

    Rules:
    - Missing context -> REVIEW_REQUIRED
    - Taxpayer is COMPOSITION -> NOT_APPLICABLE (files CMP-08 / GSTR-4, exempt from GSTR-1 and GSTR-3B)
    - Taxpayer is ISD -> NOT_APPLICABLE (files GSTR-6, does not declare outward taxable supplies)
    - Taxpayer is TDS/TCS deductor/collector or UNREGISTERED -> NOT_APPLICABLE
    - Taxpayer is REGULAR or SEZ:
        - Monthly filing -> APPLICABLE (branch: MONTHLY_OUTWARD_RECON)
        - Quarterly filing (QRMP scheme with IFF/GSTR-1 and quarterly 3B) -> APPLICABLE (branch: QRMP_QUARTERLY_OUTWARD_RECON)
        - Missing or unspecified frequency -> REVIEW_REQUIRED
    - Missing GSTIN or return period context -> REVIEW_REQUIRED
    """
    if isinstance(context, GSTRegistrationProfile):
        if context.taxpayer_type == GSTTaxpayerType.COMPOSITION:
            return ApplicabilityResult(status=ApplicabilityStatus.NOT_APPLICABLE, reason="Composition taxpayers do not file GSTR-1 and GSTR-3B.", applicable_branches=["COMPOSITION"])
        branch = "QRMP_QUARTERLY_OUTWARD_RECON" if context.filing_frequency == GSTFilingFrequency.QUARTERLY else "MONTHLY_OUTWARD_RECON"
        return ApplicabilityResult(status=ApplicabilityStatus.APPLICABLE, reason="Taxpayer is eligible for outward reconciliation.", applicable_branches=[branch])
    if context is None:
        return ApplicabilityResult(
            status=ApplicabilityStatus.REVIEW_REQUIRED,
            reason="GSTR-1 vs GSTR-3B outward reconciliation context is missing or unconstructed.",
            applicable_branches=[],
        )

    profile = context.profile
    facts = context.facts
    period = context.current_period

    # 1. Taxpayer type outward supply return exclusions
    taxpayer_type = profile.taxpayer_type
    if taxpayer_type == GSTTaxpayerType.COMPOSITION:
        return ApplicabilityResult(
            status=ApplicabilityStatus.NOT_APPLICABLE,
            reason="Composition dealers file Form CMP-08 and GSTR-4; they are not required to furnish Form GSTR-1 or GSTR-3B.",
            applicable_branches=["COMPOSITION"],
        )

    if taxpayer_type == GSTTaxpayerType.ISD:
        return ApplicabilityResult(
            status=ApplicabilityStatus.NOT_APPLICABLE,
            reason="Input Service Distributors file Form GSTR-6 to distribute inward credit and do not furnish Form GSTR-1 or GSTR-3B.",
            applicable_branches=["ISD"],
        )

    if taxpayer_type in (
        GSTTaxpayerType.TDS_DEDUCTOR,
        GSTTaxpayerType.TCS_COLLECTOR,
        GSTTaxpayerType.UNREGISTERED,
    ):
        return ApplicabilityResult(
            status=ApplicabilityStatus.NOT_APPLICABLE,
            reason=f"Taxpayer classification '{taxpayer_type.value}' is exempt from dual GSTR-1 and GSTR-3B outward reporting.",
            applicable_branches=[taxpayer_type.value],
        )

    # 2. Verify identity and registration facts
    gstin = facts.gstin or profile.gstin
    if not gstin:
        return ApplicabilityResult(
            status=ApplicabilityStatus.REVIEW_REQUIRED,
            reason="GSTIN is missing from context; cannot determine outward return reconciliation scope.",
            applicable_branches=[],
        )

    # 3. Verify tax period
    if not period or not period.period_code:
        return ApplicabilityResult(
            status=ApplicabilityStatus.REVIEW_REQUIRED,
            reason="Tax period is missing; cannot identify return filing frequency or reconciliation interval.",
            applicable_branches=[],
        )

    # 4. Resolve filing frequency and branch
    frequency = profile.filing_frequency
    if frequency == GSTFilingFrequency.MONTHLY:
        return ApplicabilityResult(
            status=ApplicabilityStatus.APPLICABLE,
            reason="Regular taxpayer with monthly GSTR-1 and GSTR-3B filing obligations subject to Rule 88C variance checks.",
            applicable_branches=["MONTHLY_OUTWARD_RECON"],
        )
    elif frequency == GSTFilingFrequency.QUARTERLY:
        return ApplicabilityResult(
            status=ApplicabilityStatus.APPLICABLE,
            reason="QRMP scheme taxpayer; subject to quarterly GSTR-1/IFF and GSTR-3B outward liability reconciliation.",
            applicable_branches=["QRMP_QUARTERLY_OUTWARD_RECON"],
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
        applicable_branches=["MONTHLY_OUTWARD_RECON"],
    )