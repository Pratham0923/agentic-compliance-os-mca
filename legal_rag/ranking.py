"""Deterministic BM25-style and metadata-aware ranking."""

from __future__ import annotations

from collections import Counter
import math
import re

from legal_rag.models import LegalChunk, RetrievalQuery, ScoredChunk


_TOKEN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)?", re.I)
_STOP = {"a", "an", "and", "are", "as", "at", "be", "for", "from", "in", "is", "it",
         "of", "on", "or", "that", "the", "this", "to", "what", "which", "why", "with"}

_MODULE_TERMS = {
    "AOC4": "financial statements registrar filing aoc-4 section 137 thirty days board report",
    "MGT7": "annual return mgt-7 mgt-7a small company section 92 rule 11 sixty days",
    "ADT1": "auditor appointment adt-1 section 139 rule 4 fifteen days",
    "AGM": "annual general meeting section 96 notice quorum meeting",
    "MOA": "memorandum section 4 schedule I incorporation clauses",
    "AOA": "articles section 5 schedule I tables entrenchment alteration",
}


def tokens(text: str) -> tuple[str, ...]:
    return tuple(token.lower() for token in _TOKEN.findall(text) if token.lower() not in _STOP)


def rank_chunks(chunks: tuple[LegalChunk, ...], query: RetrievalQuery,
                *, source_ids: tuple[str, ...] = ()) -> tuple[ScoredChunk, ...]:
    if not chunks:
        return ()
    module = (query.compliance_id or "").upper().replace("-", "").split(".")[-1]
    query_text = query.text + " " + _MODULE_TERMS.get(module, "")
    query_tokens = tokens(query_text)
    documents = [tokens(" ".join((chunk.title, chunk.section_or_rule or "", chunk.exact_text)))
                 for chunk in chunks]
    frequencies = [Counter(document) for document in documents]
    avg_length = sum(map(len, documents)) / max(len(documents), 1)
    doc_frequency = Counter(token for token in set(query_tokens)
                            for document in documents if token in document)
    requested_sources = set(source_ids)
    ranked = []
    for chunk, document, frequency in zip(chunks, documents, frequencies):
        score, signals = 0.0, []
        for token in query_tokens:
            count = frequency[token]
            if not count:
                continue
            inverse = math.log(1 + (len(documents) - doc_frequency[token] + 0.5) /
                               (doc_frequency[token] + 0.5))
            denominator = count + 1.5 * (1 - 0.75 + 0.75 * len(document) / max(avg_length, 1))
            score += inverse * count * 2.5 / denominator
        if chunk.source_id in requested_sources:
            score += 100.0
            signals.append("EXACT_SOURCE_ID")
        if module and module in chunk.modules:
            score += 4.0
            signals.append("MODULE_METADATA")
        if query.rule_id and chunk.source_id in requested_sources:
            score += 75.0
            signals.append("RULE_SOURCE_LINK")
        if score > 0:
            ranked.append(ScoredChunk(chunk, round(score, 6), tuple(signals)))
    return tuple(sorted(ranked, key=lambda item: (-item.score, item.chunk.chunk_id)))
