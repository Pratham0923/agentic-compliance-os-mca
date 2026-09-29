"""
domains/gst/compliance/gstr3b/applicability.py

Determines applicability for the GST.GSTR3B compliance module.
Evaluates taxpayer registration status, entity type, filing frequency, and return period.
Returns shared ApplicabilityStatus without making assumptions about missing facts.
"""

from typing import Optional

from core.orchestration_models import ApplicabilityResult, ApplicabilityStatus
from domains.gst.compliance.gstr3b.schema import GSTR3BContext
from domains.gst.context import GSTFilingFrequency, GSTTaxpayerType


def assess_gstr3b_applicability(
    context: Optional[GSTR3BContext],
) -> ApplicabilityResult:
    """
    Evaluates applicability for the GST.GSTR3B compliance module.

    Rules:
    - Missing context -> REVIEW_REQUIRED
    - Taxpayer is COMPOSITION -> NOT_APPLICABLE (files Form CMP-08 / GSTR-4, not GSTR-3B)
    - Taxpayer is ISD -> NOT_APPLICABLE (files Form GSTR-6)
    - Taxpayer is TDS/TCS deductor/collector -> NOT_APPLICABLE (files Form GSTR-7 / GSTR-8)
    - Taxpayer is UNREGISTERED -> NOT_APPLICABLE
    - Taxpayer is REGULAR or SEZ:
        - Monthly filing -> APPLICABLE (branch: MONTHLY_RETURN)
        - Quarterly filing (QRMP) -> APPLICABLE (branch: QRMP_QUARTERLY_RETURN)
        - Missing/unspecified frequency -> REVIEW_REQUIRED
    - Missing return period or profile facts -> REVIEW_REQUIRED
    """
    if context is None:
        return ApplicabilityResult(
            status=ApplicabilityStatus.REVIEW_REQUIRED,
            reason="GSTR-3B context is missing or could not be constructed.",
            applicable_branches=[],
        )

    profile = context.profile
    facts = context.facts
    period = context.current_period

    # 1. Taxpayer type exclusion checks
    taxpayer_type = profile.taxpayer_type
    if taxpayer_type == GSTTaxpayerType.COMPOSITION:
        return ApplicabilityResult(
            status=ApplicabilityStatus.NOT_APPLICABLE,
            reason="Taxpayer is registered under the Composition Scheme; GSTR-3B is not applicable (Form CMP-08 applies).",
            applicable_branches=["COMPOSITION"],
        )

    if taxpayer_type == GSTTaxpayerType.ISD:
        return ApplicabilityResult(
            status=ApplicabilityStatus.NOT_APPLICABLE,
            reason="Taxpayer is an Input Service Distributor (ISD); GSTR-3B is not applicable (Form GSTR-6 applies).",
            applicable_branches=["ISD"],
        )

    if taxpayer_type in (
        GSTTaxpayerType.TDS_DEDUCTOR,
        GSTTaxpayerType.TCS_COLLECTOR,
        GSTTaxpayerType.UNREGISTERED,
    ):
        return ApplicabilityResult(
            status=ApplicabilityStatus.NOT_APPLICABLE,
            reason=f"Taxpayer classification '{taxpayer_type.value}' is exempt from GSTR-3B return filing requirements.",
            applicable_branches=[taxpayer_type.value],
        )

    # 2. Verify taxpayer identification facts
    gstin = facts.gstin or profile.gstin
    if not gstin:
        return ApplicabilityResult(
            status=ApplicabilityStatus.REVIEW_REQUIRED,
            reason="GSTIN is missing from context; cannot establish GSTR-3B filing applicability.",
            applicable_branches=[],
        )

    # 3. Verify tax period
    if not period or not period.period_code:
        return ApplicabilityResult(
            status=ApplicabilityStatus.REVIEW_REQUIRED,
            reason="Tax period is missing or invalid; cannot determine applicable GSTR-3B filing cycle.",
            applicable_branches=[],
        )

    # 4. Check filing frequency and resolve applicable branch
    frequency = profile.filing_frequency
    if frequency == GSTFilingFrequency.MONTHLY:
        return ApplicabilityResult(
            status=ApplicabilityStatus.APPLICABLE,
            reason="Regular taxpayer with monthly GSTR-3B filing obligation.",
            applicable_branches=["MONTHLY_RETURN"],
        )
    elif frequency == GSTFilingFrequency.QUARTERLY:
        return ApplicabilityResult(
            status=ApplicabilityStatus.APPLICABLE,
            reason="Taxpayer under QRMP scheme; eligible for quarterly GSTR-3B return filing.",
            applicable_branches=["QRMP_QUARTERLY_RETURN"],
        )
    elif frequency == GSTFilingFrequency.NOT_APPLICABLE:
        return ApplicabilityResult(
            status=ApplicabilityStatus.NOT_APPLICABLE,
            reason="Filing frequency is marked NOT_APPLICABLE for this taxpayer profile.",
            applicable_branches=[],
        )

    # If filing frequency is unknown or missing, route to review
    return ApplicabilityResult(
        status=ApplicabilityStatus.REVIEW_REQUIRED,
        reason="Filing frequency (Monthly vs QRMP Quarterly) is unresolved in taxpayer profile.",
        applicable_branches=["MONTHLY_RETURN"],
    )