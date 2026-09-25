from pathlib import Path
import fitz
import pytest

from document_ai.cache import ExtractionCache, extract_document_cached
from document_ai.ingestion import ExtractionConfig
from document_ai.models import BoundingBox
from document_ai.ocr import OCRBlock, OCRPageResult, UnavailableOCRProvider
from document_ai.pipeline import extract_document


def pdf(path: Path, text: str = "", pages: int = 1, image: bool = False):
    doc = fitz.open()
    for _ in range(pages):
        page = doc.new_page()
        if text:
            page.insert_text((50, 70), text)
        if image:
            pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 100, 100), False)
            pix.clear_with(255)
            page.insert_image(page.rect, pixmap=pix)
    doc.save(path)
    doc.close()


class MockOCR:
    name = "mock"
    def __init__(self, fail=False): self.fail = fail; self.calls = 0
    def extract_page(self, image, page_number, **kwargs):
        self.calls += 1
        if self.fail: raise RuntimeError("mock failure")
        return OCRPageResult("FORM AOC-4", page_number, (OCRBlock("FORM AOC-4", BoundingBox(1, 2, 50, 20), confidence=0.81),), 0.81, "mock", "OCR:mock")


def test_cache_hit_and_config_or_document_invalidation(tmp_path):
    path = tmp_path / "x.pdf"; pdf(path, "AOC-4")
    cache = ExtractionCache(); first = extract_document_cached(str(path), cache=cache)
    second = extract_document_cached(str(path), cache=cache)
    assert first == second and len(cache._items) == 1
    changed = tmp_path / "y.pdf"; pdf(changed, "AOC-4 changed")
    assert extract_document_cached(str(changed), cache=cache) != first
    extract_document_cached(str(path), config=ExtractionConfig(engine_version="other"), cache=cache)
    assert len(cache._items) == 3


def test_selective_ocr_confidence_and_provenance(tmp_path):
    path = tmp_path / "scan.pdf"; pdf(path, image=True)
    provider = MockOCR(); result = extract_document(str(path), ocr_provider=provider)
    assert provider.calls == 1 and result.pages[0].ocr_status.value == "COMPLETED"
    block = result.pages[0].text_blocks[0]
    assert block.confidence == pytest.approx(.81)
    assert block.provenance.page_number == 1 and block.provenance.bounding_box == BoundingBox(1, 2, 50, 20)


def test_native_text_avoids_ocr(tmp_path):
    path = tmp_path / "native.pdf"; pdf(path, "AOC-4 native text sufficient")
    provider = MockOCR(); result = extract_document(str(path), ocr_provider=provider)
    assert provider.calls == 0 and result.ocr_required is False


def test_ocr_failure_is_structured_and_partial(tmp_path):
    path = tmp_path / "scan.pdf"; pdf(path, pages=2, image=True)
    result = extract_document(str(path), ocr_provider=MockOCR(fail=True))
    assert result.succeeded and any(w.code == "OCR_FAILED" for w in result.warnings)
    assert all(not page.ocr_text for page in result.pages)


def test_resource_limits_fail_gracefully(tmp_path):
    path = tmp_path / "scan.pdf"; pdf(path, image=True)
    config = ExtractionConfig(max_ocr_pages=1, max_rendered_image_pixels=1)
    result = extract_document(str(path), config=config, ocr_provider=MockOCR())
    assert result.succeeded and any(w.code == "RENDER_SIZE_LIMIT_EXCEEDED" for w in result.warnings)


def test_unavailable_provider_is_nonfatal(tmp_path):
    path = tmp_path / "scan.pdf"; pdf(path, image=True)
    result = extract_document(str(path), ocr_provider=UnavailableOCRProvider())
    assert result.succeeded and any(w.code == "OCR_UNAVAILABLE" for w in result.warnings)
