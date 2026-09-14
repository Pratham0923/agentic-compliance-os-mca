"""Dual-path bridge from shared extraction to legacy compliance page contracts."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .models import DocumentExtractionResult
from .pipeline import extract_document


@dataclass(frozen=True)
class SharedDocumentAdapterResult:
    document_id: str
    extraction: DocumentExtractionResult
    pages: tuple[dict, ...]

    @property
    def observations(self):
        return self.extraction.generic_fields

    @property
    def classification(self):
        return self.extraction.classification


def to_legacy_pages(result: DocumentExtractionResult) -> tuple[dict, ...]:
    """Expose the existing page shape while retaining richer data separately."""
    return tuple(
        {
            "page_number": page.page_number,
            "text": page.raw_text,
            "native_text": page.native_text,
            "ocr_text": page.ocr_text,
            "classification": page.classification.value,
            "ocr_status": page.ocr_status.value,
            "text_blocks": page.text_blocks,
            "lines": page.lines,
            "tokens": page.tokens,
            "width": page.width,
            "height": page.height,
        }
        for page in result.pages
    )


def adapt_document(
    path: str | Path,
    document_id: str | None = None,
    *,
    ocr_provider=None,
    config=None,
) -> SharedDocumentAdapterResult:
    result = extract_document(path, config=config, ocr_provider=ocr_provider)
    return SharedDocumentAdapterResult(
        document_id=document_id or Path(path).name,
        extraction=result,
        pages=to_legacy_pages(result),
    )


def adapt_documents(paths: Iterable[str | Path], *, ocr_provider=None, config=None) -> tuple[SharedDocumentAdapterResult, ...]:
    return tuple(
        adapt_document(path, ocr_provider=ocr_provider, config=config)
        for path in paths
    )
