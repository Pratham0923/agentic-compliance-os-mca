"""
domains/gst/compliance/registration/document_intake.py

Handles document ingestion, identity checks, and classification validation
for the GST.REGISTRATION compliance module.
Verifies that provided files match accepted registration evidence profiles
(e.g., FORM GST REG-06, registration certificate, taxpayer profile).
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from core.models import DocumentRecord
from domains.gst.compliance.registration.schema import GSTRegistrationEvidence
from domains.gst.orchestration import normalize_gst_document_type


_PROFILES_FILE = Path(__file__).parent / "document_profiles.json"


def load_registration_document_profiles() -> Dict[str, dict]:
    """Loads accepted document profiles from local JSON metadata."""
    if _PROFILES_FILE.exists():
        with open(_PROFILES_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("profiles", {})
    return {}


def get_accepted_registration_roles() -> Set[str]:
    """Returns the set of accepted evidence types for GST registration."""
    profiles = load_registration_document_profiles()
    if profiles:
        return set(profiles.keys())
    return {
        "GST_REGISTRATION_CERTIFICATE",
        "REG_06",
        "TAXPAYER_PROFILE",
    }


def validate_document_intake(
    documents: List[DocumentRecord],
) -> Tuple[List[DocumentRecord], List[str]]:
    """
    Filters and validates incoming document records against accepted registration profiles.

    Returns:
        Tuple of (accepted_documents, rejection_reasons)
    """
    accepted_roles = get_accepted_registration_roles()
    accepted_docs: List[DocumentRecord] = []
    rejection_reasons: List[str] = []

    for doc in documents:
        normalized_type = normalize_gst_document_type(doc.document_type)

        if normalized_type in accepted_roles:
            accepted_docs.append(doc)
        else:
            rejection_reasons.append(
                f"Document '{doc.filename}' with type '{doc.document_type}' "
                f"(normalized: '{normalized_type}') is not an accepted registration evidence type."
            )

    return accepted_docs, rejection_reasons


def build_registration_evidence(
    documents: List[DocumentRecord],
) -> GSTRegistrationEvidence:
    """
    Constructs a GSTRegistrationEvidence container from a collection of raw DocumentRecords.
    Separates primary certificate records from supplementary documents.
    """
    accepted_docs, _ = validate_document_intake(documents)

    certificate_doc: Optional[DocumentRecord] = None
    for doc in accepted_docs:
        normalized_type = normalize_gst_document_type(doc.document_type)
        if normalized_type in ("GST_REGISTRATION_CERTIFICATE", "REG_06"):
            certificate_doc = doc
            break

    # If no explicit REG-06 is found, assign the first accepted document as primary
    if certificate_doc is None and accepted_docs:
        certificate_doc = accepted_docs[0]

    return GSTRegistrationEvidence(
        documents=accepted_docs,
        certificate_record=certificate_doc,
    )