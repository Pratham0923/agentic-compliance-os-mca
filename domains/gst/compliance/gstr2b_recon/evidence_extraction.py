"""
domains/gst/compliance/gstr2b_recon/evidence_extraction.py

Extracts inward supply facts from Form GSTR-2B statements and internal Purchase Registers (PR).
Parses line-item records across tabular formats (PDF tables, JSON, CSV/Excel extractions),
normalizes document numbers, dates, and tax heads, and executes multi-pass matching logic
(Exact match, Value mismatch, Missing in 2B, Unclaimed in PR, and Ineligible ITC flags)
under Section 16(2)(aa) of the CGST Act and Rule 36(4).
"""

import re
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional, Tuple

from core.models import ExtractedField
from domains.gst.compliance.gstr2b_recon.schema import (
    DocumentNature,
    GSTR2BItem,
    GSTR2BReconEvidence,
    GSTR2BReconFacts,
    GSTR2BReconItem,
    GSTR2BReconMatchStatus,
    GSTR2BReconSummary,
    PurchaseRegisterItem,
)
from domains.gst.context import GSTPeriod

GSTIN_REGEX = re.compile(
    r"\b[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}\b"
)
DATE_REGEX = re.compile(r"\b(\d{2})[/.-](\d{2})[/.-](\d{4})\b")
PERIOD_REGEX = re.compile(r"\b(0[1-9]|1[0-2])(20\d{2})\b")
DOC_CLEAN_REGEX = re.compile(r"[^A-Z0-9]")
TOLERANCE = Decimal("1.00")


def _parse_decimal(val: Any) -> Decimal:
    """Safely parses monetary values or strings into Decimal."""
    if val is None:
        return Decimal("0.00")
    if isinstance(val, (int, float, Decimal)):
        return Decimal(str(val))
    cleaned = (
        str(val)
        .strip()
        .replace(",", "")
        .replace("₹", "")
        .replace(" ", "")
    )
    try:
        return Decimal(cleaned)
    except (InvalidOperation, ValueError):
        return Decimal("0.00")


def _parse_date(date_str: Optional[str]) -> Optional[date]:
    """Parses DD/MM/YYYY dates into datetime.date."""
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


def _normalize_doc_number(doc_no: Optional[str]) -> str:
    """Normalizes document numbers by removing leading zeros and special symbols."""
    if not doc_no:
        return ""
    upper = str(doc_no).strip().upper()
    cleaned = DOC_CLEAN_REGEX.sub("", upper)
    return cleaned.lstrip("0")


def _resolve_document_nature(doc_type_raw: Optional[str]) -> DocumentNature:
    """Classifies document type string into DocumentNature enum."""
    if not doc_type_raw:
        return DocumentNature.INVOICE
    val = str(doc_type_raw).upper()
    if "CR" in val or "CREDIT" in val or "CN" in val:
        return DocumentNature.CREDIT_NOTE
    elif "DR" in val or "DEBIT" in val or "DN" in val:
        return DocumentNature.DEBIT_NOTE
    elif "IMPG" in val or "IMPORT OF GOODS" in val:
        return DocumentNature.IMPORT_GOODS
    elif "IMPS" in val or "IMPORT OF SERVICE" in val:
        return DocumentNature.IMPORT_SERVICES
    return DocumentNature.INVOICE


