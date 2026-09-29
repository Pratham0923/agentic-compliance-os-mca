"""
domains/gst/registry.py

Defines and builds the compliance registry for the GST domain.
Registers the 5 core deterministic GST modules:
- GST.REGISTRATION
- GST.GSTR1
- GST.GSTR3B
- GST.GSTR2B_RECON
- GST.GSTR1_3B_RECON
"""

from typing import Dict

from core.compliance_domains import ComplianceDomain
from services.compliance_registry import ComplianceModule, ComplianceRegistry

from domains.gst.workflows.gstr1_3b_recon_pipeline import run_gstr1_3b_recon_pipeline
from domains.gst.workflows.gstr1_pipeline import run_gstr1_pipeline
from domains.gst.workflows.gstr2b_recon_pipeline import run_gstr2b_recon_pipeline
from domains.gst.workflows.gstr3b_pipeline import run_gstr3b_pipeline
from domains.gst.workflows.registration_pipeline import run_registration_pipeline
from domains.gst.compliance.gstr1_3b_recon.applicability import assess_gstr1_3b_recon_applicability
from domains.gst.compliance.gstr1.applicability import assess_gstr1_applicability
from domains.gst.compliance.gstr2b_recon.applicability import assess_gstr2b_recon_applicability
from domains.gst.compliance.gstr3b.applicability import assess_gstr3b_applicability
from domains.gst.compliance.registration.applicability import assess_registration_applicability


def build_gst_registry() -> ComplianceRegistry:
    """
    Constructs and populates the ComplianceRegistry for the GST domain.
    All modules use domain=ComplianceDomain.GST and specify accepted evidence types.
    """
    registry = ComplianceRegistry()

    # 1. GST.REGISTRATION
    registry.register(
        ComplianceModule(
            compliance_id="REGISTRATION",
            display_name="GST Registration Context & Verification",
            pipeline=run_registration_pipeline,
            applicability=assess_registration_applicability,
            supported_branches=[
                "REGULAR",
                "COMPOSITION",
                "ISD",
                "CASUAL",
                "NON_RESIDENT",
                "SEZ",
            ],
            accepted_evidence_types=[
                "GST_REGISTRATION_CERTIFICATE",
                "REG_06",
                "TAXPAYER_PROFILE",
            ],
            aliases=["GST_REG", "REG_06"],
            module_version="1.0.0",
            domain=ComplianceDomain.GST,
        )
    )

    # 2. GST.GSTR1
    registry.register(
        ComplianceModule(
            compliance_id="GSTR1",
            display_name="GSTR-1 Outward Supplies Compliance",
            pipeline=run_gstr1_pipeline,
            applicability=assess_gstr1_applicability,
            supported_branches=[
                "MONTHLY_FILING",
                "QRMP_IFF",
                "NIL_RETURN",
            ],
            accepted_evidence_types=[
                "GSTR1_RETURN",
                "GSTR1_SUMMARY",
                "GSTR1_JSON",
                "OUTWARD_INVOICE_REGISTER",
                "CREDIT_DEBIT_NOTES",
            ],
            aliases=["OUTWARD_SUPPLIES"],
            module_version="1.0.0",
            domain=ComplianceDomain.GST,
        )
    )

    # 3. GST.GSTR3B
    registry.register(
        ComplianceModule(
            compliance_id="GSTR3B",
            display_name="GSTR-3B Summary Return & Tax Settlement",
            pipeline=run_gstr3b_pipeline,
            applicability=assess_gstr3b_applicability,
            supported_branches=[
                "MONTHLY_FILING",
                "QRMP_QUARTERLY",
                "NIL_RETURN",
            ],
            accepted_evidence_types=[
                "GSTR3B_RETURN",
                "GSTR3B_SUMMARY",
                "GSTR3B_JSON",
                "CHALLAN_PAYMENT_RECEIPT",
                "PMT_06",
            ],
            aliases=["MONTHLY_RETURN"],
            module_version="1.0.0",
            domain=ComplianceDomain.GST,
        )
    )

    # 4. GST.GSTR2B_RECON
    registry.register(
        ComplianceModule(
            compliance_id="GSTR2B_RECON",
            display_name="GSTR-2B vs GSTR-3B ITC Reconciliation",
            pipeline=run_gstr2b_recon_pipeline,
            applicability=assess_gstr2b_recon_applicability,
            supported_branches=[
                "MONTHLY_ITC_RECON",
                "QUARTERLY_ITC_RECON",
            ],
            accepted_evidence_types=[
                "GSTR2B_STATEMENT",
                "GSTR2B_JSON",
                "GSTR3B_RETURN",
                "INWARD_PURCHASE_REGISTER",
            ],
            aliases=["ITC_RECON", "2B_3B_RECON"],
            module_version="1.0.0",
            domain=ComplianceDomain.GST,
        )
    )

    # 5. GST.GSTR1_3B_RECON
    registry.register(
        ComplianceModule(
            compliance_id="GSTR1_3B_RECON",
            display_name="GSTR-1 vs GSTR-3B Outward Liability Reconciliation",
            pipeline=run_gstr1_3b_recon_pipeline,
            applicability=assess_gstr1_3b_recon_applicability,
            supported_branches=[
                "MONTHLY_LIABILITY_RECON",
                "QUARTERLY_LIABILITY_RECON",
            ],
            accepted_evidence_types=[
                "GSTR1_RETURN",
                "GSTR1_SUMMARY",
                "GSTR3B_RETURN",
                "GSTR3B_SUMMARY",
            ],
            aliases=["OUTWARD_RECON", "1_3B_RECON"],
            module_version="1.0.0",
            domain=ComplianceDomain.GST,
        )
    )

    return registry


# Default pre-instantiated registry instance for runtime use
DEFAULT_REGISTRY: ComplianceRegistry = build_gst_registry()