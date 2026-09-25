"""
domains/gst/compliance/gstr1_3b_recon/validators.py

Deterministic statutory validation rules for the GST.GSTR1_3B_RECON compliance module.
Evaluates:
- Rule 88C CGST Rules: System-generated Form GST DRC-01B triggers (> ₹25 Lakhs and > 20% variance)
- Section 75(12) CGST Act: Self-assessed tax recovery for unpaid outward liabilities
- Individual tax head parity checks (IGST, CGST, SGST, Cess) between GSTR-1 and GSTR-3B
- Outward taxable turnover discrepancies
- Negative variance / excess tax payment checks in GSTR-3B
Produces structured core.models.Finding instances.
"""

from decimal import Decimal
from typing import List

from core.models import Finding
from domains.gst.compliance.gstr1_3b_recon.schema import GSTR1To3BReconContext

TOLERANCE = Decimal("1.00")
RULE_88C_AMOUNT_LIMIT = Decimal("2500000.00")
RULE_88C_PERCENT_LIMIT = Decimal("20.00")


def validate_rule_88c_drc_01b_variance(
    context: GSTR1To3BReconContext,
) -> List[Finding]:
    """
    Rule: GST.GSTR1_3B_RECON.RULE88C.DRC01B_THRESHOLD
    Statutory rule under Rule 88C of CGST Rules read with Section 75(12):
    When outward tax liability reported in Form GSTR-1/IFF exceeds tax paid in
    Form GSTR-3B by more than ₹25,00,000 and 20%, an automated notice in Form
    GST DRC-01B Part A is triggered. Subsequent GSTR-1 filing is blocked under
    Rule 59(6) until payment or explanation is submitted.
    """
    findings: List[Finding] = []
    summary = context.facts.summary

    if summary.drc_01b_triggered:
        findings.append(
            Finding(
                finding_id="GST-13BRECON-FINDING-001",
                domain="GST",
                compliance_id="GST.GSTR1_3B_RECON",
                rule_id="GST.GSTR1_3B_RECON.RULE88C.DRC01B_THRESHOLD",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"Outward tax reported in GSTR-1 exceeds GSTR-3B by ₹{summary.net_tax_variance:,.2f} "
                    f"({summary.variance_percentage:.2f}%), breaching the statutory Rule 88C limit "
                    f"(> ₹25 Lakhs & > 20%). Risk of immediate Form GST DRC-01B notice and portal filing block."
                ),
                remediation_hint=(
                    "Discharge differential tax liability with interest via Form GST DRC-03 or submit "
                    "reasons for discrepancy in Form GST DRC-01B Part B under Rule 59(6) to prevent blocking of Form GSTR-1."
                ),
            )
        )
    elif summary.net_tax_variance > TOLERANCE:
        findings.append(
            Finding(
                finding_id="GST-13BRECON-FINDING-001-WARN",
                domain="GST",
                compliance_id="GST.GSTR1_3B_RECON",
                rule_id="GST.GSTR1_3B_RECON.RULE88C.DRC01B_THRESHOLD",
                severity="MEDIUM",
                outcome="PASS",
                message=(
                    f"GSTR-1 tax liability exceeds GSTR-3B payment by ₹{summary.net_tax_variance:,.2f} "
                    f"({summary.variance_percentage:.2f}%). Below Rule 88C DRC-01B automatic limits, "
                    "but subject to scrutiny under Section 75(12)."
                ),
                remediation_hint="Verify whether unpaid liability pertains to credit notes or timing differences.",
            )
        )
    else:
        findings.append(
            Finding(
                finding_id="GST-13BRECON-FINDING-001-PASS",
                domain="GST",
                compliance_id="GST.GSTR1_3B_RECON",
                rule_id="GST.GSTR1_3B_RECON.RULE88C.DRC01B_THRESHOLD",
                severity="INFO",
                outcome="PASS",
                message="Outward tax liability reported in GSTR-1 is fully discharged in Form GSTR-3B. No Rule 88C risk.",
            )
        )

    return findings


def validate_individual_tax_head_variances(
    context: GSTR1To3BReconContext,
) -> List[Finding]:
    """
    Rule: GST.GSTR1_3B_RECON.HEAD_VARIANCE
    Validates tax component alignment between GSTR-1 and GSTR-3B.
    Flags any individual tax head (IGST, CGST, SGST, Cess) where GSTR-1 liability
    exceeds GSTR-3B paid amount by more than the rounding tolerance.
    """
    findings: List[Finding] = []
    summary = context.facts.summary

    underpaid_heads: List[str] = []
    for var in [
        summary.igst_variance,
        summary.cgst_variance,
        summary.sgst_variance,
        summary.cess_variance,
    ]:
        if var.is_excess_liability_in_gstr1:
            underpaid_heads.append(
                f"{var.head_name} (GSTR-1: ₹{var.gstr1_amount:,.2f}, "
                f"GSTR-3B: ₹{var.gstr3b_amount:,.2f}, Diff: ₹{var.variance:,.2f})"
            )

    if underpaid_heads:
        findings.append(
            Finding(
                finding_id="GST-13BRECON-FINDING-002",
                domain="GST",
                compliance_id="GST.GSTR1_3B_RECON",
                rule_id="GST.GSTR1_3B_RECON.HEAD_VARIANCE",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"Tax head underpayment detected in GSTR-3B compared to GSTR-1: "
                    f"{'; '.join(underpaid_heads)}."
                ),
                remediation_hint="Amend Table 3.1 in next GSTR-3B return or pay differential liability under Section 75(12) via Form GST DRC-03.",
            )
        )
    else:
        findings.append(
            Finding(
                finding_id="GST-13BRECON-FINDING-002-PASS",
                domain="GST",
                compliance_id="GST.GSTR1_3B_RECON",
                rule_id="GST.GSTR1_3B_RECON.HEAD_VARIANCE",
                severity="INFO",
                outcome="PASS",
                message="All tax heads (IGST, CGST, SGST, Cess) in GSTR-3B equal or exceed GSTR-1 declared amounts.",
            )
        )

    return findings


