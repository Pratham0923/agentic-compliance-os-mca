import base64
from pathlib import Path

import pymupdf
import pytest

from document_ai import (
    BoundingBox,
    ExtractionConfig,
    OCRBlock,
    OCRLine,
    OCRPageResult,
    OCRStatus,
    OCRToken,
    PageClassification,
    extract_document,
)
from document_ai.classifier import classify_document


PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUB"
    "AScY42YAAAAASUVORK5CYII="
)


class MockOCR:
    name = "mock-ocr"

    def __init__(self, text="CIN: U12345KA2020PTC123456\nCompany Name: Scan Co Ltd", confidence=.82):
        self.text = text
        self.confidence = confidence
        self.calls = []

    def extract_page(self, image, page_number, *, width, height, rotation=0):
        self.calls.append((len(image), page_number, width, height, rotation))
        box = BoundingBox(20, 20, 280, 80)
        token = OCRToken("CIN:", BoundingBox(20, 20, 50, 35), self.confidence)
        line = OCRLine(self.text.splitlines()[0], box, (token,), self.confidence)
        block = OCRBlock(self.text, box, (line,), (token,), self.confidence)
        return OCRPageResult(
            text=self.text,
            page_number=page_number,
            blocks=(block,),
            confidence=self.confidence,
            provider=self.name,
            extraction_method="OCR:mock-ocr",
        )


class FailingOCR:
    name = "failing-ocr"

    def extract_page(self, image, page_number, *, width, height, rotation=0):
        raise RuntimeError("synthetic OCR failure")


def make_pdf(path: Path, kinds=("image",), *, rotation=0, text=None):
    document = pymupdf.open()
    for kind in kinds:
        page = document.new_page(width=300, height=400)
        if text and kind in ("text", "mixed"):
            page.insert_text((30, 70), text, fontsize=12)
        if kind in ("image", "mixed"):
            page.insert_image(pymupdf.Rect(30, 100, 180, 250), stream=PNG_1X1)
        if rotation:
            page.set_rotation(rotation)
    document.save(path)
    document.close()


def test_image_only_scanned_page_uses_provider_and_unified_layout(tmp_path):
    path = tmp_path / "scan.pdf"
    make_pdf(path)
    provider = MockOCR()

    result = extract_document(path, ocr_provider=provider)

    page = result.pages[0]
    assert result.succeeded
    assert page.classification == PageClassification.IMAGE_ONLY
    assert page.ocr_status == OCRStatus.COMPLETED
    assert result.ocr_status == OCRStatus.COMPLETED
    assert provider.calls and provider.calls[0][1] == 1
    assert "U12345KA2020PTC123456" in page.ocr_text
    assert page.text_blocks[-1].provider == "mock-ocr"
    assert page.text_blocks[-1].provenance.extraction_method == "OCR:mock-ocr"
    assert page.text_blocks[-1].provenance.bounding_box == BoundingBox(20, 20, 280, 80)


def test_fully_scanned_pdf_ocr_processes_each_nonblank_page(tmp_path):
    path = tmp_path / "fully-scanned.pdf"
    make_pdf(path, ("image", "image"))
    provider = MockOCR("AGM NOTICE\nAGM date: 2026-09-30")

    result = extract_document(path, ocr_provider=provider)

    assert len(provider.calls) == 2
    assert all(page.ocr_status == OCRStatus.COMPLETED for page in result.pages)
    assert all(page.ocr_text for page in result.pages)


def test_mixed_low_text_preserves_native_and_adds_ocr(tmp_path):
    path = tmp_path / "mixed.pdf"
    make_pdf(path, ("mixed",), text="CIN:")
    provider = MockOCR("U12345KA2020PTC123456")

    result = extract_document(
        path,
        ExtractionConfig(minimum_native_text_chars=50),
        provider,
    )

    page = result.pages[0]
    assert page.classification == PageClassification.MIXED
    assert page.ocr_status == OCRStatus.COMPLETED
    assert "CIN:" in page.native_text
    assert "U12345KA2020PTC123456" in page.ocr_text
    assert len(page.text_blocks) >= 2


