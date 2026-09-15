"""Independent, page-aware heuristic extraction for supported MGT evidence."""

from datetime import date
from decimal import Decimal, InvalidOperation
import re

from core.models import DocumentRecord, ExtractedField
from services.pdf_reader import PDFReadError, read_pdf_pages

from .document_intake import identify_mgt_document

DATE_RE = r"(\d{1,2}[/-]\d{1,2}[/-]\d{4}|\d{4}[/-]\d{1,2}[/-]\d{1,2})"
MONEY_RE = r"(?:₹|INR|RS\.?)[\s]*([0-9][0-9,]*(?:\.\d+)?)"


def _source(document):
    return document.file_name or document.document_id


def _field(name, value, document, page, raw, confidence, method, candidates=None):
    return ExtractedField(name, value, _source(document), confidence, page, raw, method, candidates or [value])


def _date(value):
    value = value.replace("/", "-")
    parts = value.split("-")
    try:
        if len(parts[0]) == 4:
            return date(int(parts[0]), int(parts[1]), int(parts[2]))
        return date(int(parts[2]), int(parts[1]), int(parts[0]))
    except ValueError:
        return value


def _money(match):
    try:
        return Decimal(match.replace(",", ""))
    except (InvalidOperation, AttributeError):
        return match


def _page_field(name, value, document, page, raw, confidence=0.90, method="label_regex"):
    return _field(name, value, document, page, raw, confidence, method)


def _first(pattern, pages, flags=re.I):
    regex = re.compile(pattern, flags)
    for item in pages:
        match = regex.search(item.get("text", ""))
        if match:
            return item, match
    return None, None


def _rows(schedule, lines, document, page):
    rows = []
    for line in lines:
        match = re.search(r"(?:Member|Shareholder)\s*:\s*([^|;]+)(.*)$", line, re.I)
        if not match:
            continue
        tail = match.group(2)
        row = {"name": match.group(1).strip()}
        for label, key in (("shares", "shares"), ("percentage", "percentage"), ("promoter", "promoter")):
            value = re.search(label + r"\s*[:=]\s*([^|;]+)", tail, re.I)
            if value:
                row[key] = value.group(1).strip()
        rows.append(row)
    return rows


def extract_mgt_pages(document: DocumentRecord, pages: list[dict]) -> dict[str, ExtractedField]:
    """Extract independently from page text; context values are never consulted."""
    fields = {}
    all_text = "\n".join(p.get("text", "") for p in pages)
    identity, identity_conf = identify_mgt_document(all_text)
    fields["document_identity"] = _field("document_identity", identity, document, 1 if pages else None, identity, identity_conf, "mgt_heading")
    is_mgt7a = identity == "MGT7A_DRAFT"
    if identity in ("MGT7_DRAFT", "MGT7A_DRAFT"):
        fields["form_type"] = _field("form_type", "MGT7A" if is_mgt7a else "MGT7", document, 1, identity, 0.98, "form_heading")
    patterns = {
        "cin": (r"\bCIN\s*[:\-]?\s*([UL]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6})\b", 0.97),
        "company_name": (r"(?:Name of (?:the )?company|Company name)\s*[:\-]\s*([^\n|]+)", 0.92),
        "form_version": (r"(?:version|form date|effective from)\s*[:\-]\s*([^\n|]+)", 0.75),
    }
    for name, (pattern, confidence) in patterns.items():
        page, match = _first(pattern, pages)
        if match:
            fields[name] = _page_field(name, match.group(1).strip(), document, page["page_number"], match.group(0), confidence)
    page, match = _first(r"(?:financial year|FY)\s*[:\-]?\s*(\d{4})\s*(?:-|to|/)\s*(\d{4})", pages)
    if match:
        fields["financial_year"] = _page_field("financial_year", {"start_year": int(match.group(1)), "end_year": int(match.group(2))}, document, page["page_number"], match.group(0), .90)
    page, match = _first(r"AGM[^\n]*(?:date|held on)\s*[:\-]?\s*" + DATE_RE, pages)
    if match:
        fields["agm_date"] = _page_field("agm_date", _date(match.group(1)), document, page["page_number"], match.group(0), .90)
    page, match = _first(r"\b(AGM\s+(?:NOT\s+HELD|HELD)|NOT\s+HELD)\b", pages)
    if match:
        fields["agm_state"] = _page_field("agm_state", "NOT_HELD" if "NOT" in match.group(1).upper() else "HELD", document, page["page_number"], match.group(0), .88)
    page, match = _first(r"reasons?\s+(?:for\s+)?(?:AGM\s+)?not\s+held\s*[:\-]\s*([^\n]+)", pages)
    if match:
        fields["agm_not_held_reasons"] = _page_field("agm_not_held_reasons", match.group(1).strip(), document, page["page_number"], match.group(0), .78)
    for label, name in (("authorised", "authorised_capital"), ("issued", "issued_capital"), ("subscribed", "subscribed_capital"), ("paid[- ]?up", "paid_up_capital")):
        page, match = _first(label + r"\s+capital\s*[:\-]?\s*" + MONEY_RE, pages)
        if match:
            fields[name] = _page_field(name, _money(match.group(1)), document, page["page_number"], match.group(0), .90)
    class_rows = []
    for item in pages:
        for line in item.get("text", "").splitlines():
            m = re.search(r"Share Class\s*:\s*([^|;]+)(.*)$", line, re.I)
            if m:
                row = {"name": m.group(1).strip()}
                nominal = re.search(r"nominal\s*(?:value)?\s*[:=]\s*(?:₹|INR|RS\.?)?\s*([0-9,.]+)", m.group(2), re.I)
                shares = re.search(r"shares?\s*[:=]\s*([0-9,]+)", m.group(2), re.I)
                if nominal: row["nominal_value"] = _money(nominal.group(1))
                if shares: row["shares"] = int(shares.group(1).replace(",", ""))
                class_rows.append((item["page_number"], row, line))
    if class_rows:
        fields["share_classes"] = _field("share_classes", [r[1] for r in class_rows], document, class_rows[0][0], class_rows[0][2], .84, "share_class_row", [{"value": r[1], "page_number": r[0]} for r in class_rows])
    member_rows = []
    director_rows = []
    meeting_rows = []
    for item in pages:
        lines = item.get("text", "").splitlines()
        member_rows.extend((item["page_number"], row, line) for line in lines for row in _rows("members", [line], document, item["page_number"]))
        for line in lines:
            m = re.search(r"Director\s*:\s*([^|;]+)(.*)$", line, re.I)
            if m:
                row = {"name": m.group(1).strip()}
                for label, key in (("DIN", "din"), ("Designation", "designation"), ("Appointment", "appointment_date"), ("Cessation", "cessation_date")):
                    v = re.search(label + r"\s*[:=]\s*([^|;]+)", m.group(2), re.I)
                    if v: row[key] = _date(v.group(1).strip()) if "date" in key else v.group(1).strip()
                director_rows.append((item["page_number"], row, line))
            m = re.search(r"(?:Meeting|Board Meeting|AGM)\s*[:\-]\s*([^|;]+)(.*)$", line, re.I)
            if m and re.search(DATE_RE, m.group(1)):
                meeting_rows.append((item["page_number"], {"meeting": m.group(1).strip(), "details": m.group(2).strip()}, line))
    for key, rows, method in (("members", member_rows, "member_row"), ("directors_kmp", director_rows, "director_row"), ("meetings", meeting_rows, "meeting_row")):
        if rows:
            fields[key] = _field(key, [r[1] for r in rows], document, rows[0][0], rows[0][2], .82, method, [{"value": r[1], "page_number": r[0]} for r in rows])
    return fields


