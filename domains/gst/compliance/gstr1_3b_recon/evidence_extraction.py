"""
domains/gst/compliance/gstr1_3b_recon/evidence_extraction.py

Extracts outward supply declaration facts from Form GSTR-1 / IFF returns and
summary outward liabilities from Form GSTR-3B statements.
Parses tabular disclosures across:
- GSTR-1 Table 4 (B2B), Table 5 (B2C Large), Table 6 (Zero Rated/Exports),
  Table 7 (B2C Others), Table 9B (Credit/Debit Notes), and Table 11 (Advances)
- GSTR-3B Table 3.1(a) (Taxable Outward), Table 3.1(b) (Zero Rated),
  Table 3.1(c) (Nil/Exempt), and Table 3.1(e) (Non-GST)
Computes variance metrics and evaluates Rule 88C (DRC-01B) differential thresholds.
"""

import re
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional, Tuple

from core.models import ExtractedField
from domains.gst.compliance.gstr1_3b_recon.schema import (
    GSTR1OutwardDetails,
    GSTR1To3BReconEvidence,
    GSTR1To3BReconFacts,
    GSTR1To3BTableVariance,
    GSTR1To3BVarianceSummary,
    GSTR3BOutwardDetails,
    TaxBreakupValues,
)
from domains.gst.context import GSTPeriod

GSTIN_REGEX = re.compile(
    r"\b[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}\b"
)
DATE_REGEX = re.compile(r"\b(\d{2})[/.-](\d{2})[/.-](\d{4})\b")
PERIOD_REGEX = re.compile(r"\b(0[1-9]|1[0-2])(20\d{2})\b")
ARN_REGEX = re.compile(r"\bAA[0-9]{13}[0-9A-Z]{1}\b")

# Rule 88C thresholds: Tax liability difference exceeding ₹25,00,000 AND 20%
DRC_01B_TAX_THRESHOLD = Decimal("2500000.00")
DRC_01B_PERCENT_THRESHOLD = Decimal("20.00")
TOLERANCE = Decimal("1.00")


def _parse_decimal(val: Any) -> Decimal:
    """Safely parses monetary values or numeric strings into Decimal."""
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


def _parse_breakup_from_row(row: Dict[str, Any]) -> TaxBreakupValues:
    """Extracts standard tax components from a table row dictionary."""
    return TaxBreakupValues(
        taxable_value=_parse_decimal(
            row.get("taxable_value")
            or row.get("taxable_val")
            or row.get("txval")
            or row.get("total_taxable_value")
        ),
        igst=_parse_decimal(
            row.get("igst")
            or row.get("integrated_tax")
            or row.get("iamt")
        ),
        cgst=_parse_decimal(
            row.get("cgst")
            or row.get("central_tax")
            or row.get("camt")
        ),
        sgst=_parse_decimal(
            row.get("sgst")
            or row.get("state_tax")
            or row.get("samt")
            or row.get("utgst")
        ),
        cess=_parse_decimal(
            row.get("cess")
            or row.get("cess_amount")
            or row.get("csamt")
        ),
    )


