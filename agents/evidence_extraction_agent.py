import re
from typing import Dict, List

from core.models import (
    DocumentRecord,
    ExtractedField
)

from services.pdf_reader import (
    read_pdf_text,
    read_pdf_pages,
    PDFReadError
)


# ---------------------------------------------------------
# TEXT HELPERS
# ---------------------------------------------------------

def normalize_text(text: str) -> str:
    """
    Normalize PDF-extracted text.

    Also converts common PDF ligatures such as:
    ﬁ -> fi
    ﬂ -> fl
    """
    if not text:
        return ""

    text = text.replace("ﬁ", "fi")
    text = text.replace("ﬂ", "fl")
    text = text.replace("ﬀ", "ff")
    text = text.replace("ﬃ", "ffi")
    text = text.replace("ﬄ", "ffl")

    return " ".join(
        text.lower().split()
    )


def contains_phrase(
    text: str,
    phrase: str
) -> bool:

    return phrase.lower() in text.lower()

def find_text_page(
    pages,
    search_value: str
):
    """
    Find the first page containing the supplied text.

    Returns page number or None.
    """

    if not search_value:
        return None

    target = normalize_text(
        search_value
    )

    for page in pages:

        page_text = normalize_text(
            page.get("text", "")
        )

        if target in page_text:
            return page.get(
                "page_number"
            )

    return None

def find_section_pages(
    pages,
    sections
):
    """
    Return page numbers for each detected section.

    Example:
    {
        "Balance Sheet": 2,
        "Statement of Profit and Loss": 3
    }
    """

    section_pages = {}

    for section in sections:

        page_number = find_text_page(
            pages,
            section
        )

        section_pages[section] = page_number

    return section_pages

# ---------------------------------------------------------
# SECTION DETECTION
# ---------------------------------------------------------

def detect_sections(
    text: str,
    known_sections: List[str]
) -> List[str]:

    detected = []

    normalized = normalize_text(text)

    for section in known_sections:

        if normalize_text(section) in normalized:
            detected.append(section)

    return detected


# ---------------------------------------------------------
# COMPANY NAME
# ---------------------------------------------------------

def extract_company_name(
    text: str,
    expected_company_name: str | None = None
):
    """
    MVP extraction.

    If an expected company name is supplied,
    check whether it appears in the document.

    Later this can be replaced/enhanced using
    LLM-based extraction.
    """

    if not expected_company_name:
        return None, 0.0

    if normalize_text(expected_company_name) in normalize_text(text):

        return expected_company_name, 0.98

    return None, 0.0


# ---------------------------------------------------------
# FINANCIAL YEAR
# ---------------------------------------------------------

def extract_financial_year_end(
    text: str,
    expected_end_date: str | None = None
):
    """
    Initial date search.

    expected_end_date format:
    YYYY-MM-DD
    """

    if not expected_end_date:
        return None, 0.0

    year, month, day = expected_end_date.split("-")

    possible_formats = [
        expected_end_date,
        f"{day}/{month}/{year}",
        f"{day}-{month}-{year}"
    ]

    month_names = {
        "01": "January",
        "02": "February",
        "03": "March",
        "04": "April",
        "05": "May",
        "06": "June",
        "07": "July",
        "08": "August",
        "09": "September",
        "10": "October",
        "11": "November",
        "12": "December"
    }

    month_name = month_names.get(month)

    if month_name:
        possible_formats.extend([
            f"{int(day)} {month_name} {year}",
            f"{int(day)} {month_name}, {year}",
            f"{month_name} {int(day)}, {year}"
        ])

    normalized_document = normalize_text(text)

    for value in possible_formats:

        if normalize_text(value) in normalized_document:
            return expected_end_date, 0.95

    return None, 0.0


# ---------------------------------------------------------
# SIMPLE BOOLEAN DETECTION
# ---------------------------------------------------------

def detect_auditor_qualification(
    text: str
):
    """
    MVP heuristic only.

    Later this should be replaced with a more
    context-aware document analysis layer.
    """

    normalized = normalize_text(text)

    strong_qualification_phrases = [
        "qualified opinion",
        "basis for qualified opinion",
        "adverse opinion",
        "disclaimer of opinion"
    ]

    for phrase in strong_qualification_phrases:

        if phrase in normalized:
            return True, 0.90

    if "unmodified opinion" in normalized:
        return False, 0.90

    return None, 0.50


# ---------------------------------------------------------
# SIGNATORY MATCHING
# ---------------------------------------------------------

def detect_known_signatories(
    text: str,
    expected_names: List[str]
):
    detected = []

    normalized_document = normalize_text(text)

    for name in expected_names:

        if normalize_text(name) in normalized_document:
            detected.append(name)

    if not expected_names:
        return [], 0.0

    if detected:
        return detected, 0.90

    return [], 0.60


# ---------------------------------------------------------
# FINANCIAL STATEMENTS
# ---------------------------------------------------------

