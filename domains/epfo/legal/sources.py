"""
EPFO legal and authoritative reference sources.

Important design principle:
--------------------------------
The compliance engine should never invent legal requirements.

This module stores authoritative sources used to support EPFO rules.
Rules reference source IDs instead of embedding URLs or legal metadata
directly inside rule implementations.

This gives us:
    Rule -> Legal Source -> Official EPFO Document

The system can therefore maintain legal provenance for every finding.
"""

from dataclasses import dataclass, asdict
from typing import Dict, List, Optional


@dataclass(frozen=True)
class LegalSource:
    """
    Represents an authoritative EPFO legal/reference source.
    """

    source_id: str
    title: str
    authority: str
    source_type: str
    url: str
    description: str
    status: str = "ACTIVE"
    effective_from: Optional[str] = None
    effective_to: Optional[str] = None
    last_verified: Optional[str] = None

    def to_dict(self) -> dict:
        """Return the source as a serializable dictionary."""
        return asdict(self)


# ---------------------------------------------------------------------------
# AUTHORITATIVE SOURCES
# ---------------------------------------------------------------------------

LEGAL_SOURCES: Dict[str, LegalSource] = {

    "EPFO_FORM_5A": LegalSource(
        source_id="EPFO_FORM_5A",
        title="Form 5A / Return of Ownership",
        authority="Employees' Provident Fund Organisation",
        source_type="OFFICIAL_EPFO_GUIDANCE",
        url=(
            "https://www.epfindia.gov.in/site_docs/"
            "PDFs/MiscPDFs/Employer_Information_Booklet.pdf"
        ),
        description=(
            "Official EPFO employer information describing Form 5A, "
            "ownership particulars, establishment details and updating "
            "requirements."
        ),
        status="UNVERIFIED",
        last_verified="2026-10-05",
    ),

    "EPFO_SCHEME_1952": LegalSource(
        source_id="EPFO_SCHEME_1952",
        title="Employees' Provident Funds Scheme, 1952",
        authority="Government of India / Employees' Provident Fund Organisation",
        source_type="STATUTORY_SCHEME",
        url=(
            "https://www.epfindia.gov.in/site_docs/"
            "PDFs/Downloads_PDFs/EPFScheme.pdf"
        ),
        description=(
            "Official text of the Employees' Provident Funds Scheme, 1952. "
            "Used as the principal statutory reference for EPF scheme "
            "requirements."
        ),
        status="UNVERIFIED",
        last_verified="2026-10-05",
    ),

    "EPFO_UAN_GUIDANCE": LegalSource(
        source_id="EPFO_UAN_GUIDANCE",
        title="User Manual on UAN Functions",
        authority="Employees' Provident Fund Organisation",
        source_type="OFFICIAL_EPFO_GUIDANCE",
        url=(
            "https://www.epfindia.gov.in/site_docs/"
            "PDFs/UAN_PDFs/UAN_ForEmployers/"
            "UserManual_Ver1.4_Employers_new.pdf"
        ),
        description=(
            "Official EPFO employer guidance covering UAN functions, "
            "linking of member IDs, previous employment/UAN information "
            "and first-time membership declarations."
        ),
        status="UNVERIFIED",
        last_verified="2026-10-05",
    ),

    "EPFO_ECR_REVAMP_2025": LegalSource(
        source_id="EPFO_ECR_REVAMP_2025",
        title="Revamped Electronic Challan-cum-Return (ECR)",
        authority="Employees' Provident Fund Organisation",
        source_type="OFFICIAL_EPFO_CIRCULAR",
        url=(
            "https://www.epfindia.gov.in/site_docs/"
            "PDFs/Circulars/Y2025-2026/ECRRevamp_26092025.pdf"
        ),
        description=(
            "EPFO Circular No. Compliance/ECR Revamp/2025/12997 dated "
            "26 September 2025 introducing the revamped ECR system "
            "for wage month September 2025 onwards."
        ),
        status="UNVERIFIED",
        effective_from="2025-09-01",
        last_verified="2026-10-05",
    ),

    "EPFO_EMPLOYER_PORTAL": LegalSource(
        source_id="EPFO_EMPLOYER_PORTAL",
        title="EPFO Employer Unified Portal",
        authority="Employees' Provident Fund Organisation",
        source_type="OFFICIAL_EPFO_PORTAL",
        url=(
            "https://unifiedportal-emp.epfindia.gov.in/epfo/"
        ),
        description=(
            "Official EPFO employer portal providing establishment "
            "registration, ECR-related services and employer compliance "
            "workflows."
        ),
        status="UNVERIFIED",
        last_verified="2026-10-05",
    ),
}


