"""Provider-independent local hybrid retrieval."""

from __future__ import annotations

from dataclasses import replace
import re

from core.compliance_domains import ComplianceDomain
from legal_rag.citations import citation_from_chunk
from legal_rag.corpus import LegalCorpus
from legal_rag.models import (
    RetrievalQuery, RetrievalResult, RetrievalStatus, SourceAuthorityClass,
)
from legal_rag.ranking import rank_chunks, tokens


class LegalRetriever:
    def __init__(self, corpus: LegalCorpus, embedding_provider=None):
        self.corpus = corpus
        self.embedding_provider = embedding_provider

    def retrieve(self, query: RetrievalQuery) -> RetrievalResult:
        try:
            domain = ComplianceDomain.parse(query.domain)
        except ValueError as exc:
            return RetrievalResult(query, RetrievalStatus.INSUFFICIENT_LEGAL_SOURCE, message=str(exc))
        if domain is not ComplianceDomain.MCA:
            return RetrievalResult(query, RetrievalStatus.INSUFFICIENT_LEGAL_SOURCE,
                                   message=f"No authoritative legal corpus is implemented for {domain.value}")
        if not isinstance(query.text, str) or not query.text.strip() or not 1 <= query.top_k <= 20:
            return RetrievalResult(query, RetrievalStatus.INSUFFICIENT_LEGAL_SOURCE,
                                   message="A non-empty legal query and top_k between 1 and 20 are required")

        rule_sources = self.corpus.rule_sources.get(query.rule_id or "", ())
        explicit = tuple(dict.fromkeys(
            self.corpus.source_aliases.get(item, item) for item in query.source_ids + rule_sources))
        candidates = tuple(chunk for chunk in self.corpus.chunks
                           if (not query.authoritative_only or
                               chunk.authority_class is SourceAuthorityClass.AUTHORITATIVE))
        if explicit:
            linked = tuple(chunk for chunk in candidates if chunk.source_id in explicit)
            if linked:
                candidates = linked
        if len(tokens(query.text)) < 2 and not explicit and not query.rule_id:
            return RetrievalResult(query, RetrievalStatus.LEGAL_SOURCE_REVIEW_REQUIRED,
                                   message="The legal query is too ambiguous for safe source selection")
        if not explicit:
            generic = {"law", "legal", "rule", "rules", "source", "statutory", "basis", "provision",
                       "current", "latest", "version", "amendment", "effective"}
            distinctive = set(tokens(query.text)) - generic
            searchable = " ".join(
                f"{chunk.title} {chunk.section_or_rule or ''} {chunk.exact_text}" for chunk in candidates).lower()
            matched = sum(token in searchable for token in distinctive)
            required_matches = min(2, len(distinctive))
            if distinctive and matched < required_matches:
                return RetrievalResult(query, RetrievalStatus.INSUFFICIENT_LEGAL_SOURCE,
                                       message="No authoritative repository source supports this query")

        ranked = rank_chunks(candidates, query, source_ids=explicit)[:query.top_k]
        if not ranked:
            return RetrievalResult(query, RetrievalStatus.INSUFFICIENT_LEGAL_SOURCE,
                                   message="No authoritative repository source supports this query")

        conflicts = self._version_conflicts(ranked, query.text)
        status = (RetrievalStatus.LEGAL_SOURCE_REVIEW_REQUIRED if conflicts
                  else RetrievalStatus.GROUNDED)
        requested_alias = next((item for item in query.source_ids
                                if item in self.corpus.source_aliases), None)
        citations = []
        for item in ranked:
            citation = citation_from_chunk(item.chunk)
            if requested_alias and self.corpus.source_aliases[requested_alias] == item.chunk.source_id:
                citation = replace(citation, source_id=requested_alias)
            citations.append(citation)
        message = ("Conflicting or overlapping source versions require legal review"
                   if conflicts else "Authoritative repository sources retrieved")
        return RetrievalResult(query, status, ranked, tuple(citations), message, conflicts)

    @staticmethod
    def _version_conflicts(ranked, text):
        if not re.search(r"\b(current|latest|version|threshold|amendment|effective)\b", text, re.I):
            return ()
        dated = {}
        for item in ranked:
            chunk = item.chunk
            if chunk.effective_from:
                dated.setdefault(chunk.source_id, chunk.effective_from)
        if len(set(dated.values())) <= 1:
            return ()
        return tuple(f"{source_id} effective from {date}" for source_id, date in sorted(dated.items()))
