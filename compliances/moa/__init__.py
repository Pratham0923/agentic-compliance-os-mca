"""MOA Phase 3/4 bounded assessment and evidence utilities."""

from .applicability import assess_applicability, required_clause_matrix
from .structure import assess_structure, capital_arithmetic, capital_total
from .alterations import classify_alteration
from .document_intake import intake_document, identify_document
from .evidence_extraction import extract_evidence, merge_evidence

__all__ = ['assess_applicability', 'required_clause_matrix', 'assess_structure',
           'capital_arithmetic', 'capital_total', 'classify_alteration',
           'intake_document', 'identify_document', 'extract_evidence', 'merge_evidence']