# ---------------------------------------------------------------------------
# RULE -> SOURCE MAPPING
# ---------------------------------------------------------------------------

# Inventory uses actual emitted identifiers. Imported references are unverified.
import json
from pathlib import Path
RULE_INVENTORY = json.loads((Path(__file__).with_name("rule_inventory.json")).read_text(encoding="utf-8"))["rules"]
RULE_SOURCE_MAP = {
    row["rule_id"]: row["source_ids"]
    for row in RULE_INVENTORY
}
CONTROL_RULE_IDS = {row["rule_id"] for row in RULE_INVENTORY if row["rule_type"] == "ASSESSMENT_CONTROL"}

# ---------------------------------------------------------------------------
# SOURCE LOOKUP FUNCTIONS
# ---------------------------------------------------------------------------

def get_source(source_id: str) -> Optional[LegalSource]:
    """
    Return a legal source by source ID.

    Example:
        get_source("EPFO_SCHEME_1952")
    """
    return LEGAL_SOURCES.get(source_id)


def get_sources() -> List[LegalSource]:
    """
    Return all registered legal sources.
    """
    return list(LEGAL_SOURCES.values())


def get_sources_for_rule(rule_id: str) -> List[LegalSource]:
    """
    Return all legal sources associated with a rule.
    """
    source_ids = RULE_SOURCE_MAP.get(rule_id, [])

    return [
        LEGAL_SOURCES[source_id]
        for source_id in source_ids
        if source_id in LEGAL_SOURCES
    ]


def get_primary_source_for_rule(rule_id: str) -> Optional[LegalSource]:
    """
    Return the first/primary legal source for a rule.

    The first source in RULE_SOURCE_MAP is treated as the primary
    provenance source.
    """
    sources = get_sources_for_rule(rule_id)

    if not sources:
        return None

    return sources[0]


def validate_source_manifest() -> dict:
    """
    Validate the internal legal source registry.

    Checks:
    - Every mapped source ID exists.
    - Every source has a valid URL.
    - Every source has a title.
    - Every source has an authority.

    Returns:
        {
            "valid": bool,
            "errors": [...],
            "source_count": int,
            "mapped_rule_count": int
        }
    """

    errors: List[str] = []

    for source_id, source in LEGAL_SOURCES.items():

        if source.source_id != source_id:
            errors.append(
                f"Source key mismatch: {source_id} != {source.source_id}"
            )

        if not source.title.strip():
            errors.append(
                f"Missing title for source: {source_id}"
            )

        if not source.authority.strip():
            errors.append(
                f"Missing authority for source: {source_id}"
            )

        if not source.url.startswith(("http://", "https://")):
            errors.append(
                f"Invalid URL for source: {source_id}"
            )

    for rule_id, source_ids in RULE_SOURCE_MAP.items():

        if not rule_id.startswith("EPFO."):
            errors.append(
                f"Invalid EPFO rule ID: {rule_id}"
            )

        if not source_ids and rule_id not in CONTROL_RULE_IDS:
            errors.append(
                f"No legal source mapped to rule: {rule_id}"
            )

        for source_id in source_ids:
            if source_id not in LEGAL_SOURCES:
                errors.append(
                    f"Unknown source '{source_id}' "
                    f"mapped to rule '{rule_id}'"
                )

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "source_count": len(LEGAL_SOURCES),
        "mapped_rule_count": len(RULE_SOURCE_MAP),
    }
