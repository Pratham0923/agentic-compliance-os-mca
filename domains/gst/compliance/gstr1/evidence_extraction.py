"""
domains/gst/compliance/gstr1/evidence_extraction.py

Performs independent extraction of GSTR-1 facts from return documents and tables.
Extracts header facts (GSTIN, return period, ARN), summary totals, and line-item
records (B2B invoices, credit/debit notes) using structured tabular and regex patterns.
Preserves page numbers, candidate values, confidence, and provenance.
"""

import re
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional, Tuple

from core.models import ExtractedField
from domains.gst.compliance.gstr1.schema import (
    GSTR1DocumentType,
    GSTR1Evidence,
    GSTR1Facts,
    GSTR1InvoiceItem,
    GSTR1SummaryTotals,
    GSTR1SupplyType,
)
from domains.gst.context import GSTPeriod

GSTIN_REGEX = re.compile(
    r"\b[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}\b"
)
DATE_REGEX = re.compile(r"\b(\d{2})[/.-](\d{2})[/.-](\d{4})\b")
PERIOD_REGEX = re.compile(r"\b(0[1-9]|1[0-2])(20\d{2})\b")
ARN_REGEX = re.compile(r"\bAA[0-9]{13}[0-9A-Z]{1}\b")


def _parse_decimal(val: Any) -> Decimal:
    """Safely parses numbers, currencies, or strings into Decimal."""
    if val is None:
        return Decimal("0.00")
    if isinstance(val, (int, float, Decimal)):
        return Decimal(str(val))
    cleaned = str(val).strip().replace(",", "").replace("₹", "").replace(" ", "")
    try:
        return Decimal(cleaned)
    except (InvalidOperation, ValueError):
        return Decimal("0.00")


def _parse_date(date_str: Optional[str]) -> Optional[date]:
    """Parses date string into datetime.date."""
    if not date_str:
        return None
    match = DATE_REGEX.search(str(date_str))
    if match:
        day, month, year = match.groups()
        try:
            return date(int(year), int(month), int(day))
        except ValueError:
            return None
    return None


def extract_header_facts(
    evidence: GSTR1Evidence,
) -> Tuple[GSTR1Facts, Dict[str, ExtractedField]]:
    """Extracts top-level return metadata (GSTIN, period, filing status, ARN)."""
    facts = GSTR1Facts()
    extracted_fields: Dict[str, ExtractedField] = {}

    for page_num, text in evidence.raw_text_by_page.items():
        if not text:
            continue

        # GSTIN Extraction
        if "gstin" not in extracted_fields:
            match = GSTIN_REGEX.search(text)
            if match:
                val = match.group(0)
                extracted_fields["gstin"] = ExtractedField(
                    field_name="gstin",
                    value=val,
                    raw_value=val,
                    page_number=page_num,
                    confidence=0.95,
                )
                facts.gstin = val

        # ARN Extraction
        if "arn" not in extracted_fields:
            arn_match = ARN_REGEX.search(text)
            if arn_match:
                arn_val = arn_match.group(0)
                extracted_fields["arn"] = ExtractedField(
                    field_name="arn",
                    value=arn_val,
                    raw_value=arn_val,
                    page_number=page_num,
                    confidence=0.95,
                )
                facts.arn = arn_val
                facts.filing_status = "FILED"

        # Tax Period Extraction
        if "period_code" not in extracted_fields:
            p_match = PERIOD_REGEX.search(text)
            if p_match:
                period_code = p_match.group(0)
                m, y = int(p_match.group(1)), int(p_match.group(2))
                fy = f"{y}-{str(y+1)[2:]}" if m > 3 else f"{y-1}-{str(y)[2:]}"
                period_obj = GSTPeriod(
                    period_code=period_code,
                    financial_year=fy,
                    month=m,
                    year=y,
                )
                extracted_fields["period_code"] = ExtractedField(
                    field_name="period_code",
                    value=period_code,
                    raw_value=period_code,
                    page_number=page_num,
                    confidence=0.90,
                )
                facts.tax_period = period_obj

    return facts, extracted_fields


