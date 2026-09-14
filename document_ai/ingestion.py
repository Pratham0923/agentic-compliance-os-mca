"""Safe local-file validation and hashing for document extraction."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path
from typing import Iterable

from .models import DocumentMetadata


@dataclass(frozen=True)
class ExtractionConfig:
    max_file_size_bytes: int = 50 * 1024 * 1024
    max_page_count: int = 500
    allowed_roots: tuple[str | Path, ...] = ()
    allow_symlinks: bool = False
    # Keep Phase A's ordinary short text pages native; callers handling sparse
    # forms can lower this threshold to request selective OCR.
    minimum_native_text_chars: int = 10
    ocr_dpi: int = 150
    max_ocr_pages: int = 50
    max_rendered_image_pixels: int = 25_000_000
    ocr_timeout_seconds: float = 30.0
    engine_version: str = "phase-f-1"

    def __post_init__(self) -> None:
        if self.max_file_size_bytes <= 0:
            raise ValueError("max_file_size_bytes must be positive")
        if self.max_page_count <= 0:
            raise ValueError("max_page_count must be positive")
        if self.minimum_native_text_chars < 0:
            raise ValueError("minimum_native_text_chars must not be negative")
        if self.ocr_dpi <= 0:
            raise ValueError("ocr_dpi must be positive")
        if self.max_ocr_pages <= 0:
            raise ValueError("max_ocr_pages must be positive")
        if self.max_rendered_image_pixels <= 0:
            raise ValueError("max_rendered_image_pixels must be positive")
        if self.ocr_timeout_seconds <= 0:
            raise ValueError("ocr_timeout_seconds must be positive")


class DocumentIngestionError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _within_allowed_roots(path: Path, roots: Iterable[str | Path]) -> bool:
    resolved_roots = tuple(Path(root).resolve() for root in roots)
    return not resolved_roots or any(path.is_relative_to(root) for root in resolved_roots)


def validate_and_hash(
    file_path: str | Path,
    config: ExtractionConfig,
) -> tuple[Path, DocumentMetadata]:
    if file_path is None or not str(file_path).strip():
        raise DocumentIngestionError("MISSING_PATH", "No document path was supplied.")
    if "\x00" in str(file_path):
        raise DocumentIngestionError("UNSAFE_PATH", "The document path is invalid.")
    try:
        supplied = Path(file_path)
        resolved = supplied.resolve(strict=False)
    except (OSError, ValueError, TypeError) as exc:
        raise DocumentIngestionError("UNSAFE_PATH", "The document path is invalid.") from exc
    if not _within_allowed_roots(resolved, config.allowed_roots):
        raise DocumentIngestionError(
            "UNSAFE_PATH", "The document path is outside the configured allowed roots."
        )
    if not supplied.exists():
        raise DocumentIngestionError("FILE_NOT_FOUND", f"Document does not exist: {resolved}")
    if not supplied.is_file():
        raise DocumentIngestionError("NOT_A_FILE", f"Expected a file: {resolved}")
    if supplied.is_symlink() and not config.allow_symlinks:
        raise DocumentIngestionError("UNSAFE_PATH", "Symbolic-link inputs are not allowed.")
    if supplied.suffix.lower() != ".pdf":
        raise DocumentIngestionError("INVALID_FILE_TYPE", "Expected a .pdf document.")
    try:
        size = supplied.stat().st_size
    except OSError as exc:
        raise DocumentIngestionError("FILE_READ_ERROR", "Cannot inspect the document.") from exc
    if size > config.max_file_size_bytes:
        raise DocumentIngestionError(
            "FILE_SIZE_LIMIT_EXCEEDED",
            f"Document is {size} bytes; limit is {config.max_file_size_bytes} bytes.",
        )

    digest = hashlib.sha256()
    header = b""
    try:
        with supplied.open("rb") as stream:
            header = stream.read(1024)
            digest.update(header)
            while chunk := stream.read(1024 * 1024):
                digest.update(chunk)
    except OSError as exc:
        raise DocumentIngestionError("FILE_READ_ERROR", "Cannot read the document.") from exc
    if b"%PDF-" not in header:
        raise DocumentIngestionError(
            "INVALID_PDF_SIGNATURE", "The file does not contain a valid PDF signature."
        )
    return resolved, DocumentMetadata(
        file_name=resolved.name,
        resolved_path=str(resolved),
        size_bytes=size,
        sha256=digest.hexdigest(),
        media_type="application/pdf",
    )