def test_blank_page_does_not_trigger_ocr(tmp_path):
    path = tmp_path / "blank.pdf"
    make_pdf(path, ("blank",))
    provider = MockOCR()

    result = extract_document(path, ocr_provider=provider)

    assert result.pages[0].classification == PageClassification.BLANK
    assert result.pages[0].ocr_status == OCRStatus.NOT_REQUIRED
    assert not provider.calls
    assert result.ocr_status == OCRStatus.NOT_REQUIRED


def test_rotated_scan_is_rendered_normalized_while_metadata_is_preserved(tmp_path):
    path = tmp_path / "rotated.pdf"
    make_pdf(path, rotation=90)
    provider = MockOCR()

    result = extract_document(path, ocr_provider=provider)

    assert result.pages[0].original_rotation == 90
    assert provider.calls[0][-1] == 0


def test_unavailable_provider_is_structured_and_never_fabricates_text(tmp_path):
    path = tmp_path / "unavailable.pdf"
    make_pdf(path)

    result = extract_document(path)

    assert result.succeeded
    assert result.ocr_status == OCRStatus.UNAVAILABLE
    assert result.pages[0].ocr_status == OCRStatus.UNAVAILABLE
    assert any(w.code == "OCR_UNAVAILABLE" for w in result.warnings)
    assert result.pages[0].ocr_text == ""


def test_ocr_failure_is_structured_and_never_crashes(tmp_path):
    path = tmp_path / "failed.pdf"
    make_pdf(path)

    result = extract_document(path, ocr_provider=FailingOCR())

    assert result.succeeded
    assert result.ocr_status == OCRStatus.FAILED
    assert result.pages[0].ocr_status == OCRStatus.FAILED
    assert any(w.code == "OCR_FAILED" for w in result.warnings)
    assert result.pages[0].ocr_text == ""


def test_ocr_confidence_and_bbox_provenance_reach_generic_candidates(tmp_path):
    path = tmp_path / "confidence.pdf"
    make_pdf(path)
    provider = MockOCR(confidence=.62)

    result = extract_document(path, ocr_provider=provider)

    cin = next(field for field in result.generic_fields if field.field_name == "cin")
    assert cin.value == "U12345KA2020PTC123456"
    assert cin.confidence == .62
    assert cin.provider == "mock-ocr"
    assert cin.provenance.page_number == 1
    assert cin.provenance.bounding_box == BoundingBox(20, 20, 280, 80)
    assert cin.raw_text.startswith("CIN:")


def test_native_text_is_preferred_without_unnecessary_ocr(tmp_path):
    path = tmp_path / "native.pdf"
    make_pdf(path, ("text",), text="CIN: U12345KA2020PTC123456")
    provider = MockOCR()

    result = extract_document(path, ocr_provider=provider)

    assert result.pages[0].classification == PageClassification.NATIVE_TEXT
    assert result.pages[0].ocr_status == OCRStatus.NOT_REQUIRED
    assert not provider.calls


def test_repeated_ocr_extraction_is_deterministic(tmp_path):
    path = tmp_path / "repeat.pdf"
    make_pdf(path)
    first = extract_document(path, ocr_provider=MockOCR())
    second = extract_document(path, ocr_provider=MockOCR())

    assert first == second


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("FORM AOC-4\nFinancial Statements", "AOC4"),
        ("FORM MGT-7", "MGT7"),
        ("FORM MGT-7A", "MGT7A"),
        ("FORM ADT-1", "ADT1"),
        ("NOTICE OF ANNUAL GENERAL MEETING", "AGM_NOTICE"),
        ("MINUTES OF THE ANNUAL GENERAL MEETING", "AGM_MINUTES"),
        ("MEMORANDUM OF ASSOCIATION", "MOA"),
        ("ARTICLES OF ASSOCIATION", "AOA"),
        ("INDEPENDENT AUDITOR'S REPORT", "AUDITOR_REPORT"),
        ("BALANCE SHEET\nSTATEMENT OF PROFIT AND LOSS", "FINANCIAL_STATEMENTS"),
        ("BOARD RESOLUTION", "RESOLUTION"),
        ("unrelated prose", "UNKNOWN"),
    ],
)
def test_document_classifier_returns_conservative_supported_types(text, expected):
    from document_ai.models import PageExtraction

    page = PageExtraction(1, 300, 400, text, (), PageClassification.NATIVE_TEXT, native_text=text)
    assert classify_document((page,)).predicted_type == expected