def extract_table_invoices(
    raw_tables: List[Dict[str, Any]],
) -> List[GSTR1InvoiceItem]:
    """
    Parses table dictionaries extracted via Document AI into typed GSTR1InvoiceItem objects.
    Expects tables with headers matching invoice registers or GSTR-1 sections.
    """
    invoices: List[GSTR1InvoiceItem] = []

    for table_data in raw_tables:
        rows = table_data.get("rows", [])
        page_num = table_data.get("page_number", 1)

        for row in rows:
            inv_num = (
                row.get("invoice_number")
                or row.get("inv_no")
                or row.get("document_number")
            )
            if not inv_num:
                continue

            inv_date_raw = row.get("invoice_date") or row.get("inv_date")
            taxable_val = _parse_decimal(row.get("taxable_value") or row.get("taxable_val"))
            igst_val = _parse_decimal(row.get("igst") or row.get("igst_amount"))
            cgst_val = _parse_decimal(row.get("cgst") or row.get("cgst_amount"))
            sgst_val = _parse_decimal(row.get("sgst") or row.get("sgst_amount"))
            cess_val = _parse_decimal(row.get("cess") or row.get("cess_amount"))
            total_val = _parse_decimal(row.get("total_value") or row.get("invoice_value"))

            if total_val == Decimal("0.00") and taxable_val > Decimal("0.00"):
                total_val = taxable_val + igst_val + cgst_val + sgst_val + cess_val

            doc_type_raw = str(row.get("document_type", "")).upper()
            if "CREDIT" in doc_type_raw or "CN" in doc_type_raw:
                doc_type = GSTR1DocumentType.CREDIT_NOTE
            elif "DEBIT" in doc_type_raw or "DN" in doc_type_raw:
                doc_type = GSTR1DocumentType.DEBIT_NOTE
            else:
                doc_type = GSTR1DocumentType.INVOICE

            recipient_gstin = row.get("recipient_gstin") or row.get("receiver_gstin")
            supply_type = (
                GSTR1SupplyType.B2B
                if recipient_gstin
                else GSTR1SupplyType.B2CS
            )

            invoices.append(
                GSTR1InvoiceItem(
                    invoice_number=str(inv_num),
                    invoice_date=_parse_date(inv_date_raw),
                    recipient_gstin=recipient_gstin,
                    recipient_name=row.get("recipient_name"),
                    supply_type=supply_type,
                    document_type=doc_type,
                    pos_state_code=row.get("pos") or row.get("place_of_supply"),
                    taxable_value=taxable_val,
                    igst_amount=igst_val,
                    cgst_amount=cgst_val,
                    sgst_amount=sgst_val,
                    cess_amount=cess_val,
                    total_invoice_value=total_val,
                    page_number=page_num,
                    raw_text=str(row),
                )
            )

    return invoices


def extract_gstr1_facts(evidence: GSTR1Evidence) -> GSTR1Facts:
    """
    Main extraction coordinator for GSTR-1 evidence.
    Combines header text extraction and structured table parsing.
    """
    facts, extracted_fields = extract_header_facts(evidence)

    # Extract invoice rows from tabular extractions
    all_records = extract_table_invoices(evidence.raw_tables)
    invoices: List[GSTR1InvoiceItem] = []
    credit_debit_notes: List[GSTR1InvoiceItem] = []

    for item in all_records:
        if item.document_type in (GSTR1DocumentType.CREDIT_NOTE, GSTR1DocumentType.DEBIT_NOTE):
            credit_debit_notes.append(item)
        else:
            invoices.append(item)

    facts.invoices = invoices
    facts.credit_debit_notes = credit_debit_notes

    # If evidence supplies a declared summary section, assign it; otherwise compute from details
    declared_summary_data = evidence.metadata.get("declared_summary")
    if declared_summary_data and isinstance(declared_summary_data, dict):
        facts.declared_summary = GSTR1SummaryTotals(
            total_taxable_value=_parse_decimal(declared_summary_data.get("total_taxable_value")),
            total_igst=_parse_decimal(declared_summary_data.get("total_igst")),
            total_cgst=_parse_decimal(declared_summary_data.get("total_cgst")),
            total_sgst=_parse_decimal(declared_summary_data.get("total_sgst")),
            total_cess=_parse_decimal(declared_summary_data.get("total_cess")),
            total_tax_liability=_parse_decimal(declared_summary_data.get("total_tax_liability")),
            total_invoice_count=int(declared_summary_data.get("total_invoice_count", len(all_records))),
        )
    else:
        facts.declared_summary = facts.compute_detailed_totals()

    evidence.extracted_fields.update(extracted_fields)
    return facts