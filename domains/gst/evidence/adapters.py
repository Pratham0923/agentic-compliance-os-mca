"""
domains/gst/evidence/adapters.py

Standardized data adapters bridging raw domain models, portal JSON schemas,
and ERP accounting formats into the generic cross-source reconciliation pipeline.
Provides bi-directional conversions for:
- GSTR-2B inward items <-> Generic Reconciliation inputs
- Purchase Register (PR) line items <-> Generic Reconciliation inputs
- GSTR-1 outward table lines <-> GSTR-3B Table 3.1 liability rows
"""

from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from domains.gst.compliance.gstr2b_recon.schema import (
    DocumentNature,
    GSTR2BItem,
    PurchaseRegisterItem,
)
from domains.gst.compliance.gstr1_3b_recon.schema import (
    GSTR1OutwardDetails,
    GSTR3BOutwardDetails,
    TaxBreakupValues,
)
from domains.gst.evidence.normalization import (
    clean_gst_doc_number,
    normalize_gstin,
    parse_gst_date,
    parse_gst_monetary_value,
)
from domains.gst.evidence.reconciliation import (
    GenericReconciliationPipeline,
    ReconciledPair,
    VarianceMetrics,
)


# -------------------------------------------------------------------------
# Inward Supply Adapters (Purchase Register vs GSTR-2B)
# -------------------------------------------------------------------------

def pr_item_key_extractor(item: PurchaseRegisterItem) -> Tuple[str, str, str]:
    """Extracts (Supplier GSTIN, Normalized Doc No, Doc Nature) for Purchase Register."""
    gstin = normalize_gstin(item.supplier_gstin) or item.supplier_gstin.strip().upper()
    doc_no = str(item.document_number).strip().upper()
    doc_type = item.document_type.value if isinstance(item.document_type, DocumentNature) else str(item.document_type)
    return gstin, doc_no, doc_type


def gstr2b_item_key_extractor(item: GSTR2BItem) -> Tuple[str, str, str]:
    """Extracts (Supplier GSTIN, Normalized Doc No, Doc Nature) for GSTR-2B Item."""
    gstin = normalize_gstin(item.supplier_gstin) or item.supplier_gstin.strip().upper()
    doc_no = str(item.document_number).strip().upper()
    doc_type = item.document_type.value if isinstance(item.document_type, DocumentNature) else str(item.document_type)
    return gstin, doc_no, doc_type


def pr_tax_extractor(item: PurchaseRegisterItem) -> Decimal:
    """Calculates total tax claimed on a Purchase Register entry."""
    return item.igst_amount + item.cgst_amount + item.sgst_amount + item.cess_amount


def gstr2b_tax_extractor(item: GSTR2BItem) -> Decimal:
    """Calculates total tax available on an auto-drafted GSTR-2B entry."""
    return item.igst_amount + item.cgst_amount + item.sgst_amount + item.cess_amount


def build_inward_reconciliation_pipeline(
    pr_items: List[PurchaseRegisterItem],
    gstr2b_items: List[GSTR2BItem],
    tolerance: Decimal = Decimal("1.00"),
) -> GenericReconciliationPipeline[PurchaseRegisterItem, GSTR2BItem]:
    """
    Constructs a pre-configured GenericReconciliationPipeline instance
    for reconciling inward purchase registers against GSTR-2B statements.
    """
    return GenericReconciliationPipeline[PurchaseRegisterItem, GSTR2BItem](
        items_a=pr_items,
        items_b=gstr2b_items,
        key_extractor_a=pr_item_key_extractor,
        key_extractor_b=gstr2b_item_key_extractor,
        date_extractor_a=lambda pr: pr.document_date,
        date_extractor_b=lambda b2: b2.document_date,
        taxable_extractor_a=lambda pr: pr.taxable_value,
        taxable_extractor_b=lambda b2: b2.taxable_value,
        tax_extractor_a=pr_tax_extractor,
        tax_extractor_b=gstr2b_tax_extractor,
        tolerance=tolerance,
    )


# -------------------------------------------------------------------------
# Outward Supply Summary Adapters (GSTR-1 vs GSTR-3B)
# -------------------------------------------------------------------------

def outward_head_key_extractor(item: Tuple[str, TaxBreakupValues]) -> Tuple[str, str, str]:
    """Key extractor for tabular head comparisons: (Section, Head Name, Constant)."""
    section_name, _ = item
    return "OUTWARD_LIABILITY", section_name.upper(), "TAX_HEAD"


