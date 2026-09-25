"""
domains/gst/compliance/gstr1/document_intake.py

Handles document ingestion, identity checks, and classification validation
for the GST.GSTR1 compliance module.
Verifies that provided files match accepted GSTR-1 evidence profiles
(e.g., GSTR-1 filed return PDF, portal summary statement, invoice register, JSON export).
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from core.models import DocumentRecord
from domains.gst.compliance.gstr1.schema import GSTR1Evidence
from domains.gst.orchestration import normalize_gst_document_type


_PROFILES_FILE = Path(__file__).parent / "document_profiles.json"


def load_gstr1_document_profiles() -> Dict[str, dict]:
    """Loads accepted document profiles from local JSON metadata."""
    if _PROFILES_FILE.exists():
        with open(_PROFILES_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("profiles", {})
    return {}


def get_accepted_gstr1_roles() -> Set[str]:
    """Returns the set of accepted evidence types for GSTR-1 outward supplies."""
    profiles = load_gstr1_document_profiles()
    if profiles:
        return set(profiles.keys())
    return {
        "GSTR1_RETURN",
        "GSTR1_SUMMARY",
        "GSTR1_JSON",
        "OUTWARD_INVOICE_REGISTER",
        "CREDIT_DEBIT_NOTES",
    }


def validate_document_intake(
    documents: List[DocumentRecord],
) -> Tuple[List[DocumentRecord], List[str]]:
    """
    Filters and validates incoming document records against accepted GSTR-1 profiles.

    Returns:
        Tuple of (accepted_documents, rejection_reasons)
    """
    accepted_roles = get_accepted_gstr1_roles()
    accepted_docs: List[DocumentRecord] = []
    rejection_reasons: List[str] = []

    for doc in documents:
        normalized_type = normalize_gst_document_type(doc.document_type)

        if normalized_type in accepted_roles:
            accepted_docs.append(doc)
        else:
            rejection_reasons.append(
                f"Document '{doc.filename}' with type '{doc.document_type}' "
                f"(normalized: '{normalized_type}') is not an accepted GSTR-1 evidence type."
            )

    return accepted_docs, rejection_reasons


def build_gstr1_evidence(
    documents: List[DocumentRecord],
) -> GSTR1Evidence:
    """
    Constructs a GSTR1Evidence container from a collection of raw DocumentRecords.
    Identifies the primary return or summary document and classifies supporting registers.
    """
    accepted_docs, _ = validate_document_intake(documents)

    primary_doc: Optional[DocumentRecord] = None
    for doc in accepted_docs:
        normalized_type = normalize_gst_document_type(doc.document_type)
        if normalized_type in ("GSTR1_RETURN", "GSTR1_SUMMARY", "GSTR1_JSON"):
            primary_doc = doc
            break

    # If no explicit return document is found, assign the first accepted register
    if primary_doc is None and accepted_docs:
        primary_doc = accepted_docs[0]

    return GSTR1Evidence(
        documents=accepted_docs,
        primary_return_record=primary_doc,
    )