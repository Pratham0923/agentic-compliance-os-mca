"""Independent, page-aware heuristic extraction for ESIC contribution evidence."""

from datetime import date
from decimal import Decimal, InvalidOperation
import re

from core.models import DocumentRecord, ExtractedField
from domains.esic.compliance.contribution.document_intake import (
    SUPPORTED_DOCUMENT_TYPES,
)
from services.pdf_reader import PDFReadError, read_pdf_pages


DATE_RE = r"(\d{1,2}[/-]\d{1,2}[/-]\d{4}|\d{4}[/-]\d{1,2}[/-]\d{1,2})"

MONEY_RE = (
    r"(?:₹|INR|RS\.?)"
    r"[\s]*([0-9][0-9,]*(?:\.\d+)?)"
)


def _source(document):
    return document.file_name or document.document_id


def _field(
    name,
    value,
    document,
    page,
    raw,
    confidence,
    method,
    candidates=None,
):
    return ExtractedField(
        name,
        value,
        _source(document),
        confidence,
        page,
        raw,
        method,
        candidates or [value],
    )


def _date(value):
    """Convert supported date formats into a date object."""

    value = value.replace("/", "-")
    parts = value.split("-")

    try:
        if len(parts[0]) == 4:
            return date(
                int(parts[0]),
                int(parts[1]),
                int(parts[2]),
            )

        return date(
            int(parts[2]),
            int(parts[1]),
            int(parts[0]),
        )

    except ValueError:
        return value


def _money(value):
    """Convert a monetary string into Decimal."""

    try:
        return Decimal(value.replace(",", ""))
    except (InvalidOperation, AttributeError):
        return value


def _first(pattern, pages, flags=re.I):
    """Return the first matching page and regex match."""

    regex = re.compile(pattern, flags)

    for item in pages:
        match = regex.search(
            item.get("text", "")
        )

        if match:
            return item, match

    return None, None


def _page_field(
    name,
    value,
    document,
    page,
    raw,
    confidence=0.90,
    method="label_regex",
):
    return _field(
        name,
        value,
        document,
        page,
        raw,
        confidence,
        method,
    )


def extract_employee_register_pages(
    document: DocumentRecord,
    pages: list[dict],
) -> dict[str, ExtractedField]:
    """Extract labelled fields from an ESIC employee register."""

    fields = {}

    patterns = {
        "employer_code": (
            r"(?:Employer\s*(?:Code|Number|No\.?)|Employer\s*ID)"
            r"\s*[:\-]?\s*([A-Z0-9/-]+)",
            0.95,
        ),
        "ip_number": (
            r"(?:IP\s*(?:Number|No\.?)|Insurance\s*(?:Number|No\.?))"
            r"\s*[:\-]?\s*([A-Z0-9/-]+)",
            0.95,
        ),
        "employee_name": (
            r"(?:Employee\s*Name|Name\s*of\s*(?:Employee|IP))"
            r"\s*[:\-]\s*([^\n|]+)",
            0.92,
        ),
        "contribution_month": (
            r"(?:Contribution\s*Month|Contribution\s*Period|Month)"
            r"\s*[:\-]?\s*([0-9]{4}[-/][0-9]{1,2})",
            0.92,
        ),
    }

    for name, (pattern, confidence) in patterns.items():

        page, match = _first(
            pattern,
            pages,
        )

        if match:
            fields[name] = _page_field(
                name,
                match.group(1).strip(),
                document,
                page["page_number"],
                match.group(0),
                confidence,
            )

    page, match = _first(
        r"(?:Wage|Gross\s*Wage|Monthly\s*Wages?)"
        r"\s*[:\-]?\s*" + MONEY_RE,
        pages,
    )

    if match:
        fields["wage"] = _page_field(
            "wage",
            _money(match.group(1)),
            document,
            page["page_number"],
            match.group(0),
            0.92,
        )

    page, match = _first(
        r"(?:Days\s*Worked|Working\s*Days|No\.?\s*of\s*Days)"
        r"\s*[:\-]?\s*(\d{1,2})",
        pages,
    )

    if match:
        fields["days_worked"] = _page_field(
            "days_worked",
            int(match.group(1)),
            document,
            page["page_number"],
            match.group(0),
            0.92,
        )

    register_rows = extract_employee_register_rows(
        document,
        pages,
    )

    if register_rows is not None:
        fields["employee_register_rows"] = register_rows

    return fields


