"""Source-grounded legal retrieval for explanation only."""

from legal_rag.models import (
    GroundedExplanation, LegalCitation, LegalChunk, LegalSource,
    RetrievalQuery, RetrievalResult, RetrievalStatus, SourceAuthorityClass,
)
from legal_rag.service import LegalRAGService, get_default_legal_rag_service

__all__ = [
    "GroundedExplanation", "LegalCitation", "LegalChunk", "LegalSource",
    "RetrievalQuery", "RetrievalResult", "RetrievalStatus", "SourceAuthorityClass",
    "LegalRAGService", "get_default_legal_rag_service",
]