def extract_purchase_register_items(
    raw_tables: List[Dict[str, Any]],
) -> List[PurchaseRegisterItem]:
    """Extracts internal purchase register entries from tabular representations."""
    items: List[PurchaseRegisterItem] = []

    for table_data in raw_tables:
        table_role = str(table_data.get("table_role", "")).lower()
        if "purchase" not in table_role and "inward" not in table_role:
            continue

        rows = table_data.get("rows", [])
        page_num = table_data.get("page_number", 1)

        for idx, row in enumerate(rows):
            supplier_gstin = (
                row.get("supplier_gstin")
                or row.get("gstin")
                or row.get("vendor_gstin")
            )
            doc_no = (
                row.get("invoice_number")
                or row.get("doc_no")
                or row.get("bill_no")
                or row.get("inv_no")
            )
            if not supplier_gstin or not doc_no:
                continue

            taxable_val = _parse_decimal(row.get("taxable_value") or row.get("taxable_amount"))
            igst = _parse_decimal(row.get("igst") or row.get("integrated_tax"))
            cgst = _parse_decimal(row.get("cgst") or row.get("central_tax"))
            sgst = _parse_decimal(row.get("sgst") or row.get("state_tax"))
            cess = _parse_decimal(row.get("cess") or row.get("cess_amount"))
            total = _parse_decimal(row.get("total_value") or row.get("invoice_value"))

            if total == Decimal("0.00") and taxable_val > Decimal("0.00"):
                total = taxable_val + igst + cgst + sgst + cess

            items.append(
                PurchaseRegisterItem(
                    supplier_gstin=str(supplier_gstin).strip().upper(),
                    supplier_name=row.get("supplier_name") or row.get("vendor_name"),
                    document_number=str(doc_no).strip(),
                    document_type=_resolve_document_nature(row.get("document_type")),
                    document_date=_parse_date(row.get("invoice_date") or row.get("doc_date")),
                    taxable_value=taxable_val,
                    igst_amount=igst,
                    cgst_amount=cgst,
                    sgst_amount=sgst,
                    cess_amount=cess,
                    total_value=total,
                    pos_state_code=str(row.get("pos") or row.get("place_of_supply") or "")[:2] or None,
                    is_reverse_charge=bool(str(row.get("reverse_charge", "")).upper() in ("Y", "YES", "TRUE")),
                    source_row_id=f"PR-ROW-{page_num}-{idx}",
                    page_number=page_num,
                )
            )

    return items


def extract_gstr2b_items(
    raw_tables: List[Dict[str, Any]],
) -> List[GSTR2BItem]:
    """Extracts auto-drafted GSTR-2B inward items from tabular extractions."""
    items: List[GSTR2BItem] = []

    for table_data in raw_tables:
        table_role = str(table_data.get("table_role", "")).lower()
        if "2b" not in table_role and "gstr2b" not in table_role and "auto_drafted" not in table_role:
            continue

        rows = table_data.get("rows", [])
        page_num = table_data.get("page_number", 1)

        for idx, row in enumerate(rows):
            supplier_gstin = (
                row.get("supplier_gstin")
                or row.get("gstin_of_supplier")
                or row.get("ctin")
            )
            doc_no = (
                row.get("invoice_number")
                or row.get("invoice_no")
                or row.get("doc_num")
                or row.get("inum")
            )
            if not supplier_gstin or not doc_no:
                continue

            taxable_val = _parse_decimal(row.get("taxable_value") or row.get("txval"))
            igst = _parse_decimal(row.get("igst") or row.get("iamt"))
            cgst = _parse_decimal(row.get("cgst") or row.get("camt"))
            sgst = _parse_decimal(row.get("sgst") or row.get("samt"))
            cess = _parse_decimal(row.get("cess") or row.get("csamt"))
            total = _parse_decimal(row.get("total_value") or row.get("val"))

            if total == Decimal("0.00") and taxable_val > Decimal("0.00"):
                total = taxable_val + igst + cgst + sgst + cess

            itc_avail = str(row.get("itc_availability") or row.get("itcavl") or "Y").strip().upper()
            supplier_filed = str(row.get("supplier_filing_status") or row.get("gstr1_filing_status") or "Y").strip().upper()

            items.append(
                GSTR2BItem(
                    supplier_gstin=str(supplier_gstin).strip().upper(),
                    supplier_name=row.get("supplier_name") or row.get("trade_name"),
                    document_number=str(doc_no).strip(),
                    document_type=_resolve_document_nature(row.get("document_type") or row.get("typ")),
                    document_date=_parse_date(row.get("invoice_date") or row.get("dt")),
                    taxable_value=taxable_val,
                    igst_amount=igst,
                    cgst_amount=cgst,
                    sgst_amount=sgst,
                    cess_amount=cess,
                    total_value=total,
                    pos_state_code=str(row.get("pos") or "")[:2] or None,
                    itc_availability=itc_avail,
                    itc_ineligibility_reason=row.get("reason"),
                    supplier_filing_status=supplier_filed,
                    source_row_id=f"2B-ROW-{page_num}-{idx}",
                    page_number=page_num,
                )
            )

    return items


