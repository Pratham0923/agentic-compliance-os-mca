"""
domains/gst/compliance/gstr2b_recon/mandatory.py

Enforces mandatory evaluation-slot coverage and evidence completeness
for the GST.GSTR2B_RECON compliance module.
Verifies that all required deterministic reconciliation rule checks
(Section 16(2)(aa) auto-drafted presence, Rule 36(4) value capping,
ineligible credit identification, and supplier filing verification) have executed
without missing, duplicated, or unmapped evaluation slots.
"""

from typing import Dict, List, Set, Tuple

from core.models import Finding


# Complete set of mandatory rule IDs required to evaluate GSTR-2B reconciliation compliance
MANDATORY_GSTR2B_RECON_RULE_IDS: Set[str] = {
    "GST.GSTR2B_RECON.SEC16_2_AA.MISSING_IN_2B",
    "GST.GSTR2B_RECON.VALUE_MISMATCH",
    "GST.GSTR2B_RECON.INELIGIBLE_ITC",
    "GST.GSTR2B_RECON.SUPPLIER_GSTR1_UNFILED",
    "GST.GSTR2B_RECON.UNCLAIMED_IN_PR",
}

# Rules that can satisfy an evaluation slot interchangeably
ALTERNATIVE_RULE_SLOTS: Dict[str, Set[str]] = {
    "GST.GSTR2B_RECON.SEC16_SLOT": {
        "GST.GSTR2B_RECON.SEC16_2_AA.MISSING_IN_2B",
    },
    "GST.GSTR2B_RECON.VALUE_SLOT": {
        "GST.GSTR2B_RECON.VALUE_MISMATCH",
    },
    "GST.GSTR2B_RECON.ELIGIBILITY_SLOT": {
        "GST.GSTR2B_RECON.INELIGIBLE_ITC",
    },
    "GST.GSTR2B_RECON.SUPPLIER_STATUS_SLOT": {
        "GST.GSTR2B_RECON.SUPPLIER_GSTR1_UNFILED",
    },
}


def verify_mandatory_gstr2b_recon_coverage(
    findings: List[Finding],
) -> Tuple[bool, List[Finding]]:
    """
    Evaluates finding outputs to verify that all mandatory reconciliation slots
    were evaluated deterministically for GSTR-2B vs Purchase Register.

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
                finding_id="GST-2BRECON-COV-DUP-001",
                domain="GST",
                compliance_id="GST.GSTR2B_RECON",
                rule_id="GST.GSTR2B_RECON.MANDATORY.DUPLICATE_EVALUATION",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"Duplicate rule evaluations detected in GSTR-2B reconciliation: "
                    f"{', '.join(sorted(duplicate_rules))}."
                ),
                remediation_hint="Ensure each reconciliation validator runs exactly once during pipeline execution.",
            )
        )

    # 2. Check for missing mandatory evaluation slots
    missing_slots: List[str] = []

    # Section 16(2)(aa) Missing in GSTR-2B Slot
    if not (evaluated_rules & ALTERNATIVE_RULE_SLOTS["GST.GSTR2B_RECON.SEC16_SLOT"]):
        missing_slots.append("Section 16(2)(aa) auto-drafted 2B reflection check")

    # Value & Tax Discrepancy Slot (Rule 36(4))
    if not (evaluated_rules & ALTERNATIVE_RULE_SLOTS["GST.GSTR2B_RECON.VALUE_SLOT"]):
        missing_slots.append("Purchase register vs GSTR-2B tax amount comparison")

    # Explicit Ineligible ITC Flags Slot
    if not (evaluated_rules & ALTERNATIVE_RULE_SLOTS["GST.GSTR2B_RECON.ELIGIBILITY_SLOT"]):
        missing_slots.append("GSTR-2B ineligible ITC (ITC = 'N') verification")

    # Supplier Return Filing Status Slot
    if not (evaluated_rules & ALTERNATIVE_RULE_SLOTS["GST.GSTR2B_RECON.SUPPLIER_STATUS_SLOT"]):
        missing_slots.append("Supplier GSTR-1 / IFF filing status check")

    if missing_slots:
        coverage_findings.append(
            Finding(
                finding_id="GST-2BRECON-COV-MISS-001",
                domain="GST",
                compliance_id="GST.GSTR2B_RECON",
                rule_id="GST.GSTR2B_RECON.MANDATORY.MISSING_SLOTS",
                severity="HIGH",
                outcome="REVIEW",
                message=(
                    f"Incomplete mandatory GSTR-2B reconciliation evaluation. Missing slots: "
                    f"{'; '.join(missing_slots)}."
                ),
                remediation_hint="Ensure all reconciliation heuristics and statutory ITC validators are invoked.",
            )
        )
        return False, coverage_findings

    return len(coverage_findings) == 0, coverage_findings