def extract_contribution_rows(
    document: DocumentRecord,
    pages: list[dict],
) -> ExtractedField | None:
    """Extract multiple employee contribution rows from an ESIC statement."""

    rows = []

    for item in pages:
        page_number = item["page_number"]

        for line in item.get("text", "").splitlines():

            # Expected row format:
            #
            # IP: 1001 | Name: Ravi Kumar | Wage: ₹20,000 |
            # Days: 26 | Employee Contribution: ₹150 |
            # Employer Contribution: ₹650

            ip_match = re.search(
                r"(?:IP|IP Number|Insurance Number)"
                r"\s*[:=]\s*([A-Z0-9/-]+)",
                line,
                re.I,
            )

            if not ip_match:
                continue

            name_match = re.search(
                r"(?:Employee Name|Name)"
                r"\s*[:=]\s*([^|;]+)",
                line,
                re.I,
            )

            wage_match = re.search(
                r"(?:Wage|Gross Wage)"
                r"\s*[:=]\s*" + MONEY_RE,
                line,
                re.I,
            )

            days_match = re.search(
                r"(?:Days Worked|Working Days|Days)"
                r"\s*[:=]\s*(\d{1,2})",
                line,
                re.I,
            )

            employee_match = re.search(
                r"(?:Employee Contribution|Employee Share)"
                r"\s*[:=]\s*" + MONEY_RE,
                line,
                re.I,
            )

            employer_match = re.search(
                r"(?:Employer Contribution|Employer Share)"
                r"\s*[:=]\s*" + MONEY_RE,
                line,
                re.I,
            )
            total_match = re.search(
                r"(?:Total Contribution|Total Share)"
                r"\s*[:=]\s*" + MONEY_RE,
                line,
                re.I,
            )

            # Only accept a row when all compliance-critical
            # employee values are present.
            if not all(
                (
                    name_match,
                    wage_match,
                    days_match,
                    employee_match,
                    employer_match,
                )
            ):
                continue

            row = {
                "ip_number": ip_match.group(1).strip(),
                "employee_name": name_match.group(1).strip(),
                "wage": _money(wage_match.group(1)),
                "days_worked": int(days_match.group(1)),
                "employee_contribution": _money(
                    employee_match.group(1)
                ),
                "employer_contribution": _money(
                    employer_match.group(1)
                ),
            }
            if total_match:
                row["total_contribution"] = _money(total_match.group(1))

            rows.append(
                (
                    page_number,
                    row,
                    line,
                )
            )

    if not rows:
        return None

    return _field(
        "employee_contribution_rows",
        [row[1] for row in rows],
        document,
        rows[0][0],
        rows[0][2],
        0.90,
        "contribution_row",
        [
            {
                "value": row[1],
                "page_number": row[0],
            }
            for row in rows
        ],
    )
def extract_employee_register_rows(
    document: DocumentRecord,
    pages: list[dict],
) -> ExtractedField | None:
    """Extract multiple employee rows from an ESIC employee register."""

    rows = []

    for item in pages:
        page_number = item["page_number"]

        for line in item.get("text", "").splitlines():

            # Expected row format:
            # IP: 1001 | Name: Ravi Kumar | Wage: ₹20,000 | Days: 26

            ip_match = re.search(
                r"(?:IP|IP Number|Insurance Number)"
                r"\s*[:=]\s*([A-Z0-9/-]+)",
                line,
                re.I,
            )

            if not ip_match:
                continue

            name_match = re.search(
                r"(?:Employee Name|Name)"
                r"\s*[:=]\s*([^|;]+)",
                line,
                re.I,
            )

            wage_match = re.search(
                r"(?:Wage|Gross Wage)"
                r"\s*[:=]\s*" + MONEY_RE,
                line,
                re.I,
            )

            days_match = re.search(
                r"(?:Days Worked|Working Days|Days)"
                r"\s*[:=]\s*(\d{1,2})",
                line,
                re.I,
            )

            if not all(
                (
                    name_match,
                    wage_match,
                    days_match,
                )
            ):
                continue

            row = {
                "ip_number": ip_match.group(1).strip(),
                "employee_name": name_match.group(1).strip(),
                "wage": _money(wage_match.group(1)),
                "days_worked": int(days_match.group(1)),
            }

            rows.append(
                (
                    page_number,
                    row,
                    line,
                )
            )

    if not rows:
        return None

    return _field(
        "employee_register_rows",
        [row[1] for row in rows],
        document,
        rows[0][0],
        rows[0][2],
        0.90,
        "employee_register_row",
        [
            {
                "value": row[1],
                "page_number": row[0],
            }
            for row in rows
        ],
    )
