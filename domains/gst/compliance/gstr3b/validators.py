"""
domains/gst/compliance/gstr3b/validators.py

Deterministic validation rules for the GST.GSTR3B compliance module.
Evaluates:
- Table 3.1 outward liability math and reverse-charge integrity
- Table 4 Input Tax Credit (ITC) net calculations and reversal consistency
- Table 6.1 cash and credit ledger payment offset reconciliation
- Restriction checks (e.g., reverse charge cannot be settled via ITC)
Produces structured core.models.Finding instances.
"""

from decimal import Decimal
from typing import List

from core.models import Finding
from domains.gst.compliance.gstr3b.schema import GSTR3BContext

TOLERANCE = Decimal("1.00")  # Monetary rounding tolerance threshold (₹1.00)


def validate_table_3_1_liability_math(context: GSTR3BContext) -> List[Finding]:
    """
    Rule: GST.GSTR3B.TABLE31.MATH_INTEGRITY
    Verifies that tax declared across Table 3.1 sections corresponds logically
    to positive values and computed sums.
    Section 39(1) of CGST Act / Rule 61(5).
    """
    findings: List[Finding] = []
    liability = context.facts.liability

    negative_heads: List[str] = []
    for section_name, section in [
        ("3.1(a) Outward Taxable", liability.outward_taxable),
        ("3.1(b) Zero Rated", liability.zero_rated),
        ("3.1(c) Nil/Exempt", liability.nil_exempt),
        ("3.1(d) Reverse Charge", liability.inward_reverse_charge),
        ("3.1(e) Non-GST", liability.non_gst_outward),
    ]:
        if (
            section.taxable_value < Decimal("0.00")
            or section.igst < Decimal("0.00")
            or section.cgst < Decimal("0.00")
            or section.sgst < Decimal("0.00")
            or section.cess < Decimal("0.00")
        ):
            negative_heads.append(section_name)

    if negative_heads:
        findings.append(
            Finding(
                finding_id="GST-GSTR3B-FINDING-001",
                domain="GST",
                compliance_id="GST.GSTR3B",
                rule_id="GST.GSTR3B.TABLE31.MATH_INTEGRITY",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"Negative tax or taxable amounts declared in Table 3.1: "
                    f"{', '.join(negative_heads)}."
                ),
                remediation_hint="Table 3.1 outward liabilities must not contain negative amounts; net negative adjustments should be reconciled via credit notes or amendments.",
            )
        )
    else:
        findings.append(
            Finding(
                finding_id="GST-GSTR3B-FINDING-001-PASS",
                domain="GST",
                compliance_id="GST.GSTR3B",
                rule_id="GST.GSTR3B.TABLE31.MATH_INTEGRITY",
                severity="INFO",
                outcome="PASS",
                message="Table 3.1 outward liability amounts are non-negative and mathematically valid.",
            )
        )

    # Verify intra-state balance on outward taxable supplies (CGST must equal SGST)
    if (
        liability.outward_taxable.cgst > Decimal("0.00")
        or liability.outward_taxable.sgst > Decimal("0.00")
    ):
        diff = abs(liability.outward_taxable.cgst - liability.outward_taxable.sgst)
        if diff > TOLERANCE:
            findings.append(
                Finding(
                    finding_id="GST-GSTR3B-FINDING-002",
                    domain="GST",
                    compliance_id="GST.GSTR3B",
                    rule_id="GST.GSTR3B.TABLE31.CGST_SGST_SPLIT",
                    severity="HIGH",
                    outcome="FAIL",
                    message=(
                        f"Table 3.1(a) CGST (₹{liability.outward_taxable.cgst}) and "
                        f"SGST (₹{liability.outward_taxable.sgst}) are not equal (diff: ₹{diff:.2f})."
                    ),
                    remediation_hint="Ensure equal reporting of CGST and SGST for intra-state outward supplies.",
                )
            )
        else:
            findings.append(
                Finding(
                    finding_id="GST-GSTR3B-FINDING-002-PASS",
                    domain="GST",
                    compliance_id="GST.GSTR3B",
                    rule_id="GST.GSTR3B.TABLE31.CGST_SGST_SPLIT",
                    severity="INFO",
                    outcome="PASS",
                    message="Table 3.1(a) CGST and SGST amounts are balanced.",
                )
            )

    return findings


