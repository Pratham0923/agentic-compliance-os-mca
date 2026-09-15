from pathlib import Path

import pymupdf

from document_ai import (
    BoundingBox,
    EvidenceGraph,
    ExtractionObservation,
    PageClassification,
    PageExtraction,
    Provenance,
    ReconciliationState,
    TableCompleteness,
    TextLine,
    assess_quality,
    extract_tables,
    normalize_value,
    reconcile_observations,
    resolve_entity,
)
from document_ai.adapters import adapt_document
from document_ai.evidence import EntityResolutionStatus, EvidenceDocument
from document_ai.models import DocumentExtractionResult, DocumentMetadata


def _table_page(number, rows):
    lines = tuple(
        TextLine(text=row, bounding_box=BoundingBox(10, 20 + i * 20, 290, 35 + i * 20))
        for i, row in enumerate(rows)
    )
    return PageExtraction(
        number, 300, 400, "\n".join(rows), (), PageClassification.NATIVE_TEXT,
        lines=lines, native_text="\n".join(rows)
    )


def _observation(field, value, confidence=.9, page=1, method="PYMUPDF_NATIVE"):
    provenance = Provenance("digest", page, BoundingBox(1, 2, 3, 4), 0, method)
    return ExtractionObservation(
        field, value, "source.pdf", confidence, provenance, str(value),
        extraction_method=method,
    )


def test_basic_and_partial_tables_preserve_cells_and_completeness():
    complete = extract_tables((_table_page(1, ("Name  Shares", "Alice  100", "Bob  200")),))
    partial = extract_tables((_table_page(1, ("Name  Shares", "Alice  100", "Bob")),))

    assert complete[0].completeness == TableCompleteness.COMPLETE
    assert [cell.raw_text for cell in complete[0].rows[0].cells] == ["Alice", "100"]
    assert partial[0].completeness == TableCompleteness.PARTIAL
    assert len(partial[0].rows[1].cells) == 1


def test_multi_page_tables_drop_repeated_headers_and_keep_page_provenance():
    pages = (
        _table_page(1, ("Name | Shares", "Alice | 100")),
        _table_page(2, ("Name | Shares", "Bob | 200")),
    )

    tables = extract_tables(pages)

    assert len(tables) == 1
    assert tables[0].pages == (1, 2)
    assert len(tables[0].rows) == 2
    assert tables[0].rows[1].cells[0].provenance.page_number == 2


def test_normalization_preserves_raw_value_and_reports_ambiguity():
    date = normalize_value("30/09/2026", "date")
    year = normalize_value("2025-26", "financial_year")
    name = normalize_value("ABC Pvt. Ltd.", "company_name")
    ambiguous = normalize_value("09/30/2026", "date")

    assert date.raw_value == "30/09/2026"
    assert date.normalized_value == "2026-09-30"
    assert year.normalized_value == "2025-2026"
    assert name.normalized_value == "ABC LTD"
    assert ambiguous.raw_value == "09/30/2026"
    assert ambiguous.warnings


def test_identifier_and_numeric_normalization_is_conservative():
    assert normalize_value("u12345-ka2020-ptc123456", "cin").normalized_value == "U12345KA2020PTC123456"
    assert normalize_value(" din 1234 ", "din").normalized_value == "DIN1234"
    assert normalize_value("₹ 1,20,000", "money").normalized_value == "120000"
    assert normalize_value("12.5 %", "percentage").normalized_value == "12.5"


def test_entity_resolution_prefers_identifiers_and_does_not_merge_similar_names():
    assert resolve_entity("U12345KA2020PTC123456", "u12345-ka2020-ptc123456", "cin").status == EntityResolutionStatus.MATCH
    assert resolve_entity("U12345KA2020PTC123456", "U54321MH2021PLC654321", "cin").status == EntityResolutionStatus.CONFLICT
    assert resolve_entity("ABC Private Limited", "ABC Pvt. Ltd.", "company_name").status == EntityResolutionStatus.MATCH
    assert resolve_entity("ABC Limited", "ABC Technologies Limited", "company_name").status == EntityResolutionStatus.UNRESOLVED


def test_reconciliation_preserves_consistency_resolution_and_conflict_details():
    consistent = reconcile_observations((_observation("agm_date", "2026-09-25"), _observation("agm_date", "25/09/2026")))
    resolved = reconcile_observations((_observation("filing_date", "2026-10-20", .95), _observation("filing_date", "2026-10-21", .5)))
    conflict = reconcile_observations((_observation("meeting_date", "2026-09-24", .8), _observation("meeting_date", "2026-09-25", .8)))

    assert consistent[0].state == ReconciliationState.CONSISTENT
    assert resolved[0].state == ReconciliationState.RESOLVED
    assert resolved[0].selected_value == "2026-10-20"
    assert len(resolved[0].competing_observations) == 1
    assert conflict[0].state == ReconciliationState.CONFLICT
    assert len(conflict[0].competing_observations) == 2


def test_evidence_graph_keeps_documents_and_observations_queryable():
    observation = _observation("cin", "U12345KA2020PTC123456")
    graph = EvidenceGraph().add_document(EvidenceDocument("doc-1", "source.pdf", "filed_form")).add_observation(observation)

    assert graph.documents[0].document_id == "doc-1"
    assert graph.for_field("cin") == (observation,)
    assert graph.for_field("missing") == ()


def test_quality_summary_is_metadata_not_readiness():
    result = DocumentExtractionResult(
        metadata=DocumentMetadata(file_name="source.pdf"),
        page_count=1,
        pages=(_table_page(1, ("Name  Shares", "Alice  100")),),
        classification=None,
        generic_fields=(_observation("cin", "U12345KA2020PTC123456", .9),),
    )
    quality = assess_quality(result, tables=extract_tables(result.pages), reconciliations=())

    assert quality.native_text_quality == "HIGH"
    assert quality.field_coverage > 0
    assert quality.table_quality == "HIGH"
    assert quality.overall_extraction_quality in {"HIGH", "MEDIUM", "LOW"}


def test_shared_adapter_exposes_legacy_pages_without_losing_rich_result(tmp_path):
    path = Path(tmp_path) / "adapter.pdf"
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((40, 70), "CIN: U12345KA2020PTC123456", fontsize=12)
    document.save(path)
    document.close()

    adapted = adapt_document(path, "document-1")

    assert adapted.document_id == "document-1"
    assert adapted.pages[0]["page_number"] == 1
    assert adapted.pages[0]["text"]
    assert adapted.extraction.generic_fields
    assert adapted.extraction.metadata.sha256
