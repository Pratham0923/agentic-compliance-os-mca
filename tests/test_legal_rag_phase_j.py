from __future__ import annotations

from dataclasses import replace
import json

import pytest

from legal_rag.corpus import CorpusBuilder, LegalCorpus, MalformedManifestError
from legal_rag.evaluation import evaluate, load_benchmark
from legal_rag.models import (
    LegalChunk, LegalSource, RetrievalQuery, RetrievalStatus, SourceAuthorityClass,
)
from legal_rag.service import LegalRAGService, get_default_legal_rag_service
from llm.base import LLMProviderError
from llm.mock_provider import MockProvider
from llm.models import LLMResponse, ToolCall

def _manifest(tmp_path, sources):
    path = tmp_path / "source_manifest.json"
    path.write_text(json.dumps({"compliance": "TEST", "sources": sources}), encoding="utf-8")
    return path


def _synthetic_service(*, conflicting=False):
    source = LegalSource("SRC-1", "Companies Act test source", "ACT", "Government of India",
                         SourceAuthorityClass.AUTHORITATIVE, "official.txt", source_aliases=("SRC-1",),
                         modules=("AOC4",), effective_from="2020-01-01")
    chunk = LegalChunk("CH-1", "SRC-1", source.title, "ACT", source.issuing_authority,
                       source.authority_class, "Section 137 requires filing within thirty days.",
                       "Section 137", 95, "page 95", "official.txt", effective_from="2020-01-01",
                       modules=("AOC4",), source_aliases=("SRC-1",))
    sources, chunks = [source], [chunk]
    if conflicting:
        source2 = replace(source, source_id="SRC-2", source_aliases=("SRC-2",),
                          title="Companies Act amendment test source", effective_from="2025-01-01")
        chunk2 = replace(chunk, chunk_id="CH-2", source_id="SRC-2", title=source2.title,
                         source_aliases=("SRC-2",), effective_from="2025-01-01")
        sources.append(source2); chunks.append(chunk2)
    corpus = LegalCorpus(tuple(sources), tuple(chunks),
                         {item.source_id: item.source_id for item in sources},
                         {"IDENTITY-CIN": ("SRC-1",), "AOC4-DATE-AGM-001": ("SRC-1",)})
    return LegalRAGService(corpus)


def test_manifest_ingestion_deduplicates_sources_and_preserves_metadata(tmp_path):
    source_file = tmp_path / "official.txt"
    source_file.write_text("Section 137\nA copy shall be filed within thirty days.", encoding="utf-8")
    rows = [
        {"source_id": "ONE", "title": "Companies Act, Section 137", "authority": "Government of India",
         "local_file": "official.txt", "sha256": "same", "status": "CURRENT",
         "effective_from": "2020-01-01", "locators": {"section 137": [95]}},
        {"source_id": "TWO", "title": "Companies Act, Section 137 duplicate", "authority": "India Code",
         "local_file": "official.txt", "sha256": "same", "status": "CURRENT"},
    ]
    builder = CorpusBuilder(tmp_path)
    builder.ingest_manifest(_manifest(tmp_path, rows), module="AOC4")
    corpus = builder.build({"RULE-1": ("TWO",)})
    assert len(corpus.sources) == 1
    assert corpus.source("ONE") is corpus.source("TWO")
    assert corpus.sources[0].effective_from == "2020-01-01"
    assert corpus.chunks[0].section_or_rule == "Section 137"
    assert corpus.chunks[0].location.endswith("chunk 1")
    assert corpus.rule_sources["RULE-1"] == (corpus.sources[0].source_id,)


def test_missing_source_file_is_recorded_without_fabricated_chunk(tmp_path):
    builder = CorpusBuilder(tmp_path)
    builder.ingest_manifest(_manifest(tmp_path, [{
        "source_id": "MISSING", "title": "Official missing file", "authority": "Government of India",
        "local_file": "absent.pdf", "status": "CURRENT"}]))
    corpus = builder.build()
    assert not corpus.chunks
    assert corpus.issues[0].code == "MISSING_SOURCE_FILE"


