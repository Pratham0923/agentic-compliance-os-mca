"""AGM-specific PDF identity intake using only the low-level pypdf reader."""
from dataclasses import dataclass, field
from enum import Enum
import hashlib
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


@dataclass
class IntakeResult:
    document_id: str
    file_path: str | None = None
    status: IntakeStatus = IntakeStatus.IDENTITY_REVIEW_REQUIRED
    document_type: DocumentType = DocumentType.UNKNOWN
    candidate_types: list[DocumentType] = field(default_factory=list)
    pages: list[dict] = field(default_factory=list)
    sha256: str | None = None
    reason: str = ''
    future_outcome_if_material: str = 'REVIEW'


# Identity uses heading context, not mentions of documents within agenda text.
HEADINGS = {
    DocumentType.AGM_NOTICE: r'(?:AGM notice|notice (?:of|convening) (?:the )?(?:\d+(?:st|nd|rd|th)? )?annual general meeting)',
    DocumentType.NOTICE_DISPATCH_PROOF: r'(?:(?:AGM )?(?:notice )?(?:proof of dispatch|dispatch (?:proof|register|report)))',
    DocumentType.SHORTER_NOTICE_CONSENT: r'(?:(?:AGM )?(?:shorter[- ]notice consent|consent (?:for|to) shorter notice))',
    DocumentType.AGM_MINUTES: r'(?:AGM minutes|minutes of (?:the )?(?:\d+(?:st|nd|rd|th)? )?(?:annual general meeting|AGM))',
    DocumentType.ATTENDANCE_REGISTER: r'(?:(?:AGM )?attendance register(?: (?:for|of) (?:the )?(?:AGM|annual general meeting))?)',
    DocumentType.PROXY_EVIDENCE: r'(?:(?:AGM )?proxy (?:form|evidence|register)|(?:form )?MGT[- ]?11)',
    DocumentType.BOARD_NOTICE_APPROVAL: r'board resolution (?:approving|to approve) (?:the )?(?:AGM |annual general meeting )?notice',
    DocumentType.EXTENSION_ORDER: r'(?:(?:Registrar(?: of Companies)? |ROC )?(?:AGM extension order|order (?:for|granting) (?:AGM )?extension))',
    DocumentType.VOTING_SCRUTINIZER_REPORT: r'(?:(?:AGM |consolidated )?(?:voting report|scrutini[sz]er(?:\x27s|\u2019s)? report))',
}


def identify_document(pages: list[dict], document_id: str = 'document',
                      expected_type: DocumentType | None = None, file_path=None) -> IntakeResult:
    text = '\n'.join(p['text'] for p in pages)
    candidates = [kind for kind, pattern in HEADINGS.items()
                  if re.search(r'(?im)^[ \t]*(?:' + pattern + r')[ \t]*[.:]?[ \t]*$', text)]
    foreign = re.search(r'(?im)^[ \t]*(?:form[ \t]+)?(?:AOC[- ]?4|MGT[- ]?7A?|ADT[- ]?[123])\b', text)
    r = IntakeResult(document_id, file_path, candidate_types=candidates, pages=pages)
    if not pages or any(not p['text'].strip() for p in pages):
        r.status, r.reason = IntakeStatus.OCR_REQUIRED, 'At least one page lacks extractable text; partial text retained.'
    elif foreign and not candidates:
        r.status, r.reason = IntakeStatus.DOCUMENT_TYPE_MISMATCH, 'Observed non-AGM form identity.'
    elif len(candidates) != 1 or foreign:
        r.reason = 'Unknown, mixed or competing identities; requested type cannot establish identity.'
    else:
        r.document_type, r.status = candidates[0], IntakeStatus.ACCEPTED
        r.reason = 'Single supported AGM evidence heading; company/event binding is not yet verified.'
        if expected_type not in (None, DocumentType.UNKNOWN, r.document_type):
            r.status, r.reason = IntakeStatus.DOCUMENT_TYPE_MISMATCH, 'Observed identity differs from declared evidence role.'
    return r


def intake_document(file_path: str | Path | None, document_id: str,
                    expected_type: DocumentType | None = None) -> IntakeResult:
    if file_path is None or not str(file_path).strip():
        return IntakeResult(document_id, status=IntakeStatus.MISSING_FILE_PATH)
    path = Path(file_path)
    if not path.is_file():
        return IntakeResult(document_id, str(path), IntakeStatus.FILE_NOT_FOUND)
    if path.suffix.lower() != '.pdf':
        return IntakeResult(document_id, str(path), IntakeStatus.INVALID_FILE_TYPE)
    try:
        data = path.read_bytes()
        if not data.startswith(b'%PDF'):
            return IntakeResult(document_id, str(path), IntakeStatus.PDF_READ_ERROR, reason='Missing PDF signature.')
        reader = PdfReader(str(path))
        pages = [{'page_number': i, 'text': page.extract_text() or ''}
                 for i, page in enumerate(reader.pages, 1)]
    except Exception as exc:
        return IntakeResult(document_id, str(path), IntakeStatus.PDF_READ_ERROR, reason=type(exc).__name__)
    r = identify_document(pages, document_id, expected_type, str(path))
    r.sha256 = hashlib.sha256(data).hexdigest()
    return r