def extract_financial_statement_evidence(
    document: DocumentRecord,
    text: str,
    pages,
    context
):

    fields: Dict[str, ExtractedField] = {}

    company_name, confidence = extract_company_name(
        text,
        context.company.company_name
    )

    company_page = find_text_page(
        pages,
        company_name
    )

    fields["company_name"] = ExtractedField(
        field_name="company_name",
        value=company_name,
        source_document=document.file_name or document.document_id,
        confidence=confidence,
        page_number=company_page
    )

    if context.company.financial_year:

        fy_end, confidence = extract_financial_year_end(
            text,
            context.company.financial_year.end_date
        )

        fy_page = None

        for page in pages:

            page_text = normalize_text(
                page["text"]
            )

            year = context.company.financial_year.end_date

            yyyy, mm, dd = year.split("-")

            possible_values = [
                year,
                f"{dd}/{mm}/{yyyy}",
                f"{dd}-{mm}-{yyyy}",
                f"{int(dd)} march {yyyy}"
            ]

            if any(
                    normalize_text(value) in page_text
                    for value in possible_values
            ):
                fy_page = page["page_number"]
                break

        fields["financial_year_end"] = ExtractedField(
            field_name="financial_year_end",
            value=fy_end,
            source_document=document.file_name or document.document_id,
            confidence=confidence,
            page_number=fy_page
        )

    detected_sections = detect_sections(
        text,
        [
            "Balance Sheet",
            "Statement of Profit and Loss"
        ]
    )

    section_pages = find_section_pages(
        pages,
        detected_sections
    )

    section_page = None

    for section in detected_sections:

        section_page = find_text_page(
            pages,
            section
        )

        if section_page is not None:
            break

    fields["detected_sections"] = ExtractedField(
        field_name="detected_sections",
        value=detected_sections,
        source_document=document.file_name or document.document_id,
        confidence=0.95 if detected_sections else 0.50,
        page_number=section_page
    )

    document.metadata["section_pages"] = (
        section_pages
    )

    expected_signatories = [
        signatory.name
        for signatory
        in context.financial_statement_signatories
    ]

    names, confidence = detect_known_signatories(
        text,
        expected_signatories
    )

    signatory_page = None

    if names:
        signatory_page = find_text_page(
            pages,
            names[0]
        )

    fields["signatory_names"] = ExtractedField(
        field_name="signatory_names",
        value=names,
        source_document=document.file_name or document.document_id,
        confidence=confidence,
        page_number=signatory_page
    )

    return fields

def extract_board_report_evidence(
    document: DocumentRecord,
    text: str,
    pages,
    context
):

    fields = {}

    normalized = normalize_text(text)

    identity = None
    identity_confidence = 0.50

    board_report_terms = [
        "board's report",
        "boards report",
        "directors' report",
        "directors report"
    ]


    for term in board_report_terms:

        if term in normalized:
            identity = "Board's Report"
            identity_confidence = 0.95
            break
    identity_page = find_text_page(
        pages,
        identity
    )


    fields["document_identity"] = ExtractedField(
        field_name="document_identity",
        value=identity,
        source_document=document.file_name or document.document_id,
        confidence=identity_confidence,
        page_number=identity_page
    )

    expected_signatories = [
        signatory.name
        for signatory
        in context.board_report_signatories
    ]

    names, confidence = detect_known_signatories(
        text,
        expected_signatories
    )

    signatory_page = None

    if names:
        signatory_page = find_text_page(
            pages,
            names[0]
        )

    fields["signatory_names"] = ExtractedField(
        field_name="signatory_names",
        value=names,
        source_document=document.file_name or document.document_id,
        confidence=confidence,
        page_number=signatory_page
    )

    return fields

def extract_auditors_report_evidence(
    document: DocumentRecord,
    text: str,
    pages,
    context
):

    fields = {}

    detected_sections = detect_sections(
        text,
        [
            "Independent Auditor's Report",
            "Opinion",
            "Basis for Qualified Opinion",
            "Qualified Opinion"
        ]
    )

    section_page = None

    for section in detected_sections:
        section_page = find_text_page(
            pages,
            section
        )

        if section_page is not None:
            break

    fields["detected_sections"] = ExtractedField(
        field_name="detected_sections",
        value=detected_sections,
        source_document=document.file_name or document.document_id,
        confidence=0.94 if detected_sections else 0.50,
        page_number=section_page
    )

    if context.auditor:

        auditor_name, confidence = extract_company_name(
            text,
            context.auditor.name
        )

        auditor_page = find_text_page(
            pages,
            auditor_name
        )

        fields["auditor_name"] = ExtractedField(
            field_name="auditor_name",
            value=auditor_name,
            source_document=document.file_name or document.document_id,
            confidence=confidence,
            page_number=auditor_page
        )

    qualification, confidence = (
        detect_auditor_qualification(text)
    )

    qualification_page = None

    qualification_phrases = [
        "qualified opinion",
        "basis for qualified opinion",
        "adverse opinion",
        "disclaimer of opinion",
        "unmodified opinion"
    ]

    for phrase in qualification_phrases:

        qualification_page = find_text_page(
            pages,
            phrase
        )

        if qualification_page is not None:
            break

    fields["qualification_present"] = ExtractedField(
        field_name="qualification_present",
        value=qualification,
        source_document=document.file_name or document.document_id,
        confidence=confidence,
        page_number=qualification_page
    )

    return fields

def extract_document_evidence(
    document: DocumentRecord,
    context
) -> DocumentRecord:

    intake_status = document.metadata.get(
        "intake_status"
    )

    if intake_status and intake_status != "ACCEPTED":
        document.metadata["extraction_error"] = (
            f"Document intake failed: {intake_status}"
        )

        return document

    if not document.file_path:
        document.metadata["extraction_error"] = "No file path supplied."
        return document

    try:
        text = read_pdf_text(
            document.file_path
        )

        pages = read_pdf_pages(
            document.file_path
        )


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
            context
        )

    elif document.document_type == "BOARD_REPORT":

        fields = extract_board_report_evidence(
            document,
            text,
            pages,
            context
        )

    elif document.document_type == "AUDITORS_REPORT":

        fields = extract_auditors_report_evidence(
            document,
            text,
            pages,
            context
        )

    else:
        fields = {}

    document.extracted_fields.update(fields)

    document.identified = len(fields) > 0

    return document


def extract_all_aoc4_documents(
    context
):

    for document in context.documents:

        if not document.uploaded:
            continue

        extract_document_evidence(
            document,
            context
        )

    return context