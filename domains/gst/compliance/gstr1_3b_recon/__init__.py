"""
domains/gst/compliance/gstr1_3b_recon/__init__.py

GST GSTR-1 vs GSTR-3B Outward Liability Reconciliation Compliance Module.
Performs deterministic cross-return reconciliation between outward supplies declared
in Form GSTR-1 / IFF and summary tax liabilities discharged in Form GSTR-3B
under Rule 88C of the CGST Rules and Section 75(12) of the CGST Act.
"""

from domains.gst.compliance.gstr1_3b_recon.applicability import (
    assess_gstr1_3b_recon_applicability,
)
from domains.gst.compliance.gstr1_3b_recon.schema import (
    GSTR1To3BReconContext,
    GSTR1To3BReconEvidence,
    GSTR1To3BReconFacts,
    GSTR1To3BTableVariance,
    GSTR1To3BVarianceSummary,
)
from domains.gst.compliance.gstr1_3b_recon.validators import (
    run_gstr1_3b_recon_validators,
)

__all__ = [
    "GSTR1To3BReconContext",
    "GSTR1To3BReconEvidence",
    "GSTR1To3BReconFacts",
    "GSTR1To3BTableVariance",
    "GSTR1To3BVarianceSummary",
    "assess_gstr1_3b_recon_applicability",
    "run_gstr1_3b_recon_validators",
]