def validate_table_4_itc_net_calculation(context: GSTR3BContext) -> List[Finding]:
    """
    Rule: GST.GSTR3B.TABLE4.NET_ITC_CALCULATION
    Verifies that Net ITC in Table 4(C) correctly equals Table 4(A) Available minus Table 4(B) Reversed.
    Section 16, 17 of CGST Act / Rule 42, 43.
    """
    findings: List[Finding] = []
    itc = context.facts.itc

    available = itc.total_itc_available()
    reversed_itc = itc.total_itc_reversed()
    net = itc.net_itc()

    # Verify reversal does not exceed available ITC
    excess_reversals: List[str] = []
    if reversed_itc.igst > available.igst + TOLERANCE:
        excess_reversals.append(f"IGST (rev: {reversed_itc.igst}, avail: {available.igst})")
    if reversed_itc.cgst > available.cgst + TOLERANCE:
        excess_reversals.append(f"CGST (rev: {reversed_itc.cgst}, avail: {available.cgst})")
    if reversed_itc.sgst > available.sgst + TOLERANCE:
        excess_reversals.append(f"SGST (rev: {reversed_itc.sgst}, avail: {available.sgst})")
    if reversed_itc.cess > available.cess + TOLERANCE:
        excess_reversals.append(f"Cess (rev: {reversed_itc.cess}, avail: {available.cess})")

    if excess_reversals:
        findings.append(
            Finding(
                finding_id="GST-GSTR3B-FINDING-003",
                domain="GST",
                compliance_id="GST.GSTR3B",
                rule_id="GST.GSTR3B.TABLE4.REVERSAL_EXCEEDS_AVAILABLE",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"ITC reversals in Table 4(B) exceed Table 4(A) available credit: "
                    f"{', '.join(excess_reversals)}."
                ),
                remediation_hint="Verify Table 4(B) reversals against Table 4(A) available credits for the period.",
            )
        )
    else:
        findings.append(
            Finding(
                finding_id="GST-GSTR3B-FINDING-003-PASS",
                domain="GST",
                compliance_id="GST.GSTR3B",
                rule_id="GST.GSTR3B.TABLE4.REVERSAL_EXCEEDS_AVAILABLE",
                severity="INFO",
                outcome="PASS",
                message="Table 4(B) ITC reversals do not exceed Table 4(A) available credit.",
            )
        )

    # Arithmetic consistency for Net ITC
    computed_net_tax = (
        (available.igst - reversed_itc.igst)
        + (available.cgst - reversed_itc.cgst)
        + (available.sgst - reversed_itc.sgst)
        + (available.cess - reversed_itc.cess)
    )
    if abs(net.total_tax - computed_net_tax) > TOLERANCE:
        findings.append(
            Finding(
                finding_id="GST-GSTR3B-FINDING-004",
                domain="GST",
                compliance_id="GST.GSTR3B",
                rule_id="GST.GSTR3B.TABLE4.NET_ITC_CALCULATION",
                severity="HIGH",
                outcome="FAIL",
                message="Net ITC calculation discrepancy between Table 4(A) and 4(B).",
                remediation_hint="Re-compute Table 4(C) net credit as Table 4(A) Available minus Table 4(B) Reversed.",
            )
        )
    else:
        findings.append(
            Finding(
                finding_id="GST-GSTR3B-FINDING-004-PASS",
                domain="GST",
                compliance_id="GST.GSTR3B",
                rule_id="GST.GSTR3B.TABLE4.NET_ITC_CALCULATION",
                severity="INFO",
                outcome="PASS",
                message="Table 4(C) Net ITC calculation is arithmetically consistent.",
            )
        )

    return findings


