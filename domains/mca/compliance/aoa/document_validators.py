"""Document identity, provenance, completeness and evidence-conflict controls."""
from . import schema as s
from .validators import finding


AOA_TYPES = {s.DocumentType.AOA, s.DocumentType.AMENDED_AOA, s.DocumentType.EAOA_INC34,
             s.DocumentType.SECTION8_EAOA_INC31}


def validate_documents(case: s.AOACase):
    aoa_docs = [d for d in case.documents.rows if d.declared_type in AOA_TYPES or d.identified_type in AOA_TYPES]
    if not aoa_docs:
        status, reason = 'REVIEW', 'No identified AOA-family document is supplied.'
    elif any(d.supplied == s.Truth.NO for d in aoa_docs):
        status, reason = 'FAIL', 'A required AOA document is deterministically not supplied.'
    elif any(d.identified == s.Truth.NO or
             (d.declared_type not in (s.DocumentType.UNKNOWN, d.identified_type)
              and d.identified_type != s.DocumentType.UNKNOWN) for d in aoa_docs):
        status, reason = 'FAIL', 'Declared and observed AOA document identity conflict.'
    elif any(d.supplied != s.Truth.YES or d.identified != s.Truth.YES or
             d.completeness != s.Completeness.COMPLETE for d in aoa_docs):
        status, reason = 'REVIEW', 'AOA identity, supply, OCR/page coverage, or completeness is unresolved.'
    else:
        status, reason = 'PASS', 'AOA identity and document coverage are supported.'
    conflicts = case.evidence.conflicts
    return [
        finding('AOA-FORM-001', status, 'Document identity and provenance', reason,
                {'document_ids': [d.document_id for d in aoa_docs]}),
        finding('AOA-STRUCT-001', 'REVIEW' if conflicts else 'PASS', 'Independent evidence conflicts',
                'Conflicting or OCR-dependent evidence requires review.' if conflicts else 'No unresolved independent evidence conflict is recorded.',
                {'conflict_fields': [c.field_path for c in conflicts]}),
    ]
