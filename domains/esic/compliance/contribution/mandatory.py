"""Mandatory evidence validation for ESIC contribution compliance."""

from dataclasses import dataclass


@dataclass(frozen=True)
class EvidenceRequirement:
    evidence_type: str
    required: bool
    description: str


ESIC_CONTRIBUTION_EVIDENCE = (
    EvidenceRequirement(
        evidence_type="ESIC_EMPLOYEE_REGISTER",
        required=True,
        description="Employee/IP register for the contribution period.",
    ),
    EvidenceRequirement(
        evidence_type="ESIC_MONTHLY_CONTRIBUTION",
        required=True,
        description="Monthly ESIC contribution records.",
    ),
    EvidenceRequirement(
        evidence_type="ESIC_CHALLAN",
        required=True,
        description="ESIC contribution challan.",
    ),
    EvidenceRequirement(
        evidence_type="ESIC_PAYMENT_PROOF",
        required=True,
        description="Proof of ESIC contribution payment.",
    ),
)


def validate_mandatory_evidence(
    available_evidence: set[str],
) -> list[dict[str, str]]:
    """Check whether all mandatory ESIC evidence is available."""

    findings: list[dict[str, str]] = []

    for requirement in ESIC_CONTRIBUTION_EVIDENCE:
        if not requirement.required:
            continue

        if requirement.evidence_type in available_evidence:
            findings.append(
                {
                    "rule_id": _rule_for_evidence(requirement.evidence_type),
                    "status": "PASS",
                    "evidence_type": requirement.evidence_type,
                    "message": (
                        f"Required evidence available: "
                        f"{requirement.evidence_type}."
                    ),
                    "remediation": "",
                }
            )
        else:
            findings.append(
                {
                    "rule_id": _rule_for_evidence(requirement.evidence_type),
                    "status": "REVIEW",
                    "evidence_type": requirement.evidence_type,
                    "message": (
                        f"Required evidence is missing: "
                        f"{requirement.evidence_type}."
                    ),
                    "remediation": (
                        f"Provide {requirement.description.lower()}"
                    ),
                }
            )

    return findings


def _rule_for_evidence(evidence_type: str) -> str:
    return {
        "ESIC_EMPLOYEE_REGISTER": "ESIC-CONT-DOC-001",
        "ESIC_MONTHLY_CONTRIBUTION": "ESIC-CONT-DOC-002",
        "ESIC_CHALLAN": "ESIC-CONT-DOC-003",
        "ESIC_PAYMENT_PROOF": "ESIC-CONT-DOC-004",
    }[evidence_type]