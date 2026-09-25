"""Stable, compliance-neutral data contracts for document extraction."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class PageClassification(str, Enum):
    NATIVE_TEXT = "NATIVE_TEXT"
    IMAGE_ONLY = "IMAGE_ONLY"
    MIXED = "MIXED"
    BLANK = "BLANK"


class OCRStatus(str, Enum):
    NOT_REQUIRED = "NOT_REQUIRED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    UNAVAILABLE = "UNAVAILABLE"


@dataclass(frozen=True)
class BoundingBox:
    x0: float
    y0: float
    x1: float
    y1: float


@dataclass(frozen=True)
class FontMetadata:
    name: str
    size: float
    flags: int = 0
    color: int | None = None


@dataclass(frozen=True)
class TextToken:
    text: str
    bounding_box: BoundingBox
    confidence: float | None = None
    provider: str | None = None
    extraction_method: str = "PYMUPDF_NATIVE"


@dataclass(frozen=True)
class TextLine:
    text: str
    bounding_box: BoundingBox
    tokens: tuple[TextToken, ...] = ()
    confidence: float | None = None
    provider: str | None = None
    extraction_method: str = "PYMUPDF_NATIVE"


@dataclass(frozen=True)
class Provenance:
    document_sha256: str | None
    page_number: int | None = None
    bounding_box: BoundingBox | None = None
    block_index: int | None = None
    extraction_method: str = "PYMUPDF_NATIVE"


@dataclass(frozen=True)
class TextBlock:
    text: str
    bounding_box: BoundingBox
    block_index: int
    fonts: tuple[FontMetadata, ...] = ()
    provenance: Provenance | None = None
    lines: tuple[TextLine, ...] = ()
    confidence: float | None = None
    provider: str | None = None
    hints: tuple[str, ...] = ()


@dataclass(frozen=True)
class PageExtraction:
    page_number: int
    width: float
    height: float
    raw_text: str
    text_blocks: tuple[TextBlock, ...]
    classification: PageClassification
    image_count: int = 0
    lines: tuple[TextLine, ...] = ()
    tokens: tuple[TextToken, ...] = ()
    reading_order: tuple[int, ...] = ()
    heading_blocks: tuple[int, ...] = ()
    key_value_blocks: tuple[int, ...] = ()
    native_text: str = ""
    ocr_text: str = ""
    ocr_status: OCRStatus = OCRStatus.NOT_REQUIRED
    ocr_provider: str | None = None
    original_rotation: int = 0


@dataclass(frozen=True)
class EvidenceCandidate:
    value: Any
    confidence: float | None = 1.0
    provenance: Provenance | None = None
    confidence_label: str | None = None


@dataclass(frozen=True)
class ExtractionObservation:
    field_name: str
    value: Any
    source_document: str
    confidence: float | None = 1.0
    provenance: Provenance | None = None
    raw_text: str | None = None
    candidates: tuple[EvidenceCandidate, ...] = ()
    provider: str | None = None
    extraction_method: str | None = None
    confidence_label: str | None = None
    source_role: str | None = None

    @classmethod
    def from_extracted_field(
        cls,
        extracted_field: Any,
        *,
        document_sha256: str | None = None,
        bounding_box: BoundingBox | None = None,
        block_index: int | None = None,
    ) -> "ExtractionObservation":
        """Adapt the existing core.models.ExtractedField without changing it."""
        provenance = Provenance(
            document_sha256=document_sha256,
            page_number=extracted_field.page_number,
            bounding_box=bounding_box,
            block_index=block_index,
            extraction_method=extracted_field.extraction_method or "LEGACY_EXTRACTION",
        )
        return cls(
            field_name=extracted_field.field_name,
            value=extracted_field.value,
            source_document=extracted_field.source_document,
            confidence=extracted_field.confidence,
            provenance=provenance,
            raw_text=extracted_field.raw_text,
            candidates=tuple(
                EvidenceCandidate(value=value, provenance=provenance)
                for value in extracted_field.candidate_values
            ),
        )

    def to_extracted_field(self) -> Any:
        """Return a legacy ExtractedField for incremental future migration."""
        from core.models import ExtractedField

        return ExtractedField(
            field_name=self.field_name,
            value=self.value,
            source_document=self.source_document,
            confidence=self.confidence,
            page_number=self.provenance.page_number if self.provenance else None,
            raw_text=self.raw_text,
            extraction_method=(self.extraction_method or (
                self.provenance.extraction_method if self.provenance else None
            )),
            candidate_values=[candidate.value for candidate in self.candidates],
        )


@dataclass(frozen=True)
class Diagnostic:
    code: str
    message: str
    page_number: int | None = None


@dataclass(frozen=True)
class DocumentMetadata:
    file_name: str | None = None
    resolved_path: str | None = None
    size_bytes: int | None = None
    sha256: str | None = None
    media_type: str | None = None


@dataclass(frozen=True)
class DocumentExtractionResult:
    metadata: DocumentMetadata
    page_count: int = 0
    pages: tuple[PageExtraction, ...] = ()
    observations: tuple[ExtractionObservation, ...] = ()
    warnings: tuple[Diagnostic, ...] = ()
    errors: tuple[Diagnostic, ...] = ()
    ocr_required: bool = False
    ocr_status: OCRStatus = OCRStatus.NOT_REQUIRED
    classification: Any | None = None
    generic_fields: tuple[ExtractionObservation, ...] = ()
    quality_indicators: tuple[str, ...] = ()
    quality: Any | None = None
    tables: tuple[Any, ...] = ()
    reconciliations: tuple[Any, ...] = ()
    evidence_graph: Any | None = None

    @property
    def succeeded(self) -> bool:
        return not self.errors

    @property
    def page_classifications(self) -> tuple[PageClassification, ...]:
        return tuple(page.classification for page in self.pages)
