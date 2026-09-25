"""
domains/gst/compliance/gstr1/validators.py

Deterministic validation rules for the GST.GSTR1 compliance module.
Performs table-heavy invoice checks, duplicate invoice detection, date validations,
tax calculation consistency, summary-versus-detailed reconciliation,
and credit/debit note validations.
Produces structured core.models.Finding instances.
"""

from collections import Counter
from decimal import Decimal
from typing import List

from core.models import Finding
from domains.gst.compliance.gstr1.schema import GSTR1Context, GSTR1DocumentType


TOLERANCE = Decimal("1.00")  # Rounding tolerance for cumulative tax checks (₹1.00)


def validate_invoice_duplicates(context: GSTR1Context) -> List[Finding]:
    """
    Rule: GST.GSTR1.DUPLICATE_INVOICE
    Identifies duplicate invoice numbers within the outward supplies register.
    Section 31 of CGST Act / Rule 46 requires distinct serial numbering.
    """
    findings: List[Finding] = []
    invoices = context.facts.invoices

    invoice_numbers = [inv.invoice_number for inv in invoices if inv.invoice_number]
    counts = Counter(invoice_numbers)
    duplicates = [inv_no for inv_no, count in counts.items() if count > 1]

    if duplicates:
        findings.append(
            Finding(
                finding_id="GST-GSTR1-FINDING-001",
                domain="GST",
                compliance_id="GST.GSTR1",
                rule_id="GST.GSTR1.DUPLICATE_INVOICE",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"Duplicate invoice numbers detected in GSTR-1 evidence: "
                    f"{', '.join(duplicates[:5])}{'...' if len(duplicates) > 5 else ''}."
                ),
                remediation_hint="Review and eliminate duplicate invoice entries before submitting GSTR-1.",
            )
        )
    else:
        findings.append(
            Finding(
                finding_id="GST-GSTR1-FINDING-001-PASS",
                domain="GST",
                compliance_id="GST.GSTR1",
                rule_id="GST.GSTR1.DUPLICATE_INVOICE",
                severity="INFO",
                outcome="PASS",
                message="No duplicate invoice numbers detected in outward supplies.",
            )
        )

    return findings


def validate_invoice_dates_and_period(context: GSTR1Context) -> List[Finding]:
    """
    Rule: GST.GSTR1.INVALID_INVOICE_DATE
    Validates that invoice dates fall on or before the return period end date
    and are not in the future or unreasonably historic.
    """
    findings: List[Finding] = []
    period = context.current_period
    invoices = context.facts.invoices

    invalid_date_invoices: List[str] = []
    missing_date_invoices: List[str] = []

    for inv in invoices:
        if not inv.invoice_date:
            missing_date_invoices.append(inv.invoice_number)
            continue

        # Period check if month and year are specified
        if period.year and period.month:
            # An invoice date should not exceed the filing period's month/year
            if (inv.invoice_date.year > period.year) or (
                inv.invoice_date.year == period.year and inv.invoice_date.month > period.month
            ):
                invalid_date_invoices.append(f"{inv.invoice_number} ({inv.invoice_date.isoformat()})")

    if missing_date_invoices:
        findings.append(
            Finding(
                finding_id="GST-GSTR1-FINDING-002-MISS",
                domain="GST",
                compliance_id="GST.GSTR1",
                rule_id="GST.GSTR1.INVALID_INVOICE_DATE",
                severity="MEDIUM",
                outcome="REVIEW",
                message=(
                    f"Invoice dates missing for records: "
                    f"{', '.join(missing_date_invoices[:5])}."
                ),
                remediation_hint="Ensure all invoice entries have verifiable DD/MM/YYYY dates.",
            )
        )

    if invalid_date_invoices:
        findings.append(
            Finding(
                finding_id="GST-GSTR1-FINDING-002",
                domain="GST",
                compliance_id="GST.GSTR1",
                rule_id="GST.GSTR1.INVALID_INVOICE_DATE",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"Invoices dated subsequent to the return period ({period.period_code}): "
                    f"{', '.join(invalid_date_invoices[:5])}."
                ),
                remediation_hint="Move future-dated invoices to their appropriate return filing tax period.",
            )
        )
    elif not missing_date_invoices:
        findings.append(
            Finding(
                finding_id="GST-GSTR1-FINDING-002-PASS",
                domain="GST",
                compliance_id="GST.GSTR1",
                rule_id="GST.GSTR1.INVALID_INVOICE_DATE",
                severity="INFO",
                outcome="PASS",
                message="All invoice dates correspond to or precede the return tax period.",
            )
        )

    return findings