def _table_metadata(document, pages, fields):
    profiles = document.metadata.setdefault("table_profiles", {})
    text = "\n".join(p.get("text", "") for p in pages)
    for key, heading in (("members", "member"), ("directors_kmp", "director"), ("meetings", "meeting")):
        explicit_nil = bool(re.search(r"(?:nil|none|zero|no)\s+" + heading, text, re.I))
        if key in fields:
            rows = fields[key].value
            profiles[key] = {"completeness": "COMPLETE", "row_count": len(rows), "page_numbers": sorted({c["page_number"] for c in fields[key].candidate_values})}
        elif explicit_nil:
            profiles[key] = {"completeness": "COMPLETE", "row_count": 0, "page_numbers": []}
        else:
            profiles[key] = {"completeness": "UNKNOWN", "row_count": 0, "page_numbers": []}


def extract_mgt_document_evidence(document: DocumentRecord, pages=None) -> DocumentRecord:
    if document.metadata.get("intake_status") not in (None, "ACCEPTED"):
        document.metadata["extraction_error"] = "Document intake failed: " + str(document.metadata["intake_status"])
        return document
    if pages is None and not document.file_path:
        document.metadata["extraction_error"] = "No file path supplied."
        return document
    try:
        pages = pages if pages is not None else read_pdf_pages(document.file_path)
    except PDFReadError as exc:
        document.metadata["extraction_error"] = str(exc)
        return document
    document.metadata.update(pages_extracted=len(pages), raw_text_length=sum(len(p.get("text", "")) for p in pages))
    fields = extract_mgt_pages(document, pages)
    _table_metadata(document, pages, fields)
    merge_mgt_fields(document, fields)
    document.identified = bool(fields)
    return document


def extract_all_mgt_documents(context):
    """Extract uploaded MGT documents only; no context values are consulted."""
    for document in context.documents:
        if document.uploaded:
            extract_mgt_document_evidence(document)
    return context


def merge_mgt_fields(document: DocumentRecord, incoming: dict[str, ExtractedField]) -> None:
    """Retain the strongest candidate while recording every conflicting value."""
    conflicts = document.metadata.setdefault("extraction_conflicts", [])
    for name, field in incoming.items():
        existing = document.extracted_fields.get(name)
        if existing is None:
            document.extracted_fields[name] = field
            continue
        if existing.value != field.value:
            candidates = existing.candidate_values
            if existing.value not in candidates: candidates.append(existing.value)
            if field.value not in candidates: candidates.append(field.value)
            existing.candidate_values = candidates
            conflicts.append({"field_name": name, "values": list(candidates), "pages": [existing.page_number, field.page_number], "reason": "conflicting extracted candidates"})
        if field.confidence > existing.confidence:
            document.extracted_fields[name] = field
