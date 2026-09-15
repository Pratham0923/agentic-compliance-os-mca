"""Citation creation from retrieved metadata only."""

from __future__ import annotations

from legal_rag.models import LegalCitation, LegalChunk


def citation_from_chunk(chunk: LegalChunk, *, quote_chars: int = 700) -> LegalCitation:
    passage = chunk.exact_text.strip()
    if len(passage) > quote_chars:
        passage = passage[:quote_chars].rsplit(" ", 1)[0].rstrip() + "…"
    return LegalCitation(
        chunk.source_id, chunk.title, chunk.issuing_authority, chunk.authority_class,
        chunk.section_or_rule, chunk.page, chunk.location, passage, chunk.source_path,
        chunk.source_date, chunk.effective_from, chunk.effective_to,
    )
