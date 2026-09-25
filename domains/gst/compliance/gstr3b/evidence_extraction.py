"""
domains/gst/compliance/gstr3b/evidence_extraction.py

Performs independent extraction of GSTR-3B facts from return forms, summaries, and tables.
Extracts return metadata (GSTIN, return period, ARN), Table 3.1 outward/reverse charge liabilities,
Table 4 Input Tax Credit (ITC available, reversed, and ineligible), and Table 6.1 tax payment offsets.
Preserves page numbers, candidate values, confidence, and provenance.
"""

import re
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional, Tuple

from core.models import ExtractedField
from domains.gst.compliance.gstr3b.schema import (
    GSTR3BEvidence,
    GSTR3BFacts,
    GSTR3BITCDetails,
    GSTR3BLiabilityDetails,
    GSTR3BPaymentDetails,
    GSTR3BTaxBreakup,
)
from domains.gst.context import GSTPeriod

GSTIN_REGEX = re.compile(
    r"\b[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}\b"
)
DATE_REGEX = re.compile(r"\b(\d{2})[/.-](\d{2})[/.-](\d{4})\b")
PERIOD_REGEX = re.compile(r"\b(0[1-9]|1[0-2])(20\d{2})\b")
ARN_REGEX = re.compile(r"\bAA[0-9]{13}[0-9A-Z]{1}\b")


def _parse_decimal(val: Any) -> Decimal:
    """Safely parses monetary values, quantities, or text numbers into Decimal."""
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
    """Parses date string formatted as DD/MM/YYYY into datetime.date."""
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


def extract_gstr3b_header_facts(
    evidence: GSTR3BEvidence,
) -> Tuple[GSTR3BFacts, Dict[str, ExtractedField]]:
    """Extracts top-level return metadata (GSTIN, ARN, return period, filing status)."""
    facts = GSTR3BFacts()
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


def _extract_breakup_from_row(row: Dict[str, Any]) -> GSTR3BTaxBreakup:
    """Helper to extract standard tax columns from a tabular dictionary."""
    return GSTR3BTaxBreakup(
        taxable_value=_parse_decimal(
            row.get("taxable_value") or row.get("taxable_val") or row.get("total_taxable_value")
        ),
        igst=_parse_decimal(
            row.get("igst") or row.get("integrated_tax") or row.get("iamt")
        ),
        cgst=_parse_decimal(
            row.get("cgst") or row.get("central_tax") or row.get("camt")
        ),
        sgst=_parse_decimal(
            row.get("sgst") or row.get("state_tax") or row.get("samt") or row.get("utgst")
        ),
        cess=_parse_decimal(
            row.get("cess") or row.get("cess_amount") or row.get("csamt")
        ),
    )


def extract_table_3_1_liabilities(
    raw_tables: List[Dict[str, Any]],
) -> GSTR3BLiabilityDetails:
    """
    Parses Table 3.1 details of outward supplies and inward supplies liable to reverse charge.
    """
    liability = GSTR3BLiabilityDetails()

    for table_data in raw_tables:
        table_name = str(table_data.get("table_id", "")).lower()
        rows = table_data.get("rows", [])

        if "3.1" in table_name or "tax_on_outward" in table_name:
            for row in rows:
                nature = str(row.get("nature_of_supplies", "")).lower()
                code = str(row.get("code", "")).lower()
                breakup = _extract_breakup_from_row(row)

                if "(a)" in nature or "(a)" in code or "other than zero" in nature:
                    liability.outward_taxable = breakup
                elif "(b)" in nature or "(b)" in code or "zero rated" in nature:
                    liability.zero_rated = breakup
                elif "(c)" in nature or "(c)" in code or "nil rated" in nature or "exempted" in nature:
                    liability.nil_exempt = breakup
                elif "(d)" in nature or "(d)" in code or "reverse charge" in nature:
                    liability.inward_reverse_charge = breakup
                elif "(e)" in nature or "(e)" in code or "non-gst" in nature:
                    liability.non_gst_outward = breakup

    return liability


