"""
domains/gst/compliance/gstr2b_recon/schema.py

Data models and typed structures for GSTR-2B vs Purchase Register (PR) reconciliation.
Captures line items from both auto-drafted ITC statements (GSTR-2B) and inward purchase
registers (books of accounts), tracking matching states across exact, fuzzy, tolerance,
and missing categories under Section 16(2)(aa) and Rule 36(4).
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional

from core.models import DocumentRecord, ExtractedField
from domains.gst.context import GSTPeriod, GSTRegistrationProfile


class GSTR2BReconMatchStatus(str, Enum):
    """Categorization of individual line-item reconciliation outcomes."""

    EXACT_MATCH = "EXACT_MATCH"                          # GSTIN, Doc No, Date, Values match
    PROBABLE_MATCH = "PROBABLE_MATCH"                    # Normalized doc no or fuzzy date match
    VALUE_MISMATCH = "VALUE_MISMATCH"                    # Key matches, taxable or tax values differ
    IN_2B_NOT_IN_PR = "IN_2B_NOT_IN_PR"                  # Available in 2B, not booked in purchase register
    IN_PR_NOT_IN_2B = "IN_PR_NOT_IN_2B"                  # Booked in purchase register, missing in GSTR-2B
    ITC_INELIGIBLE_IN_2B = "ITC_INELIGIBLE_IN_2B"        # Present in 2B but marked ineligible (e.g., POS issue)
    SUPPLIER_GSTR1_NOT_FILED = "SUPPLIER_GSTR1_NOT_FILED" # Supplier has not filed GSTR-1
    NORMALIZED_MATCH = "PROBABLE_MATCH"
    FUZZY_MATCH = "PROBABLE_MATCH"
    TAX_VALUE_MISMATCH = "VALUE_MISMATCH"


class DocumentNature(str, Enum):
    """Inward document nature."""

    INVOICE = "INV"
    CREDIT_NOTE = "CRN"
    DEBIT_NOTE = "DBN"
    IMPORT_GOODS = "IMPG"
    IMPORT_SERVICES = "IMPS"


@dataclass
class PurchaseRegisterItem:
    """Line-item record booked in the taxpayer's internal purchase register / ERP."""

    supplier_gstin: str
    entry_id: Optional[str] = None
    supplier_name: Optional[str] = None
    document_number: str = ""
    document_type: DocumentNature = DocumentNature.INVOICE
    document_date: Optional[date] = None
    taxable_value: Decimal = Decimal("0.00")
    igst_amount: Decimal = Decimal("0.00")
    cgst_amount: Decimal = Decimal("0.00")
    sgst_amount: Decimal = Decimal("0.00")
    cess_amount: Decimal = Decimal("0.00")
    total_value: Decimal = Decimal("0.00")
    pos_state_code: Optional[str] = None
    is_reverse_charge: bool = False
    is_itc_eligible: bool = True
    source_row_id: Optional[str] = None
    page_number: int = 1


@dataclass
class GSTR2BItem:
    """Line-item record extracted from the auto-drafted Form GSTR-2B statement."""

    supplier_gstin: str
    supplier_name: Optional[str] = None
    document_number: str = ""
    document_type: DocumentNature = DocumentNature.INVOICE
    document_date: Optional[date] = None
    taxable_value: Decimal = Decimal("0.00")
    igst_amount: Decimal = Decimal("0.00")
    cgst_amount: Decimal = Decimal("0.00")
    sgst_amount: Decimal = Decimal("0.00")
    cess_amount: Decimal = Decimal("0.00")
    total_value: Decimal = Decimal("0.00")
    pos_state_code: Optional[str] = None
    itc_availability: str = "Y"  # "Y" or "N" (Section 16(2)(aa) eligibility)
    itc_ineligibility_reason: Optional[str] = None
    supplier_filing_status: str = "Y"  # Whether supplier GSTR-1 is filed
    source_row_id: Optional[str] = None
    page_number: int = 1


@dataclass
class GSTR2BReconItem:
    """Matched or unmatched pairing between a Purchase Register item and a GSTR-2B item."""

    recon_id: str = ""
    match_status: GSTR2BReconMatchStatus = GSTR2BReconMatchStatus.EXACT_MATCH
    pair_id: Optional[str] = None
    purchase_item: Optional[PurchaseRegisterItem] = None
    gstr2b_item: Optional[GSTR2BItem] = None
    taxable_diff: Decimal = Decimal("0.00")
    tax_diff: Decimal = Decimal("0.00")
    explanation: Optional[str] = None
    taxable_variance: Optional[Decimal] = None
    tax_variance: Optional[Decimal] = None
    igst_variance: Decimal = Decimal("0.00")
    cgst_variance: Decimal = Decimal("0.00")
    sgst_variance: Decimal = Decimal("0.00")
    cess_variance: Decimal = Decimal("0.00")
    remarks: Optional[str] = None

    def __post_init__(self) -> None:
        if not self.recon_id and self.pair_id:
            self.recon_id = self.pair_id
        if self.pair_id is None:
            self.pair_id = self.recon_id
        if self.taxable_variance is None:
            self.taxable_variance = self.taxable_diff
        else:
            self.taxable_diff = self.taxable_variance
        if self.tax_variance is None:
            self.tax_variance = self.tax_diff
        else:
            self.tax_diff = self.tax_variance
        if self.remarks is None:
            self.remarks = self.explanation


