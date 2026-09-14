"""Unified Phase A entry point for native document extraction."""

from __future__ import annotations

from pathlib import Path
import inspect

from .ingestion import DocumentIngestionError, ExtractionConfig, validate_and_hash
from .classifier import classify_document
from .evidence import EvidenceDocument, EvidenceGraph, assess_quality, extract_tables, reconcile_observations
from .fields import extract_generic_fields
from .models import (
    BoundingBox,
    Diagnostic,
    DocumentExtractionResult,
    DocumentMetadata,
    OCRStatus,
    PageClassification,
    PageExtraction,
    Provenance,
    TextBlock,
    TextLine,
    TextToken,
)
from .ocr import OCRPageResult, OCRProvider, UnavailableOCRProvider, normalize_confidence
from .pdf_parser import PageRenderError, PDFParseError, parse_pdf, render_page_image


def _requires_ocr(page: PageExtraction, config: ExtractionConfig) -> bool:
    if page.classification == PageClassification.BLANK:
        return False
    if page.classification == PageClassification.IMAGE_ONLY:
        return True
    return len(page.native_text.strip() or page.raw_text.strip()) < config.minimum_native_text_chars


def _ocr_block(
    block,
    *,
    page: PageExtraction,
    document_sha256: str,
    provider_name: str,
    extraction_method: str,
    block_index: int,
    page_confidence: float | None,
):
    method = extraction_method or f"OCR:{provider_name}"
    provenance = Provenance(
        document_sha256=document_sha256,
        page_number=page.page_number,
        bounding_box=block.bounding_box,
        block_index=block_index,
        extraction_method=method,
    )
    tokens = tuple(
        TextToken(
            text=token.text,
            bounding_box=token.bounding_box,
            confidence=normalize_confidence(token.confidence),
            provider=provider_name,
            extraction_method=method,
        )
        for token in block.tokens
    )
    lines = tuple(
        TextLine(
            text=line.text,
            bounding_box=line.bounding_box,
            tokens=tuple(
                TextToken(
                    text=token.text,
                    bounding_box=token.bounding_box,
                    confidence=normalize_confidence(token.confidence),
                    provider=provider_name,
                    extraction_method=method,
                )
                for token in line.tokens
            ),
            confidence=normalize_confidence(line.confidence),
            provider=provider_name,
            extraction_method=method,
        )
        for line in block.lines
    )
    text = block.text.strip()
    hints = ("heading",) if text.isupper() and len(text) <= 120 else ("paragraph",)
    if ":" in text:
        hints += ("key_value",)
    return TextBlock(
        text=text,
        bounding_box=block.bounding_box,
        block_index=block_index,
        provenance=provenance,
        lines=lines,
        confidence=normalize_confidence(
            block.confidence if block.confidence is not None else page_confidence
        ),
        provider=provider_name,
        hints=hints,
    )


