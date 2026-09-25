"""
domains/gst/compliance/registration/applicability.py

Determines applicability for the GST.REGISTRATION compliance module.
Evaluates whether taxpayer registration facts and evidence are present and within scope.
Returns shared ApplicabilityStatus without making assumptions about missing facts.
"""

from typing import Optional

from core.orchestration_models import ApplicabilityResult, ApplicabilityStatus
from domains.gst.compliance.registration.schema import GSTRegistrationContext
from domains.gst.context import GSTRegistrationStatus, GSTTaxpayerType


def assess_registration_applicability(
    context: Optional[GSTRegistrationContext],
) -> ApplicabilityResult:
    """
    Evaluates applicability for the GST.REGISTRATION compliance module.

    Rules:
    - Missing context -> REVIEW_REQUIRED
    - Taxpayer explicitly marked UNREGISTERED -> NOT_APPLICABLE
    - Taxpayer marked CANCELLED/INACTIVE prior to assessment -> REVIEW_REQUIRED
    - Missing core identifiers (GSTIN or Legal Name) -> REVIEW_REQUIRED
    - Valid declared or evidenced taxpayer profile -> APPLICABLE
    """
    if context is None:
        return ApplicabilityResult(
            status=ApplicabilityStatus.REVIEW_REQUIRED,
            reason="GST Registration context is missing or could not be constructed.",
            applicable_branches=[],
        )

    profile = context.profile
    facts = context.facts

    # 1. Unregistered entity handling
    if (
        profile.taxpayer_type == GSTTaxpayerType.UNREGISTERED
        or facts.taxpayer_type == GSTTaxpayerType.UNREGISTERED
    ):
        return ApplicabilityResult(
            status=ApplicabilityStatus.NOT_APPLICABLE,
            reason="Taxpayer is declared as UNREGISTERED under GST law.",
            applicable_branches=["UNREGISTERED"],
        )

    # 2. Missing essential identity facts (avoid making unsupported assumptions)
    gstin = facts.gstin or profile.gstin
    legal_name = facts.legal_name or profile.legal_name

    if not gstin or not legal_name:
        missing_fields = []
        if not gstin:
            missing_fields.append("GSTIN")
        if not legal_name:
            missing_fields.append("Legal Name")

        return ApplicabilityResult(
            status=ApplicabilityStatus.REVIEW_REQUIRED,
            reason=f"Registration evaluation requires taxpayer identity: missing {', '.join(missing_fields)}.",
            applicable_branches=[],
        )

    # 3. Cancelled or suspended registration checks
    status = facts.registration_status or profile.registration_status
    if status in (GSTRegistrationStatus.CANCELLED, GSTRegistrationStatus.SUSPENDED):
        return ApplicabilityResult(
            status=ApplicabilityStatus.REVIEW_REQUIRED,
            reason=f"Taxpayer registration status is {status.value}; requires verification of active filing liability.",
            applicable_branches=[status.value],
        )

    # 4. Determine applicable branch based on taxpayer type
    taxpayer_type = facts.taxpayer_type or profile.taxpayer_type
    branch_name = taxpayer_type.value if hasattr(taxpayer_type, "value") else str(taxpayer_type)

    return ApplicabilityResult(
        status=ApplicabilityStatus.APPLICABLE,
        reason=f"Taxpayer has active or declared registration as {branch_name}.",
        applicable_branches=[branch_name],
    )