def extract_monthly_contribution_pages(
    document: DocumentRecord,
    pages: list[dict],
) -> dict[str, ExtractedField]:
    """Extract labelled fields from an ESIC monthly contribution statement."""

    fields = {}

    patterns = {
        "employer_code": (
            r"(?:Employer\s*(?:Code|Number|No\.?)|Employer\s*ID)"
            r"\s*[:\-]?\s*([A-Z0-9/-]+)",
            0.95,
        ),
        "contribution_month": (
            r"(?:Contribution\s*Month|Contribution\s*Period|Month)"
            r"\s*[:\-]?\s*([0-9]{4}[-/][0-9]{1,2})",
            0.92,
        ),
        "ip_number": (
            r"(?:IP\s*(?:Number|No\.?)|Insurance\s*(?:Number|No\.?))"
            r"\s*[:\-]?\s*([A-Z0-9/-]+)",
            0.95,
        ),
        "employee_name": (
            r"(?:Employee\s*Name|Name\s*of\s*(?:Employee|IP))"
            r"\s*[:\-]\s*([^\n|]+)",
            0.92,
        ),
    }

    for name, (pattern, confidence) in patterns.items():

        page, match = _first(
            pattern,
            pages,
        )

        if match:
            fields[name] = _page_field(
                name,
                match.group(1).strip(),
                document,
                page["page_number"],
                match.group(0),
                confidence,
            )

    monetary_patterns = {
        "wage": r"(?:Wage|Gross\s*Wage|Monthly\s*Wages?)",
        "employee_contribution": (
            r"(?:Employee\s*Contribution|Employee\s*Share)"
        ),
        "employer_contribution": (
            r"(?:Employer\s*Contribution|Employer\s*Share)"
        ),
    }

    for name, label in monetary_patterns.items():
        page, match = _first(
            label + r"\s*[:\-]?\s*" + MONEY_RE,
            pages,
        )
        if match:
            fields[name] = _page_field(
                name,
                _money(match.group(1)),
                document,
                page["page_number"],
                match.group(0),
                0.92,
            )

    total_patterns = {
        "employee_contribution_total": (
            r"(?:Total\s*Employee\s*Contribution|Employee\s*Contribution\s*Total)"
        ),
        "employer_contribution_total": (
            r"(?:Total\s*Employer\s*Contribution|Employer\s*Contribution\s*Total)"
        ),
        "grand_total": r"(?:Grand\s*Total|Total\s*Contribution)",
    }
    for name, label in total_patterns.items():
        page, match = _first(
            label + r"\s*[:\-]?\s*" + MONEY_RE,
            pages,
        )
        if match:
            fields[name] = _page_field(
                name,
                _money(match.group(1)),
                document,
                page["page_number"],
                match.group(0),
                0.92,
            )

    page, match = _first(
        r"(?:Days\s*Worked|Working\s*Days|No\.?\s*of\s*Days)"
        r"\s*[:\-]?\s*(\d{1,2})",
        pages,
    )

    if match:
        fields["days_worked"] = _page_field(
            "days_worked",
            int(match.group(1)),
            document,
            page["page_number"],
            match.group(0),
            0.92,
        )

    contribution_rows = extract_contribution_rows(
        document,
        pages,
    )

    if contribution_rows is not None:
        fields["employee_contribution_rows"] = (
            contribution_rows
        )

    return fields


def extract_challan_pages(
    document: DocumentRecord,
    pages: list[dict],
) -> dict[str, ExtractedField]:
    """Extract ESIC challan evidence."""

    fields = {}

    patterns = {
        "employer_code": (
            r"(?:Employer\s*(?:Code|Number|No\.?)|Employer\s*ID)"
            r"\s*[:\-]?\s*([A-Z0-9/-]+)",
            0.95,
        ),
        "contribution_month": (
            r"(?:Contribution\s*Month|Contribution\s*Period|Month)"
            r"\s*[:\-]?\s*([0-9]{4}[-/][0-9]{1,2})",
            0.92,
        ),
        "challan_number": (
            r"(?:Challan\s*(?:Number|No\.?|ID))"
            r"\s*[:\-]?\s*([A-Z0-9/-]+)",
            0.95,
        ),
        "payment_status": (
            r"(?:Payment\s*Status|Challan\s*Status)"
            r"\s*[:\-]?\s*([A-Z ]+)",
            0.90,
        ),
    }

    for name, (pattern, confidence) in patterns.items():

        page, match = _first(
            pattern,
            pages,
        )

        if match:
            fields[name] = _page_field(
                name,
                match.group(1).strip(),
                document,
                page["page_number"],
                match.group(0),
                confidence,
            )

    page, match = _first(
        r"(?:Challan\s*Amount|Total\s*Contribution|Total\s*Amount)"
        r"\s*[:\-]?\s*" + MONEY_RE,
        pages,
    )

    if match:
        fields["challan_amount"] = _page_field(
            "challan_amount",
            _money(match.group(1)),
            document,
            page["page_number"],
            match.group(0),
            0.94,
        )

    return fields


