"""
domains/gst/orchestration.py

Provides GST-specific orchestration metadata, evidence routing configurations,
document alias mappings, and context fact projections.
Used by the shared OrchestrationService to correctly route documents and facts
when request.domain == ComplianceDomain.GST.
"""

from typing import Any, Dict, List, Optional, Set
from dataclasses import asdict

from domains.gst.context import GSTContext, GSTPeriod, GSTRegistrationProfile


# Document type aliases mapping raw upload/classifier strings to standard GST accepted evidence types
GST_DOCUMENT_TYPE_ALIASES: Dict[str, str] = {
    # Registration
    "gst_certificate": "GST_REGISTRATION_CERTIFICATE",
    "reg_06": "GST_REGISTRATION_CERTIFICATE",
    "gst_reg": "GST_REGISTRATION_CERTIFICATE",
    "registration_certificate": "GST_REGISTRATION_CERTIFICATE",
    "taxpayer_profile": "TAXPAYER_PROFILE",

    # GSTR-1
    "gstr1": "GSTR1_RETURN",
    "gstr_1": "GSTR1_RETURN",
    "gstr1_pdf": "GSTR1_RETURN",
        "gst_gstr1_filing": "GSTR1_RETURN",
        "gstr1_summary": "GSTR1_SUMMARY",
    "gstr1_json": "GSTR1_JSON",
    "outward_invoices": "OUTWARD_INVOICE_REGISTER",
    "sales_register": "OUTWARD_INVOICE_REGISTER",
    "credit_notes": "CREDIT_DEBIT_NOTES",
    "debit_notes": "CREDIT_DEBIT_NOTES",

    # GSTR-3B
    "gstr3b": "GSTR3B_RETURN",
    "gstr_3b": "GSTR3B_RETURN",
    "gstr3b_pdf": "GSTR3B_RETURN",
        "gst_gstr3b_filing": "GSTR3B_RETURN",
        "gstr3b_summary": "GSTR3B_SUMMARY",
    "gstr3b_json": "GSTR3B_JSON",
    "challan": "CHALLAN_PAYMENT_RECEIPT",
    "pmt06": "PMT_06",
    "pmt_06": "PMT_06",

    # GSTR-2B
    "gstr2b": "GSTR2B_STATEMENT",
    "gstr_2b": "GSTR2B_STATEMENT",
    "gstr2b_pdf": "GSTR2B_STATEMENT",
    "gstr2b_json": "GSTR2B_JSON",
    "gstr2b_raw_json": "GSTR2B_JSON",
    "itc_statement": "GSTR2B_STATEMENT",
    "purchase_register": "PURCHASE_REGISTER",
    "gst_purchase_register": "PURCHASE_REGISTER",
    "gst_gstr2b_portal_json": "GSTR2B_JSON",
}

# Fact projection paths for cross-module or global context checks in GST
GST_CONTEXT_FACTS: Dict[str, str] = {
    "gstin": "taxpayer_profile.gstin",
    "legal_name": "taxpayer_profile.legal_name",
    "trade_name": "taxpayer_profile.trade_name",
    "registration_status": "taxpayer_profile.registration_status",
    "taxpayer_type": "taxpayer_profile.taxpayer_type",
    "filing_frequency": "taxpayer_profile.filing_frequency",
    "state_code": "taxpayer_profile.state_code",
    "period_code": "current_tax_period.period_code",
    "financial_year": "current_tax_period.financial_year",
}

# Mapping of compliance modules to required primary document types
GST_REQUIRED_DOCUMENTS_BY_MODULE: Dict[str, Set[str]] = {
    "GST.REGISTRATION": {"GST_REGISTRATION_CERTIFICATE", "TAXPAYER_PROFILE"},
    "GST.GSTR1": {"GSTR1_RETURN", "GSTR1_SUMMARY", "OUTWARD_INVOICE_REGISTER"},
    "GST.GSTR3B": {"GSTR3B_RETURN", "GSTR3B_SUMMARY"},
    "GST.GSTR2B_RECON": {"GSTR2B_STATEMENT", "GSTR3B_RETURN"},
    "GST.GSTR1_3B_RECON": {"GSTR1_RETURN", "GSTR3B_RETURN"},
}


def normalize_gst_document_type(raw_type: str) -> str:
    """Normalizes raw input document category strings into canonical GST evidence types."""
    cleaned = raw_type.strip().lower()
    return GST_DOCUMENT_TYPE_ALIASES.get(cleaned, raw_type.upper())


def project_gst_context_facts(context: GSTContext) -> Dict[str, Any]:
    """
    Extracts a flattened dictionary of cross-module facts from GSTContext
    for consumption by orchestration and cross-document validation checks.
    """
    if not isinstance(context, GSTContext):
        return {}

    profile = context.taxpayer_profile
    period = context.current_tax_period

    return {
        "gstin": profile.gstin,
        "legal_name": profile.legal_name,
        "trade_name": profile.trade_name,
        "registration_status": (
            profile.registration_status.value
            if hasattr(profile.registration_status, "value")
            else str(profile.registration_status)
        ),
        "taxpayer_type": (
            profile.taxpayer_type.value
            if hasattr(profile.taxpayer_type, "value")
            else str(profile.taxpayer_type)
        ),
        "filing_frequency": (
            profile.filing_frequency.value
            if hasattr(profile.filing_frequency, "value")
            else str(profile.filing_frequency)
        ),
        "state_code": profile.state_code,
        "period_code": period.period_code if period else None,
        "financial_year": period.financial_year if period else None,
    }


def get_accepted_evidence_for_module(module_id: str) -> Set[str]:
    """Returns the set of recognized evidence types for a given GST module ID."""
    canonical_id = module_id.upper().replace("-", ".").replace("_", ".")
    if not canonical_id.startswith("GST."):
        canonical_id = f"GST.{canonical_id}"

    # Fallback/default mapping matching registry declarations
    mapping = {
        "GST.REGISTRATION": {
            "GST_REGISTRATION_CERTIFICATE",
            "REG_06",
            "TAXPAYER_PROFILE",
        },
        "GST.GSTR1": {
            "GSTR1_RETURN",
            "GSTR1_SUMMARY",
            "GSTR1_JSON",
            "OUTWARD_INVOICE_REGISTER",
            "CREDIT_DEBIT_NOTES",
        },
        "GST.GSTR3B": {
            "GSTR3B_RETURN",
            "GSTR3B_SUMMARY",
            "GSTR3B_JSON",
            "CHALLAN_PAYMENT_RECEIPT",
            "PMT_06",
        },
        "GST.GSTR2B_RECON": {
            "GSTR2B_STATEMENT",
            "GSTR2B_JSON",
            "GSTR3B_RETURN",
            "INWARD_PURCHASE_REGISTER",
        },
        "GST.GSTR1_3B_RECON": {
            "GSTR1_RETURN",
            "GSTR1_SUMMARY",
            "GSTR3B_RETURN",
            "GSTR3B_SUMMARY",
        },
    }
    return mapping.get(canonical_id, set())