"""Grounded legal explanation service; never modifies compliance state."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Mapping

from legal_rag.corpus import LegalCorpus, build_default_corpus
from legal_rag.models import GroundedExplanation, RetrievalQuery, RetrievalStatus
from legal_rag.retrieval import LegalRetriever
from llm.base import LLMProvider, LLMProviderError
from llm.models import LLMMessage


class LegalRAGService:
    def __init__(self, corpus: LegalCorpus, *, embedding_provider=None):
        self.corpus = corpus
        self.retriever = LegalRetriever(corpus, embedding_provider)

    def search(self, query: RetrievalQuery):
        return self.retriever.retrieve(query)

    def get_rule_source(self, rule_id: str, *, compliance_id: str | None = None, top_k: int = 5):
        return self.search(RetrievalQuery(
            f"Legal source for deterministic rule {rule_id}", compliance_id=compliance_id,
            rule_id=rule_id, top_k=top_k))

    @staticmethod
    def _source_ids(value: Any) -> tuple[str, ...]:
        values = []
        for container in (getattr(value, "source", None), getattr(value, "evidence", None)):
            if not isinstance(container, Mapping):
                continue
            for key in ("source_id", "legal_source_id"):
                if container.get(key):
                    values.append(str(container[key]))
            for key in ("source_ids", "legal_source_ids"):
                if isinstance(container.get(key), (list, tuple, set)):
                    values.extend(map(str, container[key]))
        return tuple(dict.fromkeys(values))

    def explain_finding(self, finding, *, compliance_id: str | None = None,
                        provider: LLMProvider | None = None, top_k: int = 3):
        rule_id = getattr(finding, "rule_id", None)
        message = getattr(finding, "message", str(finding))
        query = RetrievalQuery(message, compliance_id=compliance_id or getattr(finding, "compliance", None),
                               rule_id=rule_id, source_ids=self._source_ids(finding), top_k=top_k)
        return self.explain(query, provider=provider,
                            finding_context=f"Deterministic finding {rule_id}: {message}")

    def explain(self, query: RetrievalQuery, *, provider: LLMProvider | None = None,
                finding_context: str | None = None) -> GroundedExplanation:
        result = self.search(query)
        if result.status is RetrievalStatus.INSUFFICIENT_LEGAL_SOURCE:
            return GroundedExplanation(result.status, "INSUFFICIENT_LEGAL_SOURCE", (), result)
        if result.status is RetrievalStatus.LEGAL_SOURCE_REVIEW_REQUIRED:
            detail = "; ".join(result.version_conflicts) or result.message
            return GroundedExplanation(result.status, f"LEGAL_SOURCE_REVIEW_REQUIRED: {detail}",
                                       result.citations, result)
        context = finding_context or f"Question: {query.text}"
        citation = result.citations[0]
        template = (f"{context}\n\nGrounded basis: {citation.source_title}, "
                    f"{citation.section_or_rule or citation.location}: {citation.quoted_passage}")
        if provider is None:
            return GroundedExplanation(result.status, template, result.citations, result)
        passages = "\n\n".join(
            f"SOURCE {index}: {item.source_title}; {item.section_or_rule}; {item.quoted_passage}"
            for index, item in enumerate(result.citations, 1))
        messages = (
            LLMMessage("system", "Summarize only the supplied official passages. Do not add legal provisions, "
                       "citations, conclusions, or remedies. The deterministic finding remains unchanged."),
            LLMMessage("user", f"{context}\n\nRetrieved official passages:\n{passages}"),
        )
        try:
            response = provider.generate(messages)
            if response.tool_calls or not response.content.strip():
                raise LLMProviderError("Provider did not return a grounded text explanation")
            return GroundedExplanation(result.status, response.content.strip(), result.citations,
                                       result, "OPTIONAL_LLM")
        except Exception:
            return GroundedExplanation(result.status, template, result.citations, result,
                                       "DETERMINISTIC_TEMPLATE_FALLBACK")


@lru_cache(maxsize=1)
def get_default_legal_rag_service() -> LegalRAGService:
    return LegalRAGService(build_default_corpus(Path(__file__).resolve().parents[1]))
