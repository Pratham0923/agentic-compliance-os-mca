import base64
from pathlib import Path

import pymupdf

from document_ai import ExtractionConfig, PageClassification, extract_document


PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUB"
    "AScY42YAAAAASUVORK5CYII="
)


def make_pdf(path: Path, page_kinds=("text",), *, password=None):
    document = pymupdf.open()
    for kind in page_kinds:
        page = document.new_page(width=300, height=400)
        if kind in ("text", "mixed"):
            page.insert_text((40, 70), "Phase A native text", fontsize=12)
        if kind in ("image", "mixed"):
            page.insert_image(pymupdf.Rect(40, 100, 140, 200), stream=PNG_1X1)
    options = {}
    if password:
        options = {
            "encryption": pymupdf.PDF_ENCRYPT_AES_256,
            "owner_pw": "owner-secret",
            "user_pw": password,
        }
    document.save(path, **options)
    document.close()


def test_clean_native_pdf_preserves_layout_and_font_metadata(tmp_path):
    path = tmp_path / "native.pdf"
    make_pdf(path)

    result = extract_document(path)

    assert result.succeeded
    assert result.page_count == 1
    assert result.page_classifications == (PageClassification.NATIVE_TEXT,)
    assert "Phase A native text" in result.pages[0].raw_text
    assert result.pages[0].width == 300
    assert result.pages[0].height == 400
    assert result.pages[0].text_blocks[0].fonts[0].size == 12
    assert not result.ocr_required


def test_blank_image_only_and_mixed_page_classification(tmp_path):
    path = tmp_path / "classified.pdf"
    make_pdf(path, ("blank", "image", "mixed"))

    result = extract_document(path)

    assert result.page_classifications == (
        PageClassification.BLANK,
        PageClassification.IMAGE_ONLY,
        PageClassification.MIXED,
    )
    assert result.ocr_required
    assert any(warning.code == "OCR_REQUIRED" for warning in result.warnings)


def test_corrupt_pdf_is_reported_without_raising(tmp_path):
    path = tmp_path / "corrupt.pdf"
    path.write_bytes(b"%PDF-1.7\nthis is not a PDF")

    result = extract_document(path)

    assert not result.succeeded
    assert result.errors[0].code == "CORRUPT_PDF"


def test_password_protected_pdf_is_detected(tmp_path):
    path = tmp_path / "protected.pdf"
    make_pdf(path, password="user-secret")

    result = extract_document(path)

    assert not result.succeeded
    assert result.errors[0].code == "PASSWORD_PROTECTED_PDF"
    assert result.metadata.sha256


def test_missing_and_outside_allowed_root_paths_are_rejected(tmp_path):
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    outside = tmp_path / "outside.pdf"
    make_pdf(outside)
    config = ExtractionConfig(allowed_roots=(allowed,))

    missing = extract_document(allowed / "missing.pdf", config)
    unsafe = extract_document(outside, config)

    assert missing.errors[0].code == "FILE_NOT_FOUND"
    assert unsafe.errors[0].code == "UNSAFE_PATH"
    assert extract_document("\x00.pdf").errors[0].code == "UNSAFE_PATH"


def test_extension_and_pdf_signature_are_both_validated(tmp_path):
    wrong_extension = tmp_path / "document.txt"
    wrong_extension.write_bytes(b"%PDF-1.7\n")
    fake_pdf = tmp_path / "fake.pdf"
    fake_pdf.write_text("not a pdf", encoding="utf-8")

    assert extract_document(wrong_extension).errors[0].code == "INVALID_FILE_TYPE"
    assert extract_document(fake_pdf).errors[0].code == "INVALID_PDF_SIGNATURE"


def test_file_and_page_limits_are_configurable(tmp_path):
    path = tmp_path / "two-pages.pdf"
    make_pdf(path, ("text", "blank"))

    size_limited = extract_document(
        path, ExtractionConfig(max_file_size_bytes=1)
    )
    page_limited = extract_document(path, ExtractionConfig(max_page_count=1))

    assert size_limited.errors[0].code == "FILE_SIZE_LIMIT_EXCEEDED"
    assert page_limited.errors[0].code == "PAGE_COUNT_LIMIT_EXCEEDED"
    assert page_limited.page_count == 2


def test_file_hash_and_bbox_provenance_are_stable(tmp_path):
    path = tmp_path / "provenance.pdf"
    make_pdf(path)

    first = extract_document(path)
    second = extract_document(path)
    block = first.pages[0].text_blocks[0]

    assert first.metadata.sha256 == second.metadata.sha256
    assert block.bounding_box.x1 > block.bounding_box.x0
    assert block.bounding_box.y1 > block.bounding_box.y0
    assert block.provenance.document_sha256 == first.metadata.sha256
    assert block.provenance.page_number == 1
    assert block.provenance.bounding_box == block.bounding_box


def test_repeated_extraction_is_deterministic(tmp_path):
    path = tmp_path / "deterministic.pdf"
    make_pdf(path, ("text", "mixed", "blank"))

    assert extract_document(path) == extract_document(path)