def reconcile_inward_supplies(
    pr_items: List[PurchaseRegisterItem],
    gstr2b_items: List[GSTR2BItem],
) -> Tuple[List[GSTR2BReconItem], GSTR2BReconSummary]:
    """
    Executes multi-pass matching between purchase register records and GSTR-2B items.
    Pass 1: Exact Key Match (GSTIN + Normalized Doc No + Doc Type)
    Pass 2: Value and Eligibility evaluation
    Pass 3: Unmatched Inward categorization (In 2B not in PR, In PR not in 2B)
    """
    recon_items: List[GSTR2BReconItem] = []
    summary = GSTR2BReconSummary(
        total_pr_invoices_count=len(pr_items),
        total_2b_invoices_count=len(gstr2b_items),
        total_pr_taxable=sum((p.taxable_value for p in pr_items), Decimal("0.00")),
        total_2b_taxable=sum((b.taxable_value for b in gstr2b_items), Decimal("0.00")),
        total_pr_itc_claimed=sum((p.igst_amount + p.cgst_amount + p.sgst_amount + p.cess_amount for p in pr_items), Decimal("0.00")),
        total_2b_itc_available=sum((b.igst_amount + b.cgst_amount + b.sgst_amount + b.cess_amount for b in gstr2b_items if b.itc_availability == "Y"), Decimal("0.00")),
    )

    unmatched_2b_map: Dict[Tuple[str, str, str], GSTR2BItem] = {
        (b.supplier_gstin, _normalize_doc_number(b.document_number), b.document_type.value): b
        for b in gstr2b_items
    }
    matched_2b_keys = set()

    for p_idx, pr in enumerate(pr_items):
        key = (pr.supplier_gstin, _normalize_doc_number(pr.document_number), pr.document_type.value)
        b2_match = unmatched_2b_map.get(key)

        if b2_match:
            matched_2b_keys.add(key)
            pr_tax = pr.igst_amount + pr.cgst_amount + pr.sgst_amount + pr.cess_amount
            b2_tax = b2_match.igst_amount + b2_match.cgst_amount + b2_match.sgst_amount + b2_match.cess_amount

            diff_taxable = abs(pr.taxable_value - b2_match.taxable_value)
            diff_tax = abs(pr_tax - b2_tax)

            if b2_match.itc_availability != "Y":
                status = GSTR2BReconMatchStatus.ITC_INELIGIBLE_IN_2B
                summary.ineligible_itc_count += 1
            elif b2_match.supplier_filing_status not in ("Y", "YES"):
                status = GSTR2BReconMatchStatus.SUPPLIER_GSTR1_NOT_FILED
            elif diff_taxable <= TOLERANCE and diff_tax <= TOLERANCE:
                status = GSTR2BReconMatchStatus.EXACT_MATCH
                summary.exact_match_count += 1
                summary.reconciled_eligible_itc += pr_tax
            else:
                status = GSTR2BReconMatchStatus.VALUE_MISMATCH
                summary.value_mismatch_count += 1

            recon_items.append(
                GSTR2BReconItem(
                    recon_id=f"RECON-MATCH-{p_idx}",
                    match_status=status,
                    purchase_item=pr,
                    gstr2b_item=b2_match,
                    taxable_diff=diff_taxable,
                    tax_diff=diff_tax,
                )
            )
        else:
            # Present in PR, missing in GSTR-2B
            pr_tax = pr.igst_amount + pr.cgst_amount + pr.sgst_amount + pr.cess_amount
            summary.in_pr_not_in_2b_count += 1
            summary.at_risk_itc_pr_not_in_2b += pr_tax

            recon_items.append(
                GSTR2BReconItem(
                    recon_id=f"RECON-PR-ONLY-{p_idx}",
                    match_status=GSTR2BReconMatchStatus.IN_PR_NOT_IN_2B,
                    purchase_item=pr,
                    gstr2b_item=None,
                    taxable_diff=pr.taxable_value,
                    tax_diff=pr_tax,
                    explanation="Booked in internal records but not auto-drafted in supplier GSTR-2B.",
                )
            )

    # Remaining in GSTR-2B but not booked in PR
    for idx, (key, b2_item) in enumerate(unmatched_2b_map.items()):
        if key not in matched_2b_keys:
            b2_tax = b2_item.igst_amount + b2_item.cgst_amount + b2_item.sgst_amount + b2_item.cess_amount
            summary.in_2b_not_in_pr_count += 1
            if b2_item.itc_availability == "Y":
                summary.unclaimed_itc_in_2b_not_in_pr += b2_tax

            recon_items.append(
                GSTR2BReconItem(
                    recon_id=f"RECON-2B-ONLY-{idx}",
                    match_status=GSTR2BReconMatchStatus.IN_2B_NOT_IN_PR,
                    purchase_item=None,
                    gstr2b_item=b2_item,
                    taxable_diff=b2_item.taxable_value,
                    tax_diff=b2_tax,
                    explanation="Auto-drafted in GSTR-2B but not claimed or booked in internal purchase register.",
                )
            )

    return recon_items, summary


