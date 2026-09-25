"""Pluggable OCR contracts and the intentionally dependency-free fallback."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .models import BoundingBox


def normalize_confidence(value: float | int | None) -> float | None:
    """Clamp provider confidence only when the provider supplied one."""
    if value is None:
        return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    if value != value:  # NaN
        return None
    return round(max(0.0, min(1.0, value)), 4)


@dataclass(frozen=True)
class OCRToken:
    text: str
    bounding_box: BoundingBox
    confidence: float | None = None


@dataclass(frozen=True)
class OCRLine:
    text: str
    bounding_box: BoundingBox
    tokens: tuple[OCRToken, ...] = ()
    confidence: float | None = None


@dataclass(frozen=True)
class OCRBlock:
    text: str
    bounding_box: BoundingBox
    lines: tuple[OCRLine, ...] = ()
    tokens: tuple[OCRToken, ...] = ()
    confidence: float | None = None


@dataclass(frozen=True)
class OCRPageResult:
    text: str
    page_number: int
    blocks: tuple[OCRBlock, ...] = ()
    confidence: float | None = None
    provider: str = "unknown"
    extraction_method: str = "OCR"


class OCRProvider(Protocol):
    """Provider seam for Tesseract, PaddleOCR, Surya, cloud, or vision OCR."""

    @property
    def name(self) -> str:
        ...

    def extract_page(
        self,
        image: bytes,
        page_number: int,
        *,
        width: float,
        height: float,
        rotation: int = 0,
    ) -> OCRPageResult:
        ...


class OCRUnavailableError(RuntimeError):
    pass


class UnavailableOCRProvider:
    """Default provider: explicit UNAVAILABLE instead of an implicit OCR install."""

    name = "unavailable"

    def extract_page(self, image: bytes, page_number: int, **kwargs) -> OCRPageResult:
        del image, page_number, kwargs
        raise OCRUnavailableError(
            "No OCR provider is configured. Install/configure a provider for Phase B."
        )
