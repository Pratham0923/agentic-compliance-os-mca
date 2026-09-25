"""
domains/gst/compliance/gstr1_3b_recon/schema.py

Data models and structured types for Form GSTR-1 vs Form GSTR-3B outward liability reconciliation.
Tracks table-by-table outward supply declarations, tax rate breakups, credit/debit note adjustments,
and computes variances across IGST, CGST, SGST, and Cess under Rule 88C of the CGST Rules
and Section 75(12) of the CGST Act (DRC-01B liability mismatch triggers).
"""

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Dict, List, Optional

from core.models import DocumentRecord, ExtractedField
from domains.gst.context import GSTPeriod, GSTRegistrationProfile


@dataclass
class TaxBreakupValues:
    """Standard monetary tax breakup across heads."""

    taxable_value: Decimal = Decimal("0.00")
    igst: Decimal = Decimal("0.00")
    cgst: Decimal = Decimal("0.00")
    sgst: Decimal = Decimal("0.00")
    cess: Decimal = Decimal("0.00")

    @property
    def total_tax(self) -> Decimal:
        """Returns the sum of all tax heads excluding taxable value."""
        return self.igst + self.cgst + self.sgst + self.cess

    @property
    def total_value(self) -> Decimal:
        """Returns the gross total including taxable base and taxes."""
        return self.taxable_value + self.total_tax


@dataclass
class GSTR1OutwardDetails:
    """
    Consolidated outward supply figures extracted from Form GSTR-1 / IFF tables.
    Matches the reporting lines of Tables 4, 5, 6, 7, 9, 10, and 11.
    """

    # Table 4 & 4A: B2B Supplies (regular, reverse charge, SEZ with/without payment)
    b2b_taxable: TaxBreakupValues = field(default_factory=TaxBreakupValues)

    # Table 5: B2C Large Inter-State Supplies (invoice value > ₹2.5L / threshold)
    b2c_large: TaxBreakupValues = field(default_factory=TaxBreakupValues)

    # Table 6: Zero Rated Supplies and Deemed Exports
    zero_rated_exports: TaxBreakupValues = field(default_factory=TaxBreakupValues)

    # Table 7: B2C Others (Small supplies net of credit/debit notes)
    b2c_others: TaxBreakupValues = field(default_factory=TaxBreakupValues)

    # Table 8: Nil Rated, Exempted, and Non-GST Supplies
    nil_exempt_non_gst_value: Decimal = Decimal("0.00")

    # Table 9B: Credit and Debit Notes (Registered & Unregistered)
    credit_notes: TaxBreakupValues = field(default_factory=TaxBreakupValues)
    debit_notes: TaxBreakupValues = field(default_factory=TaxBreakupValues)

    # Table 11: Advances received and advance adjustments
    advances_adjusted: TaxBreakupValues = field(default_factory=TaxBreakupValues)

    @property
    def nil_exempt(self) -> TaxBreakupValues:
        return TaxBreakupValues(taxable_value=self.nil_exempt_non_gst_value)

    def net_taxable_outward(self) -> TaxBreakupValues:
        """
        Computes net taxable outward supplies (excluding reverse charge outward supplies)
        to compare with GSTR-3B Table 3.1(a) + 3.1(b).
        Formula: (B2B + B2C Large + Zero Rated + B2C Others + Debit Notes + Adv Adjustments) - Credit Notes
        """
        return TaxBreakupValues(
            taxable_value=(
                self.b2b_taxable.taxable_value
                + self.b2c_large.taxable_value
                + self.zero_rated_exports.taxable_value
                + self.b2c_others.taxable_value
                + self.debit_notes.taxable_value
                + self.advances_adjusted.taxable_value
                - self.credit_notes.taxable_value
            ),
            igst=(
                self.b2b_taxable.igst
                + self.b2c_large.igst
                + self.zero_rated_exports.igst
                + self.b2c_others.igst
                + self.debit_notes.igst
                + self.advances_adjusted.igst
                - self.credit_notes.igst
            ),
            cgst=(
                self.b2b_taxable.cgst
                + self.b2c_large.cgst
                + self.zero_rated_exports.cgst
                + self.b2c_others.cgst
                + self.debit_notes.cgst
                + self.advances_adjusted.cgst
                - self.credit_notes.cgst
            ),
            sgst=(
                self.b2b_taxable.sgst
                + self.b2c_large.sgst
                + self.zero_rated_exports.sgst
                + self.b2c_others.sgst
                + self.debit_notes.sgst
                + self.advances_adjusted.sgst
                - self.credit_notes.sgst
            ),
            cess=(
                self.b2b_taxable.cess
                + self.b2c_large.cess
                + self.zero_rated_exports.cess
                + self.b2c_others.cess
                + self.debit_notes.cess
                + self.advances_adjusted.cess
                - self.credit_notes.cess
            ),
        )


@dataclass
class GSTR3BOutwardDetails:
    """
    Summary outward liabilities declared in Form GSTR-3B Table 3.1.
    """

    # Table 3.1(a): Outward taxable supplies (other than zero rated, nil, and exempted)
    table_3_1_a: TaxBreakupValues = field(default_factory=TaxBreakupValues)

    # Table 3.1(b): Outward taxable supplies (zero rated)
    table_3_1_b: TaxBreakupValues = field(default_factory=TaxBreakupValues)

    # Table 3.1(c): Other outward supplies (Nil rated, exempted)
    table_3_1_c_value: Decimal = Decimal("0.00")

    # Table 3.1(e): Non-GST outward supplies
    table_3_1_e_value: Decimal = Decimal("0.00")
    table_3_1_d_rcm: TaxBreakupValues = field(default_factory=TaxBreakupValues)

    @property
    def table_3_1_c(self) -> TaxBreakupValues:
        return TaxBreakupValues(taxable_value=self.table_3_1_c_value)

    def total_taxable_outward(self) -> TaxBreakupValues:
        """Returns the aggregated taxable outward liability declared in Table 3.1(a) and 3.1(b)."""
        return TaxBreakupValues(
            taxable_value=self.table_3_1_a.taxable_value + self.table_3_1_b.taxable_value,
            igst=self.table_3_1_a.igst + self.table_3_1_b.igst,
            cgst=self.table_3_1_a.cgst + self.table_3_1_b.cgst,
            sgst=self.table_3_1_a.sgst + self.table_3_1_b.sgst,
            cess=self.table_3_1_a.cess + self.table_3_1_b.cess,
        )


