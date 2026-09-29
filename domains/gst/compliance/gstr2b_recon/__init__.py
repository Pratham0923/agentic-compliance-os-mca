"""
domains/gst/compliance/gstr2b_recon/__init__.py

GST GSTR-2B vs Purchase Register (PR) ITC Reconciliation Compliance Module.
Executes deterministic multi-pass reconciliation between auto-drafted ITC (Form GSTR-2B)
and internal purchase registers (books of accounts) under Section 16(2)(aa) of the CGST Act
and Rule 36(4) of the CGST Rules.
"""

from domains.gst.compliance.gstr2b_recon.applicability import assess_gstr2b_recon_applicability
from domains.gst.compliance.gstr2b_recon.schema import (
    GSTR2BReconContext,
    GSTR2BReconEvidence,
    GSTR2BReconFacts,
    GSTR2BReconItem,
    GSTR2BReconMatchStatus,
    GSTR2BReconSummary,
    PurchaseRegisterItem,
)
from domains.gst.compliance.gstr2b_recon.validators import run_gstr2b_recon_validators

__all__ = [
    "GSTR2BReconContext",
    "GSTR2BReconEvidence",
    "GSTR2BReconFacts",
    "GSTR2BReconItem",
    "GSTR2BReconMatchStatus",
    "GSTR2BReconSummary",
    "PurchaseRegisterItem",
    "assess_gstr2b_recon_applicability",
    "run_gstr2b_recon_validators",
]