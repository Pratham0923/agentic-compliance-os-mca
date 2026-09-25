"""
domains/gst/compliance/gstr1/cross_validators.py

Deterministic cross-validators connecting GSTR-1 outward supply facts
with declared taxpayer registration context and state profiles.
Validates GSTIN alignment, state-code matching, and inter-state tax logic.
"""

from decimal import Decimal
from typing import List

from core.models import Finding
from domains.gst.compliance.gstr1.schema import GSTR1Context

TOLERANCE = Decimal("1.00")


def cross_validate_gstr1_registration_identity(
    context: GSTR1Context,
) -> List[Finding]:
    """
    Rule: GST.GSTR1.CROSS.GSTIN_MATCH
    Cross-checks the GSTIN declared on the GSTR-1 return/evidence against
    the registered taxpayer profile.
    """
    findings: List[Finding] = []
    profile_gstin = context.profile.gstin
    return_gstin = context.facts.gstin

    if not return_gstin:
        findings.append(
            Finding(
                finding_id="GST-GSTR1-CROSS-001-MISS",
                domain="GST",
                compliance_id="GST.GSTR1",
                rule_id="GST.GSTR1.CROSS.GSTIN_MATCH",
                severity="MEDIUM",
                outcome="REVIEW",
                message="GSTR-1 evidence does not contain an explicit supplier GSTIN to verify.",
                remediation_hint="Ensure the GSTR-1 return document or export displays the taxpayer GSTIN.",
            )
        )
        return findings

    if profile_gstin and return_gstin != profile_gstin:
        findings.append(
            Finding(
                finding_id="GST-GSTR1-CROSS-001",
                domain="GST",
                compliance_id="GST.GSTR1",
                rule_id="GST.GSTR1.CROSS.GSTIN_MATCH",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"GSTIN on GSTR-1 return ('{return_gstin}') does not match "
                    f"taxpayer profile registration ('{profile_gstin}')."
                ),
                remediation_hint="Verify that the uploaded GSTR-1 return belongs to the selected taxpayer profile.",
            )
        )
    else:
        findings.append(
            Finding(
                finding_id="GST-GSTR1-CROSS-001-PASS",
                domain="GST",
                compliance_id="GST.GSTR1",
                rule_id="GST.GSTR1.CROSS.GSTIN_MATCH",
                severity="INFO",
                outcome="PASS",
                message="GSTR-1 supplier GSTIN matches the registered taxpayer profile.",
            )
        )

    return findings


def cross_validate_place_of_supply_tax_type(
    context: GSTR1Context,
) -> List[Finding]:
    """
    Rule: GST.GSTR1.CROSS.POS_TAX_TYPE
    Verifies that intra-state vs inter-state tax components match the Place of Supply (POS).
    If Supplier State == POS State -> Intra-state (CGST + SGST).
    If Supplier State != POS State -> Inter-state (IGST).
    """
    findings: List[Finding] = []
    supplier_state = context.profile.state_code or (
        context.profile.gstin[:2] if context.profile.gstin and len(context.profile.gstin) >= 2 else None
    )

    if not supplier_state:
        return findings

    mismatched_pos_invoices: List[str] = []

    for inv in context.facts.invoices:
        if not inv.pos_state_code:
            continue

        pos_state = inv.pos_state_code.strip()
        has_igst = inv.igst_amount > TOLERANCE
        has_cgst_sgst = (inv.cgst_amount > TOLERANCE) or (inv.sgst_amount > TOLERANCE)

        # Intra-state transaction check
        if pos_state == supplier_state:
            if has_igst and not has_cgst_sgst:
                mismatched_pos_invoices.append(
                    f"{inv.invoice_number} (Intra-state POS {pos_state} charged IGST)"
                )
        # Inter-state transaction check
        else:
            if has_cgst_sgst and not has_igst:
                mismatched_pos_invoices.append(
                    f"{inv.invoice_number} (Inter-state POS {pos_state} charged CGST/SGST)"
                )

    if mismatched_pos_invoices:
        findings.append(
            Finding(
                finding_id="GST-GSTR1-CROSS-002",
                domain="GST",
                compliance_id="GST.GSTR1",
                rule_id="GST.GSTR1.CROSS.POS_TAX_TYPE",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"Place of Supply tax type mismatch on invoice(s): "
                    f"{', '.join(mismatched_pos_invoices[:3])}."
                ),
                remediation_hint="Charge IGST for inter-state supplies and CGST/SGST for intra-state supplies.",
            )
        )
    else:
        findings.append(
            Finding(
                finding_id="GST-GSTR1-CROSS-002-PASS",
                domain="GST",
                compliance_id="GST.GSTR1",
                rule_id="GST.GSTR1.CROSS.POS_TAX_TYPE",
                severity="INFO",
                outcome="PASS",
                message="Place of Supply aligns with CGST/SGST vs IGST charging rules across invoices.",
            )
        )

    return findings


def run_gstr1_cross_validators(context: GSTR1Context) -> List[Finding]:
    """
    Executes all cross-document and registration alignment validators for GSTR-1.
    """
    findings: List[Finding] = []
    findings.extend(cross_validate_gstr1_registration_identity(context))
    findings.extend(cross_validate_place_of_supply_tax_type(context))
    return findings