def validate_table_6_1_payment_offsets(context: GSTR3BContext) -> List[Finding]:
    """
    Rule: GST.GSTR3B.TABLE61.PAYMENT_OFFSET_CONSISTENCY
    Reconciles Table 6.1 tax payable with amounts paid through cash and ITC.
    Tax Payable == Paid Through ITC + Paid in Cash.
    """
    findings: List[Finding] = []
    payment = context.facts.payment

    payable = payment.tax_payable
    itc_paid = payment.paid_through_itc
    cash_paid = payment.paid_in_cash

    unbalanced_heads: List[str] = []

    for head_name, p_val, itc_val, cash_val in [
        ("IGST", payable.igst, itc_paid.igst, cash_paid.igst),
        ("CGST", payable.cgst, itc_paid.cgst, cash_paid.cgst),
        ("SGST", payable.sgst, itc_paid.sgst, cash_paid.sgst),
        ("Cess", payable.cess, itc_paid.cess, cash_paid.cess),
    ]:
        if p_val > Decimal("0.00"):
            diff = abs(p_val - (itc_val + cash_val))
            if diff > TOLERANCE:
                unbalanced_heads.append(
                    f"{head_name} (Payable: {p_val}, Settled: {itc_val + cash_val}, Diff: {diff:.2f})"
                )

    if unbalanced_heads:
        findings.append(
            Finding(
                finding_id="GST-GSTR3B-FINDING-005",
                domain="GST",
                compliance_id="GST.GSTR3B",
                rule_id="GST.GSTR3B.TABLE61.PAYMENT_OFFSET_CONSISTENCY",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"Table 6.1 tax payable is not fully discharged by ITC and Cash payments: "
                    f"{', '.join(unbalanced_heads)}."
                ),
                remediation_hint="Ensure total tax payable matches the sum of credit ledger offset and cash ledger payment.",
            )
        )
    else:
        findings.append(
            Finding(
                finding_id="GST-GSTR3B-FINDING-005-PASS",
                domain="GST",
                compliance_id="GST.GSTR3B",
                rule_id="GST.GSTR3B.TABLE61.PAYMENT_OFFSET_CONSISTENCY",
                severity="INFO",
                outcome="PASS",
                message="Table 6.1 tax payments fully discharge declared liabilities.",
            )
        )

    return findings


def validate_reverse_charge_cash_payment_restriction(
    context: GSTR3BContext,
) -> List[Finding]:
    """
    Rule: GST.GSTR3B.RCM.CASH_PAYMENT_MANDATORY
    Statutory restriction under Section 49(4) of CGST Act:
    Tax liability on inward supplies liable to reverse charge (Table 3.1(d))
    CANNOT be discharged using Input Tax Credit. It MUST be paid in cash.
    """
    findings: List[Finding] = []
    liability = context.facts.liability
    payment = context.facts.payment

    rcm_total_tax = liability.inward_reverse_charge.total_tax
    cash_total_paid = (
        payment.paid_in_cash.igst
        + payment.paid_in_cash.cgst
        + payment.paid_in_cash.sgst
        + payment.paid_in_cash.cess
    )

    if rcm_total_tax > Decimal("0.00"):
        if cash_total_paid < (rcm_total_tax - TOLERANCE):
            findings.append(
                Finding(
                    finding_id="GST-GSTR3B-FINDING-006",
                    domain="GST",
                    compliance_id="GST.GSTR3B",
                    rule_id="GST.GSTR3B.RCM.CASH_PAYMENT_MANDATORY",
                    severity="HIGH",
                    outcome="FAIL",
                    message=(
                        f"Reverse charge liability of ₹{rcm_total_tax:.2f} declared in Table 3.1(d), "
                        f"but total cash paid in Table 6.1 is only ₹{cash_total_paid:.2f}. "
                        "Reverse charge liability must be paid in cash."
                    ),
                    remediation_hint="Discharge 100% of reverse-charge liability via electronic cash ledger.",
                )
            )
        else:
            findings.append(
                Finding(
                    finding_id="GST-GSTR3B-FINDING-006-PASS",
                    domain="GST",
                    compliance_id="GST.GSTR3B",
                    rule_id="GST.GSTR3B.RCM.CASH_PAYMENT_MANDATORY",
                    severity="INFO",
                    outcome="PASS",
                    message="Reverse charge liability is adequately covered by electronic cash ledger payments.",
                )
            )

    return findings


def run_gstr3b_validators(context: GSTR3BContext) -> List[Finding]:
    """
    Executes all deterministic GSTR-3B validation rules and compiles findings.
    """
    findings: List[Finding] = []
    findings.extend(validate_table_3_1_liability_math(context))
    findings.extend(validate_table_4_itc_net_calculation(context))
    findings.extend(validate_table_6_1_payment_offsets(context))
    findings.extend(validate_reverse_charge_cash_payment_restriction(context))
    return findings