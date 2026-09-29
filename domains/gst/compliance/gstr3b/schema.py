"""
domains/gst/compliance/gstr3b/schema.py

Defines typed dataclasses and structures for GSTR-3B monthly/quarterly return facts,
including Table 3.1 outward/reverse-charge tax liabilities, Table 4 Input Tax Credit (ITC),
Table 5 exempt/nil-rated inward supplies, and Table 6.1 tax payment offsets.
Captures extracted facts cleanly without making legal or compliance determinations.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, Dict, List, Optional

from core.models import DocumentRecord, ExtractedField
from domains.gst.context import GSTPeriod, GSTRegistrationProfile


@dataclass
class GSTR3BTaxBreakup:
    """Represents monetary breakdown across tax heads for liabilities or ITC."""

    taxable_value: Decimal = Decimal("0.00")
    igst: Decimal = Decimal("0.00")
    cgst: Decimal = Decimal("0.00")
    sgst: Decimal = Decimal("0.00")
    cess: Decimal = Decimal("0.00")

    @property
    def total_tax(self) -> Decimal:
        return self.igst + self.cgst + self.sgst + self.cess


@dataclass
class GSTR3BLiabilityDetails:
    """Table 3.1 & 3.2 Outward supplies and inward supplies liable to reverse charge."""

    # 3.1(a) Outward taxable supplies (other than zero rated, nil rated and exempted)
    outward_taxable: GSTR3BTaxBreakup = field(default_factory=GSTR3BTaxBreakup)
    # 3.1(b) Outward taxable supplies (zero rated)
    zero_rated: GSTR3BTaxBreakup = field(default_factory=GSTR3BTaxBreakup)
    # 3.1(c) Other outward supplies (nil rated, exempted)
    nil_exempt: GSTR3BTaxBreakup = field(default_factory=GSTR3BTaxBreakup)
    # 3.1(d) Inward supplies liable to reverse charge
    inward_reverse_charge: GSTR3BTaxBreakup = field(default_factory=GSTR3BTaxBreakup)
    # 3.1(e) Non-GST outward supplies
    non_gst_outward: GSTR3BTaxBreakup = field(default_factory=GSTR3BTaxBreakup)

    def total_declared_liability(self) -> GSTR3BTaxBreakup:
        """Computes aggregate tax liability across Table 3.1."""
        return GSTR3BTaxBreakup(
            taxable_value=(
                self.outward_taxable.taxable_value
                + self.zero_rated.taxable_value
                + self.nil_exempt.taxable_value
                + self.inward_reverse_charge.taxable_value
                + self.non_gst_outward.taxable_value
            ),
            igst=(
                self.outward_taxable.igst
                + self.zero_rated.igst
                + self.inward_reverse_charge.igst
            ),
            cgst=(
                self.outward_taxable.cgst
                + self.inward_reverse_charge.cgst
            ),
            sgst=(
                self.outward_taxable.sgst
                + self.inward_reverse_charge.sgst
            ),
            cess=(
                self.outward_taxable.cess
                + self.zero_rated.cess
                + self.inward_reverse_charge.cess
            ),
        )


@dataclass
class GSTR3BITCDetails:
    """Table 4 Eligible and Ineligible Input Tax Credit."""

    # 4(A) ITC Available (whether in full or part)
    itc_import_goods: GSTR3BTaxBreakup = field(default_factory=GSTR3BTaxBreakup)       # 4(A)(1)
    itc_import_services: GSTR3BTaxBreakup = field(default_factory=GSTR3BTaxBreakup)    # 4(A)(2)
    itc_reverse_charge: GSTR3BTaxBreakup = field(default_factory=GSTR3BTaxBreakup)     # 4(A)(3)
    itc_isd: GSTR3BTaxBreakup = field(default_factory=GSTR3BTaxBreakup)                # 4(A)(4)
    itc_all_other: GSTR3BTaxBreakup = field(default_factory=GSTR3BTaxBreakup)          # 4(A)(5)

    # 4(B) ITC Reversed
    itc_reversed_rules: GSTR3BTaxBreakup = field(default_factory=GSTR3BTaxBreakup)     # 4(B)(1) Rule 38, 42, 43 & Sec 17(5)
    itc_reversed_others: GSTR3BTaxBreakup = field(default_factory=GSTR3BTaxBreakup)    # 4(B)(2) Others

    # 4(D) Other Details
    ineligible_itc_17_5: GSTR3BTaxBreakup = field(default_factory=GSTR3BTaxBreakup)    # 4(D)(1)
    ineligible_itc_others: GSTR3BTaxBreakup = field(default_factory=GSTR3BTaxBreakup)  # 4(D)(2)

    def total_itc_available(self) -> GSTR3BTaxBreakup:
        """Sum of 4(A) ITC Available."""
        return GSTR3BTaxBreakup(
            igst=(
                self.itc_import_goods.igst
                + self.itc_import_services.igst
                + self.itc_reverse_charge.igst
                + self.itc_isd.igst
                + self.itc_all_other.igst
            ),
            cgst=(
                self.itc_reverse_charge.cgst
                + self.itc_isd.cgst
                + self.itc_all_other.cgst
            ),
            sgst=(
                self.itc_reverse_charge.sgst
                + self.itc_isd.sgst
                + self.itc_all_other.sgst
            ),
            cess=(
                self.itc_import_goods.cess
                + self.itc_import_services.cess
                + self.itc_reverse_charge.cess
                + self.itc_isd.cess
                + self.itc_all_other.cess
            ),
        )

    def total_itc_reversed(self) -> GSTR3BTaxBreakup:
        """Sum of 4(B) ITC Reversed."""
        return GSTR3BTaxBreakup(
            igst=self.itc_reversed_rules.igst + self.itc_reversed_others.igst,
            cgst=self.itc_reversed_rules.cgst + self.itc_reversed_others.cgst,
            sgst=self.itc_reversed_rules.sgst + self.itc_reversed_others.sgst,
            cess=self.itc_reversed_rules.cess + self.itc_reversed_others.cess,
        )

    def net_itc(self) -> GSTR3BTaxBreakup:
        """Table 4(C) Net ITC Available = 4(A) - 4(B)."""
        avail = self.total_itc_available()
        rev = self.total_itc_reversed()
        return GSTR3BTaxBreakup(
            igst=avail.igst - rev.igst,
            cgst=avail.cgst - rev.cgst,
            sgst=avail.sgst - rev.sgst,
            cess=avail.cess - rev.cess,
        )


@dataclass
class GSTR3BPaymentDetails:
    """Table 6.1 Payment of tax through cash ledger and credit ledger offset."""

    tax_payable: GSTR3BTaxBreakup = field(default_factory=GSTR3BTaxBreakup)
    paid_through_itc: GSTR3BTaxBreakup = field(default_factory=GSTR3BTaxBreakup)
    paid_in_cash: GSTR3BTaxBreakup = field(default_factory=GSTR3BTaxBreakup)
    interest_paid_cash: Decimal = Decimal("0.00")
    late_fee_paid_cash: Decimal = Decimal("0.00")


@dataclass
class GSTR3BFacts:
    """Consolidated facts extracted from GSTR-3B return evidence or API exports."""

    gstin: Optional[str] = None
    legal_name: Optional[str] = None
    trade_name: Optional[str] = None
    tax_period: Optional[GSTPeriod] = None
    filing_status: Optional[str] = None  # FILED, SUBMITTED
    arn: Optional[str] = None             # Application Reference Number
    filing_date: Optional[date] = None
    liability: GSTR3BLiabilityDetails = field(default_factory=GSTR3BLiabilityDetails)
    itc: GSTR3BITCDetails = field(default_factory=GSTR3BITCDetails)
    payment: GSTR3BPaymentDetails = field(default_factory=GSTR3BPaymentDetails)


@dataclass
class GSTR3BEvidence:
    """Container for documents, raw table extracts, and extracted fields for GSTR-3B."""

    documents: List[DocumentRecord] = field(default_factory=list)
    extracted_fields: Dict[str, ExtractedField] = field(default_factory=dict)
    primary_return_record: Optional[DocumentRecord] = None
    raw_tables: List[Dict[str, Any]] = field(default_factory=list)
    raw_text_by_page: Dict[int, str] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class GSTR3BContext:
    """Complete context container needed to run the GST.GSTR3B compliance module."""

    profile: GSTRegistrationProfile
    current_period: GSTPeriod
    facts: GSTR3BFacts
    evidence: GSTR3BEvidence = field(default_factory=GSTR3BEvidence)
    metadata: Dict[str, Any] = field(default_factory=dict)