def extract_gstr1_outward_tables(
    raw_tables: List[Dict[str, Any]],
) -> GSTR1OutwardDetails:
    """Parses outward supply categories across Form GSTR-1 / IFF tables."""
    details = GSTR1OutwardDetails()

    for table_data in raw_tables:
        table_role = str(table_data.get("table_role", "")).lower()
        table_id = str(table_data.get("table_id", "")).lower()
        rows = table_data.get("rows", [])

        # Filter to GSTR-1 / IFF tables
        if (
            "gstr1" not in table_role
            and "iff" not in table_role
            and "table_" not in table_id
            and table_id not in {"4", "5", "6", "7", "8", "9b", "11"}
        ):
            continue

        for row in rows:
            section_code = str(
                row.get("table_number")
                or row.get("table_no")
                or row.get("section")
                or table_id
            ).lower()
            section_code = section_code.replace("table_", "")
            breakup = _parse_breakup_from_row(row)

            # Table 4: B2B Inward supplies
            if section_code in {"4", "4a"} or "b2b" in section_code:
                details.b2b_taxable.taxable_value += breakup.taxable_value
                details.b2b_taxable.igst += breakup.igst
                details.b2b_taxable.cgst += breakup.cgst
                details.b2b_taxable.sgst += breakup.sgst
                details.b2b_taxable.cess += breakup.cess

            # Table 5: B2C Large
            elif "5" in section_code or "b2cl" in section_code:
                details.b2c_large.taxable_value += breakup.taxable_value
                details.b2c_large.igst += breakup.igst
                details.b2c_large.cgst += breakup.cgst
                details.b2c_large.sgst += breakup.sgst
                details.b2c_large.cess += breakup.cess

            # Table 6: Zero rated and deemed exports
            elif "6" in section_code or "exp" in section_code or "zero_rated" in section_code:
                details.zero_rated_exports.taxable_value += breakup.taxable_value
                details.zero_rated_exports.igst += breakup.igst
                details.zero_rated_exports.cgst += breakup.cgst
                details.zero_rated_exports.sgst += breakup.sgst
                details.zero_rated_exports.cess += breakup.cess

            # Table 7: B2C Small / Others
            elif "7" in section_code or "b2cs" in section_code:
                details.b2c_others.taxable_value += breakup.taxable_value
                details.b2c_others.igst += breakup.igst
                details.b2c_others.cgst += breakup.cgst
                details.b2c_others.sgst += breakup.sgst
                details.b2c_others.cess += breakup.cess

            # Table 8: Nil, Exempted, Non-GST
            elif "8" in section_code or "nil_exempt" in section_code:
                details.nil_exempt_non_gst_value += _parse_decimal(
                    row.get("total_nil_exempt_value") or row.get("total_value") or breakup.taxable_value
                )

            # Table 9B: Credit and Debit Notes
            elif "9b" in section_code or "cdnr" in section_code or "cdnur" in section_code:
                note_type = str(
                    row.get("note_type")
                    or row.get("document_type")
                    or row.get("doc_type", "")
                ).upper()
                if "C" in note_type or "CREDIT" in note_type:
                    details.credit_notes.taxable_value += breakup.taxable_value
                    details.credit_notes.igst += breakup.igst
                    details.credit_notes.cgst += breakup.cgst
                    details.credit_notes.sgst += breakup.sgst
                    details.credit_notes.cess += breakup.cess
                elif "D" in note_type or "DEBIT" in note_type:
                    details.debit_notes.taxable_value += breakup.taxable_value
                    details.debit_notes.igst += breakup.igst
                    details.debit_notes.cgst += breakup.cgst
                    details.debit_notes.sgst += breakup.sgst
                    details.debit_notes.cess += breakup.cess

            # Table 11: Advances received & adjusted
            elif "11" in section_code or "at" in section_code or "txpa" in section_code:
                details.advances_adjusted.taxable_value += breakup.taxable_value
                details.advances_adjusted.igst += breakup.igst
                details.advances_adjusted.cgst += breakup.cgst
                details.advances_adjusted.sgst += breakup.sgst
                details.advances_adjusted.cess += breakup.cess

    return details


def extract_gstr3b_outward_tables(
    raw_tables: List[Dict[str, Any]],
) -> GSTR3BOutwardDetails:
    """Parses outward liability figures from Form GSTR-3B Table 3.1."""
    details = GSTR3BOutwardDetails()

    for table_data in raw_tables:
        table_role = str(table_data.get("table_role", "")).lower()
        table_id = str(table_data.get("table_id", "")).lower()
        rows = table_data.get("rows", [])

        if "3b" not in table_role and "gstr3b" not in table_role and "3.1" not in table_id:
            continue

        for row in rows:
            nature = str(row.get("nature_of_supplies", "")).lower()
            code = str(row.get("code", "")).lower()
            breakup = _parse_breakup_from_row(row)

            # 3.1(a) Outward taxable supplies
            if "(a)" in nature or "(a)" in code or "other than zero" in nature:
                details.table_3_1_a = breakup
            # 3.1(b) Zero rated
            elif "(b)" in nature or "(b)" in code or "zero rated" in nature:
                details.table_3_1_b = breakup
            # 3.1(c) Nil rated, exempted
            elif "(c)" in nature or "(c)" in code or "nil rated" in nature or "exempted" in nature:
                details.table_3_1_c_value = breakup.taxable_value
            elif "(d)" in nature or "(d)" in code or "reverse charge" in nature:
                details.table_3_1_d_rcm = breakup
            # 3.1(e) Non-GST outward supplies
            elif "(e)" in nature or "(e)" in code or "non-gst" in nature:
                details.table_3_1_e_value = breakup.taxable_value

    return details