def build_outward_head_reconciliation_pipeline(
    gstr1_outward: GSTR1OutwardDetails,
    gstr3b_outward: GSTR3BOutwardDetails,
    tolerance: Decimal = Decimal("1.00"),
) -> GenericReconciliationPipeline[Tuple[str, TaxBreakupValues], Tuple[str, TaxBreakupValues]]:
    """
    Constructs an adapter pipeline to reconcile consolidated outward categories
    between GSTR-1 and GSTR-3B Table 3.1.
    """
    g1_net = gstr1_outward.net_taxable_outward()
    g3b_total = gstr3b_outward.total_taxable_outward()

    items_a = [
        ("NET_TAXABLE_OUTWARD", g1_net),
        ("B2B_SUPPLIES", gstr1_outward.b2b_taxable),
        ("ZERO_RATED_EXPORTS", gstr1_outward.zero_rated_exports),
    ]

    items_b = [
        ("NET_TAXABLE_OUTWARD", g3b_total),
        ("B2B_SUPPLIES", gstr3b_outward.table_3_1_a),
        ("ZERO_RATED_EXPORTS", gstr3b_outward.table_3_1_b),
    ]

    return GenericReconciliationPipeline[Tuple[str, TaxBreakupValues], Tuple[str, TaxBreakupValues]](
        items_a=items_a,
        items_b=items_b,
        key_extractor_a=outward_head_key_extractor,
        key_extractor_b=outward_head_key_extractor,
        date_extractor_a=None,
        date_extractor_b=None,
        taxable_extractor_a=lambda it: it[1].taxable_value,
        taxable_extractor_b=lambda it: it[1].taxable_value,
        tax_extractor_a=lambda it: it[1].total_tax,
        tax_extractor_b=lambda it: it[1].total_tax,
        tolerance=tolerance,
    )


# -------------------------------------------------------------------------
# Raw Portal / JSON Extraction Adapters
# -------------------------------------------------------------------------

def adapt_raw_portal_b2b_to_gstr2b_items(raw_b2b_list: List[Dict[str, Any]]) -> List[GSTR2BItem]:
    """
    Transforms raw JSON responses from the GST Portal API (e.g. /returns/gstr2b)
    into validated GSTR2BItem domain entities.
    """
    adapted_items: List[GSTR2BItem] = []

    for ctin_block in raw_b2b_list:
        supplier_gstin = ctin_block.get("ctin") or ctin_block.get("supplier_gstin", "")
        supplier_name = ctin_block.get("trdNm") or ctin_block.get("trade_name")

        for inv in ctin_block.get("inv", []):
            doc_no = str(inv.get("inum") or inv.get("doc_num") or "")
            doc_dt = parse_gst_date(inv.get("dt") or inv.get("doc_date"))
            doc_type_raw = str(inv.get("typ") or inv.get("doc_type") or "INV").upper()

            if "CR" in doc_type_raw or "CN" in doc_type_raw:
                doc_type = DocumentNature.CREDIT_NOTE
            elif "DR" in doc_type_raw or "DN" in doc_type_raw:
                doc_type = DocumentNature.DEBIT_NOTE
            else:
                doc_type = DocumentNature.INVOICE

            total_val = parse_gst_monetary_value(inv.get("val") or inv.get("tot_val"))
            pos = str(inv.get("pos") or "")[:2] or None
            rev_charge = str(inv.get("rev") or inv.get("rchrg") or "N").upper() == "Y"
            itc_avail = str(inv.get("itcavl") or "Y").upper()
            inelig_reason = inv.get("rsn") or inv.get("reason")
            filing_status = str(inv.get("srn_status") or inv.get("filing_status") or "Y").upper()

            txval_sum = Decimal("0.00")
            iamt_sum = Decimal("0.00")
            camt_sum = Decimal("0.00")
            samt_sum = Decimal("0.00")
            csamt_sum = Decimal("0.00")

            for item in inv.get("items", []):
                txval_sum += parse_gst_monetary_value(item.get("txval"))
                iamt_sum += parse_gst_monetary_value(item.get("iamt"))
                camt_sum += parse_gst_monetary_value(item.get("camt"))
                samt_sum += parse_gst_monetary_value(item.get("samt"))
                csamt_sum += parse_gst_monetary_value(item.get("csamt"))

            if total_val == Decimal("0.00") and txval_sum > Decimal("0.00"):
                total_val = txval_sum + iamt_sum + camt_sum + samt_sum + csamt_sum

            adapted_items.append(
                GSTR2BItem(
                    supplier_gstin=supplier_gstin.strip().upper(),
                    supplier_name=supplier_name,
                    document_number=doc_no.strip(),
                    document_type=doc_type,
                    document_date=doc_dt,
                    taxable_value=txval_sum,
                    igst_amount=iamt_sum,
                    cgst_amount=camt_sum,
                    sgst_amount=samt_sum,
                    cess_amount=csamt_sum,
                    total_value=total_val,
                    pos_state_code=pos,
                    itc_availability=itc_avail,
                    itc_ineligibility_reason=inelig_reason,
                    supplier_filing_status=filing_status,
                )
            )

    return adapted_items