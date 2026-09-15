"""Honest retrieval benchmark runner."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

from legal_rag.models import RetrievalQuery, RetrievalStatus
from legal_rag.service import LegalRAGService, get_default_legal_rag_service


@dataclass(frozen=True)
class BenchmarkMetrics:
    questions: int
    answerable_questions: int
    top1_hits: int
    topk_hits: int
    correct_citation_questions: int
    no_answer_questions: int
    correct_no_answers: int

    @property
    def top1_source_hit_rate(self):
        return self.top1_hits / self.answerable_questions if self.answerable_questions else 0.0

    @property
    def topk_source_hit_rate(self):
        return self.topk_hits / self.answerable_questions if self.answerable_questions else 0.0

    @property
    def citation_correctness_rate(self):
        return self.correct_citation_questions / self.answerable_questions if self.answerable_questions else 0.0

    @property
    def no_answer_correctness_rate(self):
        return self.correct_no_answers / self.no_answer_questions if self.no_answer_questions else 0.0


def load_benchmark(path: str | Path | None = None):
    path = Path(path) if path else Path(__file__).with_name("benchmark.json")
    return json.loads(path.read_text(encoding="utf-8"))


def evaluate(service: LegalRAGService | None = None, rows=None) -> BenchmarkMetrics:
    service = service or get_default_legal_rag_service()
    rows = rows or load_benchmark()
    answerable = top1 = topk = citations_ok = no_answers = correct_no_answers = 0
    for row in rows:
        query = RetrievalQuery(row["question"], domain=row.get("domain", "MCA"),
                               compliance_id=row.get("module"), rule_id=row.get("rule_id"), top_k=5)
        result = service.search(query)
        expected_status = row.get("expected_status")
        if expected_status:
            no_answers += 1
            correct_no_answers += int(result.status.value == expected_status and not result.citations)
            continue
        answerable += 1
        expected = set(row["expected_source_ids"])
        retrieved_aliases = [set(item.chunk.source_aliases) | {item.chunk.source_id} for item in result.chunks]
        top1 += int(bool(retrieved_aliases and expected & retrieved_aliases[0]))
        topk += int(any(expected & aliases for aliases in retrieved_aliases))
        valid = bool(result.citations) and all(
            service.corpus.source(citation.source_id) is not None and citation.quoted_passage
            and citation.authority_class.value == "AUTHORITATIVE" for citation in result.citations)
        citations_ok += int(valid)
    return BenchmarkMetrics(len(rows), answerable, top1, topk, citations_ok,
                            no_answers, correct_no_answers)