ReconciledItemPair = GSTR2BReconItem
MatchStatus = GSTR2BReconMatchStatus


@dataclass
class GSTR2BReconSummary:
    """Aggregate reconciliation metrics across all processed purchase and 2B records."""

    total_pr_invoices_count: int = 0
    total_2b_invoices_count: int = 0
    exact_match_count: int = 0
    value_mismatch_count: int = 0
    in_2b_not_in_pr_count: int = 0
    in_pr_not_in_2b_count: int = 0
    ineligible_itc_count: int = 0

    total_pr_taxable: Decimal = Decimal("0.00")
    total_2b_taxable: Decimal = Decimal("0.00")
    total_pr_itc_claimed: Decimal = Decimal("0.00")
    total_2b_itc_available: Decimal = Decimal("0.00")

    reconciled_eligible_itc: Decimal = Decimal("0.00")
    at_risk_itc_pr_not_in_2b: Decimal = Decimal("0.00")
    unclaimed_itc_in_2b_not_in_pr: Decimal = Decimal("0.00")

    total_pr_invoices: Optional[int] = None
    total_gstr2b_invoices: Optional[int] = None
    matched_invoices_count: Optional[int] = None
    missing_in_2b_count: Optional[int] = None
    unclaimed_in_pr_count: Optional[int] = None
    total_pr_tax_claimed: Optional[Decimal] = None
    total_gstr2b_tax_available: Optional[Decimal] = None
    eligible_matched_itc: Optional[Decimal] = None
    itc_at_risk_missing_in_2b: Optional[Decimal] = None
    ineligible_itc_in_2b: Optional[Decimal] = None
    supplier_unfiled_itc: Optional[Decimal] = None
    total_pr_taxable_value: Optional[Decimal] = None
    total_2b_taxable_value: Optional[Decimal] = None

    def __post_init__(self) -> None:
        if self.total_pr_invoices is not None:
            self.total_pr_invoices_count = self.total_pr_invoices
        if self.total_gstr2b_invoices is not None:
            self.total_2b_invoices_count = self.total_gstr2b_invoices
        if self.matched_invoices_count is None:
            self.matched_invoices_count = self.exact_match_count
        if self.missing_in_2b_count is None:
            self.missing_in_2b_count = self.in_pr_not_in_2b_count
        if self.unclaimed_in_pr_count is None:
            self.unclaimed_in_pr_count = self.in_2b_not_in_pr_count
        if self.total_pr_tax_claimed is not None:
            self.total_pr_itc_claimed = self.total_pr_tax_claimed
        if self.total_gstr2b_tax_available is not None:
            self.total_2b_itc_available = self.total_gstr2b_tax_available
        if self.eligible_matched_itc is not None:
            self.reconciled_eligible_itc = self.eligible_matched_itc
        if self.itc_at_risk_missing_in_2b is None:
            self.itc_at_risk_missing_in_2b = self.at_risk_itc_pr_not_in_2b
        if self.total_pr_taxable_value is not None:
            self.total_pr_taxable = self.total_pr_taxable_value
        if self.total_2b_taxable_value is not None:
            self.total_2b_taxable = self.total_2b_taxable_value


@dataclass
class GSTR2BReconFacts:
    """Consolidated facts and pairings for GSTR-2B vs PR reconciliation."""

    gstin: Optional[str] = None
    tax_period: Optional[GSTPeriod] = None
    purchase_register_items: List[PurchaseRegisterItem] = field(default_factory=list)
    gstr2b_items: List[GSTR2BItem] = field(default_factory=list)
    reconciled_items: List[GSTR2BReconItem] = field(default_factory=list)
    summary: GSTR2BReconSummary = field(default_factory=GSTR2BReconSummary)


@dataclass
class GSTR2BReconEvidence:
    """Evidence container holding GSTR-2B exports, purchase registers, and extraction metadata."""

    documents: List[DocumentRecord] = field(default_factory=list)
    extracted_fields: Dict[str, ExtractedField] = field(default_factory=dict)
    primary_gstr2b_record: Optional[DocumentRecord] = None
    primary_pr_record: Optional[DocumentRecord] = None
    raw_tables: List[Dict[str, Any]] = field(default_factory=list)
    raw_text_by_page: Dict[int, str] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class GSTR2BReconContext:
    """Complete context container required to run the GST.GSTR2B_RECON module."""

    profile: GSTRegistrationProfile
    current_period: GSTPeriod
    facts: GSTR2BReconFacts
    evidence: GSTR2BReconEvidence = field(default_factory=GSTR2BReconEvidence)
    metadata: Dict[str, Any] = field(default_factory=dict)