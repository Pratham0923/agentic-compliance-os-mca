"""
domains/gst/compliance/registration/validators.py

Deterministic validation rules for the GST.REGISTRATION compliance module.
Evaluates GSTIN structure, checksum state, identity consistency, registration status,
and taxpayer classification.
Produces structured core.models.Finding instances mapped to stable rule IDs.
"""

import re
from typing import List

from core.models import Finding
from domains.gst.compliance.registration.schema import GSTRegistrationContext
from domains.gst.context import GSTRegistrationStatus, GSTTaxpayerType

# State code validation table according to GST State Code List (01-38, 97, 99)
VALID_STATE_CODES = {
    f"{i:02d}" for i in range(1, 39)
} | {"97", "99"}

GSTIN_STRUCTURE_REGEX = re.compile(
    r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$"
)


def _validate_gstin_checksum(gstin: str) -> bool:
    """
    Computes and verifies the Mod 36 Luhn-variant checksum digit for a 15-digit GSTIN.
    Algorithm reference: GSTN / CBIC specifications.
    """
    chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    char_map = {c: i for i, c in enumerate(chars)}

    factor = 1
    total = 0
    mod = len(chars)

    for i in range(14):
        code = char_map[gstin[i]]
        product = code * factor
        factor = 2 if factor == 1 else 1
        quotient, remainder = divmod(product, mod)
        total += quotient + remainder

    remainder = total % mod
    check_code = (mod - remainder) % mod
    expected_check_char = chars[check_code]

    return gstin[14] == expected_check_char


def validate_gstin_presence_and_format(
    context: GSTRegistrationContext,
) -> List[Finding]:
    """
    Rule: GST.REG.GSTIN.001
    Checks presence and regex format of the 15-character GSTIN.
    """
    findings: List[Finding] = []
    gstin = context.facts.gstin or context.profile.gstin

    if not gstin:
        findings.append(
            Finding(
                finding_id="GST-REG-FINDING-001",
                domain="GST",
                compliance_id="GST.REGISTRATION",
                rule_id="GST.REG.GSTIN.PRESENCE",
                severity="HIGH",
                outcome="FAIL",
                message="Taxpayer GSTIN is missing from both declared profile and evidence.",
                remediation_hint="Provide a valid 15-character GSTIN for the taxpayer.",
            )
        )
        return findings

    if not GSTIN_STRUCTURE_REGEX.match(gstin):
        findings.append(
            Finding(
                finding_id="GST-REG-FINDING-002",
                domain="GST",
                compliance_id="GST.REGISTRATION",
                rule_id="GST.REG.GSTIN.FORMAT",
                severity="HIGH",
                outcome="FAIL",
                message=f"GSTIN '{gstin}' does not conform to the standard 15-character alphanumeric format.",
                remediation_hint="Verify the GSTIN format: 2 digits state code, 10 characters PAN, 1 entity entity, 'Z', 1 check digit.",
            )
        )
    else:
        findings.append(
            Finding(
                finding_id="GST-REG-FINDING-002-PASS",
                domain="GST",
                compliance_id="GST.REGISTRATION",
                rule_id="GST.REG.GSTIN.FORMAT",
                severity="INFO",
                outcome="PASS",
                message=f"GSTIN '{gstin}' conforms to the standard 15-character alphanumeric format.",
            )
        )

    return findings