def _apply_ocr(
    page: PageExtraction,
    ocr_result: OCRPageResult,
    *,
    document_sha256: str,
    provider_name: str,
) -> PageExtraction:
    method = ocr_result.extraction_method or f"OCR:{provider_name}"
    ocr_blocks = tuple(
        _ocr_block(
            block,
            page=page,
            document_sha256=document_sha256,
            provider_name=ocr_result.provider or provider_name,
            extraction_method=method,
            block_index=100000 + index,
            page_confidence=ocr_result.confidence,
        )
        for index, block in enumerate(ocr_result.blocks)
        if block.text.strip()
    )


    if not ocr_blocks and ocr_result.text.strip():
        # The page rectangle is the only honest location available when a
        # provider returns text but no block geometry; never invent token boxes.
        from .ocr import OCRBlock

        ocr_blocks = (
            _ocr_block(
                OCRBlock(
                    text=ocr_result.text,
                    bounding_box=BoundingBox(0, 0, page.width, page.height),
                    confidence=ocr_result.confidence,
                ),
                page=page,
                document_sha256=document_sha256,
                provider_name=ocr_result.provider or provider_name,
                extraction_method=method,
                block_index=100000,
                page_confidence=ocr_result.confidence,
            ),
        )
    ocr_lines = tuple(line for block in ocr_blocks for line in block.lines)
    ocr_tokens = tuple(token for line in ocr_lines for token in line.tokens)
    native = page.native_text or page.raw_text
    combined = "\n".join(part for part in (native.strip(), ocr_result.text.strip()) if part)
    return PageExtraction(
        page_number=page.page_number,
        width=page.width,
        height=page.height,
        raw_text=combined,
        text_blocks=page.text_blocks + ocr_blocks,
        classification=page.classification,
        image_count=page.image_count,
        lines=page.lines + ocr_lines,
        tokens=page.tokens + ocr_tokens,
        reading_order=page.reading_order + tuple(block.block_index for block in ocr_blocks),
        heading_blocks=page.heading_blocks + tuple(
            block.block_index for block in ocr_blocks if "heading" in block.hints
        ),
        key_value_blocks=page.key_value_blocks + tuple(
            block.block_index for block in ocr_blocks if "key_value" in block.hints
        ),
        native_text=native,
        ocr_text=ocr_result.text,
        ocr_status=OCRStatus.COMPLETED,
        ocr_provider=ocr_result.provider or provider_name,
        original_rotation=page.original_rotation,
    )


def _invoke_ocr_provider(
    provider: OCRProvider,
    image: bytes,
    page: PageExtraction,
) -> OCRPageResult:
    """Call both the rich provider contract and minimal future adapters."""
    method = provider.extract_page
    parameters = inspect.signature(method).parameters
    kwargs = {
        name: value
        for name, value in {
            "width": page.width,
            "height": page.height,
            "rotation": 0,
        }.items()
        if name in parameters or any(
            parameter.kind == inspect.Parameter.VAR_KEYWORD
            for parameter in parameters.values()
        )
    }
    return method(image, page.page_number, **kwargs)