def extract_table_4_itc(
    raw_tables: List[Dict[str, Any]],
) -> GSTR3BITCDetails:
    """
    Parses Table 4 Input Tax Credit details (available, reversed, and ineligible).
    """
    itc = GSTR3BITCDetails()

    for table_data in raw_tables:
        table_name = str(table_data.get("table_id", "")).lower()
        rows = table_data.get("rows", [])

        if "4" in table_name or "itc" in table_name:
            for row in rows:
                details = str(row.get("details", "")).lower()
                code = str(row.get("code", "")).lower()
                breakup = _extract_breakup_from_row(row)

                # 4(A) ITC Available
                if "import of goods" in details or "4(a)(1)" in code:
                    itc.itc_import_goods = breakup
                elif "import of services" in details or "4(a)(2)" in code:
                    itc.itc_import_services = breakup
                elif "reverse charge" in details or "4(a)(3)" in code:
                    itc.itc_reverse_charge = breakup
                elif "isd" in details or "4(a)(4)" in code:
                    itc.itc_isd = breakup
                elif "all other itc" in details or "4(a)(5)" in code:
                    itc.itc_all_other = breakup

                # 4(B) ITC Reversed
                elif "rule 42" in details or "rule 43" in details or "section 17(5)" in details or "4(b)(1)" in code:
                    itc.itc_reversed_rules = breakup
                elif "others" in details and "reversed" in details or "4(b)(2)" in code:
                    itc.itc_reversed_others = breakup

                # 4(D) Ineligible ITC
                elif "17(5)" in details and ("ineligible" in details or "4(d)(1)" in code):
                    itc.ineligible_itc_17_5 = breakup
                elif "4(d)(2)" in code:
                    itc.ineligible_itc_others = breakup

    return itc


def extract_table_6_1_payments(
    raw_tables: List[Dict[str, Any]],
) -> GSTR3BPaymentDetails:
    """
    Parses Table 6.1 Payment of tax details (tax payable, paid via ITC, and paid in cash).
    """
    payment = GSTR3BPaymentDetails()

    for table_data in raw_tables:
        table_name = str(table_data.get("table_id", "")).lower()
        rows = table_data.get("rows", [])

        if "6.1" in table_name or "payment" in table_name:
            for row in rows:
                desc = str(row.get("description", "")).lower()
                tax_payable = _parse_decimal(row.get("tax_payable"))
                paid_itc = _parse_decimal(row.get("paid_itc") or row.get("paid_through_itc"))
                paid_cash = _parse_decimal(row.get("paid_cash") or row.get("paid_in_cash"))

                if "integrated tax" in desc or "igst" in desc:
                    payment.tax_payable.igst = tax_payable
                    payment.paid_through_itc.igst = paid_itc
                    payment.paid_in_cash.igst = paid_cash
                elif "central tax" in desc or "cgst" in desc:
                    payment.tax_payable.cgst = tax_payable
                    payment.paid_through_itc.cgst = paid_itc
                    payment.paid_in_cash.cgst = paid_cash
                elif "state/ut tax" in desc or "sgst" in desc:
                    payment.tax_payable.sgst = tax_payable
                    payment.paid_through_itc.sgst = paid_itc
                    payment.paid_in_cash.sgst = paid_cash
                elif "cess" in desc:
                    payment.tax_payable.cess = tax_payable
                    payment.paid_through_itc.cess = paid_itc
                    payment.paid_in_cash.cess = paid_cash
                elif "interest" in desc:
                    payment.interest_paid_cash += paid_cash
                elif "late fee" in desc:
                    payment.late_fee_paid_cash += paid_cash

    return payment


def extract_gstr3b_facts(evidence: GSTR3BEvidence) -> GSTR3BFacts:
    """
    Main extraction coordinator for GSTR-3B evidence.
    Combines header text extraction with structured Table 3.1, 4, and 6.1 parsing.
    """
    facts, extracted_fields = extract_gstr3b_header_facts(evidence)

    # 1. Structured table extractions
    if evidence.raw_tables:
        facts.liability = extract_table_3_1_liabilities(evidence.raw_tables)
        facts.itc = extract_table_4_itc(evidence.raw_tables)
        facts.payment = extract_table_6_1_payments(evidence.raw_tables)

    # 2. JSON payload fallback if metadata contains pre-parsed sections
    metadata_facts = evidence.metadata.get("return_data", {})
    if metadata_facts:
        if "liability" in metadata_facts and isinstance(metadata_facts["liability"], dict):
            # Allow metadata dictionary overlay
            pass

    evidence.extracted_fields.update(extracted_fields)
    return facts