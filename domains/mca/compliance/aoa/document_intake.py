"""Conservative content identity and PDF intake; no filing-form validation."""
from dataclasses import dataclass, field
from enum import Enum
import hashlib
from io import BytesIO
from pathlib import Path
import re

from pypdf import PdfReader

from .schema import DocumentType


class IntakeStatus(str, Enum):
    ACCEPTED = 'ACCEPTED'
    MISSING_FILE_PATH = 'MISSING_FILE_PATH'
    FILE_NOT_FOUND = 'FILE_NOT_FOUND'
    INVALID_FILE_TYPE = 'INVALID_FILE_TYPE'
    PDF_READ_ERROR = 'PDF_READ_ERROR'
    OCR_REQUIRED = 'OCR_REQUIRED'
    DOCUMENT_TYPE_MISMATCH = 'DOCUMENT_TYPE_MISMATCH'
    IDENTITY_REVIEW_REQUIRED = 'IDENTITY_REVIEW_REQUIRED'


@dataclass(frozen=True)
class IdentityCandidate:
    document_type: DocumentType
    page_number: int
    raw_text: str
    confidence: float = .95
    extraction_method: str = 'AOA_DOCUMENT_HEADING'


@dataclass
class IntakeResult:
    document_id: str
    file_path: str | None = None
    status: IntakeStatus = IntakeStatus.IDENTITY_REVIEW_REQUIRED
    document_type: DocumentType = DocumentType.UNKNOWN
    candidate_types: list[DocumentType] = field(default_factory=list)
    identity_evidence: list[IdentityCandidate] = field(default_factory=list)
    pages: list[dict] = field(default_factory=list)
    sha256: str | None = None
    reason: str = ''
    future_outcome_if_material: str = 'REVIEW'


# Anchored headings, not arbitrary body mentions, filenames or expected roles.
HEADINGS = {
    DocumentType.EAOA_INC34: r'(?:Form\s+(?:No\.?\s*)?)?INC\s*[-–]?\s*34(?:\s*[-:—]\s*e[- ]?AOA.*)?',
    DocumentType.SECTION8_EAOA_INC31: r'(?:Form\s+(?:No\.?\s*)?)?INC\s*[-–]?\s*31(?:\s*[-:—]\s*e[- ]?AOA.*)?',
    DocumentType.AMENDED_AOA: r'(?:amended|altered|restated)\s+(?:articles(?:\s+of\s+association)?|AOA)(?:\s+of\s+.+)?',
    DocumentType.AOA: r'(?:articles\s+of\s+association|e[- ]?AOA(?:\s*\(e[- ]?articles\s+of\s+association\))?|AOA)(?:\s+of\s+.+)?',
    DocumentType.MOA: r'(?:memorandum\s+of\s+association|MOA)(?:\s+of\s+.+)?',
    DocumentType.SPECIAL_RESOLUTION: r'(?:certified\s+(?:true\s+)?copy\s+of\s+(?:a\s+)?)?special\s+resolution(?:\s+(?:for|to|altering|dated)\s+.+)?',
    DocumentType.GOVERNMENT_ORDER: r'(?:central\s+government|regional\s+director|government)\s+(?:approval\s+)?order(?:\s+(?:no\.?|reference)\s*[:.]?\s*.+)?',
    DocumentType.CONVERSION_EVIDENCE: r'(?:conversion\s+(?:evidence|certificate)|certificate\s+of\s+(?:incorporation\s+on\s+)?conversion)(?:\s+of\s+.+)?',
    DocumentType.ENTRENCHMENT_EVIDENCE: r'entrenchment\s+(?:evidence|notice|agreement)(?:\s+of\s+.+)?',
}
AOA_FAMILY = {DocumentType.AOA, DocumentType.AMENDED_AOA, DocumentType.EAOA_INC34, DocumentType.SECTION8_EAOA_INC31}


def identify_document(pages, document_id='document', expected_type=None, file_path=None):
    pages = [dict(p) for p in pages]
    evidence = []
    for index, page in enumerate(pages, 1):
        for line in page.get('text', '').splitlines():
            for typ, pattern in HEADINGS.items():
                if re.fullmatch(pattern, line.strip(), re.I):
                    evidence.append(IdentityCandidate(typ, page.get('page_number', index), line.strip()))
    candidates = list(dict.fromkeys(e.document_type for e in evidence))
    # General AOA headings can corroborate a specific AOA identity. An amended
    # electronic AOA is representable as e-AOA plus independently extracted state.
    if any(t in candidates for t in AOA_FAMILY - {DocumentType.AOA}):
        candidates = [t for t in candidates if t != DocumentType.AOA]
    if any(t in candidates for t in (DocumentType.EAOA_INC34, DocumentType.SECTION8_EAOA_INC31)):
        candidates = [t for t in candidates if t != DocumentType.AMENDED_AOA]
    result = IntakeResult(document_id, file_path, candidate_types=candidates, identity_evidence=evidence, pages=pages)
    if len(candidates) == 1:
        result.document_type = candidates[0]
    if not pages or any(not p.get('text', '').strip() for p in pages):
        result.status = IntakeStatus.OCR_REQUIRED
        result.reason = 'At least one page has no extractable text; partial content retained, OCR not performed.'
    elif len(candidates) != 1:
        result.reason = 'No unique content identity; competing candidates retained.'
    elif expected_type not in (None, DocumentType.UNKNOWN, result.document_type):
        result.status = IntakeStatus.DOCUMENT_TYPE_MISMATCH
        result.reason = 'Observed identity differs from declared type; declaration did not influence identity.'
    else:
        result.status = IntakeStatus.ACCEPTED
        result.reason = 'Text and content identity accepted; no legal validity or completeness conclusion.'
    return result


def intake_document(file_path, document_id, expected_type=None):
    if file_path is None or not str(file_path).strip():
        return IntakeResult(document_id, status=IntakeStatus.MISSING_FILE_PATH)
    path = Path(file_path)
    try:
        if not path.is_file():
            return IntakeResult(document_id, str(path), IntakeStatus.FILE_NOT_FOUND)
        if path.suffix.lower() != '.pdf':
            return IntakeResult(document_id, str(path), IntakeStatus.INVALID_FILE_TYPE)
        data = path.read_bytes()
        if not data.startswith(b'%PDF'):
            raise ValueError('Missing PDF signature')
        reader = PdfReader(BytesIO(data))
        pages = [{'page_number': i, 'text': page.extract_text() or ''} for i, page in enumerate(reader.pages, 1)]
    except Exception as exc:
        return IntakeResult(document_id, str(path), IntakeStatus.PDF_READ_ERROR, reason=type(exc).__name__)
    result = identify_document(pages, document_id, expected_type, str(path))
    result.sha256 = hashlib.sha256(data).hexdigest()
    return result
