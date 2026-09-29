"""
domains/gst/compliance/gstr1_3b_recon/mandatory.py

Enforces mandatory evaluation-slot coverage and evidence completeness
for the GST.GSTR1_3B_RECON compliance module.
Verifies that all required deterministic outward liability reconciliation checks
(Rule 88C DRC-01B statutory threshold verification, individual tax head alignment,
taxable turnover parity, and excess tax payment evaluation) have been executed
without missing, duplicated, or unmapped evaluation slots.
"""

from typing import Dict, List, Set, Tuple

from core.models import Finding


# Complete set of mandatory rule IDs required to evaluate GSTR-1 vs GSTR-3B reconciliation
MANDATORY_GSTR1_3B_RECON_RULE_IDS: Set[str] = {
    "GST.GSTR1_3B_RECON.RULE88C.DRC01B_THRESHOLD",
    "GST.GSTR1_3B_RECON.HEAD_VARIANCE",
    "GST.GSTR1_3B_RECON.TURNOVER_VARIANCE",
    "GST.GSTR1_3B_RECON.EXCESS_TAX_PAID_3B",
}

# Rules that can satisfy an evaluation slot interchangeably
ALTERNATIVE_RULE_SLOTS: Dict[str, Set[str]] = {
    "GST.GSTR1_3B_RECON.RULE88C_SLOT": {
        "GST.GSTR1_3B_RECON.RULE88C.DRC01B_THRESHOLD",
    },
    "GST.GSTR1_3B_RECON.HEAD_VARIANCE_SLOT": {
        "GST.GSTR1_3B_RECON.HEAD_VARIANCE",
    },
    "GST.GSTR1_3B_RECON.TURNOVER_SLOT": {
        "GST.GSTR1_3B_RECON.TURNOVER_VARIANCE",
    },
    "GST.GSTR1_3B_RECON.EXCESS_PAYMENT_SLOT": {
        "GST.GSTR1_3B_RECON.EXCESS_TAX_PAID_3B",
    },
}


def verify_mandatory_gstr1_3b_recon_coverage(
    findings: List[Finding],
) -> Tuple[bool, List[Finding]]:
    """
    Evaluates finding outputs to verify that all mandatory reconciliation slots
    were evaluated deterministically for Form GSTR-1 vs Form GSTR-3B.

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
                finding_id="GST-13BRECON-COV-DUP-001",
                domain="GST",
                compliance_id="GST.GSTR1_3B_RECON",
                rule_id="GST.GSTR1_3B_RECON.MANDATORY.DUPLICATE_EVALUATION",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"Duplicate rule evaluations detected in GSTR-1 vs GSTR-3B reconciliation: "
                    f"{', '.join(sorted(duplicate_rules))}."
                ),
                remediation_hint="Ensure each outward reconciliation validator runs exactly once during pipeline execution.",
            )
        )

    # 2. Check for missing mandatory evaluation slots
    missing_slots: List[str] = []

    # Rule 88C / DRC-01B Statutory Threshold Slot
    if not (evaluated_rules & ALTERNATIVE_RULE_SLOTS["GST.GSTR1_3B_RECON.RULE88C_SLOT"]):
        missing_slots.append("Rule 88C DRC-01B statutory differential threshold verification")

    # Individual Tax Head Parity Slot (IGST, CGST, SGST, Cess)
    if not (evaluated_rules & ALTERNATIVE_RULE_SLOTS["GST.GSTR1_3B_RECON.HEAD_VARIANCE_SLOT"]):
        missing_slots.append("Tax head-level parity comparison (IGST, CGST, SGST, Cess)")

    # Taxable Turnover Alignment Slot
    if not (evaluated_rules & ALTERNATIVE_RULE_SLOTS["GST.GSTR1_3B_RECON.TURNOVER_SLOT"]):
        missing_slots.append("Net taxable outward supply turnover reconciliation")

    # Excess Tax Payment Slot
    if not (evaluated_rules & ALTERNATIVE_RULE_SLOTS["GST.GSTR1_3B_RECON.EXCESS_PAYMENT_SLOT"]):
        missing_slots.append("GSTR-3B excess tax payment / unmapped invoice check")

    if missing_slots:
        coverage_findings.append(
            Finding(
                finding_id="GST-13BRECON-COV-MISS-001",
                domain="GST",
                compliance_id="GST.GSTR1_3B_RECON",
                rule_id="GST.GSTR1_3B_RECON.MANDATORY.MISSING_SLOTS",
                severity="HIGH",
                outcome="REVIEW",
                message=(
                    f"Incomplete mandatory GSTR-1 vs GSTR-3B reconciliation coverage. Missing slots: "
                    f"{'; '.join(missing_slots)}."
                ),
                remediation_hint="Ensure all outward reconciliation rules and variance calculators are invoked.",
            )
        )
        return False, coverage_findings

    return len(coverage_findings) == 0, coverage_findings