def _compute_head_variance(
    head_name: str, gstr1_val: Decimal, gstr3b_val: Decimal
) -> GSTR1To3BTableVariance:
    """Helper to compute variance and percentage differential for a specific tax head."""
    diff = gstr1_val - gstr3b_val
    pct = Decimal("0.00")
    if gstr1_val > Decimal("0.00"):
        pct = (diff / gstr1_val) * Decimal("100.00")
    elif gstr3b_val > Decimal("0.00"):
        pct = Decimal("-100.00")

    return GSTR1To3BTableVariance(
        head_name=head_name,
        gstr1_amount=gstr1_val,
        gstr3b_amount=gstr3b_val,
        variance=diff,
        variance_percentage=pct.quantize(Decimal("0.01")),
        is_excess_liability_in_gstr1=diff > TOLERANCE,
    )


def compute_outward_reconciliation_summary(
    g1_outward: GSTR1OutwardDetails,
    g3b_outward: GSTR3BOutwardDetails,
) -> GSTR1To3BVarianceSummary:
    """
    Computes table and head-level variances between GSTR-1 net outward supplies
    and GSTR-3B Table 3.1 taxable supplies, checking Rule 88C (DRC-01B) criteria.
    """
    g1_net = g1_outward.net_taxable_outward()
    g3b_total = g3b_outward.total_taxable_outward()

    igst_var = _compute_head_variance("IGST", g1_net.igst, g3b_total.igst)
    cgst_var = _compute_head_variance("CGST", g1_net.cgst, g3b_total.cgst)
    sgst_var = _compute_head_variance("SGST", g1_net.sgst, g3b_total.sgst)
    cess_var = _compute_head_variance("CESS", g1_net.cess, g3b_total.cess)

    g1_tax = g1_net.total_tax
    g3b_tax = g3b_total.total_tax
    net_tax_var = g1_tax - g3b_tax

    net_taxable_var = g1_net.taxable_value - g3b_total.taxable_value
    pct = Decimal("0.00")
    if g1_tax > Decimal("0.00"):
        pct = ((net_tax_var) / g1_tax) * Decimal("100.00")

    drc_01b_triggers: List[str] = []
    drc_triggered = False

    # Rule 88C check: Excess tax liability reported in GSTR-1 vs GSTR-3B
    # Threshold: Excess > ₹25,00,000 AND Excess percentage > 20%
    if net_tax_var > DRC_01B_TAX_THRESHOLD and pct > DRC_01B_PERCENT_THRESHOLD:
        drc_triggered = True
        drc_01b_triggers.append(
            f"Net tax liability declared in GSTR-1 exceeds GSTR-3B by ₹{net_tax_var:.2f} "
            f"({pct:.2f}%), breaching the statutory Rule 88C thresholds of ₹25L and 20%."
        )

    return GSTR1To3BVarianceSummary(
        gstr1_total_tax=g1_tax,
        gstr3b_total_tax=g3b_tax,
        net_tax_variance=net_tax_var,
        variance_percentage=pct.quantize(Decimal("0.01")),
        gstr1_taxable_total=g1_net.taxable_value,
        gstr3b_taxable_total=g3b_total.taxable_value,
        total_gstr1_taxable=g1_net.taxable_value,
        total_gstr3b_taxable=g3b_total.taxable_value,
        total_gstr1_tax=g1_tax,
        total_gstr3b_tax=g3b_tax,
        net_taxable_variance=net_taxable_var,
        igst_variance=igst_var,
        cgst_variance=cgst_var,
        sgst_variance=sgst_var,
        cess_variance=cess_var,
        drc_01b_triggered=drc_triggered,
        drc_01b_reasons=drc_01b_triggers,
    )


def extract_gstr1_3b_recon_facts(
    evidence: GSTR1To3BReconEvidence,
) -> GSTR1To3BReconFacts:
    """
    Main extraction coordinator for the GSTR-1 vs GSTR-3B reconciliation module.
    Extracts headers, return outward tables, calculates variances, and updates evidence.
    """
    facts = GSTR1To3BReconFacts()
    extracted_fields: Dict[str, ExtractedField] = {}

    # Extract metadata from text pages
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
                facts.gstr3b_arn = arn_val

    # Parse outward supply details
    facts.gstr1_outward = extract_gstr1_outward_tables(evidence.raw_tables)
    facts.gstr3b_outward = extract_gstr3b_outward_tables(evidence.raw_tables)

    # Calculate reconciliation variances
    facts.summary = compute_outward_reconciliation_summary(
        facts.gstr1_outward, facts.gstr3b_outward
    )

    evidence.extracted_fields.update(extracted_fields)
    return facts