def test_classifier_preserves_candidates_for_ambiguous_signals():
    from document_ai.models import PageExtraction

    text = "BOARD REPORT\nINDEPENDENT AUDITOR'S REPORT"
    page = PageExtraction(1, 300, 400, text, (), PageClassification.NATIVE_TEXT, native_text=text)
    classification = classify_document((page,))

    assert classification.predicted_type == "UNKNOWN"
    assert len(classification.candidate_types) == 2
    assert classification.supporting_evidence


def test_generic_fields_are_candidate_first_and_independent_of_expected_values(tmp_path):
    path = tmp_path / "fields.pdf"
    make_pdf(
        path,
        ("text",),
        text=(
            "Company Name: Alpha Limited\n"
            "Company Name: Beta Limited\n"
            "CIN: U12345KA2020PTC123456\n"
            "CIN: U54321MH2021PLC654321\n"
            "Financial Year: 2025-26\n"
            "Share Capital: INR 1,20,000\n"
            "Percentage: 12.5%\n"
            "Resolution No: 7"
        ),
    )

    result = extract_document(path)
    fields = result.generic_fields
    names = [field.value for field in fields if field.field_name == "company_name"]
    cins = [field.value for field in fields if field.field_name == "cin"]

    assert names == ["Alpha Limited", "Beta Limited"]
    assert cins == ["U12345KA2020PTC123456", "U54321MH2021PLC654321"]
    assert all(len(field.candidates) == 2 for field in fields if field.field_name in {"company_name", "cin"})
    assert all(field.provenance.page_number == 1 for field in fields)
    assert any(field.field_name == "financial_year" and field.value == "2025-26" for field in fields)
    assert any(field.field_name == "share_capital" and field.value == "120000" for field in fields)
    assert any(field.field_name == "percentage" and field.value == "12.5" for field in fields)
    assert any(field.field_name == "resolution_number" and field.value == "7" for field in fields)


def test_generic_field_primitives_cover_identifiers_dates_addresses_and_time(tmp_path):
    path = tmp_path / "corporate-fields.pdf"
    make_pdf(
        path,
        ("text",),
        text=(
            "DIN: 12345678\nPAN: ABCDE1234F\nFRN: 123456W\n"
            "Membership No: M12345\nSRN: A12345678\n"
            "AGM date: 30/09/2026\nFiling date: 2026-10-20\n"
            "Appointment date: 1 September 2026\n"
            "Registered Address: 1 Main Street, Bengaluru\n"
            "Meeting Time: 10:30 AM"
        ),
    )

    fields = extract_document(path).generic_fields
    by_name = {field.field_name: field for field in fields}

    assert by_name["din"].value == "12345678"
    assert by_name["pan"].value == "ABCDE1234F"
    assert by_name["frn"].value == "123456W"
    assert by_name["membership_number"].value == "M12345"
    assert by_name["srn"].value == "A12345678"
    assert by_name["agm_date"].value == "2026-09-30"
    assert by_name["filing_date"].value == "2026-10-20"
    assert by_name["appointment_date"].value == "2026-09-01"
    assert "Bengaluru" in by_name["address"].value
    assert by_name["meeting_time"].value == "10:30 AM"


def test_content_signal_outranks_misleading_filename_and_filename_alone_is_unknown():
    from document_ai.models import PageExtraction

    page = PageExtraction(1, 300, 400, "FORM MGT-7", (), PageClassification.NATIVE_TEXT, native_text="FORM MGT-7")
    assert classify_document((page,), file_name="wrong_auditor_report.pdf").predicted_type == "MGT7"
    assert classify_document((), file_name="auditor_report.pdf").predicted_type == "UNKNOWN"


def test_noisy_ocr_without_provider_confidence_remains_explicitly_unknown(tmp_path):
    path = tmp_path / "noisy.pdf"
    make_pdf(path)
    provider = MockOCR("CIN: U12345KA2020PTC123456", confidence=None)

    result = extract_document(path, ocr_provider=provider)
    cin = next(field for field in result.generic_fields if field.field_name == "cin")

    assert cin.value == "U12345KA2020PTC123456"
    assert cin.confidence is None
    assert cin.confidence_label == "UNKNOWN"
    assert cin.provider == "mock-ocr"
