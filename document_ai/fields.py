"""Generic candidate-first corporate field extraction primitives.

These are intentionally document-agnostic heuristics. They produce observations
for downstream validation; they do not decide compliance or reconcile documents.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import re

from .models import (
    BoundingBox,
    EvidenceCandidate,
    ExtractionObservation,
    PageExtraction,
    Provenance,
)


@dataclass(frozen=True)
class _Match:
    field_name: str
    value: object
    raw_value: str
    raw_text: str
    provenance: Provenance
    confidence: float | None
    confidence_label: str


def _confidence(
    page: PageExtraction,
    provenance: Provenance,
    pattern_confidence: float,
    label: str,
) -> tuple[float | None, str]:
    source_is_ocr = provenance.extraction_method.upper().startswith("OCR")
    source_confidence = next(
        (
            block.confidence
            for block in page.text_blocks
            if block.provenance == provenance
        ),
        None,
    )
    if source_is_ocr and source_confidence is None:
        return None, "UNKNOWN"
    if source_confidence is not None:
        return min(pattern_confidence, source_confidence), label
    return pattern_confidence, label


def _date(value: str) -> tuple[object, str]:
    value = value.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d %B %Y", "%d %b %Y"):
        try:
            return datetime.strptime(value, fmt).date().isoformat(), "HIGH"
        except ValueError:
            pass
    return value, "LOW"


def _money(value: str) -> str:
    return re.sub(r"[^0-9.()-]", "", value.replace(",", "")).strip()


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip(" \t:;,." )


def _regions(page: PageExtraction):
    if page.lines:
        for line in page.lines:
            provenance = next(
                (
                    block.provenance
                    for block in page.text_blocks
                    if any(candidate.text == line.text for candidate in block.lines)
                ),
                None,
            )
            if provenance is None:
                provenance = Provenance(None, page.page_number, line.bounding_box)
            yield line.text, line.bounding_box, provenance
    elif page.text_blocks:
        for block in page.text_blocks:
            yield block.text, block.bounding_box, block.provenance or Provenance(None, page.page_number, block.bounding_box)
    elif page.raw_text:
        yield page.raw_text, BoundingBox(0, 0, page.width, page.height), Provenance(None, page.page_number, BoundingBox(0, 0, page.width, page.height))


_SPECS = (
    ("cin", r"\b([UL]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6})\b", None, .90, "HIGH"),
    ("pan", r"\b([A-Z]{5}\d{4}[A-Z])\b", None, .82, "MEDIUM"),
    ("din", r"(?i)\b(?:DIN|director identification number)\s*[:#-]?\s*(\d{8})\b", None, .92, "HIGH"),
    ("frn", r"(?i)\b(?:FRN|firm registration number)\s*[:#-]?\s*([0-9]{5,8}[A-Z]?)\b", None, .92, "HIGH"),
    ("membership_number", r"(?i)\b(?:membership(?: no\.?| number)?|M\.\s*No\.?)\s*[:#-]?\s*([A-Z0-9/-]{4,20})\b", None, .88, "HIGH"),
    ("srn", r"(?i)\b(?:SRN|service request number)\s*[:#-]?\s*([A-Z]{1,5}\d{5,12})\b", None, .92, "HIGH"),
    ("form_identifier", r"(?i)\b((?:AOC|MGT|ADT)\s*[- ]?\s*[1474](?:A)?|FORM\s+[A-Z0-9-]+)\b", None, .88, "HIGH"),
    ("company_name", r"(?i)\b(?:company name|name of (?:the )?company|registered name)\s*[:#-]\s*([^\n]+)", _clean, .90, "HIGH"),
    ("financial_year", r"(?i)\b(?:financial year|FY)\s*[:#-]?\s*(20\d{2}\s*(?:-|/|to)\s*(?:20)?\d{2})\b", _clean, .90, "HIGH"),
    ("agm_date", r"(?i)\b(?:AGM date|date of (?:the )?AGM|annual general meeting.*?on)\s*[:#-]?\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2}|\d{1,2}\s+[A-Za-z]+\s+20\d{2})", _date, .90, "HIGH"),
    ("filing_date", r"(?i)\b(?:filing date|date of filing|filed on)\s*[:#-]?\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2}|\d{1,2}\s+[A-Za-z]+\s+20\d{2})", _date, .90, "HIGH"),
    ("appointment_date", r"(?i)\b(?:appointment date|appointed on|date of appointment)\s*[:#-]?\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2}|\d{1,2}\s+[A-Za-z]+\s+20\d{2})", _date, .90, "HIGH"),
    ("date", r"\b(20\d{2}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b", _date, .70, "MEDIUM"),
    ("address", r"(?i)\b(?:registered office|registered address|address)\s*[:#-]\s*([^\n]+)", _clean, .86, "MEDIUM"),
    ("monetary_value", r"(?i)\b(?:share capital|paid[- ]?up capital|authorised capital|amount|value)\s*[:#-]?\s*(?:INR|RS\.?|₹)?\s*([0-9][0-9,]*(?:\.\d{1,2})?)", _money, .86, "MEDIUM"),
    ("percentage", r"(?i)\b(?:percentage|consent|holding|share)\s*[:#-]?\s*(\d+(?:\.\d+)?)\s*%", _clean, .84, "MEDIUM"),
    ("share_capital", r"(?i)\b(?:share capital|paid[- ]?up capital|authorised capital)\s*[:#-]?\s*(?:INR|RS\.?|₹)?\s*([0-9][0-9,]*(?:\.\d{1,2})?)", _money, .90, "HIGH"),
    ("resolution_number", r"(?i)\b(?:resolution|resolution no\.?|resolution number)\s*[:#-]?\s*(\d+[A-Z]?)\b", _clean, .88, "HIGH"),
    ("meeting_time", r"(?i)\b(?:meeting time|AGM time|time)\s*[:#-]?\s*(\d{1,2}:\d{2}(?:\s*[AP]M)?)\b", _clean, .88, "HIGH"),
)


def extract_generic_fields(
    pages: tuple[PageExtraction, ...] | list[PageExtraction],
    *,
    source_document: str,
) -> tuple[ExtractionObservation, ...]:
    matches: list[_Match] = []
    for page in pages:
        for text, box, base_provenance in _regions(page):
            if not text.strip():
                continue
            provenance = Provenance(
                document_sha256=base_provenance.document_sha256,
                page_number=page.page_number,
                bounding_box=box,
                block_index=base_provenance.block_index,
                extraction_method=base_provenance.extraction_method,
            )
            for field_name, pattern, normalizer, pattern_confidence, label in _SPECS:
                for found in re.finditer(pattern, text):
                    raw_value = found.group(1).strip()
                    parsed = normalizer(raw_value) if normalizer else raw_value.upper()
                    value, parsed_label = parsed if isinstance(parsed, tuple) else (parsed, label)
                    confidence, source_label = _confidence(
                        page, provenance, pattern_confidence, parsed_label or label
                    )
                    matches.append(
                        _Match(
                            field_name, value, raw_value, text.strip(),
                            provenance, confidence, source_label,
                        )
                    )
    grouped: dict[str, list[_Match]] = {}
    for match in matches:
        grouped.setdefault(match.field_name, []).append(match)
    observations = []
    for field_name, candidates in grouped.items():
        candidate_values = tuple(
            EvidenceCandidate(
                value=candidate.value,
                confidence=candidate.confidence,
                provenance=candidate.provenance,
                confidence_label=candidate.confidence_label,
            )
            for candidate in candidates
        )
        # Stable ranking: stronger confidence first, then document order.
        ranked = sorted(
            enumerate(candidates),
            key=lambda item: (item[1].confidence is not None, item[1].confidence or -1, -item[0]),
            reverse=True,
        )
        for _, candidate in ranked:
            observations.append(
                ExtractionObservation(
                    field_name=field_name,
                    value=candidate.value,
                    source_document=source_document,
                    confidence=candidate.confidence,
                    provenance=candidate.provenance,
                    raw_text=candidate.raw_text,
                    candidates=candidate_values,
                    provider=(
                        candidate.provenance.extraction_method.split(":", 1)[1]
                        if candidate.provenance.extraction_method.upper().startswith("OCR:")
                        else None
                    ),
                    extraction_method=candidate.provenance.extraction_method,
                    confidence_label=candidate.confidence_label,
                )
            )
    return tuple(observations)
