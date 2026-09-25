"""
domains/gst/compliance/gstr2b_recon/validators.py

Deterministic statutory validation rules for the GST.GSTR2B_RECON compliance module.
Enforces:
- Section 16(2)(aa) CGST Act: Ineligible credit claim for invoices missing in Form GSTR-2B
- Rule 36(4) CGST Rules: Input Tax Credit restricted to auto-drafted amounts
- Value discrepancy enforcement between purchase books and GSTR-2B
- Ineligible ITC claiming restrictions (blocked credits, non-filing suppliers, POS issues)
- Unclaimed inward supply identification
Produces structured core.models.Finding instances.
"""

from decimal import Decimal
from typing import List

from core.models import Finding
from domains.gst.compliance.gstr2b_recon.schema import (
    GSTR2BReconContext,
    GSTR2BReconMatchStatus,
)

TOLERANCE = Decimal("1.00")


def validate_missing_in_2b_itc_risk(context: GSTR2BReconContext) -> List[Finding]:
    """
    Rule: GST.GSTR2B_RECON.SEC16_2_AA.MISSING_IN_2B
    Under Section 16(2)(aa) of the CGST Act (effective Jan 1, 2022) read with Rule 36(4),
    no taxpayer can claim ITC unless details of such invoice have been furnished by the supplier
    in Form GSTR-1/IFF and communicated in Form GSTR-2B.
    Flags all purchase register entries missing in GSTR-2B as at-risk.
    """
    findings: List[Finding] = []
    summary = context.facts.summary

    missing_items = [
        item
        for item in context.facts.reconciled_items
        if item.match_status == GSTR2BReconMatchStatus.IN_PR_NOT_IN_2B
    ]

    if missing_items:
        at_risk_tax = summary.at_risk_itc_pr_not_in_2b
        sample_invoices = [
            f"{it.purchase_item.document_number} (₹{it.tax_diff:.2f})"
            for it in missing_items[:5]
            if it.purchase_item
        ]

        findings.append(
            Finding(
                finding_id="GST-2BRECON-FINDING-001",
                domain="GST",
                compliance_id="GST.GSTR2B_RECON",
                rule_id="GST.GSTR2B_RECON.SEC16_2_AA.MISSING_IN_2B",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"Found {len(missing_items)} invoice(s) in books missing from GSTR-2B. "
                    f"At-risk ITC under Section 16(2)(aa): ₹{at_risk_tax:.2f}. "
                    f"Sample invoices: {', '.join(sample_invoices)}."
                ),
                remediation_hint=(
                    "Follow up with suppliers under Section 16(2)(aa) to file Form GSTR-1/IFF. Do not claim ITC in Form GSTR-3B "
                    "for these invoices until reflected in GSTR-2B to avoid Section 73/74 demand notices."
                ),
            )
        )
    return findings


