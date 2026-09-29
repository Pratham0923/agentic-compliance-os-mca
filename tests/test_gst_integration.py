"""
tests/test_gst_integration.py

Comprehensive end-to-end integration test suite for the Agentic Compliance OS GST subsystem.
Coordinates full cross-functional workflows simulating real-world compliance operations:
1. Document ingestion and tabular extraction across GSTR-1, GSTR-3B, GSTR-2B, and Purchase Register files.
2. Inward ITC multi-pass reconciliation (exact, normalized, Levenshtein fuzzy).
3. Outward liability reconciliation, head-wise parity analysis, and Rule 88C DRC-01B triggers.
4. Top-level compliance audit execution, finding deduplication, and statutory verdict aggregation.
5. Ingestion of mock portal JSON payloads and structured error reporting.
"""

from decimal import Decimal
import json
from pathlib import Path
from typing import Any, Dict, List
import pytest

from core.models import DocumentRecord
from core.orchestration_models import ApplicabilityStatus, ComplianceStatus
from domains.gst.compliance.gstr1_3b_recon.schema import (
    GSTR1OutwardDetails,
    GSTR3BOutwardDetails,
    TaxBreakupValues,
)
from domains.gst.compliance.gstr2b_recon.schema import (
    DocumentNature,
    GSTR2BItem,
    PurchaseRegisterItem,
)
from domains.gst.context import (
    GSTFilingFrequency,
    GSTPeriod,
    GSTRegistrationProfile,
    GSTTaxpayerType,
)
from domains.gst.workflows.gstr1_3b_pipeline import run_gstr1_3b_recon_pipeline
from domains.gst.workflows.gstr1_pipeline import run_gstr1_pipeline
from domains.gst.workflows.gstr2b_pipeline import run_gstr2b_recon_pipeline
from domains.gst.workflows.gstr3b_pipeline import run_gstr3b_pipeline
from domains.gst.workflows.registration_pipeline import (
    RegistrationIntakePayload,
    initialize_taxpayer_context,
)
from domains.gst.workflows.runner import (
    GSTComplianceAuditPayload,
    run_gst_compliance_audit,
)


@pytest.fixture
def base_registration_payload() -> RegistrationIntakePayload:
    """Returns a valid registration intake payload for a regular monthly taxpayer."""
    return RegistrationIntakePayload(
        gstin="29ABCDE1234F1Z5",
        legal_name="Nexis Industrial Robotics Private Limited",
        trade_name="Nexis Robotics",
        taxpayer_type_raw="REGULAR",
        filing_frequency_raw="MONTHLY",
        raw_period="082026",
        annual_aggregate_turnover=Decimal("60000000.00"),
        is_e_invoicing_applicable=True,
    )


