"""
domains/gst/compliance/registration/evidence_extraction.py

Performs independent extraction of registration facts from provided documents.
Extracts GSTIN, legal name, trade name, constitution, registration date, and status
without relying blindly on client declarations.
Preserves raw text, page numbers, confidence, and provenance.
"""

import re
from datetime import date, datetime
from typing import Dict, List, Optional, Tuple

from core.models import DocumentRecord, ExtractedField
from domains.gst.compliance.registration.schema import (
    GSTRegistrationEvidence,
    GSTRegistrationFacts,
)
from domains.gst.context import GSTRegistrationStatus, GSTTaxpayerType


# Standard GSTIN regex: 2 state digits + 10 PAN chars + 1 entity entity number + 1 'Z' + 1 check digit/char
GSTIN_REGEX = re.compile(
    r"\b[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}\b"
)
PAN_REGEX = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]{1}\b")
DATE_REGEX = re.compile(r"\b(\d{2})[/.-](\d{2})[/.-](\d{4})\b")


def _parse_date(date_str: str) -> Optional[date]:
    """Attempts to parse standard Indian date representations (DD/MM/YYYY)."""
    match = DATE_REGEX.search(date_str)
    if match:
        day, month, year = match.groups()
        try:
            return date(int(year), int(month), int(day))
        except ValueError:
            return None
    return None


def _extract_field_with_regex(
    pattern: re.Pattern, text: str, page_number: int, field_name: str
) -> Optional[ExtractedField]:
    """Helper to extract a regex match as an ExtractedField with provenance."""
    match = pattern.search(text)
    if match:
        val = match.group(0).strip()
        return ExtractedField(
            field_name=field_name,
            value=val,
            raw_value=val,
            page_number=page_number,
            confidence=0.95,
            provenance={"pattern": pattern.pattern},
        )
    return None


def extract_registration_facts(
    evidence: GSTRegistrationEvidence,
) -> Tuple[GSTRegistrationFacts, Dict[str, ExtractedField]]:
    """
    Independently inspects the raw text across evidence documents to extract
    registration attributes.

    Returns:
        Tuple of (GSTRegistrationFacts, Dict of ExtractedField by name)
    """
    extracted_fields: Dict[str, ExtractedField] = {}
    facts = GSTRegistrationFacts()

    # Iterate over documents and page text
    raw_texts = evidence.raw_text_by_page

    # If raw_text_by_page is empty but documents have extracted data, fall back to doc attributes
    for page_num, text in raw_texts.items():
        if not text:
            continue

        # 1. GSTIN Extraction
        if "gstin" not in extracted_fields:
            gstin_field = _extract_field_with_regex(
                GSTIN_REGEX, text, page_num, "gstin"
            )
            if gstin_field:
                extracted_fields["gstin"] = gstin_field
                facts.gstin = str(gstin_field.value)
                facts.state_code = facts.gstin[:2]
                facts.pan = facts.gstin[2:12]

        # 2. Legal Name Extraction
        # Look for patterns like "Legal Name : <NAME>" or "Registration Certificate ... 1. Legal Name"
        if "legal_name" not in extracted_fields:
            name_match = re.search(
                r"(?:Legal Name|Name of Business)\s*[:\-]?\s*([A-Za-z0-9\s.,&'-]+?)(?=\n|Trade Name|Trade|2\.|$)",
                text,
                re.IGNORECASE,
            )
            if name_match:
                name_val = name_match.group(1).strip()
                if len(name_val) >= 3 and not name_val.lower().startswith("form"):
                    field = ExtractedField(
                        field_name="legal_name",
                        value=name_val,
                        raw_value=name_match.group(0),
                        page_number=page_num,
                        confidence=0.85,
                    )
                    extracted_fields["legal_name"] = field
                    facts.legal_name = name_val

        # 3. Trade Name Extraction
        if "trade_name" not in extracted_fields:
            trade_match = re.search(
                r"Trade Name\s*(?:,\s*if any)?\s*[:\-]?\s*([A-Za-z0-9\s.,&'-]+?)(?=\n|Constitution|3\.|$)",
                text,
                re.IGNORECASE,
            )
            if trade_match:
                trade_val = trade_match.group(1).strip()
                if len(trade_val) >= 2:
                    field = ExtractedField(
                        field_name="trade_name",
                        value=trade_val,
                        raw_value=trade_match.group(0),
                        page_number=page_num,
                        confidence=0.85,
                    )
                    extracted_fields["trade_name"] = field
                    facts.trade_name = trade_val

        # 4. Registration Date Extraction
        if "registration_date" not in extracted_fields:
            date_match = re.search(
                r"(?:Date of Liability|Date of Registration|Period of Validity From)\s*[:\-]?\s*(\d{2}[/.-]\d{2}[/.-]\d{4})",
                text,
                re.IGNORECASE,
            )
            if date_match:
                date_val = _parse_date(date_match.group(1))
                if date_val:
                    field = ExtractedField(
                        field_name="registration_date",
                        value=date_val.isoformat(),
                        raw_value=date_match.group(0),
                        page_number=page_num,
                        confidence=0.90,
                    )
                    extracted_fields["registration_date"] = field
                    facts.registration_date = date_val

        # 5. Taxpayer Type / Constitution Detection
        if "taxpayer_type" not in extracted_fields:
            if re.search(r"\bComposition\b", text, re.IGNORECASE):
                facts.taxpayer_type = GSTTaxpayerType.COMPOSITION
                extracted_fields["taxpayer_type"] = ExtractedField(
                    field_name="taxpayer_type",
                    value=GSTTaxpayerType.COMPOSITION.value,
                    raw_value="Composition",
                    page_number=page_num,
                    confidence=0.90,
                )
            elif re.search(r"\bInput Service Distributor\b|\bISD\b", text, re.IGNORECASE):
                facts.taxpayer_type = GSTTaxpayerType.ISD
                extracted_fields["taxpayer_type"] = ExtractedField(
                    field_name="taxpayer_type",
                    value=GSTTaxpayerType.ISD.value,
                    raw_value="Input Service Distributor",
                    page_number=page_num,
                    confidence=0.90,
                )
            elif re.search(r"\bRegular\b", text, re.IGNORECASE):
                facts.taxpayer_type = GSTTaxpayerType.REGULAR
                extracted_fields["taxpayer_type"] = ExtractedField(
                    field_name="taxpayer_type",
                    value=GSTTaxpayerType.REGULAR.value,
                    raw_value="Regular",
                    page_number=page_num,
                    confidence=0.85,
                )

        # 6. Registration Status Detection
        if facts.registration_status == GSTRegistrationStatus.UNKNOWN:
            if re.search(r"\bCancelled\b|\bCancellation\b", text, re.IGNORECASE):
                facts.registration_status = GSTRegistrationStatus.CANCELLED
            elif re.search(r"\bSuspended\b|\bSuspension\b", text, re.IGNORECASE):
                facts.registration_status = GSTRegistrationStatus.SUSPENDED
            elif re.search(r"\bActive\b|\bApproved\b|\bRegistered\b", text, re.IGNORECASE):
                facts.registration_status = GSTRegistrationStatus.ACTIVE

    # Update evidence with extracted fields
    evidence.extracted_fields.update(extracted_fields)

    return facts, extracted_fields