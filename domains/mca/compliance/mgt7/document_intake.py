"""MGT-specific file intake and identity recognition.

This module deliberately does not use the AOC-4 classifier. It only establishes
whether a file can be read and whether its contents resemble a supported MGT
evidence type; substantive validation belongs to later phases.
"""

from pathlib import Path
import re

from core.models import DocumentRecord
from services.pdf_reader import (
    PDFReadError, get_pdf_page_count, pdf_has_extractable_text, read_pdf_text,
)

MGT7_DRAFT = "MGT7_DRAFT"
MGT7A_DRAFT = "MGT7A_DRAFT"
AGM_RECORDS = "AGM_RECORDS"
DIRECTORS_KMP_EVIDENCE = "DIRECTORS_KMP_EVIDENCE"
MEMBERS_SHAREHOLDING_EVIDENCE = "MEMBERS_SHAREHOLDING_EVIDENCE"
FINANCIAL_STATEMENTS = "FINANCIAL_STATEMENTS"
UNKNOWN = "UNKNOWN"

_ALIASES = {
    "MGT7": MGT7_DRAFT, "MGT-7": MGT7_DRAFT,
    "MGT7A": MGT7A_DRAFT, "MGT-7A": MGT7A_DRAFT,
    "AGM_NOTICE_MINUTES": AGM_RECORDS,
    "DIRECTORS_KMP": DIRECTORS_KMP_EVIDENCE,
    "MEMBERS_SHAREHOLDING": MEMBERS_SHAREHOLDING_EVIDENCE,
}


def identify_mgt_document(text: str) -> tuple[str, float]:
    """Return a supported identity without guessing from a filename."""
    normalized = re.sub(r"\s+", " ", text or "").upper()
    if re.search(r"MGT\s*[-–]?\s*7\s*A\b", normalized):
        return MGT7A_DRAFT, 0.98
    if re.search(r"MGT\s*[-–]?\s*7\b", normalized):
        return MGT7_DRAFT, 0.98
    if "NOTICE OF ANNUAL GENERAL MEETING" in normalized or "MINUTES OF ANNUAL GENERAL MEETING" in normalized:
        return AGM_RECORDS, 0.92
    if re.search(r"REGISTER OF (DIRECTORS|KMP)|DIRECTOR\s+DIN|KEY MANAGERIAL PERSONNEL", normalized):
        return DIRECTORS_KMP_EVIDENCE, 0.88
    if re.search(r"REGISTER OF MEMBERS|SHAREHOLDER|SHAREHOLDING", normalized):
        return MEMBERS_SHAREHOLDING_EVIDENCE, 0.86
    if "BALANCE SHEET" in normalized or "STATEMENT OF PROFIT AND LOSS" in normalized:
        return FINANCIAL_STATEMENTS, 0.84
    return UNKNOWN, 0.50


def validate_mgt_document_file(document: DocumentRecord) -> DocumentRecord:
    document.metadata.update({
        "file_exists": False, "file_readable": False,
        "has_extractable_text": False, "page_count": None,
        "intake_status": "UNKNOWN", "detected_document_type": UNKNOWN,
    })
    if not document.file_path:
        document.metadata.update(intake_status="FILE_NOT_FOUND", intake_error="No file path was supplied.")
        return document
    path = Path(document.file_path)
    if not path.exists():
        document.metadata.update(intake_status="FILE_NOT_FOUND", intake_error=f"File does not exist: {path}")
        return document
    document.metadata["file_exists"] = True
    if path.suffix.lower() != ".pdf":
        document.metadata.update(intake_status="INVALID_FILE_TYPE", intake_error="Expected a PDF document.")
        return document
    try:
        text = read_pdf_text(str(path))
    except PDFReadError as exc:
        document.metadata.update(intake_status="PDF_READ_ERROR", intake_error=str(exc))
        return document
    document.metadata.update(file_readable=True, page_count=get_pdf_page_count(str(path)), raw_text_length=len(text))
    readable = pdf_has_extractable_text(str(path), minimum_characters=50)
    document.metadata["has_extractable_text"] = readable
    if not readable:
        document.metadata.update(intake_status="OCR_REQUIRED", intake_error="Insufficient machine-readable text; OCR may be required.")
        return document
    detected, confidence = identify_mgt_document(text)
    document.metadata.update(detected_document_type=detected, identity_confidence=confidence)
    if detected == UNKNOWN:
        document.metadata.update(intake_status="IDENTITY_REVIEW_REQUIRED", intake_error="Unsupported or ambiguous MGT evidence identity.")
        return document
    declared = _ALIASES.get(document.document_type.upper(), document.document_type)
    if declared != detected:
        document.metadata.update(intake_status="DOCUMENT_TYPE_MISMATCH", intake_error=f"Declared {document.document_type}; detected {detected}.")
        return document
    document.identified = True
    document.metadata["intake_status"] = "ACCEPTED"
    return document


def process_mgt_document_intake(context):
    for document in context.documents:
        if document.uploaded:
            validate_mgt_document_file(document)
    return context
