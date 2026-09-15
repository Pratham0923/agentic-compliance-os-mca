from pathlib import Path
from typing import Optional

from core.models import DocumentRecord

from services.pdf_reader import (
    read_pdf_text,
    get_pdf_page_count,
    pdf_has_extractable_text,
    PDFReadError
)
from domains.mca.evidence.document_identity import (
    detect_document_type
)

def validate_document_file(
    document: DocumentRecord
) -> DocumentRecord:
    """
    Validate the physical file behind a DocumentRecord.

    This does NOT perform compliance validation.
    It only checks whether the document file exists,
    is readable, and contains extractable text.
    """

    # -----------------------------------------------------
    # RESET / INITIALIZE INTAKE METADATA
    # -----------------------------------------------------

    document.metadata["file_exists"] = False
    document.metadata["file_readable"] = False
    document.metadata["has_extractable_text"] = False
    document.metadata["page_count"] = None
    document.metadata["intake_status"] = "UNKNOWN"

    # -----------------------------------------------------
    # FILE PATH CHECK
    # -----------------------------------------------------

    if not document.file_path:
        document.metadata["intake_status"] = "MISSING_FILE_PATH"
        document.metadata["intake_error"] = (
            "No file path was supplied."
        )

        return document

    path = Path(document.file_path)

    # -----------------------------------------------------
    # FILE EXISTENCE
    # -----------------------------------------------------

    if not path.exists():
        document.metadata["intake_status"] = "FILE_NOT_FOUND"
        document.metadata["intake_error"] = (
            f"File does not exist: {document.file_path}"
        )

        return document

    document.metadata["file_exists"] = True

    # -----------------------------------------------------
    # FILE TYPE
    # -----------------------------------------------------

    if path.suffix.lower() != ".pdf":
        document.metadata["intake_status"] = "INVALID_FILE_TYPE"
        document.metadata["intake_error"] = (
            "Expected a PDF document."
        )

        return document

    # -----------------------------------------------------
    # PDF READABILITY
    # -----------------------------------------------------

    try:
        text = read_pdf_text(
            document.file_path
        )

    except PDFReadError as exc:
        document.metadata["intake_status"] = "PDF_READ_ERROR"
        document.metadata["intake_error"] = str(exc)

        return document

    document.metadata["file_readable"] = True

    # -----------------------------------------------------
    # PAGE COUNT
    # -----------------------------------------------------

    document.metadata["page_count"] = (
        get_pdf_page_count(
            document.file_path
        )
    )

    # -----------------------------------------------------
    # TEXT CHECK
    # -----------------------------------------------------

    readable_text = (
        pdf_has_extractable_text(
            document.file_path,
            minimum_characters=50
        )
    )

    document.metadata["has_extractable_text"] = readable_text

    if not readable_text:
        document.metadata["intake_status"] = "OCR_REQUIRED"
        document.metadata["intake_error"] = (
            "The PDF contains insufficient machine-readable "
            "text and may require OCR."
        )

        return document

    # -----------------------------------------------------
    # SUCCESS
    # -----------------------------------------------------

    document.metadata["raw_text_length"] = len(text)

    # -----------------------------------------------------
    # DOCUMENT IDENTITY DETECTION
    # -----------------------------------------------------

    detected_type, identity_confidence = (
        detect_document_type(text)
    )

    document.metadata["detected_document_type"] = (
        detected_type
    )

    document.metadata["identity_confidence"] = (
        identity_confidence
    )

    # -----------------------------------------------------
    # DOCUMENT IDENTITY VALIDATION
    # -----------------------------------------------------

    if detected_type == "UNKNOWN":
        document.metadata["intake_status"] = (
            "IDENTITY_REVIEW_REQUIRED"
        )

        document.metadata["intake_error"] = (
            "The document could not be confidently "
            "identified from its contents."
        )

        return document

    if detected_type != document.document_type:
        document.metadata["intake_status"] = (
            "DOCUMENT_TYPE_MISMATCH"
        )

        document.metadata["intake_error"] = (
            f"Document was declared as "
            f"{document.document_type} but appears "
            f"to be {detected_type}."
        )

        return document

    # -----------------------------------------------------
    # SUCCESS
    # -----------------------------------------------------

    document.metadata["intake_status"] = "ACCEPTED"

    return document