def validate_itc_value_mismatches(context: GSTR2BReconContext) -> List[Finding]:
    """
    Rule: GST.GSTR2B_RECON.VALUE_MISMATCH
    Validates tax and taxable value differences between purchase books and GSTR-2B.
    Flags excess claims where purchase register tax exceeds auto-drafted GSTR-2B tax.
    """
    findings: List[Finding] = []
    value_mismatches = [
        item
        for item in context.facts.reconciled_items
        if item.match_status == GSTR2BReconMatchStatus.VALUE_MISMATCH
    ]

    excess_claimed_items: List[str] = []
    total_excess_claimed = Decimal("0.00")

    for item in value_mismatches:
        if not item.purchase_item or not item.gstr2b_item:
            continue

        pr_tax = (
            item.purchase_item.igst_amount
            + item.purchase_item.cgst_amount
            + item.purchase_item.sgst_amount
            + item.purchase_item.cess_amount
        )
        b2_tax = (
            item.gstr2b_item.igst_amount
            + item.gstr2b_item.cgst_amount
            + item.gstr2b_item.sgst_amount
            + item.gstr2b_item.cess_amount
        )

        if pr_tax > (b2_tax + TOLERANCE):
            diff = pr_tax - b2_tax
            total_excess_claimed += diff
            excess_claimed_items.append(
                f"{item.purchase_item.document_number} (PR: ₹{pr_tax:.2f} vs 2B: ₹{b2_tax:.2f})"
            )

    if excess_claimed_items:
        findings.append(
            Finding(
                finding_id="GST-2BRECON-FINDING-002",
                domain="GST",
                compliance_id="GST.GSTR2B_RECON",
                rule_id="GST.GSTR2B_RECON.VALUE_MISMATCH",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"Tax claimed in purchase register exceeds GSTR-2B on {len(excess_claimed_items)} invoice(s). "
                    f"Total excess claimed: ₹{total_excess_claimed:.2f}. "
                    f"Records: {', '.join(excess_claimed_items[:3])}."
                ),
                remediation_hint="Restrict ITC claim in GSTR-3B to the tax amount appearing in GSTR-2B as per Rule 36(4).",
            )
        )
    elif value_mismatches:
        findings.append(
            Finding(
                finding_id="GST-2BRECON-FINDING-002-REVIEW",
                domain="GST",
                compliance_id="GST.GSTR2B_RECON",
                rule_id="GST.GSTR2B_RECON.VALUE_MISMATCH",
                severity="MEDIUM",
                outcome="REVIEW",
                message=(
                    f"Identified {len(value_mismatches)} record(s) with value differences where PR <= 2B. "
                    "Review taxable base rounding or rate variations."
                ),
                remediation_hint="Verify whether vendor reported a higher invoice value in GSTR-1 than booked in ERP.",
            )
        )
    else:
        if context.facts.summary.total_pr_invoices is None:
            return findings
        findings.append(
            Finding(
                finding_id="GST-2BRECON-FINDING-002-PASS",
                domain="GST",
                compliance_id="GST.GSTR2B_RECON",
                rule_id="GST.GSTR2B_RECON.VALUE_MISMATCH",
                severity="INFO",
                outcome="PASS",
                message="Matched invoices have zero value/tax discrepancies between books and GSTR-2B.",
            )
        )

    return findings


def validate_ineligible_itc_flags(context: GSTR2BReconContext) -> List[Finding]:
    """
    Rule: GST.GSTR2B_RECON.INELIGIBLE_ITC
    Identifies invoices explicitly flagged as ineligible in GSTR-2B (e.g., ITC Availability = 'N'
    due to Place of Supply rules, Section 16(4) time-bar, or recipient state restrictions).
    """
    findings: List[Finding] = []
    ineligible_items = [
        item
        for item in context.facts.reconciled_items
        if item.match_status == GSTR2BReconMatchStatus.ITC_INELIGIBLE_IN_2B
    ]

    if ineligible_items:
        ineligible_tax = sum(
            (
                (
                    it.gstr2b_item.igst_amount
                    + it.gstr2b_item.cgst_amount
                    + it.gstr2b_item.sgst_amount
                    + it.gstr2b_item.cess_amount
                )
                for it in ineligible_items
                if it.gstr2b_item
            ),
            Decimal("0.00"),
        )
        sample_notes = [
            f"{it.gstr2b_item.document_number} ({it.gstr2b_item.itc_ineligibility_reason or 'Marked N in 2B'})"
            for it in ineligible_items[:3]
            if it.gstr2b_item
        ]

        findings.append(
            Finding(
                finding_id="GST-2BRECON-FINDING-003",
                domain="GST",
                compliance_id="GST.GSTR2B_RECON",
                rule_id="GST.GSTR2B_RECON.INELIGIBLE_ITC",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"{len(ineligible_items)} invoice(s) totaling ₹{ineligible_tax:.2f} are flagged "
                    f"ineligible for credit in Form GSTR-2B. Entries: {', '.join(sample_notes)}."
                ),
                remediation_hint=(
                    "Exclude ineligible credits from Table 4(A) or declare under Table 4(B)/4(D) in GSTR-3B "
                    "to prevent statutory recovery."
                ),
            )
        )
    else:
        if context.facts.summary.total_pr_invoices is None:
            return findings
        findings.append(
            Finding(
                finding_id="GST-2BRECON-FINDING-003-PASS",
                domain="GST",
                compliance_id="GST.GSTR2B_RECON",
                rule_id="GST.GSTR2B_RECON.INELIGIBLE_ITC",
                severity="INFO",
                outcome="PASS",
                message="No matched supplies flagged as ineligible (ITC = 'N') in Form GSTR-2B.",
            )
        )

    return findings