def test_malformed_manifest_is_rejected(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{not-json", encoding="utf-8")
    with pytest.raises(MalformedManifestError, match="Malformed"):
        CorpusBuilder(tmp_path).ingest_manifest(path)
    empty = tmp_path / "empty.json"
    empty.write_text("{}", encoding="utf-8")
    with pytest.raises(MalformedManifestError, match="sources array"):
        CorpusBuilder(tmp_path).ingest_manifest(empty)


def test_repository_corpus_ingests_manifests_and_preserves_page_locations():
    corpus = get_default_legal_rag_service().corpus
    assert len(corpus.sources) >= 50 and len(corpus.chunks) >= 300
    assert len(corpus.source_aliases) > len(corpus.sources)
    chunk = next(item for item in corpus.chunks
                 if item.section_or_rule and "Section 137" in item.section_or_rule and item.page == 95)
    assert chunk.location.startswith("PDF page 95") and "within thirty days" in chunk.exact_text.lower()


def test_exact_source_and_rule_id_are_strong_retrieval_signals():
    service = get_default_legal_rag_service()
    exact = service.search(RetrievalQuery("filing", source_ids=("CA2013-S137",), top_k=2))
    rule = service.get_rule_source("AOC4-DATE-AGM-001", compliance_id="AOC4", top_k=2)
    assert exact.status is RetrievalStatus.GROUNDED
    assert exact.citations[0].source_id == "CA2013-S137"
    assert "EXACT_SOURCE_ID" in exact.chunks[0].signals
    assert rule.status is RetrievalStatus.GROUNDED
    assert "RULE_SOURCE_LINK" in rule.chunks[0].signals


@pytest.mark.parametrize("module, question, expected", [
    ("AOC4", "What is the filing deadline for AOC-4 after the annual general meeting?", "CA2013-S137"),
    ("MGT7", "Why is a small company routed to MGT-7A?", "SRC-2021-159"),
    ("ADT1", "What legal source governs appointment of an auditor and filing ADT-1?", "ADT-S01"),
    ("AGM", "When must an annual general meeting be held?", "AGM-S01"),
    ("MOA", "Which Companies Act provisions describe clauses of a memorandum?", "MOA-S01"),
    ("AOA", "Which Companies Act provisions govern articles and Schedule I tables?", "AOA-S01"),
])
def test_general_module_queries_retrieve_authoritative_sources(module, question, expected):
    result = get_default_legal_rag_service().search(
        RetrievalQuery(question, compliance_id=module, top_k=5))
    assert result.status is RetrievalStatus.GROUNDED
    assert any(expected in item.chunk.source_aliases for item in result.chunks)
    assert all(item.authority_class is SourceAuthorityClass.AUTHORITATIVE for item in result.citations)


def test_ambiguous_no_source_and_future_domain_fail_safely():
    service = get_default_legal_rag_service()
    ambiguous = service.search(RetrievalQuery("deadline"))
    absent = service.search(RetrievalQuery("quasar xenobiology ordinance 9999"))
    future = service.search(RetrievalQuery("EPFO ECR contribution", domain="EPFO"))
    assert ambiguous.status is RetrievalStatus.LEGAL_SOURCE_REVIEW_REQUIRED
    assert absent.status is future.status is RetrievalStatus.INSUFFICIENT_LEGAL_SOURCE
    assert not absent.citations and not future.citations


def test_conflicting_versions_surface_review_instead_of_silent_selection():
    result = _synthetic_service(conflicting=True).search(
        RetrievalQuery("What is the current filing version?", compliance_id="AOC4"))
    assert result.status is RetrievalStatus.LEGAL_SOURCE_REVIEW_REQUIRED
    assert len(result.version_conflicts) == 2


def test_grounded_citations_are_real_stable_and_never_invent_sections():
    service = _synthetic_service()
    query = RetrievalQuery("Why must filing occur within thirty days?", compliance_id="AOC4")
    one, two = service.explain(query), service.explain(query)
    assert one == two and one.status is RetrievalStatus.GROUNDED
    assert one.citations[0].source_id in service.corpus.source_aliases
    assert one.citations[0].section_or_rule == "Section 137"
    assert one.citations[0].quoted_passage in service.corpus.chunks[0].exact_text
    failed = service.explain(RetrievalQuery("unknown galactic provision"))
    assert failed.explanation == "INSUFFICIENT_LEGAL_SOURCE" and not failed.citations


def test_optional_llm_only_summarizes_retrieval_and_preserves_citations():
    service = _synthetic_service()
    query = RetrievalQuery("filing within thirty days", compliance_id="AOC4")
    explained = service.explain(query, provider=MockProvider([LLMResponse("Grounded summary only.")]))
    assert explained.mode == "OPTIONAL_LLM" and explained.citations[0].source_id == "SRC-1"
    fallback = service.explain(query, provider=MockProvider([LLMProviderError("offline")]))
    assert fallback.mode == "DETERMINISTIC_TEMPLATE_FALLBACK"
    assert fallback.deterministic_result_unchanged


def test_benchmark_has_three_questions_per_module_and_reports_real_metrics():
    rows = load_benchmark()
    for module in ("AOC4", "MGT7", "ADT1", "AGM", "MOA", "AOA"):
        assert sum(row.get("module") == module for row in rows) >= 3
    metrics = evaluate(get_default_legal_rag_service(), rows)
    assert metrics.questions == len(rows) == 20
    assert 0 <= metrics.top1_source_hit_rate <= 1
    assert 0 <= metrics.topk_source_hit_rate <= 1
    assert metrics.no_answer_correctness_rate == 1


def test_conversation_moves_from_deterministic_finding_to_grounded_basis():
    from tests.test_conversational_phase_i import _agent, _call
    agent, session, provider = _agent([
        _call("assess_compliance", {"requested_compliances": ["AOC4"]}),
        LLMResponse("The deterministic result is NOT_READY_FOR_FILING because of the CIN finding."),
        LLMResponse(tool_calls=(ToolCall("legal", "get_legal_basis", {}),), finish_reason="TOOL_CALL"),
        LLMResponse("The retrieved official passage grounds the explanation."),
    ], "NOT_READY_FOR_FILING")
    agent.legal_service = _synthetic_service()
    first = agent.chat("Why is this NOT_READY?", session)
    second = agent.chat("What is the legal basis?", session)
    assert first.tool_calls == ("assess_compliance",)
    assert second.tool_calls == ("get_legal_basis",)
    tool_payload = json.loads(provider.requests[-1][-1].content)
    assert tool_payload["data"]["status"] == "GROUNDED"
    assert tool_payload["data"]["citations"][0]["source_id"] == "SRC-1"
    assert agent.assessments.get(second.assessment_id).assessment.overall_readiness == "NOT_READY_FOR_FILING"
