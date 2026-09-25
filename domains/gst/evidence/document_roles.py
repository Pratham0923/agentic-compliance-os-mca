"""
domains/gst/evidence/document_roles.py

Canonical registry of recognized document roles, categories, and authority levels
across the Indian GST compliance domain.
Provides reverse lookups, alias mappings, and categorization helpers for inward,
outward, summary, challan, and audit documentation.
"""

from enum import Enum
from typing import Dict, FrozenSet, List, Optional, Set


class GSTDocumentCategory(str, Enum):
    """Broad functional classifications of GST regulatory evidence."""

    OUTWARD_RETURN = "OUTWARD_RETURN"
    INWARD_STATEMENT = "INWARD_STATEMENT"
    SUMMARY_RETURN = "SUMMARY_RETURN"
    INTERNAL_REGISTER = "INTERNAL_REGISTER"
    PAYMENT_CHALLAN = "PAYMENT_CHALLAN"
    STATUTORY_NOTICE = "STATUTORY_NOTICE"
    ANNUAL_AUDIT = "ANNUAL_AUDIT"
    DATA_EXPORT = "DATA_EXPORT"
    UNKNOWN = "UNKNOWN"


class GSTDocumentRole(str, Enum):
    """Canonical role identifiers for all GST documents handled by the compliance OS."""

    # Outward Supplies
    GSTR1_RETURN = "GSTR1_RETURN"
    GSTR1_JSON = "GSTR1_JSON"
    IFF_STATEMENT = "IFF_STATEMENT"

    # Inward Supplies & Auto-Drafted Statements
    GSTR2A_STATEMENT = "GSTR2A_STATEMENT"
    GSTR2B_STATEMENT = "GSTR2B_STATEMENT"
    GSTR2B_JSON = "GSTR2B_JSON"

    # Summary & Composite Returns
    GSTR3B_RETURN = "GSTR3B_RETURN"
    GSTR3B_SUMMARY = "GSTR3B_SUMMARY"
    GSTR3B_JSON = "GSTR3B_JSON"
    CMP08_STATEMENT = "CMP08_STATEMENT"
    GSTR4_RETURN = "GSTR4_RETURN"
    GSTR6_RETURN = "GSTR6_RETURN"

    # Internal Books & Accounting Registers
    PURCHASE_REGISTER = "PURCHASE_REGISTER"
    SALES_REGISTER = "SALES_REGISTER"
    INWARD_INVOICE_REGISTER = "INWARD_INVOICE_REGISTER"
    OUTWARD_INVOICE_REGISTER = "OUTWARD_INVOICE_REGISTER"

    # Annual Returns & Reconciliations
    GSTR9_ANNUAL_RETURN = "GSTR9_ANNUAL_RETURN"
    GSTR9C_RECONCILIATION = "GSTR9C_RECONCILIATION"

    # Challans, Notices & Orders
    PMT06_CHALLAN = "PMT06_CHALLAN"
    DRC01B_NOTICE = "DRC01B_NOTICE"
    DRC01C_NOTICE = "DRC01C_NOTICE"
    DRC03_INTIMATION = "DRC03_INTIMATION"

    UNKNOWN = "UNKNOWN"


# Mapping from canonical role to its primary functional category
DOCUMENT_ROLE_TO_CATEGORY: Dict[GSTDocumentRole, GSTDocumentCategory] = {
    GSTDocumentRole.GSTR1_RETURN: GSTDocumentCategory.OUTWARD_RETURN,
    GSTDocumentRole.GSTR1_JSON: GSTDocumentCategory.DATA_EXPORT,
    GSTDocumentRole.IFF_STATEMENT: GSTDocumentCategory.OUTWARD_RETURN,
    GSTDocumentRole.GSTR2A_STATEMENT: GSTDocumentCategory.INWARD_STATEMENT,
    GSTDocumentRole.GSTR2B_STATEMENT: GSTDocumentCategory.INWARD_STATEMENT,
    GSTDocumentRole.GSTR2B_JSON: GSTDocumentCategory.DATA_EXPORT,
    GSTDocumentRole.GSTR3B_RETURN: GSTDocumentCategory.SUMMARY_RETURN,
    GSTDocumentRole.GSTR3B_SUMMARY: GSTDocumentCategory.SUMMARY_RETURN,
    GSTDocumentRole.GSTR3B_JSON: GSTDocumentCategory.DATA_EXPORT,
    GSTDocumentRole.CMP08_STATEMENT: GSTDocumentCategory.SUMMARY_RETURN,
    GSTDocumentRole.GSTR4_RETURN: GSTDocumentCategory.SUMMARY_RETURN,
    GSTDocumentRole.GSTR6_RETURN: GSTDocumentCategory.SUMMARY_RETURN,
    GSTDocumentRole.PURCHASE_REGISTER: GSTDocumentCategory.INTERNAL_REGISTER,
    GSTDocumentRole.SALES_REGISTER: GSTDocumentCategory.INTERNAL_REGISTER,
    GSTDocumentRole.INWARD_INVOICE_REGISTER: GSTDocumentCategory.INTERNAL_REGISTER,
    GSTDocumentRole.OUTWARD_INVOICE_REGISTER: GSTDocumentCategory.INTERNAL_REGISTER,
    GSTDocumentRole.GSTR9_ANNUAL_RETURN: GSTDocumentCategory.ANNUAL_AUDIT,
    GSTDocumentRole.GSTR9C_RECONCILIATION: GSTDocumentCategory.ANNUAL_AUDIT,
    GSTDocumentRole.PMT06_CHALLAN: GSTDocumentCategory.PAYMENT_CHALLAN,
    GSTDocumentRole.DRC01B_NOTICE: GSTDocumentCategory.STATUTORY_NOTICE,
    GSTDocumentRole.DRC01C_NOTICE: GSTDocumentCategory.STATUTORY_NOTICE,
    GSTDocumentRole.DRC03_INTIMATION: GSTDocumentCategory.PAYMENT_CHALLAN,
    GSTDocumentRole.UNKNOWN: GSTDocumentCategory.UNKNOWN,
}

