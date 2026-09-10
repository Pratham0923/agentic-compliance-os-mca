"""PDF intake and conservative MOA document identity detection."""
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
import hashlib, re
from pypdf import PdfReader
from .schema import DocumentType


class IntakeStatus(str, Enum):
    ACCEPTED='ACCEPTED'; MISSING_FILE_PATH='MISSING_FILE_PATH'; FILE_NOT_FOUND='FILE_NOT_FOUND'; INVALID_FILE_TYPE='INVALID_FILE_TYPE'; PDF_READ_ERROR='PDF_READ_ERROR'; OCR_REQUIRED='OCR_REQUIRED'; DOCUMENT_TYPE_MISMATCH='DOCUMENT_TYPE_MISMATCH'; IDENTITY_REVIEW_REQUIRED='IDENTITY_REVIEW_REQUIRED'

@dataclass
class IntakeResult:
    document_id: str
    file_path: str|None = None
    status: IntakeStatus = IntakeStatus.IDENTITY_REVIEW_REQUIRED
    document_type: DocumentType = DocumentType.UNKNOWN
    candidate_types: list[DocumentType] = field(default_factory=list)
    pages: list[dict] = field(default_factory=list)
    sha256: str|None = None
    reason: str = ''
    future_outcome_if_material: str = 'REVIEW'


HEADINGS = {
 DocumentType.EMOA_INC33: r'(?:e[- ]?MOA|Form\s+INC[- ]?33|INC[- ]?33)',
 DocumentType.SECTION8_INC13: r'(?:section\s*8.*(?:e[- ]?MOA|INC[- ]?13)|Form\s+INC[- ]?13|INC[- ]?13)',
 DocumentType.AMENDED_MOA: r'(?:amended|altered)\s+memorandum(?:\s+of\s+association)?',
 DocumentType.SPECIAL_RESOLUTION: r'(?:special\s+resolution|resolution\s+altering\s+memorandum)',
 DocumentType.GOVERNMENT_ORDER: r'(?:central\s+government|regional\s+director|government)\s+order',
 DocumentType.NAME_APPROVAL: r'(?:name\s+(?:approval|reservation)|RUN\s+approval)',
 DocumentType.SUBSCRIBER_EVIDENCE: r'(?:first\s+subscriber(?:s)?\s+sheet|subscriber\s+evidence)',
 DocumentType.CAPITAL_ALTERATION_SUPPORT: r'(?:capital\s+alteration|SH[- ]?7|capital\s+support)',
 DocumentType.MOA: r'(?:memorandum\s+of\s+association|\bMOA\b)',
}

def identify_document(pages, document_id='document', expected_type=None, file_path=None):
    text='\n'.join(p.get('text','') for p in pages)
    candidates=[t for t,p in HEADINGS.items() if re.search(r'(?im)^\s*'+p+r'\b[^\n]*$',text)]
    specific = [DocumentType.EMOA_INC33, DocumentType.SECTION8_INC13, DocumentType.AMENDED_MOA,
                DocumentType.SPECIAL_RESOLUTION, DocumentType.GOVERNMENT_ORDER,
                DocumentType.NAME_APPROVAL, DocumentType.SUBSCRIBER_EVIDENCE,
                DocumentType.CAPITAL_ALTERATION_SUPPORT]
    if any(t in candidates for t in specific):
        candidates = [t for t in candidates if t is not DocumentType.MOA]
    result=IntakeResult(document_id,file_path,candidate_types=candidates,pages=pages)
    if not pages or any(not p.get('text','').strip() for p in pages):
        result.status, result.reason=IntakeStatus.OCR_REQUIRED,'At least one page lacks extractable text; partial text retained.'
    elif len(candidates)!=1:
        result.reason='Unknown or competing MOA document identity.'
    else:
        result.document_type, result.status=candidates[0],IntakeStatus.ACCEPTED
        if expected_type not in (None, DocumentType.UNKNOWN, result.document_type):
            result.status, result.reason=IntakeStatus.DOCUMENT_TYPE_MISMATCH,'Observed identity differs from declared evidence role.'
    return result

def intake_document(file_path, document_id, expected_type=None):
    if file_path is None or not str(file_path).strip(): return IntakeResult(document_id,status=IntakeStatus.MISSING_FILE_PATH)
    path=Path(file_path)
    if not path.is_file(): return IntakeResult(document_id,str(path),IntakeStatus.FILE_NOT_FOUND)
    if path.suffix.lower()!='.pdf': return IntakeResult(document_id,str(path),IntakeStatus.INVALID_FILE_TYPE)
    try:
        data=path.read_bytes()
        if not data.startswith(b'%PDF'): return IntakeResult(document_id,str(path),IntakeStatus.PDF_READ_ERROR,reason='Missing PDF signature.')
        reader=PdfReader(str(path)); pages=[{'page_number':i,'text':p.extract_text() or ''} for i,p in enumerate(reader.pages,1)]
    except Exception as exc: return IntakeResult(document_id,str(path),IntakeStatus.PDF_READ_ERROR,reason=type(exc).__name__)
    result=identify_document(pages,document_id,expected_type,str(path)); result.sha256=hashlib.sha256(data).hexdigest(); return result