def validate_taxable_turnover_variance(
    context: GSTR1To3BReconContext,
) -> List[Finding]:
    """
    Rule: GST.GSTR1_3B_RECON.TURNOVER_VARIANCE
    Checks parity between net taxable outward supplies declared in GSTR-1
    and taxable supplies declared in GSTR-3B Table 3.1(a) + 3.1(b).
    """
    findings: List[Finding] = []
    summary = context.facts.summary

    diff = summary.net_taxable_variance

    if diff > TOLERANCE:
        findings.append(
            Finding(
                finding_id="GST-13BRECON-FINDING-003",
                domain="GST",
                compliance_id="GST.GSTR1_3B_RECON",
                rule_id="GST.GSTR1_3B_RECON.TURNOVER_VARIANCE",
                severity="MEDIUM",
                outcome="REVIEW",
                message=(
                    f"Net taxable turnover mismatch: GSTR-1 reports ₹{summary.gstr1_taxable_total:,.2f} "
                    f"while GSTR-3B reports ₹{summary.gstr3b_taxable_total:,.2f} "
                    f"(Difference: ₹{diff:,.2f})."
                ),
                remediation_hint="Reconcile outward invoice lines against GSTR-3B Table 3.1 declared taxable turnover.",
            )
        )
    elif diff < -TOLERANCE:
        findings.append(
            Finding(
                finding_id="GST-13BRECON-FINDING-003-OVER",
                domain="GST",
                compliance_id="GST.GSTR1_3B_RECON",
                rule_id="GST.GSTR1_3B_RECON.TURNOVER_VARIANCE",
                severity="LOW",
                outcome="INFO",
                message=(
                    f"GSTR-3B reports higher taxable turnover (₹{summary.gstr3b_taxable_total:,.2f}) "
                    f"than GSTR-1 (₹{summary.gstr1_taxable_total:,.2f}). Excess declared: ₹{abs(diff):,.2f}."
                ),
                remediation_hint="Ensure missing outward invoices or debit notes are reported in subsequent GSTR-1 filing.",
            )
        )
    else:
        findings.append(
            Finding(
                finding_id="GST-13BRECON-FINDING-003-PASS",
                domain="GST",
                compliance_id="GST.GSTR1_3B_RECON",
                rule_id="GST.GSTR1_3B_RECON.TURNOVER_VARIANCE",
                severity="INFO",
                outcome="PASS",
                message="Taxable outward turnover matches consistently between GSTR-1 and GSTR-3B.",
            )
        )

    return findings


def validate_excess_tax_paid_in_3b(
    context: GSTR1To3BReconContext,
) -> List[Finding]:
    """
    Rule: GST.GSTR1_3B_RECON.EXCESS_TAX_PAID_3B
    Detects instances where tax paid in GSTR-3B exceeds liability declared in GSTR-1.
    Represents potential advance tax payment or opportunities for outward amendment.
    """
    findings: List[Finding] = []
    summary = context.facts.summary

    if summary.net_tax_variance < -TOLERANCE:
        excess_paid = abs(summary.net_tax_variance)
        findings.append(
            Finding(
                finding_id="GST-13BRECON-FINDING-004",
                domain="GST",
                compliance_id="GST.GSTR1_3B_RECON",
                rule_id="GST.GSTR1_3B_RECON.EXCESS_TAX_PAID_3B",
                severity="LOW",
                outcome="INFO",
                message=(
                    f"Tax paid in GSTR-3B (₹{summary.gstr3b_total_tax:,.2f}) exceeds GSTR-1 liability "
                    f"(₹{summary.gstr1_total_tax:,.2f}) by ₹{excess_paid:,.2f}."
                ),
                remediation_hint=(
                    "Check if invoices were omitted from GSTR-1 or if excess tax was deposited; "
                    "declare unmapped invoices in next GSTR-1 or adjust future GSTR-3B liability."
                ),
            )
        )
    else:
        findings.append(
            Finding(
                finding_id="GST-13BRECON-FINDING-004-PASS",
                domain="GST",
                compliance_id="GST.GSTR1_3B_RECON",
                rule_id="GST.GSTR1_3B_RECON.EXCESS_TAX_PAID_3B",
                severity="INFO",
                outcome="PASS",
                message="No excess tax payment identified in GSTR-3B over GSTR-1.",
            )
        )

    return findings


def run_gstr1_3b_recon_validators(
    context: GSTR1To3BReconContext,
) -> List[Finding]:
    """
    Executes all deterministic GSTR-1 vs GSTR-3B outward reconciliation validators.
    """
    findings: List[Finding] = []
    findings.extend(validate_rule_88c_drc_01b_variance(context))
    findings.extend(validate_individual_tax_head_variances(context))
    findings.extend(validate_taxable_turnover_variance(context))
    findings.extend(validate_excess_tax_paid_in_3b(context))
    return findings