def extract_document(
    path: str | Path,
    config: ExtractionConfig | None = None,
    ocr_provider: OCRProvider | None = None,
) -> DocumentExtractionResult:
    """Validate and extract one PDF with selective OCR and generic fields."""
    config = config or ExtractionConfig()
    try:
        file_name = Path(path).name if path is not None else None
    except (OSError, TypeError, ValueError):
        file_name = None
    metadata = DocumentMetadata(file_name=file_name)
    try:
        resolved, metadata = validate_and_hash(path, config)
    except DocumentIngestionError as exc:
        return DocumentExtractionResult(
            metadata=metadata,
            errors=(Diagnostic(exc.code, str(exc)),),
        )

    try:
        pages, warnings = parse_pdf(resolved, metadata.sha256 or "", config)
    except PDFParseError as exc:
        return DocumentExtractionResult(
            metadata=metadata,
            page_count=exc.page_count,
            errors=(Diagnostic(exc.code, str(exc)),),
        )

    provider = ocr_provider or UnavailableOCRProvider()
    mutable_pages = list(pages)
    ocr_required = any(_requires_ocr(page, config) for page in mutable_pages)
    ocr_status = OCRStatus.NOT_REQUIRED
    if ocr_required:
        ocr_status = OCRStatus.COMPLETED
        ocr_pages_processed = 0
        for index, page in enumerate(mutable_pages):
            if not _requires_ocr(page, config):
                continue
            if ocr_pages_processed >= config.max_ocr_pages:
                warnings += (Diagnostic("OCR_PAGE_LIMIT_EXCEEDED", "OCR page limit exceeded; page left unprocessed.", page.page_number),)
                mutable_pages[index] = PageExtraction(**{**page.__dict__, "ocr_status": OCRStatus.UNAVAILABLE})
                ocr_status = OCRStatus.UNAVAILABLE
                continue
            scale = config.ocr_dpi / 72.0
            if page.width * scale * page.height * scale > config.max_rendered_image_pixels:
                warnings += (Diagnostic("RENDER_SIZE_LIMIT_EXCEEDED", "Rendered page dimensions exceed the configured safety limit.", page.page_number),)
                mutable_pages[index] = PageExtraction(**{**page.__dict__, "ocr_status": OCRStatus.FAILED})
                ocr_status = OCRStatus.FAILED
                continue
            try:
                image = render_page_image(resolved, page.page_number, dpi=config.ocr_dpi)
                ocr_result = _invoke_ocr_provider(provider, image, page)
                if not isinstance(ocr_result, OCRPageResult):
                    raise TypeError("OCR provider must return OCRPageResult")
                if ocr_result.page_number != page.page_number:
                    raise ValueError("OCR provider returned the wrong page number")
                mutable_pages[index] = _apply_ocr(
                    page,
                    ocr_result,
                    document_sha256=metadata.sha256 or "",
                    provider_name=getattr(provider, "name", provider.__class__.__name__),
                )
                ocr_pages_processed += 1
            except Exception as exc:
                code = "OCR_UNAVAILABLE" if isinstance(exc, (ImportError, OSError)) or provider.__class__ is UnavailableOCRProvider else "OCR_FAILED"
                if isinstance(exc, PageRenderError):
                    code = "PAGE_RENDER_FAILED"
                message = str(exc) or "OCR processing failed."
                page_status = OCRStatus.UNAVAILABLE if code == "OCR_UNAVAILABLE" else OCRStatus.FAILED
                mutable_pages[index] = PageExtraction(
                    **{**page.__dict__, "ocr_status": page_status,
                       "ocr_provider": getattr(provider, "name", provider.__class__.__name__)}
                )
                warnings += (Diagnostic(code, message, page.page_number),)
                ocr_status = page_status if ocr_status == OCRStatus.COMPLETED else ocr_status
        if any(page.ocr_status == OCRStatus.FAILED for page in mutable_pages):
            ocr_status = OCRStatus.FAILED
        elif any(page.ocr_status == OCRStatus.UNAVAILABLE for page in mutable_pages):
            ocr_status = OCRStatus.UNAVAILABLE
        warnings += (Diagnostic("OCR_REQUIRED", "At least one page required selective OCR."),)

    pages = tuple(mutable_pages)
    classification = classify_document(pages, file_name=metadata.file_name)
    generic_fields = extract_generic_fields(
        pages,
        source_document=metadata.file_name or metadata.resolved_path or "document",
    )
    tables = extract_tables(pages)
    reconciliations = reconcile_observations(generic_fields)
    graph = EvidenceGraph(
        documents=(EvidenceDocument(metadata.sha256 or metadata.file_name or "document", metadata.file_name),),
        observations=generic_fields,
    )
    quality = []
    if any(page.classification == PageClassification.IMAGE_ONLY for page in pages):
        quality.append("HAS_IMAGE_ONLY_PAGE")
    if any(page.classification == PageClassification.MIXED for page in pages):
        quality.append("HAS_MIXED_PAGE")
    if any(page.ocr_status == OCRStatus.COMPLETED for page in pages):
        quality.append("OCR_CONTENT_AVAILABLE")
    return DocumentExtractionResult(
        metadata=metadata,
        page_count=len(pages),
        pages=pages,
        warnings=warnings,
        ocr_required=ocr_required,
        ocr_status=ocr_status,
        classification=classification,
        observations=generic_fields,
        generic_fields=generic_fields,
        quality_indicators=tuple(quality),
        tables=tables,
        reconciliations=reconciliations,
        evidence_graph=graph,
        quality=assess_quality(
            DocumentExtractionResult(
                metadata=metadata,
                page_count=len(pages),
                pages=pages,
                ocr_required=ocr_required,
                ocr_status=ocr_status,
                classification=classification,
                generic_fields=generic_fields,
            ),
            tables=tables,
            reconciliations=reconciliations,
        ),
    )