def validate_gstin_state_and_checksum(
    context: GSTRegistrationContext,
) -> List[Finding]:
    """
    Rule: GST.REG.GSTIN.002
    Validates state code prefix and Mod 36 checksum calculation.
    """
    findings: List[Finding] = []
    gstin = context.facts.gstin or context.profile.gstin

    if not gstin or not GSTIN_STRUCTURE_REGEX.match(gstin):
        return findings

    state_code = gstin[:2]
    if state_code not in VALID_STATE_CODES:
        findings.append(
            Finding(
                finding_id="GST-REG-FINDING-003",
                domain="GST",
                compliance_id="GST.REGISTRATION",
                rule_id="GST.REG.STATE_CODE.VALID",
                severity="HIGH",
                outcome="FAIL",
                message=f"GSTIN '{gstin}' contains invalid state code prefix '{state_code}'.",
                remediation_hint="Ensure the first 2 digits of the GSTIN represent a valid Indian state/UT code.",
            )
        )
    else:
        findings.append(
            Finding(
                finding_id="GST-REG-FINDING-003-PASS",
                domain="GST",
                compliance_id="GST.REGISTRATION",
                rule_id="GST.REG.STATE_CODE.VALID",
                severity="INFO",
                outcome="PASS",
                message=f"GSTIN '{gstin}' state code prefix '{state_code}' is valid.",
            )
        )

    # Checksum validation
    if not _validate_gstin_checksum(gstin):
        findings.append(
            Finding(
                finding_id="GST-REG-FINDING-004",
                domain="GST",
                compliance_id="GST.REGISTRATION",
                rule_id="GST.REG.CHECKSUM.VALID",
                severity="HIGH",
                outcome="FAIL",
                message=f"GSTIN '{gstin}' failed Mod-36 checksum verification.",
                remediation_hint="Check the final checksum digit of the GSTIN against the official certificate.",
            )
        )
    else:
        findings.append(
            Finding(
                finding_id="GST-REG-FINDING-004-PASS",
                domain="GST",
                compliance_id="GST.REGISTRATION",
                rule_id="GST.REG.CHECKSUM.VALID",
                severity="INFO",
                outcome="PASS",
                message=f"GSTIN '{gstin}' passed Mod-36 checksum verification.",
            )
        )

    return findings


def validate_profile_evidence_consistency(
    context: GSTRegistrationContext,
) -> List[Finding]:
    """
    Rule: GST.REG.CONSISTENCY.001
    Compares declared taxpayer profile against independently extracted evidence.
    """
    findings: List[Finding] = []
    declared_gstin = context.profile.gstin
    extracted_gstin = context.facts.gstin

    if declared_gstin and extracted_gstin and declared_gstin != extracted_gstin:
        findings.append(
            Finding(
                finding_id="GST-REG-FINDING-005",
                domain="GST",
                compliance_id="GST.REGISTRATION",
                rule_id="GST.REG.GSTIN.CONSISTENCY",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"Declared profile GSTIN '{declared_gstin}' conflicts with "
                    f"evidence extracted GSTIN '{extracted_gstin}'."
                ),
                remediation_hint="Reconcile the uploaded registration certificate with the declared taxpayer profile.",
            )
        )
    elif declared_gstin and extracted_gstin:
        findings.append(
            Finding(
                finding_id="GST-REG-FINDING-005-PASS",
                domain="GST",
                compliance_id="GST.REGISTRATION",
                rule_id="GST.REG.GSTIN.CONSISTENCY",
                severity="INFO",
                outcome="PASS",
                message="Declared profile GSTIN matches evidence extracted GSTIN.",
            )
        )

    # Legal Name comparison
    declared_name = context.profile.legal_name
    extracted_name = context.facts.legal_name
    if declared_name and extracted_name:
        # Standardize whitespace and punctuation for comparison
        clean_declared = re.sub(r"[^A-Z0-9]", "", declared_name.upper())
        clean_extracted = re.sub(r"[^A-Z0-9]", "", extracted_name.upper())
        if clean_declared != clean_extracted:
            findings.append(
                Finding(
                    finding_id="GST-REG-FINDING-006",
                    domain="GST",
                    compliance_id="GST.REGISTRATION",
                    rule_id="GST.REG.LEGAL_NAME.CONSISTENCY",
                    severity="MEDIUM",
                    outcome="REVIEW",
                    message=(
                        f"Declared legal name '{declared_name}' differs from "
                        f"name found in evidence '{extracted_name}'."
                    ),
                    remediation_hint="Review legal entity name alignment between profile declaration and REG-06 certificate.",
                )
            )
        else:
            findings.append(
                Finding(
                    finding_id="GST-REG-FINDING-006-PASS",
                    domain="GST",
                    compliance_id="GST.REGISTRATION",
                    rule_id="GST.REG.LEGAL_NAME.CONSISTENCY",
                    severity="INFO",
                    outcome="PASS",
                    message="Declared legal name matches name in evidence.",
                )
            )

    return findings


