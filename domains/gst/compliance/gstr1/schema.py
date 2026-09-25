"""
domains/gst/compliance/gstr1/schema.py

Defines typed dataclasses and structures for GSTR-1 outward supplies facts,
line-item invoices, credit/debit notes, and summary totals.
Captures extracted facts cleanly without making legal or compliance determinations.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional

from core.models import DocumentRecord, ExtractedField
from domains.gst.context import GSTPeriod, GSTRegistrationProfile


class GSTR1SupplyType(str, Enum):
    """Classification of outward supplies in GSTR-1."""

    B2B = "B2B"          # Business to Business (Table 4A, 4B, 4C, 6B, 6C)
    B2CL = "B2CL"        # Business to Consumer Large (Table 5A, 5B)
    B2CS = "B2CS"        # Business to Consumer Small (Table 7)
    EXPORT = "EXPORT"    # Export Supplies (Table 6A)
    NIL_RATED = "NIL"    # Nil Rated / Exempted / Non-GST (Table 8)
    ADVANCES = "ADV"     # Tax Liability on Advance Received (Table 11A)


class GSTR1DocumentType(str, Enum):
    """Document classification for GSTR-1 line items."""

    INVOICE = "INVOICE"
    CREDIT_NOTE = "CREDIT_NOTE"
    DEBIT_NOTE = "DEBIT_NOTE"
    REVISED_INVOICE = "REVISED_INVOICE"


@dataclass
class GSTR1InvoiceItem:
    """Represents an individual line-item or invoice-level record extracted from GSTR-1."""

    invoice_number: str
    invoice_date: Optional[date] = None
    recipient_gstin: Optional[str] = None
    recipient_name: Optional[str] = None
    supply_type: GSTR1SupplyType = GSTR1SupplyType.B2B
    document_type: GSTR1DocumentType = GSTR1DocumentType.INVOICE
    pos_state_code: Optional[str] = None  # Place of Supply
    is_reverse_charge: bool = False
    rate: Decimal = Decimal("0.00")
    taxable_value: Decimal = Decimal("0.00")
    igst_amount: Decimal = Decimal("0.00")
    cgst_amount: Decimal = Decimal("0.00")
    sgst_amount: Decimal = Decimal("0.00")
    cess_amount: Decimal = Decimal("0.00")
    total_invoice_value: Decimal = Decimal("0.00")
    original_invoice_number: Optional[str] = None  # For Credit/Debit Notes
    page_number: Optional[int] = None
    raw_text: Optional[str] = None

    def __post_init__(self) -> None:
        if self.invoice_number:
            self.invoice_number = self.invoice_number.strip().upper()
        if self.recipient_gstin:
            self.recipient_gstin = self.recipient_gstin.strip().upper()
        if self.pos_state_code:
            self.pos_state_code = self.pos_state_code.strip()


@dataclass
class GSTR1SummaryTotals:
    """Table-level aggregate totals declared in GSTR-1 return summary."""

    total_taxable_value: Decimal = Decimal("0.00")
    total_igst: Decimal = Decimal("0.00")
    total_cgst: Decimal = Decimal("0.00")
    total_sgst: Decimal = Decimal("0.00")
    total_cess: Decimal = Decimal("0.00")
    total_tax_liability: Decimal = Decimal("0.00")
    total_invoice_count: int = 0
    b2b_taxable_value: Decimal = Decimal("0.00")
    b2c_taxable_value: Decimal = Decimal("0.00")
    export_taxable_value: Decimal = Decimal("0.00")
    nil_exempt_taxable_value: Decimal = Decimal("0.00")
    credit_note_taxable_value: Decimal = Decimal("0.00")
    debit_note_taxable_value: Decimal = Decimal("0.00")


@dataclass
class GSTR1Facts:
    """Consolidated facts extracted from GSTR-1 return evidence or JSON payloads."""

    gstin: Optional[str] = None
    legal_name: Optional[str] = None
    trade_name: Optional[str] = None
    tax_period: Optional[GSTPeriod] = None
    filing_status: Optional[str] = None  # FILED, SAVED, SUBMITTED
    arn: Optional[str] = None             # Application Reference Number
    filing_date: Optional[date] = None
    invoices: List[GSTR1InvoiceItem] = field(default_factory=list)
    credit_debit_notes: List[GSTR1InvoiceItem] = field(default_factory=list)
    declared_summary: Optional[GSTR1SummaryTotals] = None

    def compute_detailed_totals(self) -> GSTR1SummaryTotals:
        """Helper to calculate computed sum from detailed line-item records."""
        totals = GSTR1SummaryTotals()
        all_items = self.invoices + self.credit_debit_notes
        totals.total_invoice_count = len(all_items)

        for item in all_items:
            sign = Decimal("-1") if item.document_type == GSTR1DocumentType.CREDIT_NOTE else Decimal("1")
            
            totals.total_taxable_value += item.taxable_value * sign
            totals.total_igst += item.igst_amount * sign
            totals.total_cgst += item.cgst_amount * sign
            totals.total_sgst += item.sgst_amount * sign
            totals.total_cess += item.cess_amount * sign

            if item.supply_type == GSTR1SupplyType.B2B:
                totals.b2b_taxable_value += item.taxable_value * sign
            elif item.supply_type in (GSTR1SupplyType.B2CL, GSTR1SupplyType.B2CS):
                totals.b2c_taxable_value += item.taxable_value * sign
            elif item.supply_type == GSTR1SupplyType.EXPORT:
                totals.export_taxable_value += item.taxable_value * sign
            elif item.supply_type == GSTR1SupplyType.NIL_RATED:
                totals.nil_exempt_taxable_value += item.taxable_value * sign

        totals.total_tax_liability = (
            totals.total_igst + totals.total_cgst + totals.total_sgst + totals.total_cess
        )
        return totals


@dataclass
class GSTR1Evidence:
    """Container for documents, raw table extracts, and extracted fields for GSTR-1."""

    documents: List[DocumentRecord] = field(default_factory=list)
    extracted_fields: Dict[str, ExtractedField] = field(default_factory=dict)
    primary_return_record: Optional[DocumentRecord] = None
    raw_tables: List[Dict[str, Any]] = field(default_factory=list)
    raw_text_by_page: Dict[int, str] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class GSTR1Context:
    """Complete context container needed to run the GST.GSTR1 compliance module."""

    profile: GSTRegistrationProfile
    current_period: GSTPeriod
    facts: GSTR1Facts
    evidence: GSTR1Evidence = field(default_factory=GSTR1Evidence)
    metadata: Dict[str, Any] = field(default_factory=dict)