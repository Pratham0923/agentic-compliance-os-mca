"""Orchestration for deterministic AOC-4 document evidence extraction."""

from typing import Dict

from core.models import DocumentRecord, ExtractedField
from domains.mca.compliance.aoc4.evidence_extraction import (
    OPINION_ADVERSE,
    OPINION_DISCLAIMER,
    OPINION_QUALIFIED,
    OPINION_UNMODIFIED,
    classify_auditor_opinion,
    detect_sections,
    extract_aoc1_evidence,
    extract_auditor_identity,
    extract_board_issue_responses,
    extract_board_response,
    extract_company_name,
    extract_financial_year_end,
    extract_modified_opinion_issues,
    extract_signatories,
    find_section_pages,
    find_text_page,
    normalize_text,
)
from services.pdf_reader import PDFReadError, read_pdf_pages, read_pdf_text


def _source(document: DocumentRecord) -> str:
    return document.file_name or document.document_id


def _section_field(
    document: DocumentRecord,
    text: str,
    pages,
    known_sections,
    confidence_when_found: float,
) -> ExtractedField:
    sections = detect_sections(text, known_sections)
    section_pages = find_section_pages(pages, sections)
    document.metadata["section_pages"] = section_pages
    first_page = next(
        (
            section_pages[section]
            for section in sections
            if section_pages[section] is not None
        ),
        None,
    )
    return ExtractedField(
        field_name="detected_sections",
        value=sections,
        source_document=_source(document),
        confidence=confidence_when_found if sections else 0.50,
        page_number=first_page,
        raw_text=sections[0] if sections else None,
        extraction_method="known_section_heading",
        candidate_values=[
            {
                "value": section,
                "page_number": section_pages[section],
            }
            for section in sections
        ],
    )


def extract_financial_statement_evidence(
    document: DocumentRecord,
    text: str,
    pages,
    context=None,
) -> Dict[str, ExtractedField]:
    del context
    return {
        "company_name": extract_company_name(pages, _source(document)),
        "financial_year_end": extract_financial_year_end(
            pages,
            _source(document),
        ),
        "detected_sections": _section_field(
            document,
            text,
            pages,
            [
                "Balance Sheet",
                "Statement of Profit and Loss",
                "Notes to Accounts",
                "Cash Flow Statement",
                "Statement of Changes in Equity",
            ],
            0.95,
        ),
        "signatory_names": extract_signatories(
            pages,
            _source(document),
        ),
    }


def extract_board_report_evidence(
    document: DocumentRecord,
    text: str,
    pages,
    context=None,
) -> Dict[str, ExtractedField]:
    del context
    normalized = normalize_text(text)
    terms = (
        "board's report",
        "boards report",
        "directors' report",
        "directors report",
    )
    identity = next(
        ("Board's Report" for term in terms if term in normalized),
        None,
    )
    identity_page = find_text_page(pages, identity)
    return {
        "document_identity": ExtractedField(
            field_name="document_identity",
            value=identity,
            source_document=_source(document),
            confidence=0.95 if identity else 0.50,
            page_number=identity_page,
            raw_text=identity,
            extraction_method="board_report_heading",
        ),
        "signatory_names": extract_signatories(
            pages,
            _source(document),
        ),
        "auditor_qualification_response_present": extract_board_response(
            pages,
            _source(document),
        ),
        "board_issue_responses": extract_board_issue_responses(
            pages,
            _source(document),
        ),
    }


def extract_auditors_report_evidence(
    document: DocumentRecord,
    text: str,
    pages,
    context=None,
) -> Dict[str, ExtractedField]:
    del context
    fields = {
        "detected_sections": _section_field(
            document,
            text,
            pages,
            [
                "Independent Auditor's Report",
                "Opinion",
                "Basis for Qualified Opinion",
                "Qualified Opinion",
                "Adverse Opinion",
                "Disclaimer of Opinion",
            ],
            0.94,
        ),
    }
    fields.update(extract_auditor_identity(pages, _source(document)))
    opinion = classify_auditor_opinion(pages, _source(document))
    fields["auditor_opinion"] = opinion
    fields["modified_opinion_issues"] = extract_modified_opinion_issues(
        pages,
        _source(document),
    )

    if opinion.value in {
        OPINION_QUALIFIED,
        OPINION_ADVERSE,
        OPINION_DISCLAIMER,
    }:
        legacy_value = True
    elif opinion.value == OPINION_UNMODIFIED:
        legacy_value = False
    else:
        legacy_value = None
    fields["qualification_present"] = ExtractedField(
        field_name="qualification_present",
        value=legacy_value,
        source_document=_source(document),
        confidence=opinion.confidence,
        page_number=opinion.page_number,
        raw_text=opinion.raw_text,
        extraction_method="derived_from_auditor_opinion",
        candidate_values=opinion.candidate_values,
    )
    return fields


def _merge_extracted_fields(
    document: DocumentRecord,
    fields: Dict[str, ExtractedField],
) -> None:
    """Keep stronger evidence and enrich equal-strength missing provenance."""
    for field_name, incoming in fields.items():
        existing = document.extracted_fields.get(field_name)
        if existing is None or incoming.confidence > existing.confidence:
            document.extracted_fields[field_name] = incoming
            continue
        if incoming.confidence != existing.confidence:
            continue
        if existing.page_number is None and incoming.page_number is not None:
            existing.page_number = incoming.page_number
        if existing.raw_text is None and incoming.raw_text is not None:
            existing.raw_text = incoming.raw_text
        if (
            existing.extraction_method is None
            and incoming.extraction_method is not None
        ):
            existing.extraction_method = incoming.extraction_method
        if not existing.candidate_values and incoming.candidate_values:
            existing.candidate_values = incoming.candidate_values


def extract_document_evidence(
    document: DocumentRecord,
    context=None,
) -> DocumentRecord:
    del context
    intake_status = document.metadata.get("intake_status")
    if intake_status and intake_status != "ACCEPTED":
        document.metadata["extraction_error"] = (
            f"Document intake failed: {intake_status}"
        )
        return document
    if not document.file_path:
        document.metadata["extraction_error"] = "No file path supplied."
        return document

    try:
        text = read_pdf_text(document.file_path)
        pages = read_pdf_pages(document.file_path)
    except PDFReadError as exc:
        document.metadata["extraction_error"] = str(exc)
        return document

    document.metadata["raw_text_length"] = len(text)
    document.metadata["pages_extracted"] = len(pages)

    if document.document_type == "FINANCIAL_STATEMENTS":
        fields = extract_financial_statement_evidence(
            document,
            text,
            pages,
        )
    elif document.document_type == "BOARD_REPORT":
        fields = extract_board_report_evidence(
            document,
            text,
            pages,
        )
    elif document.document_type == "AUDITORS_REPORT":
        fields = extract_auditors_report_evidence(
            document,
            text,
            pages,
        )
    elif document.document_type == "AOC_1":
        fields = extract_aoc1_evidence(
            pages,
            _source(document),
        )
    else:
        fields = {}

    _merge_extracted_fields(document, fields)
    document.identified = bool(fields)
    return document


def extract_all_aoc4_documents(context):
    for document in context.documents:
        if document.uploaded:
            extract_document_evidence(document)
    return context
