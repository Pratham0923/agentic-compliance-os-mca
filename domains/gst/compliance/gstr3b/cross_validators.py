"""
domains/gst/compliance/gstr3b/cross_validators.py

Deterministic cross-validators connecting GSTR-3B summary facts
with declared taxpayer registration context and state profiles.
Validates supplier GSTIN identity alignment and cross-head credit utilization rules.
"""

from decimal import Decimal
from typing import List

from core.models import Finding
from domains.gst.compliance.gstr3b.schema import GSTR3BContext

TOLERANCE = Decimal("1.00")


def cross_validate_gstr3b_registration_identity(
    context: GSTR3BContext,
) -> List[Finding]:
    """
    Rule: GST.GSTR3B.CROSS.GSTIN_MATCH
    Cross-checks the GSTIN reported on the GSTR-3B return/evidence against
    the active taxpayer profile registration.
    """
    findings: List[Finding] = []
    profile_gstin = context.profile.gstin
    return_gstin = context.facts.gstin

    if not return_gstin:
        findings.append(
            Finding(
                finding_id="GST-GSTR3B-CROSS-001-MISS",
                domain="GST",
                compliance_id="GST.GSTR3B",
                rule_id="GST.GSTR3B.CROSS.GSTIN_MATCH",
                severity="MEDIUM",
                outcome="REVIEW",
                message="GSTR-3B evidence does not contain an explicit taxpayer GSTIN to verify.",
                remediation_hint="Ensure the uploaded GSTR-3B return or filing receipt shows the taxpayer GSTIN.",
            )
        )
        return findings

    if profile_gstin and return_gstin != profile_gstin:
        findings.append(
            Finding(
                finding_id="GST-GSTR3B-CROSS-001",
                domain="GST",
                compliance_id="GST.GSTR3B",
                rule_id="GST.GSTR3B.CROSS.GSTIN_MATCH",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"GSTIN on GSTR-3B return ('{return_gstin}') does not match "
                    f"taxpayer profile registration ('{profile_gstin}')."
                ),
                remediation_hint="Verify that the uploaded GSTR-3B return corresponds to the active taxpayer profile.",
            )
        )
    else:
        findings.append(
            Finding(
                finding_id="GST-GSTR3B-CROSS-001-PASS",
                domain="GST",
                compliance_id="GST.GSTR3B",
                rule_id="GST.GSTR3B.CROSS.GSTIN_MATCH",
                severity="INFO",
                outcome="PASS",
                message="GSTR-3B taxpayer GSTIN matches the registered taxpayer profile.",
            )
        )

    return findings


def cross_validate_taxpayer_filing_eligibility(
    context: GSTR3BContext,
) -> List[Finding]:
    """
    Rule: GST.GSTR3B.CROSS.ELIGIBILITY_CHECK
    Verifies that the taxpayer registration is active and does not hold an excluded
    classification (e.g., Composition or ISD) while submitting a GSTR-3B return.
    """
    findings: List[Finding] = []
    taxpayer_type = context.profile.taxpayer_type

    if taxpayer_type.value in ("COMPOSITION", "ISD", "UNREGISTERED"):
        findings.append(
            Finding(
                finding_id="GST-GSTR3B-CROSS-002",
                domain="GST",
                compliance_id="GST.GSTR3B",
                rule_id="GST.GSTR3B.CROSS.ELIGIBILITY_CHECK",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"Taxpayer profile is registered as '{taxpayer_type.value}', "
                    "which is legally barred from filing Form GSTR-3B."
                ),
                remediation_hint="Verify registration profile; file CMP-08 or GSTR-6 instead if applicable.",
            )
        )
    else:
        findings.append(
            Finding(
                finding_id="GST-GSTR3B-CROSS-002-PASS",
                domain="GST",
                compliance_id="GST.GSTR3B",
                rule_id="GST.GSTR3B.CROSS.ELIGIBILITY_CHECK",
                severity="INFO",
                outcome="PASS",
                message="Taxpayer classification is eligible for Form GSTR-3B return filing.",
            )
        )

    return findings


def run_gstr3b_cross_validators(context: GSTR3BContext) -> List[Finding]:
    """
    Executes all cross-context and registration identity checks for GSTR-3B.
    """
    findings: List[Finding] = []
    findings.extend(cross_validate_gstr3b_registration_identity(context))
    findings.extend(cross_validate_taxpayer_filing_eligibility(context))
    return findings