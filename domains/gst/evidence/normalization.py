"""
domains/gst/evidence/normalization.py

Deterministic data normalization routines for the Indian GST compliance engine.
Standardizes heterogeneous raw inputs across OCR extractions, portal JSON payloads,
and ERP accounting registers:
- GSTIN validation and state code parsing (15-character alphanumeric format)
- Document / Invoice number sanitization (stripping non-alphanumeric noise, slashes, leading zeros)
- Monetary / Tax value parsing with Decimal precision and symbol stripping (₹, commas, scientific notation)
- Return period code formatting ('MMYYYY' vs Financial Year 'YYYY-YY')
- Date resolution across DD/MM/YYYY, YYYY-MM-DD, and relative period notations
"""

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Optional, Tuple

GSTIN_PATTERN = re.compile(
    r"\b([0-9]{2})([A-Z]{5}[0-9]{4}[A-Z]{1})([1-9A-Z]{1})(Z)([0-9A-Z]{1})\b"
)
DOC_CLEAN_PATTERN = re.compile(r"[^A-Z0-9]")
MONEY_CLEAN_PATTERN = re.compile(r"[₹$,\s]")
PERIOD_MMYYYY_PATTERN = re.compile(r"\b(0[1-9]|1[0-2])(20\d{2})\b")
PERIOD_FY_PATTERN = re.compile(r"\b(20\d{2})-(20\d{2}|\d{2})\b")

DATE_FORMATS = (
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%d.%m.%Y",
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%d %b %Y",
    "%d %B %Y",
)


def normalize_gstin(raw_val: Optional[str]) -> Optional[str]:
    """
    Validates and normalizes an Indian GSTIN into canonical 15-character uppercase format.
    Returns None if the string does not match the statutory GSTIN pattern.
    """
    if not raw_val:
        return None
    val = str(raw_val).strip().upper()
    match = GSTIN_PATTERN.search(val)
    if match:
        return match.group(0)
    return None


def extract_state_code_from_gstin(raw_gstin: Optional[str]) -> Optional[str]:
    """Extracts the 2-digit state code from a normalized GSTIN."""
    clean = normalize_gstin(raw_gstin)
    if clean:
        return clean[:2]
    return None


def clean_gst_doc_number(raw_doc_no: Optional[str]) -> str:
    """
    Normalizes invoice/document numbers by stripping whitespace, slashes,
    hyphens, special characters, and leading zeros.
    Example: 'INV/2026-27/000492' -> 'INV202627492', '0001054' -> '1054'.
    """
    if not raw_doc_no:
        return ""
    val = str(raw_doc_no).strip().upper()
    cleaned = DOC_CLEAN_PATTERN.sub("", val)
    return cleaned.lstrip("0")


def parse_gst_monetary_value(raw_val: Any) -> Decimal:
    """
    Safely converts arbitrary monetary inputs (floats, ints, formatted currency strings)
    into a precise two-decimal Decimal value without rounding artifacts.
    Handles '₹', '$', commas, spaces, and negative balance representations '(X)'.
    """
    if raw_val is None:
        return Decimal("0.00")
    if isinstance(raw_val, (int, Decimal)):
        return Decimal(str(raw_val)).quantize(Decimal("0.01"))
    if isinstance(raw_val, float):
        return Decimal(str(round(raw_val, 2))).quantize(Decimal("0.01"))

    val_str = str(raw_val).strip()
    if not val_str or val_str.lower() in ("nil", "null", "none", "-", "na"):
        return Decimal("0.00")

    # Check for accounting negative notation: (1234.50) -> -1234.50
    is_negative = False
    if val_str.startswith("(") and val_str.endswith(")"):
        is_negative = True
        val_str = val_str[1:-1]
    elif val_str.startswith("-"):
        is_negative = True
        val_str = val_str[1:]

    cleaned = MONEY_CLEAN_PATTERN.sub("", val_str)
    try:
        parsed = Decimal(cleaned)
        if is_negative:
            parsed = -parsed
        return parsed.quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return Decimal("0.00")


def parse_gst_date(raw_date: Any) -> Optional[date]:
    """
    Parses varied string date representations into standard datetime.date objects.
    Tolerates formats: DD/MM/YYYY, DD-MM-YYYY, YYYY-MM-DD, DD Month YYYY.
    """
    if raw_date is None:
        return None
    if isinstance(raw_date, date):
        return raw_date
    if isinstance(raw_date, datetime):
        return raw_date.date()

    date_str = str(raw_date).strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(date_str, fmt).date()
        except (ValueError, TypeError):
            continue

    # Secondary fallback for slash/dash variations with regex
    fallback_match = re.search(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})\b", date_str)
    if fallback_match:
        d, m, y = fallback_match.groups()
        y_int = int(y)
        if y_int < 100:
            y_int += 2000
        try:
            return date(y_int, int(m), int(d))
        except ValueError:
            return None

    return None


def parse_gst_period(raw_period: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    """
    Parses and standardizes tax period notations into (period_code, financial_year).
    Examples:
    - '082026' -> ('082026', '2026-27')
    - 'Aug-26' / 'August 2026' -> ('082026', '2026-27')
    - '2026-27' -> (None, '2026-27')
    """
    if not raw_period:
        return None, None

    val = str(raw_period).strip()

    # Match direct MMYYYY code
    mmyyyy = PERIOD_MMYYYY_PATTERN.search(val)
    if mmyyyy:
        month, year = int(mmyyyy.group(1)), int(mmyyyy.group(2))
        period_code = f"{month:02d}{year}"
        fy = f"{year}-{str(year + 1)[2:]}" if month > 3 else f"{year - 1}-{str(year)[2:]}"
        return period_code, fy

    # Match direct FY pattern
    fy_match = PERIOD_FY_PATTERN.search(val)
    if fy_match:
        start_yr = int(fy_match.group(1))
        end_raw = fy_match.group(2)
        end_yr_short = end_raw[-2:]
        return None, f"{start_yr}-{end_yr_short}"

    # Match named month and year e.g. "August 2026", "Sep 2026"
    for fmt in ("%b %Y", "%B %Y", "%b-%y", "%B-%y", "%b-%Y", "%B-%Y"):
        try:
            dt = datetime.strptime(val, fmt)
            month, year = dt.month, dt.year
            period_code = f"{month:02d}{year}"
            fy = f"{year}-{str(year + 1)[2:]}" if month > 3 else f"{year - 1}-{str(year)[2:]}"
            return period_code, fy
        except (ValueError, TypeError):
            continue

    return None, None