@dataclass
class GSTR1To3BTableVariance:
    """Represents differential liability for an individual tax head or supply classification."""

    head_name: str = ""
    gstr1_amount: Decimal = Decimal("0.00")
    gstr3b_amount: Decimal = Decimal("0.00")
    variance: Decimal = Decimal("0.00")               # gstr1_amount - gstr3b_amount
    variance_percentage: Decimal = Decimal("0.00")    # (variance / gstr1_amount) * 100
    is_excess_liability_in_gstr1: bool = False        # GSTR-1 > GSTR-3B (Rule 88C DRC-01B trigger)


@dataclass
class TaxHeadVariance(GSTR1To3BTableVariance):
    """Compatibility name used by the GST validator contract."""

    head: str = ""

    def __post_init__(self) -> None:
        if not self.head_name:
            self.head_name = self.head


def _variance_head(variance: GSTR1To3BTableVariance) -> str:
    return variance.head_name or getattr(variance, "head", "")


@dataclass
class GSTR1To3BVarianceSummary:
    """
    High-level metrics comparing GSTR-1 declarations against GSTR-3B payments.
    Evaluates DRC-01B thresholds (Rule 88C): Tax difference exceeding ₹25,00,000 and 20%.
    """

    gstr1_total_tax: Decimal = Decimal("0.00")
    gstr3b_total_tax: Decimal = Decimal("0.00")
    net_tax_variance: Decimal = Decimal("0.00")        # Total tax differential
    variance_percentage: Decimal = Decimal("0.00")

    gstr1_taxable_total: Decimal = Decimal("0.00")
    gstr3b_taxable_total: Decimal = Decimal("0.00")
    net_taxable_variance: Decimal = Decimal("0.00")

    # Table-level head variances
    igst_variance: GSTR1To3BTableVariance = field(
        default_factory=lambda: GSTR1To3BTableVariance("IGST")
    )
    cgst_variance: GSTR1To3BTableVariance = field(
        default_factory=lambda: GSTR1To3BTableVariance("CGST")
    )
    sgst_variance: GSTR1To3BTableVariance = field(
        default_factory=lambda: GSTR1To3BTableVariance("SGST")
    )
    cess_variance: GSTR1To3BTableVariance = field(
        default_factory=lambda: GSTR1To3BTableVariance("CESS")
    )

    drc_01b_triggered: bool = False
    drc_01b_reasons: List[str] = field(default_factory=list)
    total_gstr1_taxable: Optional[Decimal] = None
    total_gstr3b_taxable: Optional[Decimal] = None
    total_gstr1_tax: Optional[Decimal] = None
    total_gstr3b_tax: Optional[Decimal] = None

    def __post_init__(self) -> None:
        if self.total_gstr1_taxable is not None:
            self.gstr1_taxable_total = self.total_gstr1_taxable
        if self.total_gstr3b_taxable is not None:
            self.gstr3b_taxable_total = self.total_gstr3b_taxable
        if self.total_gstr1_tax is not None:
            self.gstr1_total_tax = self.total_gstr1_tax
        if self.total_gstr3b_tax is not None:
            self.gstr3b_total_tax = self.total_gstr3b_tax


@dataclass
class GSTR1To3BReconFacts:
    """Extracted facts for both outward returns and computed reconciliation variance."""

    gstin: Optional[str] = None
    tax_period: Optional[GSTPeriod] = None
    gstr1_arn: Optional[str] = None
    gstr3b_arn: Optional[str] = None
    gstr1_filing_date: Optional[str] = None
    gstr3b_filing_date: Optional[str] = None

    gstr1_outward: GSTR1OutwardDetails = field(default_factory=GSTR1OutwardDetails)
    gstr3b_outward: GSTR3BOutwardDetails = field(default_factory=GSTR3BOutwardDetails)
    summary: GSTR1To3BVarianceSummary = field(default_factory=GSTR1To3BVarianceSummary)


@dataclass
class GSTR1To3BReconEvidence:
    """Evidence container holding GSTR-1, GSTR-3B returns, and extracted metadata."""

    documents: List[DocumentRecord] = field(default_factory=list)
    extracted_fields: Dict[str, ExtractedField] = field(default_factory=dict)
    primary_gstr1_record: Optional[DocumentRecord] = None
    primary_gstr3b_record: Optional[DocumentRecord] = None
    raw_tables: List[Dict[str, Any]] = field(default_factory=list)
    raw_text_by_page: Dict[int, str] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class GSTR1To3BReconContext:
    """Complete execution context container for the GST.GSTR1_3B_RECON module."""

    profile: GSTRegistrationProfile
    current_period: GSTPeriod
    facts: GSTR1To3BReconFacts
    evidence: GSTR1To3BReconEvidence = field(default_factory=GSTR1To3BReconEvidence)
    metadata: Dict[str, Any] = field(default_factory=dict)
    