def validate_registration_status(
    context: GSTRegistrationContext,
) -> List[Finding]:
    """
    Rule: GST.REG.STATUS.001
    Validates active operational status of the taxpayer registration.
    """
    findings: List[Finding] = []
    status = context.facts.registration_status or context.profile.registration_status

    if status == GSTRegistrationStatus.ACTIVE:
        findings.append(
            Finding(
                finding_id="GST-REG-FINDING-007-PASS",
                domain="GST",
                compliance_id="GST.REGISTRATION",
                rule_id="GST.REG.STATUS.ACTIVE",
                severity="INFO",
                outcome="PASS",
                message="Taxpayer registration status is verified as ACTIVE.",
            )
        )
    elif status in (GSTRegistrationStatus.SUSPENDED, GSTRegistrationStatus.CANCELLED):
        findings.append(
            Finding(
                finding_id="GST-REG-FINDING-007",
                domain="GST",
                compliance_id="GST.REGISTRATION",
                rule_id="GST.REG.STATUS.ACTIVE",
                severity="HIGH",
                outcome="FAIL",
                message=f"Taxpayer registration is {status.value}. Periodic filings cannot proceed normally.",
                remediation_hint="Verify revocation or cancellation orders on the GST portal before attempting filing.",
            )
        )
    else:
        findings.append(
            Finding(
                finding_id="GST-REG-FINDING-008",
                domain="GST",
                compliance_id="GST.REGISTRATION",
                rule_id="GST.REG.STATUS.UNKNOWN",
                severity="MEDIUM",
                outcome="REVIEW",
                message="Taxpayer registration status is unverified or unknown.",
                remediation_hint="Provide an updated FORM GST REG-06 or portal profile showing active registration.",
            )
        )

    return findings


def validate_taxpayer_classification(
    context: GSTRegistrationContext,
) -> List[Finding]:
    """
    Rule: GST.REG.CLASSIFICATION.001
    Ensures taxpayer registration type is identified and compatible with standard compliance branches.
    """
    findings: List[Finding] = []
    taxpayer_type = context.facts.taxpayer_type or context.profile.taxpayer_type

    if taxpayer_type in (
        GSTTaxpayerType.REGULAR,
        GSTTaxpayerType.COMPOSITION,
        GSTTaxpayerType.ISD,
        GSTTaxpayerType.SEZ_UNIT,
        GSTTaxpayerType.SEZ_DEVELOPER,
    ):
        findings.append(
            Finding(
                finding_id="GST-REG-FINDING-009-PASS",
                domain="GST",
                compliance_id="GST.REGISTRATION",
                rule_id="GST.REG.TAXPAYER_TYPE.VALID",
                severity="INFO",
                outcome="PASS",
                message=f"Taxpayer classification '{taxpayer_type.value}' is valid and supported.",
            )
        )
    else:
        findings.append(
            Finding(
                finding_id="GST-REG-FINDING-009",
                domain="GST",
                compliance_id="GST.REGISTRATION",
                rule_id="GST.REG.TAXPAYER_TYPE.VALID",
                severity="MEDIUM",
                outcome="REVIEW",
                message=f"Taxpayer type '{taxpayer_type.value}' requires special compliance review.",
                remediation_hint="Confirm whether special provisions apply for this registration category.",
            )
        )

    return findings


def run_registration_validators(
    context: GSTRegistrationContext,
) -> List[Finding]:
    """
    Executes all deterministic registration rules sequentially and consolidates findings.
    """
    findings: List[Finding] = []
    findings.extend(validate_gstin_presence_and_format(context))
    findings.extend(validate_gstin_state_and_checksum(context))
    findings.extend(validate_profile_evidence_consistency(context))
    findings.extend(validate_registration_status(context))
    findings.extend(validate_taxpayer_classification(context))
    return findings

