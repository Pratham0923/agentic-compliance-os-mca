"""
domains/gst/compliance/gstr2b_recon/document_intake.py

Handles document ingestion, identity checks, and classification validation
for the GST.GSTR2B_RECON compliance module.
Verifies that provided files match accepted evidence profiles:
Form GSTR-2B statement (PDF/Excel/JSON) and internal Purchase Registers / books.
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from core.models import DocumentRecord, Finding
from domains.gst.compliance.gstr2b_recon.schema import GSTR2BReconEvidence
from domains.gst.orchestration import normalize_gst_document_type


_PROFILES_FILE = Path(__file__).parent / "document_profiles.json"


def load_gstr2b_recon_document_profiles() -> Dict[str, dict]:
    """Loads accepted document profiles from local JSON metadata."""
    if _PROFILES_FILE.exists():
        with open(_PROFILES_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("profiles", {})
    return {}


def get_accepted_gstr2b_recon_roles() -> Set[str]:
    """Returns the set of accepted evidence types for GSTR-2B reconciliation."""
    profiles = load_gstr2b_recon_document_profiles()
    if profiles:
        return set(profiles.keys())
    return {
        "GSTR2B_STATEMENT",
        "GSTR2B_JSON",
        "PURCHASE_REGISTER",
        "INWARD_INVOICE_REGISTER",
    }


def validate_document_intake(
    documents: List[DocumentRecord],
) -> Tuple[List[DocumentRecord], List[str]]:
    """
    Filters and validates incoming document records against accepted reconciliation profiles.

    Returns:
        Tuple of (accepted_documents, rejection_reasons)
    """
    accepted_roles = get_accepted_gstr2b_recon_roles()
    accepted_docs: List[DocumentRecord] = []
    rejection_reasons: List[str] = []

    for doc in documents:
        normalized_type = normalize_gst_document_type(doc.document_role or doc.document_type)

        if normalized_type in accepted_roles:
            accepted_docs.append(doc)
        else:
            rejection_reasons.append(
                f"Document '{doc.filename}' with type '{doc.document_type}' "
                f"(normalized: '{normalized_type}') is not an accepted GSTR-2B reconciliation evidence type."
            )

    return accepted_docs, rejection_reasons


def validate_gstr2b_intake_documents(
    documents: List[DocumentRecord],
) -> Tuple[List[DocumentRecord], List[Finding]]:
    """Return accepted documents and structured intake findings for the pipeline."""
    accepted_docs, rejection_reasons = validate_document_intake(documents)
    findings = [
        Finding(
            finding_id=f"GST-2B-INTAKE-{index:03d}",
            domain="GST",
            compliance_id="GST.GSTR2B_RECON",
            rule_id="GST.GSTR2B_RECON.DOCUMENT_INTAKE",
            severity="MEDIUM",
            outcome="REVIEW",
            message=reason,
        )
        for index, reason in enumerate(rejection_reasons, start=1)
    ]
    return accepted_docs, findings


def build_gstr2b_recon_evidence(
    documents: List[DocumentRecord],
) -> GSTR2BReconEvidence:
    """
    Constructs a GSTR2BReconEvidence container from raw DocumentRecords.
    Identifies the primary GSTR-2B statement and the primary purchase register.
    """
    accepted_docs, _ = validate_document_intake(documents)

    primary_2b_doc: Optional[DocumentRecord] = None
    primary_pr_doc: Optional[DocumentRecord] = None

    for doc in accepted_docs:
        normalized_type = normalize_gst_document_type(doc.document_type)

        if normalized_type in ("GSTR2B_STATEMENT", "GSTR2B_JSON") and primary_2b_doc is None:
            primary_2b_doc = doc
        elif normalized_type in ("PURCHASE_REGISTER", "INWARD_INVOICE_REGISTER") and primary_pr_doc is None:
            primary_pr_doc = doc

    return GSTR2BReconEvidence(
        documents=accepted_docs,
        primary_gstr2b_record=primary_2b_doc,
        primary_pr_record=primary_pr_doc,
    )