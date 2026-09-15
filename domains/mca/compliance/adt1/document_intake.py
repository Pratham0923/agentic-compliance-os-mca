"""ADT-only PDF intake. No OCR, portal checks or attachment validation."""
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
import re
from pypdf import PdfReader


class IntakeStatus(str, Enum):
    ACCEPTED = "ACCEPTED"
    FILE_NOT_FOUND = "FILE_NOT_FOUND"
    INVALID_FILE_TYPE = "INVALID_FILE_TYPE"
    PDF_READ_ERROR = "PDF_READ_ERROR"
    OCR_REQUIRED = "OCR_REQUIRED"
    DOCUMENT_TYPE_MISMATCH = "DOCUMENT_TYPE_MISMATCH"
    IDENTITY_REVIEW_REQUIRED = "IDENTITY_REVIEW_REQUIRED"


class DocumentType(str, Enum):
    ADT1_DRAFT = "ADT1_DRAFT"
    AUDITOR_CONSENT = "AUDITOR_CONSENT"
    COMPANY_INTIMATION = "COMPANY_INTIMATION"
    ELIGIBILITY_CERTIFICATE = "ELIGIBILITY_CERTIFICATE"
    MEMBER_AGM_RESOLUTION = "MEMBER_AGM_RESOLUTION"
    BOARD_RESOLUTION = "BOARD_RESOLUTION"
    RESIGNATION_VACANCY = "RESIGNATION_VACANCY"
    GOVERNMENT_ORDER = "GOVERNMENT_ORDER"
    UNKNOWN = "UNKNOWN"


@dataclass
class IntakeResult:
    document_id: str
    file_path: str | None
    status: IntakeStatus
    document_type: DocumentType = DocumentType.UNKNOWN
    pages: list[dict] = field(default_factory=list)
    candidate_types: list[DocumentType] = field(default_factory=list)
    reason: str = ""
    future_outcome_if_material: str = "REVIEW"


def identify_document(pages, document_id="document", expected_type=None, file_path=None):
    text = "\n".join(p['text'] for p in pages)
    patterns = {
        DocumentType.ADT1_DRAFT: r"(?im)^\s*(?:e[- ]?form\s+|form\s+)?ADT\s*[-\u2013]?\s*1\b",
        DocumentType.AUDITOR_CONSENT: r"(?im)^\s*(?:auditor(?:'s)?\s+consent|consent\s+(?:letter|to act as auditor))\b",
        DocumentType.COMPANY_INTIMATION: r"(?im)^\s*(?:company intimation|appointment letter|letter of appointment)\b",
        DocumentType.ELIGIBILITY_CERTIFICATE: r"(?im)^\s*(?:eligibility certificate|certificate of eligibility)\b",
        DocumentType.MEMBER_AGM_RESOLUTION: r"(?im)^\s*(?:(?:AGM|members?|general meeting)\s+(?:resolution|minutes)|minutes of (?:the )?(?:annual general meeting|AGM))[ \t]*[:.]?[ \t]*$",
        DocumentType.BOARD_RESOLUTION: r"(?im)^\s*(?:board resolution|minutes of (?:the )?board meeting)[ \t]*[:.]?[ \t]*$",
        DocumentType.RESIGNATION_VACANCY: r"(?im)^\s*(?:resignation (?:letter|notice)|casual vacancy|vacancy evidence)\b",
        DocumentType.GOVERNMENT_ORDER: r"(?im)^\s*(?:(?:central government|government|CAG|Tribunal|NCLT)\s+(?:appointment )?order)\b",
    }
    candidates = [kind for kind, pattern in patterns.items() if re.search(pattern, text)]
    foreign = re.search(r"(?im)^\s*(?:form\s+)?(?:AOC[- ]?4|MGT[- ]?7A?|ADT[- ]?[23])\b", text)
    result = IntakeResult(document_id, file_path, IntakeStatus.IDENTITY_REVIEW_REQUIRED,
                          pages=pages, candidate_types=candidates)
    if not pages or any(not p['text'].strip() for p in pages):
        result.status, result.reason = IntakeStatus.OCR_REQUIRED, "At least one page has no extractable text"
    elif foreign and not candidates:
        result.status, result.reason = IntakeStatus.DOCUMENT_TYPE_MISMATCH, "Different form identity"
    elif len(candidates) != 1 or foreign:
        result.reason = "Unknown or competing document identities"
    else:
        result.document_type = candidates[0]
        result.status = IntakeStatus.ACCEPTED
        if expected_type is not None and result.document_type != expected_type:
            result.status = IntakeStatus.DOCUMENT_TYPE_MISMATCH
            result.reason = "Observed identity differs from requested evidence role"
    return result


def intake_document(file_path, document_id, expected_type=None):
    path = Path(file_path)
    if not path.is_file():
        return IntakeResult(document_id, str(path), IntakeStatus.FILE_NOT_FOUND)
    if path.suffix.lower() != '.pdf':
        return IntakeResult(document_id, str(path), IntakeStatus.INVALID_FILE_TYPE)
    try:
        # The shared helper hides page extraction exceptions as blank text. Read
        # directly with the same low-level library to preserve PDF_READ_ERROR.
        reader = PdfReader(str(path))
        pages = [{'page_number': i, 'text': page.extract_text() or ''}
                 for i, page in enumerate(reader.pages, 1)]
    except Exception as exc:
        return IntakeResult(document_id, str(path), IntakeStatus.PDF_READ_ERROR,
                            reason=type(exc).__name__)
    return identify_document(pages, document_id, expected_type, str(path))