def extract_payment_proof_pages(
    document: DocumentRecord,
    pages: list[dict],
) -> dict[str, ExtractedField]:
    """Extract ESIC payment proof evidence."""

    fields = {}

    patterns = {
        "employer_code": (
            r"(?:Employer\s*(?:Code|Number|No\.?)|Employer\s*ID)"
            r"\s*[:\-]?\s*([A-Z0-9/-]+)",
            0.95,
        ),
        "contribution_month": (
            r"(?:Contribution\s*Month|Contribution\s*Period|Month)"
            r"\s*[:\-]?\s*([0-9]{4}[-/][0-9]{1,2})",
            0.92,
        ),
        "payment_reference": (
            r"(?:Payment\s*(?:Reference|Ref\.?|ID)|Transaction\s*(?:ID|Reference|No\.?))"
            r"\s*[:\-]?\s*([A-Z0-9/-]+)",
            0.94,
        ),
        "challan_number": (
            r"(?:Challan\s*(?:Number|No\.?|ID))"
            r"\s*[:\-]?\s*([A-Z0-9/-]+)",
            0.95,
        ),
        "payment_status": (
            r"(?:Payment\s*Status|Transaction\s*Status)"
            r"\s*[:\-]?\s*([A-Z ]+)",
            0.90,
        ),
    }

    for name, (pattern, confidence) in patterns.items():

        page, match = _first(
            pattern,
            pages,
        )

        if match:
            fields[name] = _page_field(
                name,
                match.group(1).strip(),
                document,
                page["page_number"],
                match.group(0),
                confidence,
            )

    page, match = _first(
        r"(?:Payment\s*Amount|Amount\s*Paid|Transaction\s*Amount)"
        r"\s*[:\-]?\s*" + MONEY_RE,
        pages,
    )

    if match:
        fields["payment_amount"] = _page_field(
            "payment_amount",
            _money(match.group(1)),
            document,
            page["page_number"],
            match.group(0),
            0.94,
        )

    page, match = _first(
        r"(?:Payment\s*Date|Transaction\s*Date|Date\s*of\s*Payment)"
        r"\s*[:\-]?\s*" + DATE_RE,
        pages,
    )

    if match:
        fields["payment_date"] = _page_field(
            "payment_date",
            _date(match.group(1)),
            document,
            page["page_number"],
            match.group(0),
            0.94,
        )

    return fields


def merge_esic_fields(
    document: DocumentRecord,
    incoming: dict[str, ExtractedField],
) -> None:
    """Retain strongest evidence and record extraction conflicts."""

    conflicts = document.metadata.setdefault(
        "extraction_conflicts",
        [],
    )

    for name, field in incoming.items():

        existing = document.extracted_fields.get(name)

        if existing is None:
            document.extracted_fields[name] = field
            continue

        if existing.value != field.value:

            candidates = existing.candidate_values

            if existing.value not in candidates:
                candidates.append(existing.value)

            if field.value not in candidates:
                candidates.append(field.value)

            existing.candidate_values = candidates

            conflicts.append(
                {
                    "field_name": name,
                    "values": list(candidates),
                    "pages": [
                        existing.page_number,
                        field.page_number,
                    ],
                    "reason": "conflicting extracted candidates",
                }
            )

        if field.confidence > existing.confidence:
            document.extracted_fields[name] = field


def extract_esic_document_evidence(
    document: DocumentRecord,
    pages=None,
) -> DocumentRecord:
    """Extract evidence from one ESIC document."""

    intake_status = document.metadata.get(
        "intake_status"
    )

    if intake_status not in (None, "ACCEPTED"):
        document.metadata["extraction_error"] = (
            "Document intake failed: "
            + str(intake_status)
        )
        return document

    if pages is None and not document.file_path:
        document.metadata["extraction_error"] = (
            "No file path supplied."
        )
        return document

    try:
        pages = (
            pages
            if pages is not None
            else read_pdf_pages(document.file_path)
        )

    except PDFReadError as exc:
        document.metadata["extraction_error"] = str(exc)
        return document

    document.metadata.update(
        pages_extracted=len(pages),
        raw_text_length=sum(
            len(page.get("text", ""))
            for page in pages
        ),
    )

    if document.document_type == "ESIC_EMPLOYEE_REGISTER":

        fields = extract_employee_register_pages(
            document,
            pages,
        )

    elif document.document_type == "ESIC_MONTHLY_CONTRIBUTION":

        fields = extract_monthly_contribution_pages(
            document,
            pages,
        )

    elif document.document_type == "ESIC_CHALLAN":

        fields = extract_challan_pages(
            document,
            pages,
        )

    elif document.document_type == "ESIC_PAYMENT_PROOF":

        fields = extract_payment_proof_pages(
            document,
            pages,
        )

    else:
        fields = {}

    merge_esic_fields(
        document,
        fields,
    )

    document.identified = bool(fields)

    return document


def extract_all_esic_documents(context):
    """Extract uploaded ESIC documents only."""

    for document in context.documents:

        if (
            document.uploaded
            and document.document_type in SUPPORTED_DOCUMENT_TYPES
        ):
            extract_esic_document_evidence(
                document
            )

    return context