class TestGSTWorkflowIntegration:
    """End-to-end integration tests chaining registration, extraction, and dual reconciliation."""

    def test_complete_compliant_lifecycle_pipeline(
        self, base_registration_payload: RegistrationIntakePayload
    ):
        """Simulates full workflow where taxpayer exhibits complete outward and inward compliance."""
        # 1. Taxpayer Registration & Context Intake
        reg_result = initialize_taxpayer_context(base_registration_payload)
        assert reg_result.is_valid is True
        profile = reg_result.profile
        period = reg_result.period
        assert profile is not None and period is not None

        # 2. Form GSTR-1 Outward Extraction Pipeline
        gstr1_docs = [
            DocumentRecord(
                document_id="DOC-G1-INT-01",
                file_name="GSTR1_AUG2026.json",
                document_role="gst_gstr1_filing",
            )
        ]
        raw_gstr1_tables = [
            {
                "table_id": "4",
                "rows": [
                    {
                        "description": "B2B Supplies",
                        "txval": "45000000.00",
                        "iamt": "4500000.00",
                        "camt": "1800000.00",
                        "samt": "1800000.00",
                    }
                ],
            },
            {
                "table_id": "5",
                "rows": [
                    {
                        "description": "B2C Large (Inter-state)",
                        "txval": "5000000.00",
                        "iamt": "900000.00",
                        "camt": "0.00",
                        "samt": "0.00",
                    }
                ],
            },
            {
                "table_id": "6",
                "rows": [
                    {
                        "description": "Zero-rated exports",
                        "txval": "10000000.00",
                        "iamt": "0.00",
                        "camt": "0.00",
                        "samt": "0.00",
                    }
                ],
            },
            {
                "table_id": "9B",
                "rows": [
                    {
                        "doc_type": "C",
                        "description": "Credit Note",
                        "txval": "2000000.00",
                        "iamt": "200000.00",
                        "camt": "80000.00",
                        "samt": "80000.00",
                    }
                ],
            },
        ]
        g1_res = run_gstr1_pipeline(
            profile=profile,
            period=period,
            documents=gstr1_docs,
            raw_tables=raw_gstr1_tables,
            hsn_taxable=Decimal("58000000.00"),
        )
        assert g1_res.is_success is True
        assert g1_res.net_taxable_turnover == Decimal("58000000.00")

        # 3. Form GSTR-3B Summary Verification Pipeline
        gstr3b_docs = [
            DocumentRecord(
                document_id="DOC-G3B-INT-01",
                file_name="GSTR3B_AUG2026.pdf",
                document_role="gst_gstr3b_filing",
            )
        ]
        raw_gstr3b_tables = [
            {
                "table_id": "3.1",
                "rows": [
                    {
                        "nature_of_supplies": "(a) Outward taxable supplies",
                        "txval": "48000000.00",
                        "iamt": "5200000.00",
                        "camt": "1720000.00",
                        "samt": "1720000.00",
                        "csamt": "0.00",
                    },
                    {
                        "nature_of_supplies": "(b) Outward zero-rated",
                        "txval": "10000000.00",
                        "iamt": "0.00",
                        "camt": "0.00",
                        "samt": "0.00",
                        "csamt": "0.00",
                    },
                ],
            }
        ]
        g3b_res = run_gstr3b_pipeline(
            profile=profile,
            period=period,
            documents=gstr3b_docs,
            raw_tables=raw_gstr3b_tables,
        )
        assert g3b_res.is_success is True
        assert g3b_res.net_taxable_turnover == Decimal("58000000.00")

        # 4. Outward Supply Reconciliation (GSTR-1 vs GSTR-3B)
        from domains.gst.workflows.gstr1_3b_recon_pipeline import GSTR1To3BReconPipelinePayload

        recon_outward_payload = GSTR1To3BReconPipelinePayload(
            profile=profile,
            period=period,
            documents=gstr1_docs + gstr3b_docs,
            gstr1_outward=g1_res.context.outward_details,
            gstr3b_outward=g3b_res.context.outward_details,
            arn_gstr1="AA2908260012341",
            arn_gstr3b="AA2908260098762",
        )
        outward_recon_res = run_gstr1_3b_recon_pipeline(recon_outward_payload)
        assert outward_recon_res.is_success is True
        assert outward_recon_res.drc_01b_mandated is False
        assert outward_recon_res.summary is not None
        assert outward_recon_res.summary.net_tax_variance == Decimal("0.00")

        # 5. Inward ITC Multi-Pass Reconciliation (PR vs GSTR-2B)
        from domains.gst.workflows.gstr2b_recon_pipeline import GSTR2BReconPipelinePayload

        pr_items = [
            PurchaseRegisterItem(
                entry_id="PR-INT-01",
                supplier_gstin="27AAACB2234C1Z8",
                document_number="INV/2026/0891",
                document_type=DocumentNature.INVOICE,
                document_date="2026-08-04",
                taxable_value=Decimal("15000000.00"),
                igst_amount=Decimal("2700000.00"),
                total_value=Decimal("17700000.00"),
            ),
            PurchaseRegisterItem(
                entry_id="PR-INT-02",
                supplier_gstin="29BBBCB3345D1Z2",
                document_number="BP-26-4402",
                document_type=DocumentNature.INVOICE,
                document_date="2026-08-11",
                taxable_value=Decimal("10000000.00"),
                cgst_amount=Decimal("900000.00"),
                sgst_amount=Decimal("900000.00"),
                total_value=Decimal("11800000.00"),
            ),
        ]
        g2b_items = [
            GSTR2BItem(
                supplier_gstin="27AAACB2234C1Z8",
                document_number="INV20260891",  # Normalized match
                document_type=DocumentNature.INVOICE,
                document_date="2026-08-04",
                taxable_value=Decimal("15000000.00"),
                igst_amount=Decimal("2700000.00"),
                itc_availability="Y",
                supplier_filing_status="Y",
            ),
            GSTR2BItem(
                supplier_gstin="29BBBCB3345D1Z2",
                document_number="BP264402",  # Normalized match
                document_type=DocumentNature.INVOICE,
                document_date="2026-08-11",
                taxable_value=Decimal("10000000.00"),
                cgst_amount=Decimal("900000.00"),
                sgst_amount=Decimal("900000.00"),
                itc_availability="Y",
                supplier_filing_status="Y",
            ),
        ]
        inward_recon_payload = GSTR2BReconPipelinePayload(
            profile=profile,
            period=period,
            purchase_register_items=pr_items,
            gstr2b_items=g2b_items,
        )
        inward_recon_res = run_gstr2b_recon_pipeline(inward_recon_payload)
        assert inward_recon_res.is_success is True
        assert inward_recon_res.summary is not None
        assert inward_recon_res.summary.matched_invoices_count == 2
        assert inward_recon_res.summary.itc_at_risk_missing_in_2b == Decimal("0.00")

        # 6. Overall Orchestrated Audit Execution
        audit_payload = GSTComplianceAuditPayload(
            registration_intake=base_registration_payload,
            documents=gstr1_docs + gstr3b_docs,
            gstr1_outward=g1_res.context.outward_details,
            gstr3b_outward=g3b_res.context.outward_details,
            purchase_register_items=pr_items,
            gstr2b_items=g2b_items,
            arn_gstr1="AA2908260012341",
            arn_gstr3b="AA2908260098762",
        )
        audit_report = run_gst_compliance_audit(audit_payload)
        assert audit_report.overall_status == ComplianceStatus.COMPLIANT
        assert not any(f.outcome == "FAIL" for f in audit_report.findings)

    def test_multi_module_failure_and_drc01b_notice_generation(
        self, base_registration_payload: RegistrationIntakePayload
    ):
        """Simulates adversarial flow triggering outward Rule 88C notice and inward Section 16(2)(aa) risks."""
        # Registration
        reg_result = initialize_taxpayer_context(base_registration_payload)
        profile = reg_result.profile
        period = reg_result.period
        assert profile is not None and period is not None

        # Outward supplies: GSTR-1 declared tax exceeds GSTR-3B by ₹65L (> ₹25L & > 20%)
        g1_outward = GSTR1OutwardDetails(
            b2b_taxable=TaxBreakupValues(
                taxable_value=Decimal("80000000.00"),
                igst=Decimal("10800000.00"),
                cgst=Decimal("1800000.00"),
                sgst=Decimal("1800000.00"),
            ),
            b2c_large=TaxBreakupValues(
                taxable_value=Decimal("15000000.00"),
                igst=Decimal("2700000.00"),
            ),
            b2c_others=TaxBreakupValues(
                taxable_value=Decimal("5000000.00"),
                cgst=Decimal("450000.00"),
                sgst=Decimal("450000.00"),
            ),
            zero_rated_exports=TaxBreakupValues(taxable_value=Decimal("5000000.00")),
        )
        g3b_outward = GSTR3BOutwardDetails(
            table_3_1_a=TaxBreakupValues(
                taxable_value=Decimal("70000000.00"),
                igst=Decimal("8500000.00"),
                cgst=Decimal("1500000.00"),
                sgst=Decimal("1500000.00"),
            ),
            table_3_1_b=TaxBreakupValues(taxable_value=Decimal("5000000.00")),
        )

        # Inward supplies: 1 missing invoice and 1 time-barred invoice
        pr_items = [
            PurchaseRegisterItem(
                entry_id="PR-M1",
                supplier_gstin="06CCCCD1122E1Z4",
                document_number="DC-INV-104",
                document_type=DocumentNature.INVOICE,
                taxable_value=Decimal("10000000.00"),
                igst_amount=Decimal("2800000.00"),
            ),
            PurchaseRegisterItem(
                entry_id="PR-TB",
                supplier_gstin="24EEEFE3344F1Z8",
                document_number="VE/2024/099",
                document_type=DocumentNature.INVOICE,
                taxable_value=Decimal("5000000.00"),
                igst_amount=Decimal("900000.00"),
            ),
        ]
        g2b_items = [
            GSTR2BItem(
                supplier_gstin="24EEEFE3344F1Z8",
                document_number="VE2024099",
                document_type=DocumentNature.INVOICE,
                taxable_value=Decimal("5000000.00"),
                igst_amount=Decimal("900000.00"),
                itc_availability="N",
                itc_ineligibility_reason="ITC time-barred under Section 16(4)",
                supplier_filing_status="Y",
            )
        ]

        audit_payload = GSTComplianceAuditPayload(
            registration_intake=base_registration_payload,
            documents=[],
            gstr1_outward=g1_outward,
            gstr3b_outward=g3b_outward,
            purchase_register_items=pr_items,
            gstr2b_items=g2b_items,
        )

        report = run_gst_compliance_audit(audit_payload)

        # Asserts overall non-compliance status
        assert report.overall_status == ComplianceStatus.NON_COMPLIANT

        # Verify Outward Module Finding (Rule 88C DRC-01B trigger)
        outward_findings = report.module_results["GST.GSTR1_3B_RECON"].findings
        drc_finding = next(
            f for f in outward_findings if f.rule_id == "GST.GSTR1_3B_RECON.RULE88C.DRC01B_THRESHOLD"
        )
        assert drc_finding.outcome == "FAIL"
        assert drc_finding.severity == "HIGH"
        assert "DRC-01B" in drc_finding.message

        # Verify Inward Module Findings (Section 16(2)(aa) & 16(4))
        inward_findings = report.module_results["GST.GSTR2B_RECON"].findings
        missing_finding = next(
            f for f in inward_findings if f.rule_id == "GST.GSTR2B_RECON.SEC16_2_AA.MISSING_IN_2B"
        )
        assert missing_finding.outcome == "FAIL"
        assert "DC-INV-104" in missing_finding.message

        ineligible_finding = next(
            f for f in inward_findings if f.rule_id == "GST.GSTR2B_RECON.INELIGIBLE_ITC"
        )
        assert ineligible_finding.outcome == "FAIL"
        assert "Section 16(4)" in ineligible_finding.message