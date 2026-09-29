"""
domains/gst/compliance/gstr1/mandatory.py

Enforces mandatory evaluation-slot coverage and evidence completeness
for the GST.GSTR1 compliance module.
Verifies that all required deterministic outward supply rule checks have executed
exactly once and detects missing, duplicated, or unresolved rule slots.
"""

from typing import Dict, List, Set, Tuple

from core.models import Finding


# Complete set of mandatory rule IDs required to evaluate GSTR-1 outward compliance
MANDATORY_GSTR1_RULE_IDS: Set[str] = {
    "GST.GSTR1.DUPLICATE_INVOICE",
    "GST.GSTR1.INVALID_INVOICE_DATE",
    "GST.GSTR1.TAX_CALCULATION_MISMATCH",
    "GST.GSTR1.SUMMARY_DETAIL_MISMATCH",
    "GST.GSTR1.CROSS.GSTIN_MATCH",
    "GST.GSTR1.CROSS.POS_TAX_TYPE",
}

# Rules that can satisfy an evaluation slot interchangeably
ALTERNATIVE_RULE_SLOTS: Dict[str, Set[str]] = {
    "GST.GSTR1.DATE_SLOT": {
        "GST.GSTR1.INVALID_INVOICE_DATE",
    },
    "GST.GSTR1.SUMMARY_SLOT": {
        "GST.GSTR1.SUMMARY_DETAIL_MISMATCH",
    },
    "GST.GSTR1.GSTIN_MATCH_SLOT": {
        "GST.GSTR1.CROSS.GSTIN_MATCH",
    },
}


def verify_mandatory_gstr1_coverage(
    findings: List[Finding],
) -> Tuple[bool, List[Finding]]:
    """
    Evaluates finding outputs to verify that all mandatory evaluation slots
    were evaluated deterministically for GSTR-1.

    Returns:
        Tuple of (is_complete: bool, coverage_findings: List[Finding])
    """
    coverage_findings: List[Finding] = []
    evaluated_rules: Set[str] = {f.rule_id for f in findings}

    # 1. Detect duplicate rule evaluations
    seen_rules: Set[str] = set()
    duplicate_rules: Set[str] = set()
    for finding in findings:
        if finding.rule_id in seen_rules:
            duplicate_rules.add(finding.rule_id)
        seen_rules.add(finding.rule_id)

    if duplicate_rules:
        coverage_findings.append(
            Finding(
                finding_id="GST-GSTR1-COV-DUP-001",
                domain="GST",
                compliance_id="GST.GSTR1",
                rule_id="GST.GSTR1.MANDATORY.DUPLICATE_EVALUATION",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"Duplicate rule evaluations detected for rule IDs: "
                    f"{', '.join(sorted(duplicate_rules))}."
                ),
                remediation_hint="Review pipeline rule dispatching to ensure each GSTR-1 validator executes only once.",
            )
        )

    # 2. Check for missing primary evaluation slots
    missing_slots: List[str] = []

    # Check Duplicate Invoices Slot
    if "GST.GSTR1.DUPLICATE_INVOICE" not in evaluated_rules:
        missing_slots.append("Duplicate invoice verification")

    # Check Invoice Dates Slot
    if not (evaluated_rules & ALTERNATIVE_RULE_SLOTS["GST.GSTR1.DATE_SLOT"]):
        missing_slots.append("Invoice date and tax period consistency")

    # Check Tax Calculation Consistency Slot
    if "GST.GSTR1.TAX_CALCULATION_MISMATCH" not in evaluated_rules:
        missing_slots.append("Invoice tax rate and amount consistency")

    # Check Summary vs Detail Reconciliation Slot
    if not (evaluated_rules & ALTERNATIVE_RULE_SLOTS["GST.GSTR1.SUMMARY_SLOT"]):
        missing_slots.append("Declared summary versus itemized details check")

    # Check Cross GSTIN Match Slot
    if not (evaluated_rules & ALTERNATIVE_RULE_SLOTS["GST.GSTR1.GSTIN_MATCH_SLOT"]):
        missing_slots.append("Cross-validation of supplier GSTIN with profile")

    # Check Place of Supply (POS) Tax Type Slot
    if "GST.GSTR1.CROSS.POS_TAX_TYPE" not in evaluated_rules:
        missing_slots.append("Place of Supply intra-state vs inter-state tax mapping")

    if missing_slots:
        coverage_findings.append(
            Finding(
                finding_id="GST-GSTR1-COV-MISS-001",
                domain="GST",
                compliance_id="GST.GSTR1",
                rule_id="GST.GSTR1.MANDATORY.MISSING_SLOTS",
                severity="HIGH",
                outcome="REVIEW",
                message=(
                    f"Incomplete mandatory GSTR-1 evaluation. Missing slots: "
                    f"{'; '.join(missing_slots)}."
                ),
                remediation_hint="Ensure all outward supplies validators and cross-checks are invoked on the context.",
            )
        )
        return False, coverage_findings

    return len(coverage_findings) == 0, coverage_findings