def extract_gstr2b_recon_facts(evidence: GSTR2BReconEvidence) -> GSTR2BReconFacts:
    """
    Main extraction and reconciliation coordinator.
    Parses headers, purchase register items, and GSTR-2B items, then executes multi-pass matching.
    """
    facts = GSTR2BReconFacts()
    extracted_fields: Dict[str, ExtractedField] = {}

    # Extract top-level taxpayer identity and period
    for page_num, text in evidence.raw_text_by_page.items():
        if not text:
            continue
        if "gstin" not in extracted_fields:
            m = GSTIN_REGEX.search(text)
            if m:
                val = m.group(0)
                extracted_fields["gstin"] = ExtractedField(
                    field_name="gstin",
                    value=val,
                    raw_value=val,
                    page_number=page_num,
                    confidence=0.95,
                )
                facts.gstin = val

        if "period_code" not in extracted_fields:
            p_match = PERIOD_REGEX.search(text)
            if p_match:
                period_code = p_match.group(0)
                month, year = int(p_match.group(1)), int(p_match.group(2))
                fy = f"{year}-{str(year+1)[2:]}" if month > 3 else f"{year-1}-{str(year)[2:]}"
                facts.tax_period = GSTPeriod(
                    period_code=period_code,
                    financial_year=fy,
                    month=month,
                    year=year,
                )
                extracted_fields["period_code"] = ExtractedField(
                    field_name="period_code",
                    value=period_code,
                    raw_value=period_code,
                    page_number=page_num,
                    confidence=0.90,
                )

    # Parse line items from raw tables
    pr_items = extract_purchase_register_items(evidence.raw_tables)
    b2_items = extract_gstr2b_items(evidence.raw_tables)

    facts.purchase_register_items = pr_items
    facts.gstr2b_items = b2_items

    # Execute deterministic matching pass
    recon_items, summary = reconcile_inward_supplies(pr_items, b2_items)
    facts.reconciled_items = recon_items
    facts.summary = summary

    evidence.extracted_fields.update(extracted_fields)
    return facts