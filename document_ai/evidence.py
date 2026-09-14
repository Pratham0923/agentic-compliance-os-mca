"""Phase D evidence intelligence: tables, normalization, entities and conflicts."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import re
from typing import Any, Iterable

from .models import (
    BoundingBox,
    EvidenceCandidate,
    ExtractionObservation,
    PageExtraction,
    Provenance,
)


class TableCompleteness(str, Enum):
    COMPLETE = "COMPLETE"
    PARTIAL = "PARTIAL"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class TableCell:
    raw_text: str
    row_index: int
    column_index: int
    bounding_box: BoundingBox | None = None
    confidence: float | None = None
    provenance: Provenance | None = None


@dataclass(frozen=True)
class TableRow:
    cells: tuple[TableCell, ...]
    row_index: int


@dataclass(frozen=True)
class Table:
    pages: tuple[int, ...]
    bounding_box: BoundingBox | None
    headers: tuple[TableCell, ...]
    rows: tuple[TableRow, ...]
    extraction_method: str
    confidence: float | None
    completeness: TableCompleteness


def _split_row(text: str) -> list[str]:
    if "|" in text:
        return [part.strip() for part in text.strip().strip("|").split("|")]
    return [part.strip() for part in re.split(r"\s{2,}|\t+", text.strip()) if part.strip()]


def _line_provenance(page: PageExtraction, text: str, index: int) -> tuple[BoundingBox | None, Provenance | None]:
    for line in page.lines:
        if line.text.strip() == text.strip():
            block = next((b for b in page.text_blocks if any(l == line for l in b.lines)), None)
            return line.bounding_box, block.provenance if block else Provenance(None, page.page_number, line.bounding_box)
    box = BoundingBox(0, 0, page.width, page.height)
    return box, Provenance(None, page.page_number, box, index)


def extract_tables(pages: Iterable[PageExtraction]) -> tuple[Table, ...]:
    """Extract obvious delimited/aligned rows without interpreting their meaning."""
    tables: list[Table] = []
    pending: list[tuple[PageExtraction, list[str], list[str]]] = []
    for page in pages:
        candidates = []
        lines = page.lines or ()
        if not lines and page.raw_text:
            lines = tuple()
        source_lines = [(line.text, line.bounding_box) for line in lines]
        if not source_lines:
            source_lines = [(line, BoundingBox(0, 0, page.width, page.height)) for line in page.raw_text.splitlines()]
        for text, _ in source_lines:
            parts = _split_row(text)
            if len(parts) >= 2:
                candidates.append((text, parts))
        if len(candidates) < 1:
            continue
        header_text, headers = candidates[0]
        row_items = []
        header_seen = False
        for text, _ in source_lines:
            parts = _split_row(text)
            if not header_seen:
                if text == header_text:
                    header_seen = True
                continue
            if text.strip():
                row_items.append((text, parts))
        if not row_items:
            continue
        table_boxes = []
        header_cells = []
        for col, value in enumerate(headers):
            box, provenance = _line_provenance(page, header_text, 0)
            header_cells.append(TableCell(value, 0, col, box, None, provenance))
            if box:
                table_boxes.append(box)
        rows = []
        partial = False
        for row_index, (row_text, values) in enumerate(row_items, 1):
            if values == headers:
                continue
            if len(values) != len(headers):
                partial = True
            box, provenance = _line_provenance(page, row_text, row_index)
            cells = tuple(
                TableCell(
                    value,
                    row_index,
                    col,
                    box,
                    None,
                    provenance,
                )
                for col, value in enumerate(values)
            )
            rows.append(TableRow(cells, row_index))
            if box:
                table_boxes.append(box)
        if not rows:
            continue
        min_x = min(box.x0 for box in table_boxes)
        min_y = min(box.y0 for box in table_boxes)
        max_x = max(box.x1 for box in table_boxes)
        max_y = max(box.y1 for box in table_boxes)
        method = "OCR_TABLE_HEURISTIC" if any(
            cell.provenance and cell.provenance.extraction_method.upper().startswith("OCR")
            for row in rows for cell in row.cells
        ) else "NATIVE_TABLE_HEURISTIC"
        table = Table(
            pages=(page.page_number,),
            bounding_box=BoundingBox(min_x, min_y, max_x, max_y),
            headers=tuple(header_cells),
            rows=tuple(rows),
            extraction_method=method,
            confidence=None,
            completeness=TableCompleteness.PARTIAL if partial else TableCompleteness.COMPLETE,
        )
        if tables and tables[-1].headers and tuple(c.raw_text for c in tables[-1].headers) == tuple(headers):
            previous = tables.pop()
            tables.append(
                Table(
                    pages=previous.pages + table.pages,
                    bounding_box=previous.bounding_box,
                    headers=previous.headers,
                    rows=previous.rows + table.rows,
                    extraction_method=previous.extraction_method,
                    confidence=previous.confidence,
                    completeness=(
                        TableCompleteness.PARTIAL
                        if previous.completeness == TableCompleteness.PARTIAL or table.completeness == TableCompleteness.PARTIAL
                        else TableCompleteness.COMPLETE
                    ),
                )
            )
        else:
            tables.append(table)
    return tuple(tables)


@dataclass(frozen=True)
class NormalizationResult:
    raw_value: Any
    normalized_value: Any
    normalization_method: str
    warnings: tuple[str, ...] = ()
    provenance: Provenance | None = None
    confidence: float | None = None


def _date(value: str) -> tuple[str, tuple[str, ...]]:
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d %B %Y", "%d %b %Y"):
        try:
            return datetime.strptime(value.strip(), fmt).date().isoformat(), ()
        except ValueError:
            pass
    return value, ("AMBIGUOUS_OR_UNSUPPORTED_DATE",)


def normalize_value(value: Any, kind: str, *, provenance: Provenance | None = None, confidence: float | None = None) -> NormalizationResult:
    raw = value
    text = str(value).strip()
    warnings: tuple[str, ...] = ()
    if kind == "date":
        normalized, warnings = _date(text)
        method = "ISO_DATE" if not warnings else "DATE_PRESERVED_RAW"
    elif kind in {"cin", "pan", "din", "frn", "srn", "membership_number", "form_identifier"}:
        normalized = re.sub(r"[\s-]+", "", text).upper()
        method = "IDENTIFIER_CANONICAL_CASE_AND_SEPARATORS"
    elif kind in {"company_name", "person_name", "auditor_firm_name"}:
        normalized = re.sub(r"[^A-Z0-9 ]", "", text.upper())
        normalized = re.sub(r"\b(PRIVATE|PVT)\b", "", normalized)
        normalized = re.sub(r"\bLIMITED\b", "LTD", normalized)
        normalized = re.sub(r"\s+", " ", normalized).strip()
        method = "NAME_CASE_PUNCTUATION_AND_COMMON_SUFFIXES"
    elif kind in {"money", "share_quantity", "percentage"}:
        normalized = re.sub(r"[^0-9.()-]", "", text.replace(",", ""))
        method = "NUMERIC_SYMBOL_AND_GROUPING_NORMALIZATION"
    elif kind == "financial_year":
        match = re.fullmatch(r"(20\d{2})\s*(?:-|/|to)\s*(20)?(\d{2})", text, re.I)
        if match:
            start = int(match.group(1))
            end = int((match.group(2) or str(start // 100)) + match.group(3))
            normalized = f"{start:04d}-{end:04d}"
            method = "FINANCIAL_YEAR_EXPANSION"
        else:
            normalized, warnings, method = text, ("INVALID_FINANCIAL_YEAR",), "FINANCIAL_YEAR_PRESERVED_RAW"
    elif kind == "address":
        normalized = re.sub(r"\s+", " ", text).strip(" ,")
        method = "ADDRESS_WHITESPACE_NORMALIZATION"
    else:
        normalized, method = text, "IDENTITY"
    return NormalizationResult(raw, normalized, method, warnings, provenance, confidence)


class EntityResolutionStatus(str, Enum):
    MATCH = "MATCH"
    POSSIBLE_MATCH = "POSSIBLE_MATCH"
    CONFLICT = "CONFLICT"
    UNRESOLVED = "UNRESOLVED"


@dataclass(frozen=True)
class EntityResolution:
    left: Any
    right: Any
    entity_type: str
    status: EntityResolutionStatus
    reason: str
    confidence: float | None = None


_IDENTIFIER_KINDS = {"cin", "din", "pan", "frn", "srn", "membership_number"}


def resolve_entity(left: Any, right: Any, entity_type: str) -> EntityResolution:
    l = normalize_value(left, entity_type).normalized_value
    r = normalize_value(right, entity_type).normalized_value
    if entity_type in _IDENTIFIER_KINDS:
        return EntityResolution(left, right, entity_type, EntityResolutionStatus.MATCH if l == r else EntityResolutionStatus.CONFLICT,
                                "Strong identifier equality" if l == r else "Strong identifiers conflict", 1.0 if l == r else 0.0)
    if l == r:
        return EntityResolution(left, right, entity_type, EntityResolutionStatus.MATCH, "Canonical names match", .95)
    l_words, r_words = set(str(l).split()), set(str(r).split())
    similarity = len(l_words & r_words) / max(1, len(l_words | r_words))
    if similarity >= .75:
        return EntityResolution(left, right, entity_type, EntityResolutionStatus.POSSIBLE_MATCH, "Name similarity without strong identifier", .7)
    return EntityResolution(left, right, entity_type, EntityResolutionStatus.UNRESOLVED, "Insufficient evidence to merge", None)


class ReconciliationState(str, Enum):
    CONSISTENT = "CONSISTENT"
    RESOLVED = "RESOLVED"
    CONFLICT = "CONFLICT"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


@dataclass(frozen=True)
class ReconciliationResult:
    field_name: str
    state: ReconciliationState
    selected_value: Any | None
    supporting_observations: tuple[ExtractionObservation, ...]
    competing_observations: tuple[ExtractionObservation, ...]
    reason: str
    confidence: float | None


def reconcile_observations(
    observations: Iterable[ExtractionObservation],
    *,
    source_roles: dict[str, str] | None = None,
) -> tuple[ReconciliationResult, ...]:
    grouped: dict[str, list[ExtractionObservation]] = {}
    for observation in observations:
        grouped.setdefault(observation.field_name, []).append(observation)
    results = []
    for field_name, items in grouped.items():
        if not items:
            results.append(ReconciliationResult(field_name, ReconciliationState.INSUFFICIENT_EVIDENCE, None, (), (), "No observations", None))
            continue
        kind = "date" if "date" in field_name.lower() else field_name
        normalized = [normalize_value(item.value, kind).normalized_value for item in items]
        unique = list(dict.fromkeys(str(value) for value in normalized))
        if len(unique) == 1:
            return_value = items[0].value
            results.append(ReconciliationResult(field_name, ReconciliationState.CONSISTENT, return_value, tuple(items), (), "All observations normalize to the same value", items[0].confidence))
            continue
        ranked = sorted(items, key=lambda item: (item.confidence is not None, item.confidence or -1), reverse=True)
        selected = ranked[0]
        second = ranked[1]
        if selected.confidence is not None and second.confidence is not None and selected.confidence - second.confidence >= .25:
            results.append(ReconciliationResult(field_name, ReconciliationState.RESOLVED, selected.value, (selected,), tuple(ranked[1:]), "Selected materially stronger confidence; competitors retained", selected.confidence))
        else:
            results.append(ReconciliationResult(field_name, ReconciliationState.CONFLICT, None, (), tuple(items), "Competing candidates have no transparent decisive basis", None))
    return tuple(results)


@dataclass(frozen=True)
class EvidenceDocument:
    document_id: str
    file_name: str | None = None
    document_role: str | None = None


@dataclass(frozen=True)
class EvidenceEntity:
    entity_id: str
    entity_type: str
    label: str


@dataclass(frozen=True)
class EvidenceGraph:
    documents: tuple[EvidenceDocument, ...] = ()
    entities: tuple[EvidenceEntity, ...] = ()
    observations: tuple[ExtractionObservation, ...] = ()

    def add_document(self, document: EvidenceDocument) -> "EvidenceGraph":
        return EvidenceGraph(self.documents + (document,), self.entities, self.observations)

    def add_observation(self, observation: ExtractionObservation) -> "EvidenceGraph":
        return EvidenceGraph(self.documents, self.entities, self.observations + (observation,))

    def for_field(self, field_name: str) -> tuple[ExtractionObservation, ...]:
        return tuple(item for item in self.observations if item.field_name == field_name)


@dataclass(frozen=True)
class ExtractionQuality:
    native_text_quality: str
    ocr_quality: str
    classification_confidence: float | None
    field_coverage: float
    unresolved_conflicts: int
    low_confidence_count: int
    table_quality: str
    overall_extraction_quality: str


def assess_quality(result, *, tables: Iterable[Table] = (), reconciliations: Iterable[ReconciliationResult] = ()) -> ExtractionQuality:
    pages = result.pages
    native = "HIGH" if pages and all(page.native_text.strip() for page in pages if page.classification.value != "BLANK") else "LOW"
    ocr_pages = [page for page in pages if page.ocr_status.value == "COMPLETED"]
    ocr = "HIGH" if ocr_pages and all(page.text_blocks for page in ocr_pages) else ("LOW" if ocr_pages else "NOT_USED")
    fields = result.generic_fields
    low = sum(1 for item in fields if item.confidence is not None and item.confidence < .7 or item.confidence is None)
    conflicts = [item for item in reconciliations if item.state == ReconciliationState.CONFLICT]
    table_list = tuple(tables)
    table_quality = "NOT_USED" if not table_list else ("HIGH" if all(t.completeness == TableCompleteness.COMPLETE for t in table_list) else "PARTIAL")
    overall = "LOW" if conflicts or low else ("HIGH" if native == "HIGH" and (ocr in {"HIGH", "NOT_USED"}) else "MEDIUM")
    return ExtractionQuality(native, ocr, getattr(result.classification, "confidence", None), min(1.0, len(fields) / 5), len(conflicts), low, table_quality, overall)
