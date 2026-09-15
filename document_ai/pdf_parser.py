"""Native PDF text and layout parsing backed by PyMuPDF; no OCR."""

from __future__ import annotations

from pathlib import Path

import pymupdf
import re

from .ingestion import ExtractionConfig
from .models import (
    BoundingBox,
    Diagnostic,
    FontMetadata,
    PageClassification,
    PageExtraction,
    TextLine,
    TextBlock,
    TextToken,
)
from .provenance import native_provenance


class PDFParseError(Exception):
    def __init__(self, code: str, message: str, *, page_count: int = 0):
        super().__init__(message)
        self.code = code
        self.page_count = page_count


class PageRenderError(RuntimeError):
    pass


def _bbox(values: tuple[float, float, float, float] | list[float]) -> BoundingBox:
    return BoundingBox(*(round(float(value), 4) for value in values))


def _fonts(block: dict) -> tuple[FontMetadata, ...]:
    unique: dict[tuple, FontMetadata] = {}
    for line in block.get("lines", ()):
        for span in line.get("spans", ()):
            font = FontMetadata(
                name=str(span.get("font", "")),
                size=round(float(span.get("size", 0.0)), 4),
                flags=int(span.get("flags", 0)),
                color=int(span["color"]) if span.get("color") is not None else None,
            )
            unique[(font.name, font.size, font.flags, font.color)] = font
    return tuple(unique.values())


def _block_text(block: dict) -> str:
    lines = []
    for line in block.get("lines", ()):
        lines.append("".join(str(span.get("text", "")) for span in line.get("spans", ())))
    return "\n".join(lines)


def _classification(has_text: bool, image_count: int) -> PageClassification:
    if has_text and image_count:
        return PageClassification.MIXED
    if has_text:
        return PageClassification.NATIVE_TEXT
    if image_count:
        return PageClassification.IMAGE_ONLY
    return PageClassification.BLANK


def parse_pdf(
    path: Path,
    document_sha256: str,
    config: ExtractionConfig,
) -> tuple[tuple[PageExtraction, ...], tuple[Diagnostic, ...]]:
    try:
        document = pymupdf.open(path)
    except (pymupdf.FileDataError, RuntimeError, ValueError) as exc:
        raise PDFParseError("CORRUPT_PDF", "The PDF is malformed or corrupt.") from exc

    try:
        if document.needs_pass:
            raise PDFParseError(
                "PASSWORD_PROTECTED_PDF",
                "The PDF is password protected and cannot be parsed without credentials.",
                page_count=document.page_count,
            )
        if document.page_count > config.max_page_count:
            raise PDFParseError(
                "PAGE_COUNT_LIMIT_EXCEEDED",
                f"PDF has {document.page_count} pages; limit is {config.max_page_count} pages.",
                page_count=document.page_count,
            )

        pages = []
        warnings = []
        for page_index in range(document.page_count):
            page_number = page_index + 1
            try:
                page = document.load_page(page_index)
                layout = page.get_text("dict", sort=True)
                raw_text = page.get_text("text", sort=True)
                native_tokens = []
                for word in page.get_text("words", sort=True):
                    if len(word) < 5 or not str(word[4]).strip():
                        continue
                    native_tokens.append(
                        TextToken(
                            text=str(word[4]),
                            bounding_box=_bbox(word[:4]),
                            extraction_method="PYMUPDF_NATIVE",
                        )
                    )
                image_xrefs = {image[0] for image in page.get_images(full=True)}
                image_blocks = sum(
                    1 for block in layout.get("blocks", ()) if block.get("type") == 1
                )
                image_count = max(len(image_xrefs), image_blocks)
                blocks = []
                all_lines = []
                for block in layout.get("blocks", ()):
                    if block.get("type") != 0:
                        continue
                    text = _block_text(block)
                    if not text.strip():
                        continue
                    block_index = int(block.get("number", len(blocks)))
                    box = _bbox(block["bbox"])
                    block_lines = []
                    for line in block.get("lines", ()):
                        line_text = "".join(
                            str(span.get("text", ""))
                            for span in line.get("spans", ())
                        )
                        if not line_text.strip():
                            continue
                        line_box = _bbox(line["bbox"])
                        line_tokens = tuple(
                            token
                            for token in native_tokens
                            if line_box.x0 <= (token.bounding_box.x0 + token.bounding_box.x1) / 2 <= line_box.x1
                            and line_box.y0 <= (token.bounding_box.y0 + token.bounding_box.y1) / 2 <= line_box.y1
                        )
                        block_lines.append(
                            TextLine(
                                text=line_text,
                                bounding_box=line_box,
                                tokens=line_tokens,
                            )
                        )
                        all_lines.append(block_lines[-1])
                    sizes = [font.size for font in _fonts(block) if font.size > 0]
                    heading = bool(
                        sizes
                        and max(sizes) >= 14
                        and len(text.strip()) <= 120
                    ) or bool(
                        len(text.strip()) <= 90
                        and text.strip().isupper()
                        and len(re.findall(r"[A-Z]", text)) >= 3
                    )
                    key_value = bool(re.search(r"^\s*[^:\n]{1,80}:\s*[^:\n]+", text))
                    hints = ("heading",) if heading else ()
                    if key_value:
                        hints += ("key_value",)
                    if not hints:
                        hints = ("paragraph",)
                    blocks.append(
                        TextBlock(
                            text=text,
                            bounding_box=box,
                            block_index=block_index,
                            fonts=_fonts(block),
                            provenance=native_provenance(
                                document_sha256, page_number, box, block_index
                            ),
                            lines=tuple(block_lines),
                            hints=hints,
                        )
                    )
                classification = _classification(bool(raw_text.strip()), image_count)
                pages.append(
                    PageExtraction(
                        page_number=page_number,
                        width=round(float(page.rect.width), 4),
                        height=round(float(page.rect.height), 4),
                        raw_text=raw_text,
                        text_blocks=tuple(blocks),
                        classification=classification,
                        image_count=image_count,
                        lines=tuple(all_lines),
                        tokens=tuple(native_tokens),
                        reading_order=tuple(block.block_index for block in blocks),
                        heading_blocks=tuple(
                            block.block_index for block in blocks if "heading" in block.hints
                        ),
                        key_value_blocks=tuple(
                            block.block_index for block in blocks if "key_value" in block.hints
                        ),
                        native_text=raw_text,
                        original_rotation=int(page.rotation or 0) % 360,
                    )
                )
            except (pymupdf.FileDataError, RuntimeError, ValueError) as exc:
                raise PDFParseError(
                    "PAGE_PARSE_ERROR",
                    f"Page {page_number} could not be parsed.",
                    page_count=document.page_count,
                ) from exc
        if not pages:
            warnings.append(Diagnostic("EMPTY_PDF", "The PDF contains no pages."))
        return tuple(pages), tuple(warnings)
    finally:
        document.close()


def render_page_image(path: Path, page_number: int, *, dpi: int = 150) -> bytes:
    """Render one page for OCR; PyMuPDF applies page rotation while rendering."""
    try:
        document = pymupdf.open(path)
        try:
            page = document.load_page(page_number - 1)
            return page.get_pixmap(dpi=dpi, alpha=False).tobytes("png")
        finally:
            document.close()
    except (pymupdf.FileDataError, RuntimeError, ValueError, IndexError) as exc:
        raise PageRenderError(f"Page {page_number} could not be rendered for OCR.") from exc
