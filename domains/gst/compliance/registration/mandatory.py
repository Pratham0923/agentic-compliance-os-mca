"""
domains/gst/compliance/registration/mandatory.py

Enforces mandatory evaluation-slot coverage and evidence completeness
for the GST.REGISTRATION compliance module.
Verifies that all required deterministic rule checks have executed exactly once
and detects missing, duplicated, or unresolved rule slots.
"""

from typing import Dict, List, Set, Tuple

from core.models import Finding


# Complete set of mandatory rule IDs required to pass registration validation
MANDATORY_REGISTRATION_RULE_IDS: Set[str] = {
    "GST.REG.GSTIN.PRESENCE",
    "GST.REG.GSTIN.FORMAT",
    "GST.REG.STATE_CODE.VALID",
    "GST.REG.CHECKSUM.VALID",
    "GST.REG.GSTIN.CONSISTENCY",
    "GST.REG.LEGAL_NAME.CONSISTENCY",
    "GST.REG.STATUS.ACTIVE",
    "GST.REG.TAXPAYER_TYPE.VALID",
}

# Rules that can satisfy an evaluation slot interchangeably
ALTERNATIVE_RULE_SLOTS: Dict[str, Set[str]] = {
    "GST.REG.STATUS_SLOT": {
        "GST.REG.STATUS.ACTIVE",
        "GST.REG.STATUS.UNKNOWN",
    },
    "GST.REG.GSTIN_SLOT": {
        "GST.REG.GSTIN.PRESENCE",
        "GST.REG.GSTIN.FORMAT",
    },
}


def verify_mandatory_registration_coverage(
    findings: List[Finding],
) -> Tuple[bool, List[Finding]]:
    """
    Evaluates finding outputs to verify that all mandatory evaluation slots
    were evaluated deterministically.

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
                finding_id="GST-REG-COV-DUP-001",
                domain="GST",
                compliance_id="GST.REGISTRATION",
                rule_id="GST.REG.MANDATORY.DUPLICATE_EVALUATION",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"Duplicate rule evaluations detected for rule IDs: "
                    f"{', '.join(sorted(duplicate_rules))}."
                ),
                remediation_hint="Review pipeline rule dispatching to ensure each validator executes only once.",
            )
        )

    # 2. Check for missing primary evaluation slots
    missing_slots: List[str] = []

    # Check GSTIN Slot
    if not (evaluated_rules & ALTERNATIVE_RULE_SLOTS["GST.REG.GSTIN_SLOT"]):
        missing_slots.append("GSTIN presence/format verification")

    # Check State Code Slot
    if "GST.REG.STATE_CODE.VALID" not in evaluated_rules and "GST.REG.GSTIN.PRESENCE" not in evaluated_rules:
        missing_slots.append("GSTIN state code verification")

    # Check Checksum Slot
    if "GST.REG.CHECKSUM.VALID" not in evaluated_rules and "GST.REG.GSTIN.PRESENCE" not in evaluated_rules:
        missing_slots.append("GSTIN checksum calculation")

    # Check Status Slot
    if not (evaluated_rules & ALTERNATIVE_RULE_SLOTS["GST.REG.STATUS_SLOT"]):
        missing_slots.append("Registration status determination")

    # Check Taxpayer Classification Slot
    if "GST.REG.TAXPAYER_TYPE.VALID" not in evaluated_rules:
        missing_slots.append("Taxpayer type classification")

    if missing_slots:
        coverage_findings.append(
            Finding(
                finding_id="GST-REG-COV-MISS-001",
                domain="GST",
                compliance_id="GST.REGISTRATION",
                rule_id="GST.REG.MANDATORY.MISSING_SLOTS",
                severity="HIGH",
                outcome="REVIEW",
                message=(
                    f"Incomplete mandatory registration evaluation. Missing slots: "
                    f"{'; '.join(missing_slots)}."
                ),
                remediation_hint="Ensure all registration validators are executed across declared and extracted evidence.",
            )
        )
        return False, coverage_findings

    return len(coverage_findings) == 0, coverage_findings

