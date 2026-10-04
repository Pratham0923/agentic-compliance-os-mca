"""Document intake validation for ESIC contribution compliance."""

from pathlib import Path

from core.models import DocumentRecord


SUPPORTED_DOCUMENT_TYPES = {
    "ESIC_EMPLOYEE_REGISTER",
    "ESIC_MONTHLY_CONTRIBUTION",
    "ESIC_CHALLAN",
    "ESIC_PAYMENT_PROOF",
}


def validate_document_file(
    document: DocumentRecord,
) -> DocumentRecord:
    """Validate one ESIC contribution document."""

    if document.document_type not in SUPPORTED_DOCUMENT_TYPES:
        document.metadata["intake_status"] = "UNSUPPORTED_DOCUMENT_TYPE"
        return document

    if not document.file_path:
        document.metadata["intake_status"] = "MISSING_FILE"
        return document

    if Path(document.file_path).suffix.lower() != ".pdf":
        document.metadata["intake_status"] = "UNSUPPORTED_FILE_FORMAT"
        return document

    if not Path(document.file_path).is_file():
        document.metadata["intake_status"] = "MISSING_FILE"
        return document

    document.metadata["intake_status"] = "ACCEPTED"

    return document