# String aliases, common OCR misreads, and portal headers mapped to canonical roles
ROLE_ALIASES: Dict[str, GSTDocumentRole] = {
    # GSTR-1 / IFF
    "gstr1": GSTDocumentRole.GSTR1_RETURN,
    "gstr_1": GSTDocumentRole.GSTR1_RETURN,
    "gstr1_pdf": GSTDocumentRole.GSTR1_RETURN,
    "gstr1_excel": GSTDocumentRole.GSTR1_RETURN,
    "gstr1_summary": GSTDocumentRole.GSTR1_RETURN,
    "form_gstr1": GSTDocumentRole.GSTR1_RETURN,
    "form_gstr_1": GSTDocumentRole.GSTR1_RETURN,
    "gstr1_return": GSTDocumentRole.GSTR1_RETURN,
    "gstr1_json": GSTDocumentRole.GSTR1_JSON,
    "gstr_1_json": GSTDocumentRole.GSTR1_JSON,
    "portal_gstr1_json": GSTDocumentRole.GSTR1_JSON,
    "iff": GSTDocumentRole.IFF_STATEMENT,
    "iff_return": GSTDocumentRole.IFF_STATEMENT,
    "form_iff": GSTDocumentRole.IFF_STATEMENT,
    "qrmp_iff": GSTDocumentRole.IFF_STATEMENT,
    "iff_statement": GSTDocumentRole.IFF_STATEMENT,

    # GSTR-2A / 2B
    "gstr2a": GSTDocumentRole.GSTR2A_STATEMENT,
    "gstr_2a": GSTDocumentRole.GSTR2A_STATEMENT,
    "form_gstr2a": GSTDocumentRole.GSTR2A_STATEMENT,
    "gstr2b": GSTDocumentRole.GSTR2B_STATEMENT,
    "gstr_2b": GSTDocumentRole.GSTR2B_STATEMENT,
    "gstr2b_pdf": GSTDocumentRole.GSTR2B_STATEMENT,
    "gstr2b_excel": GSTDocumentRole.GSTR2B_STATEMENT,
    "form_gstr2b": GSTDocumentRole.GSTR2B_STATEMENT,
    "form_gstr_2b": GSTDocumentRole.GSTR2B_STATEMENT,
    "gstr2b_statement": GSTDocumentRole.GSTR2B_STATEMENT,
    "auto_drafted_itc_statement": GSTDocumentRole.GSTR2B_STATEMENT,
    "gstr2b_json": GSTDocumentRole.GSTR2B_JSON,
    "gstr2b_raw_json": GSTDocumentRole.GSTR2B_JSON,
    "gstr_2b_json": GSTDocumentRole.GSTR2B_JSON,
    "portal_2b_json": GSTDocumentRole.GSTR2B_JSON,

    # GSTR-3B
    "gstr3b": GSTDocumentRole.GSTR3B_RETURN,
    "gstr_3b": GSTDocumentRole.GSTR3B_RETURN,
    "gstr3b_pdf": GSTDocumentRole.GSTR3B_RETURN,
    "form_gstr3b": GSTDocumentRole.GSTR3B_RETURN,
    "form_gstr_3b": GSTDocumentRole.GSTR3B_RETURN,
    "gstr3b_return": GSTDocumentRole.GSTR3B_RETURN,
    "gstr3b_summary": GSTDocumentRole.GSTR3B_SUMMARY,
    "gstr3b_excel": GSTDocumentRole.GSTR3B_SUMMARY,
    "gstr3b_report": GSTDocumentRole.GSTR3B_SUMMARY,
    "gstr3b_json": GSTDocumentRole.GSTR3B_JSON,
    "gstr_3b_json": GSTDocumentRole.GSTR3B_JSON,
    "portal_gstr3b_json": GSTDocumentRole.GSTR3B_JSON,

    # Registers
    "purchase_register": GSTDocumentRole.PURCHASE_REGISTER,
    "pr": GSTDocumentRole.PURCHASE_REGISTER,
    "purchase_journal": GSTDocumentRole.PURCHASE_REGISTER,
    "inward_register": GSTDocumentRole.PURCHASE_REGISTER,
    "bills_register": GSTDocumentRole.PURCHASE_REGISTER,
    "ap_register": GSTDocumentRole.PURCHASE_REGISTER,
    "tally_purchase_register": GSTDocumentRole.INWARD_INVOICE_REGISTER,
    "sap_miro_register": GSTDocumentRole.INWARD_INVOICE_REGISTER,
    "sales_register": GSTDocumentRole.SALES_REGISTER,
    "sr": GSTDocumentRole.SALES_REGISTER,
    "sales_journal": GSTDocumentRole.SALES_REGISTER,
    "outward_register": GSTDocumentRole.SALES_REGISTER,
    "ar_register": GSTDocumentRole.SALES_REGISTER,
    "inward_invoice_register": GSTDocumentRole.INWARD_INVOICE_REGISTER,
    "vendor_invoices_report": GSTDocumentRole.INWARD_INVOICE_REGISTER,
    "outward_invoice_register": GSTDocumentRole.OUTWARD_INVOICE_REGISTER,

    # Annual & Reconciliations
    "gstr9": GSTDocumentRole.GSTR9_ANNUAL_RETURN,
    "gstr_9": GSTDocumentRole.GSTR9_ANNUAL_RETURN,
    "form_gstr9": GSTDocumentRole.GSTR9_ANNUAL_RETURN,
    "gstr9_annual_return": GSTDocumentRole.GSTR9_ANNUAL_RETURN,
    "gstr9c": GSTDocumentRole.GSTR9C_RECONCILIATION,
    "gstr_9c": GSTDocumentRole.GSTR9C_RECONCILIATION,
    "form_gstr9c": GSTDocumentRole.GSTR9C_RECONCILIATION,
    "gstr9c_reconciliation": GSTDocumentRole.GSTR9C_RECONCILIATION,

    # Challans & Notices
    "pmt06": GSTDocumentRole.PMT06_CHALLAN,
    "pmt_06": GSTDocumentRole.PMT06_CHALLAN,
    "gst_pmt_06": GSTDocumentRole.PMT06_CHALLAN,
    "drc01b": GSTDocumentRole.DRC01B_NOTICE,
    "drc_01b": GSTDocumentRole.DRC01B_NOTICE,
    "form_gst_drc_01b": GSTDocumentRole.DRC01B_NOTICE,
    "drc01c": GSTDocumentRole.DRC01C_NOTICE,
    "drc_01c": GSTDocumentRole.DRC01C_NOTICE,
    "form_gst_drc_01c": GSTDocumentRole.DRC01C_NOTICE,
    "drc03": GSTDocumentRole.DRC03_INTIMATION,
    "drc_03": GSTDocumentRole.DRC03_INTIMATION,
    "form_gst_drc_03": GSTDocumentRole.DRC03_INTIMATION,
}


def normalize_role_name(raw_role: Optional[str]) -> GSTDocumentRole:
    """Normalizes an arbitrary input string or enum value into a canonical GSTDocumentRole."""
    if not raw_role:
        return GSTDocumentRole.UNKNOWN

    cleaned = (
        str(raw_role)
        .strip()
        .lower()
        .replace("-", "_")
        .replace(" ", "_")
        .replace(".", "")
    )

    if cleaned in ROLE_ALIASES:
        return ROLE_ALIASES[cleaned]

    upper_clean = cleaned.upper()
    try:
        return GSTDocumentRole(upper_clean)
    except ValueError:
        return GSTDocumentRole.UNKNOWN


def get_category_for_role(role: GSTDocumentRole) -> GSTDocumentCategory:
    """Retrieves the high-level GSTDocumentCategory for a canonical role."""
    return DOCUMENT_ROLE_TO_CATEGORY.get(role, GSTDocumentCategory.UNKNOWN)


def get_roles_by_category(category: GSTDocumentCategory) -> FrozenSet[GSTDocumentRole]:
    """Returns all canonical roles associated with a specific category."""
    return frozenset(
        r for r, cat in DOCUMENT_ROLE_TO_CATEGORY.items() if cat == category
    )