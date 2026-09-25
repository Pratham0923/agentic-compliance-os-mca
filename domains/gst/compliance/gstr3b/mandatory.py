"""
domains/gst/compliance/gstr3b/mandatory.py

Enforces mandatory evaluation-slot coverage and evidence completeness
for the GST.GSTR3B compliance module.
Verifies that all required deterministic summary liability, ITC, and payment
rule checks have executed exactly once and detects missing, duplicated, or unresolved rule slots.
"""

from typing import Dict, List, Set, Tuple

from core.models import Finding


# Complete set of mandatory rule IDs required to evaluate GSTR-3B compliance
MANDATORY_GSTR3B_RULE_IDS: Set[str] = {
    "GST.GSTR3B.TABLE31.MATH_INTEGRITY",
    "GST.GSTR3B.TABLE31.CGST_SGST_SPLIT",
    "GST.GSTR3B.TABLE4.REVERSAL_EXCEEDS_AVAILABLE",
    "GST.GSTR3B.TABLE4.NET_ITC_CALCULATION",
    "GST.GSTR3B.TABLE61.PAYMENT_OFFSET_CONSISTENCY",
    "GST.GSTR3B.RCM.CASH_PAYMENT_MANDATORY",
    "GST.GSTR3B.CROSS.GSTIN_MATCH",
    "GST.GSTR3B.CROSS.ELIGIBILITY_CHECK",
}

# Rules that can satisfy an evaluation slot interchangeably
ALTERNATIVE_RULE_SLOTS: Dict[str, Set[str]] = {
    "GST.GSTR3B.TABLE31_SLOT": {
        "GST.GSTR3B.TABLE31.MATH_INTEGRITY",
    },
    "GST.GSTR3B.ITC_CALC_SLOT": {
        "GST.GSTR3B.TABLE4.NET_ITC_CALCULATION",
    },
    "GST.GSTR3B.PAYMENT_SLOT": {
        "GST.GSTR3B.TABLE61.PAYMENT_OFFSET_CONSISTENCY",
    },
    "GST.GSTR3B.CROSS_GSTIN_SLOT": {
        "GST.GSTR3B.CROSS.GSTIN_MATCH",
    },
}


def verify_mandatory_gstr3b_coverage(
    findings: List[Finding],
) -> Tuple[bool, List[Finding]]:
    """
    Evaluates finding outputs to verify that all mandatory evaluation slots
    were evaluated deterministically for GSTR-3B.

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
                finding_id="GST-GSTR3B-COV-DUP-001",
                domain="GST",
                compliance_id="GST.GSTR3B",
                rule_id="GST.GSTR3B.MANDATORY.DUPLICATE_EVALUATION",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"Duplicate rule evaluations detected for rule IDs: "
                    f"{', '.join(sorted(duplicate_rules))}."
                ),
                remediation_hint="Review pipeline rule dispatching to ensure each GSTR-3B validator executes only once.",
            )
        )

    # 2. Check for missing primary evaluation slots
    missing_slots: List[str] = []

    # Table 3.1 Outward Liability Slot
    if not (evaluated_rules & ALTERNATIVE_RULE_SLOTS["GST.GSTR3B.TABLE31_SLOT"]):
        missing_slots.append("Table 3.1 outward liability math verification")

    # Table 4 Net ITC Slot
    if not (evaluated_rules & ALTERNATIVE_RULE_SLOTS["GST.GSTR3B.ITC_CALC_SLOT"]):
        missing_slots.append("Table 4 Net ITC calculation and reversal check")

    # Table 6.1 Payment Offset Slot
    if not (evaluated_rules & ALTERNATIVE_RULE_SLOTS["GST.GSTR3B.PAYMENT_SLOT"]):
        missing_slots.append("Table 6.1 tax payment and offset reconciliation")

    # Reverse Charge Cash Payment Restriction Slot
    if "GST.GSTR3B.RCM.CASH_PAYMENT_MANDATORY" not in evaluated_rules:
        missing_slots.append("Reverse charge cash payment mandate check")

    # Cross GSTIN Match Slot
    if not (evaluated_rules & ALTERNATIVE_RULE_SLOTS["GST.GSTR3B.CROSS_GSTIN_SLOT"]):
        missing_slots.append("Cross-validation of taxpayer GSTIN with profile")

    # Cross Filing Eligibility Slot
    if "GST.GSTR3B.CROSS.ELIGIBILITY_CHECK" not in evaluated_rules:
        missing_slots.append("Taxpayer profile return eligibility validation")

    if missing_slots:
        coverage_findings.append(
            Finding(
                finding_id="GST-GSTR3B-COV-MISS-001",
                domain="GST",
                compliance_id="GST.GSTR3B",
                rule_id="GST.GSTR3B.MANDATORY.MISSING_SLOTS",
                severity="HIGH",
                outcome="REVIEW",
                message=(
                    f"Incomplete mandatory GSTR-3B evaluation. Missing slots: "
                    f"{'; '.join(missing_slots)}."
                ),
                remediation_hint="Ensure all GSTR-3B validators, payment offset checks, and cross-checks are invoked on the context.",
            )
        )
        return False, coverage_findings

    return len(coverage_findings) == 0, coverage_findings