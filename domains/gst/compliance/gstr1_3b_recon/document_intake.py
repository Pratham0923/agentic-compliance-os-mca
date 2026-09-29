"""
domains/gst/compliance/gstr1_3b_recon/document_intake.py

Handles document ingestion, identity checks, and classification validation
for the GST.GSTR1_3B_RECON compliance module.
Verifies that provided files match accepted outward return evidence profiles:
Form GSTR-1 / IFF statement (PDF/Excel/JSON) and Form GSTR-3B summary returns.
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from core.models import DocumentRecord
from domains.gst.compliance.gstr1_3b_recon.schema import GSTR1To3BReconEvidence
from domains.gst.orchestration import normalize_gst_document_type


_PROFILES_FILE = Path(__file__).parent / "document_profiles.json"


def load_gstr1_3b_recon_document_profiles() -> Dict[str, dict]:
    """Loads accepted document profiles from local JSON metadata."""
    if _PROFILES_FILE.exists():
        with open(_PROFILES_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("profiles", {})
    return {}


def get_accepted_gstr1_3b_recon_roles() -> Set[str]:
    """Returns the set of accepted evidence types for GSTR-1 vs GSTR-3B reconciliation."""
    profiles = load_gstr1_3b_recon_document_profiles()
    if profiles:
        return set(profiles.keys())
    return {
        "GSTR1_RETURN",
        "GSTR1_JSON",
        "IFF_STATEMENT",
        "GSTR3B_RETURN",
        "GSTR3B_SUMMARY",
        "GSTR3B_JSON",
    }


def validate_document_intake(
    documents: List[DocumentRecord],
) -> Tuple[List[DocumentRecord], List[str]]:
    """
    Filters and validates incoming document records against accepted outward reconciliation profiles.

    Returns:
        Tuple of (accepted_documents, rejection_reasons)
    """
    accepted_roles = get_accepted_gstr1_3b_recon_roles()
    accepted_docs: List[DocumentRecord] = []
    rejection_reasons: List[str] = []

    for doc in documents:
        normalized_type = normalize_gst_document_type(doc.document_type)

        if normalized_type in accepted_roles:
            accepted_docs.append(doc)
        else:
            rejection_reasons.append(
                f"Document '{doc.filename}' with type '{doc.document_type}' "
                f"(normalized: '{normalized_type}') is not an accepted GSTR-1 vs GSTR-3B evidence type."
            )

    return accepted_docs, rejection_reasons


def build_gstr1_3b_recon_evidence(
    documents: List[DocumentRecord],
) -> GSTR1To3BReconEvidence:
    """
    Constructs a GSTR1To3BReconEvidence container from raw DocumentRecords.
    Identifies the primary GSTR-1 / IFF record and the primary GSTR-3B return record.
    """
    accepted_docs, _ = validate_document_intake(documents)

    primary_gstr1_doc: Optional[DocumentRecord] = None
    primary_gstr3b_doc: Optional[DocumentRecord] = None

    for doc in accepted_docs:
        normalized_type = normalize_gst_document_type(doc.document_type)

        if normalized_type in ("GSTR1_RETURN", "GSTR1_JSON", "IFF_STATEMENT") and primary_gstr1_doc is None:
            primary_gstr1_doc = doc
        elif normalized_type in ("GSTR3B_RETURN", "GSTR3B_SUMMARY", "GSTR3B_JSON") and primary_gstr3b_doc is None:
            primary_gstr3b_doc = doc

    return GSTR1To3BReconEvidence(
        documents=accepted_docs,
        primary_gstr1_record=primary_gstr1_doc,
        primary_gstr3b_record=primary_gstr3b_doc,
    )