def validate_supplier_filing_status(context: GSTR2BReconContext) -> List[Finding]:
    """
    Rule: GST.GSTR2B_RECON.SUPPLIER_GSTR1_UNFILED
    Identifies inward supplies where the supplier saved but failed to file Form GSTR-1/IFF.
    Credit is not legally available until supplier filing is completed.
    """
    findings: List[Finding] = []
    unfiled_items = [
        item
        for item in context.facts.reconciled_items
        if item.match_status == GSTR2BReconMatchStatus.SUPPLIER_GSTR1_NOT_FILED
        or (
            item.gstr2b_item is not None
            and str(item.gstr2b_item.supplier_filing_status).upper() not in ("Y", "YES", "TRUE")
        )
    ]

    if unfiled_items:
        findings.append(
            Finding(
                finding_id="GST-2BRECON-FINDING-004",
                domain="GST",
                compliance_id="GST.GSTR2B_RECON",
                rule_id="GST.GSTR2B_RECON.SUPPLIER_GSTR1_UNFILED",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"{len(unfiled_items)} supply item(s) appear in GSTR-2B with unfiled supplier GSTR-1 status. "
                    "Tax cannot be claimed as eligible ITC until supplier formally submits return."
                ),
                remediation_hint="Notify supplier to complete Form GSTR-1 submission and obtain ARN.",
            )
        )
    else:
        if context.facts.summary.total_pr_invoices is None:
            return findings
        findings.append(
            Finding(
                finding_id="GST-2BRECON-FINDING-004-PASS",
                domain="GST",
                compliance_id="GST.GSTR2B_RECON",
                rule_id="GST.GSTR2B_RECON.SUPPLIER_GSTR1_UNFILED",
                severity="INFO",
                outcome="PASS",
                message="All supplier outward returns reflecting in GSTR-2B are confirmed filed.",
            )
        )

    return findings


def validate_unclaimed_gstr2b_supplies(context: GSTR2BReconContext) -> List[Finding]:
    """
    Rule: GST.GSTR2B_RECON.UNCLAIMED_IN_PR
    Detects inward supplies present and eligible in Form GSTR-2B but omitted from purchase books.
    Represents an unavailed Input Tax Credit opportunity.
    """
    findings: List[Finding] = []
    unclaimed_tax = context.facts.summary.unclaimed_itc_in_2b_not_in_pr
    unclaimed_count = context.facts.summary.in_2b_not_in_pr_count or sum(
        1 for item in context.facts.reconciled_items
        if item.match_status == GSTR2BReconMatchStatus.IN_2B_NOT_IN_PR
    )

    if unclaimed_count > 0 and unclaimed_tax > TOLERANCE:
        findings.append(
            Finding(
                finding_id="GST-2BRECON-FINDING-005",
                domain="GST",
                compliance_id="GST.GSTR2B_RECON",
                rule_id="GST.GSTR2B_RECON.UNCLAIMED_IN_PR",
                severity="LOW",
                outcome="INFO",
                message=(
                    f"Found {unclaimed_count} invoice(s) in GSTR-2B totaling ₹{unclaimed_tax:,.2f} "
                    "eligible ITC not recorded in internal purchase register."
                ),
                remediation_hint="Verify with procurement/accounts payable to book missing bills and claim eligible ITC.",
            )
        )
    else:
        findings.append(
            Finding(
                finding_id="GST-2BRECON-FINDING-005-PASS",
                domain="GST",
                compliance_id="GST.GSTR2B_RECON",
                rule_id="GST.GSTR2B_RECON.UNCLAIMED_IN_PR",
                severity="INFO",
                outcome="PASS",
                message="No significant unbooked GSTR-2B eligible credits detected.",
            )
        )

    return findings


def run_gstr2b_recon_validators(context: GSTR2BReconContext) -> List[Finding]:
    """
    Executes all deterministic GSTR-2B reconciliation validation rules.
    """
    findings: List[Finding] = []
    missing_findings = validate_missing_in_2b_itc_risk(context)
    if not missing_findings:
        missing_findings = [
            Finding(
                finding_id="GST-2BRECON-FINDING-001-PASS",
                domain="GST",
                compliance_id="GST.GSTR2B_RECON",
                rule_id="GST.GSTR2B_RECON.SEC16_2_AA.MISSING_IN_2B",
                severity="INFO",
                outcome="PASS",
                message="All purchase register invoices are reflected in Form GSTR-2B.",
            )
        ]
    findings.extend(missing_findings)
    findings.extend(validate_itc_value_mismatches(context))
    findings.extend(validate_ineligible_itc_flags(context))
    findings.extend(validate_supplier_filing_status(context))
    findings.extend(validate_unclaimed_gstr2b_supplies(context))
    return findings