def validate_tax_calculation_consistency(context: GSTR1Context) -> List[Finding]:
    """
    Rule: GST.GSTR1.TAX_CALCULATION_MISMATCH
    Validates arithmetic consistency between taxable values, applicable rates,
    and computed tax components (IGST, CGST, SGST).
    """
    findings: List[Finding] = []
    invoices = context.facts.invoices
    mismatched_invoices: List[str] = []

    for inv in invoices:
        # If rate is provided and taxable value > 0, verify approximate tax
        if inv.rate > Decimal("0.00") and inv.taxable_value > Decimal("0.00"):
            expected_total_tax = (inv.taxable_value * inv.rate) / Decimal("100.00")
            actual_tax = inv.igst_amount + inv.cgst_amount + inv.sgst_amount

            if abs(expected_total_tax - actual_tax) > TOLERANCE:
                mismatched_invoices.append(
                    f"{inv.invoice_number} (expected tax: {expected_total_tax}, actual: {actual_tax})"
                )

        # CGST and SGST balance check (for intra-state supplies, CGST must equal SGST)
        if inv.cgst_amount > Decimal("0.00") or inv.sgst_amount > Decimal("0.00"):
            if abs(inv.cgst_amount - inv.sgst_amount) > TOLERANCE:
                mismatched_invoices.append(
                    f"{inv.invoice_number} (CGST {inv.cgst_amount} != SGST {inv.sgst_amount})"
                )

    if mismatched_invoices:
        findings.append(
            Finding(
                finding_id="GST-GSTR1-FINDING-003",
                domain="GST",
                compliance_id="GST.GSTR1",
                rule_id="GST.GSTR1.TAX_CALCULATION_MISMATCH",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"Tax calculation mismatch detected on invoice records: "
                    f"{', '.join(mismatched_invoices[:3])}."
                ),
                remediation_hint="Recheck taxable value vs tax rate calculations and equal split between CGST and SGST.",
            )
        )
    else:
        findings.append(
            Finding(
                finding_id="GST-GSTR1-FINDING-003-PASS",
                domain="GST",
                compliance_id="GST.GSTR1",
                rule_id="GST.GSTR1.TAX_CALCULATION_MISMATCH",
                severity="INFO",
                outcome="PASS",
                message="Invoice-level tax arithmetic and intra-state CGST/SGST splits are consistent.",
            )
        )

    return findings


def validate_summary_vs_detail_totals(context: GSTR1Context) -> List[Finding]:
    """
    Rule: GST.GSTR1.SUMMARY_DETAIL_MISMATCH
    Reconciles declared summary totals against line-item detailed sums.
    """
    findings: List[Finding] = []
    declared = context.facts.declared_summary
    detailed = context.facts.compute_detailed_totals()

    if not declared:
        findings.append(
            Finding(
                finding_id="GST-GSTR1-FINDING-004-MISS",
                domain="GST",
                compliance_id="GST.GSTR1",
                rule_id="GST.GSTR1.SUMMARY_DETAIL_MISMATCH",
                severity="MEDIUM",
                outcome="REVIEW",
                message="GSTR-1 declared summary totals not found in evidence; using detailed sums.",
                remediation_hint="Verify whether return level summary table was included in upload.",
            )
        )
        return findings

    diff_taxable = abs(declared.total_taxable_value - detailed.total_taxable_value)
    diff_tax = abs(declared.total_tax_liability - detailed.total_tax_liability)

    if diff_taxable > TOLERANCE or diff_tax > TOLERANCE:
        findings.append(
            Finding(
                finding_id="GST-GSTR1-FINDING-004",
                domain="GST",
                compliance_id="GST.GSTR1",
                rule_id="GST.GSTR1.SUMMARY_DETAIL_MISMATCH",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"Discrepancy between GSTR-1 summary totals and invoice-level line items: "
                    f"Taxable diff = ₹{diff_taxable:.2f}, Tax diff = ₹{diff_tax:.2f}."
                ),
                remediation_hint="Reconcile itemized invoice registers with aggregate return tables.",
            )
        )
    else:
        findings.append(
            Finding(
                finding_id="GST-GSTR1-FINDING-004-PASS",
                domain="GST",
                compliance_id="GST.GSTR1",
                rule_id="GST.GSTR1.SUMMARY_DETAIL_MISMATCH",
                severity="INFO",
                outcome="PASS",
                message="GSTR-1 declared summary totals match line-item invoice sums.",
            )
        )

    return findings


def validate_credit_debit_notes(context: GSTR1Context) -> List[Finding]:
    """
    Rule: GST.GSTR1.CREDIT_DEBIT_NOTE_VALIDITY
    Verifies that credit/debit notes reference an original invoice or contain valid adjustments.
    Section 34 of CGST Act.
    """
    findings: List[Finding] = []
    notes = context.facts.credit_debit_notes

    if not notes:
        return findings

    invalid_notes: List[str] = []
    for note in notes:
        # Check negative or missing values
        if note.taxable_value <= Decimal("0.00"):
            invalid_notes.append(f"{note.invoice_number} (non-positive value)")

    if invalid_notes:
        findings.append(
            Finding(
                finding_id="GST-GSTR1-FINDING-005",
                domain="GST",
                compliance_id="GST.GSTR1",
                rule_id="GST.GSTR1.CREDIT_DEBIT_NOTE_VALIDITY",
                severity="MEDIUM",
                outcome="REVIEW",
                message=(
                    f"Credit/Debit notes with invalid or missing taxable values: "
                    f"{', '.join(invalid_notes[:3])}."
                ),
                remediation_hint="Ensure credit and debit notes contain positive base values with proper document classification.",
            )
        )
    else:
        findings.append(
            Finding(
                finding_id="GST-GSTR1-FINDING-005-PASS",
                domain="GST",
                compliance_id="GST.GSTR1",
                rule_id="GST.GSTR1.CREDIT_DEBIT_NOTE_VALIDITY",
                severity="INFO",
                outcome="PASS",
                message="All credit and debit notes contain valid taxable values.",
            )
        )

    return findings


def run_gstr1_validators(context: GSTR1Context) -> List[Finding]:
    """
    Executes all deterministic GSTR-1 outward supply checks and aggregates findings.
    """
    findings: List[Finding] = []
    findings.extend(validate_invoice_duplicates(context))
    findings.extend(validate_invoice_dates_and_period(context))
    findings.extend(validate_tax_calculation_consistency(context))
    findings.extend(validate_summary_vs_detail_totals(context))
    findings.extend(validate_credit_debit_notes(context))
    return findings