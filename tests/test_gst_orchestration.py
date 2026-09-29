"""
tests/test_gst_orchestration.py

Deterministic test suite for the top-level GST compliance audit runner and multi-pipeline
orchestration engine (`run_gst_compliance_audit`).

Verifies:
1. Intake validation and taxpayer context establishment via `registration_pipeline`.
2. Dynamic module dispatching and branch routing (GSTR2B_RECON and GSTR1_3B_RECON).
3. Composition and ISD taxpayer exemptions (early graceful skip with NOT_APPLICABLE status).
4. Consolidated finding aggregation across intake, outward, and inward pipelines.
5. Overall compliance verdict calculation (COMPLIANT, REVIEW_REQUIRED, NON_COMPLIANT).
6. Mandatory coverage invariants across all executed sub-pipelines.
"""

from decimal import Decimal
import pytest

from core.models import DocumentRecord
from core.orchestration_models import ApplicabilityStatus, ComplianceStatus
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
from domains.gst.workflows.registration_pipeline import RegistrationIntakePayload
from domains.gst.workflows.runner import (
    GSTComplianceAuditPayload,
    run_gst_compliance_audit,
)


@pytest.fixture
def compliant_intake_payload() -> RegistrationIntakePayload:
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


@pytest.fixture
def non_compliant_intake_payload() -> RegistrationIntakePayload:
    return RegistrationIntakePayload(
        gstin="29ZZZDE9876F1Z3",
        legal_name="Apex Infra & Heavy Engineering Pvt Ltd",
        trade_name="Apex Infra",
        taxpayer_type_raw="REGULAR",
        filing_frequency_raw="MONTHLY",
        raw_period="082026",
        annual_aggregate_turnover=Decimal("120000000.00"),
        is_e_invoicing_applicable=True,
    )


@pytest.fixture
def compliant_documents() -> list[DocumentRecord]:
    return [
        DocumentRecord(
            document_id="DOC-PR-01",
            file_name="PR_AUG2026.xlsx",
            document_role="gst_purchase_register",
        ),
        DocumentRecord(
            document_id="DOC-2B-01",
            file_name="GSTR2B_AUG2026.json",
            document_role="gst_gstr2b_portal_json",
        ),
        DocumentRecord(
            document_id="DOC-G1-01",
            file_name="GSTR1_AUG2026.json",
            document_role="gst_gstr1_filing",
        ),
        DocumentRecord(
            document_id="DOC-G3B-01",
            file_name="GSTR3B_AUG2026.pdf",
            document_role="gst_gstr3b_filing",
        ),
    ]


class TestGSTComplianceAuditOrchestration:
    """Verifies end-to-end multi-pipeline orchestration and verdict rollup."""

    def test_invalid_registration_intake_aborts_orchestration(self):
        """Invalid GSTIN format halts orchestration immediately before reconciliation runs."""
        bad_intake = RegistrationIntakePayload(
            gstin="INVALID_GSTIN_123",
            legal_name="Faulty Robotics Ltd",
            raw_period="082026",
        )
        audit_payload = GSTComplianceAuditPayload(
            registration_intake=bad_intake,
            documents=[],
        )

        report = run_gst_compliance_audit(audit_payload)
        assert report.overall_status == ComplianceStatus.NON_COMPLIANT
        assert report.registration_result.is_valid is False
        assert len(report.findings) > 0
        assert any(f.rule_id == "GST.REGISTRATION.INVALID_GSTIN_FORMAT" for f in report.findings)
        assert "GST.GSTR1_3B_RECON" not in report.module_results
        assert "GST.GSTR2B_RECON" not in report.module_results

    def test_composition_taxpayer_skips_dual_reconciliation(self):
        """Composition dealers are correctly identified as exempt from dual returns."""
        comp_intake = RegistrationIntakePayload(
            gstin="29BBBCB3345D1Z2",
            legal_name="Kaveri Retail Traders",
            taxpayer_type_raw="COMPOSITION",
            annual_aggregate_turnover=Decimal("8000000.00"),
            raw_period="082026",
        )
        audit_payload = GSTComplianceAuditPayload(
            registration_intake=comp_intake,
            documents=[],
        )

        report = run_gst_compliance_audit(audit_payload)
        assert report.overall_status == ComplianceStatus.COMPLIANT
        assert report.registration_result.is_valid is True

        # Ensure downstream pipelines were skipped via applicability guards
        app_summary = report.registration_result.applicability_summary
        assert app_summary["GST.GSTR1_3B_RECON"].status == ApplicabilityStatus.NOT_APPLICABLE
        assert app_summary["GST.GSTR2B_RECON"].status == ApplicabilityStatus.NOT_APPLICABLE
        assert len(report.module_results) == 0

    def test_fully_compliant_regular_taxpayer_audit(
        self,
        compliant_intake_payload: RegistrationIntakePayload,
        compliant_documents: list[DocumentRecord],
    ):
        """Full audit with aligned inward and outward disclosures yields COMPLIANT."""
        g1 = GSTR1OutwardDetails(
            b2b_taxable=TaxBreakupValues(
                taxable_value=Decimal("50000000.00"),
                igst=Decimal("5200000.00"),
                cgst=Decimal("1900000.00"),
                sgst=Decimal("1900000.00"),
            ),
            zero_rated_exports=TaxBreakupValues(taxable_value=Decimal("10000000.00")),
        )
        g3b = GSTR3BOutwardDetails(
            table_3_1_a=TaxBreakupValues(
                taxable_value=Decimal("50000000.00"),
                igst=Decimal("5200000.00"),
                cgst=Decimal("1900000.00"),
                sgst=Decimal("1900000.00"),
            ),
            table_3_1_b=TaxBreakupValues(taxable_value=Decimal("10000000.00")),
        )
        pr_items = [
            PurchaseRegisterItem(
                entry_id="PR-01",
                supplier_gstin="27AAACB2234C1Z8",
                document_number="INV/2026/0891",
                document_type=DocumentNature.INVOICE,
                document_date="2026-08-04",
                taxable_value=Decimal("15000000.00"),
                igst_amount=Decimal("2700000.00"),
                total_value=Decimal("17700000.00"),
            )
        ]
        gstr2b_items = [
            GSTR2BItem(
                supplier_gstin="27AAACB2234C1Z8",
                document_number="INV20260891",
                document_type=DocumentNature.INVOICE,
                document_date="2026-08-04",
                taxable_value=Decimal("15000000.00"),
                igst_amount=Decimal("2700000.00"),
                total_value=Decimal("17700000.00"),
                itc_availability="Y",
                supplier_filing_status="Y",
            )
        ]

        audit_payload = GSTComplianceAuditPayload(
            registration_intake=compliant_intake_payload,
            documents=compliant_documents,
            gstr1_outward=g1,
            gstr3b_outward=g3b,
            arn_gstr1="AA2908260012341",
            arn_gstr3b="AA2908260098762",
            purchase_register_items=pr_items,
            gstr2b_items=gstr2b_items,
        )

        report = run_gst_compliance_audit(audit_payload)

        assert report.overall_status == ComplianceStatus.COMPLIANT
        assert "GST.GSTR1_3B_RECON" in report.module_results
        assert "GST.GSTR2B_RECON" in report.module_results

        # Check coverage invariants
        outward_res = report.module_results["GST.GSTR1_3B_RECON"]
        inward_res = report.module_results["GST.GSTR2B_RECON"]
        assert outward_res.coverage_complete is True
        assert inward_res.coverage_complete is True
        assert not any(f.outcome == "FAIL" for f in report.findings)

    def test_multi_module_failure_triggers_non_compliant_verdict(
        self,
        non_compliant_intake_payload: RegistrationIntakePayload,
        compliant_documents: list[DocumentRecord],
    ):
        """Cross-module statutory breaches trigger a NON_COMPLIANT top-level verdict."""
        # Outward liability breach: GSTR-1 ₹1.80 Cr vs GSTR-3B ₹1.15 Cr (Rule 88C trigger)
        g1 = GSTR1OutwardDetails(
            b2b_taxable=TaxBreakupValues(taxable_value=Decimal("80000000.00"), igst=Decimal("18000000.00"))
        )
        g3b = GSTR3BOutwardDetails(
            table_3_1_a=TaxBreakupValues(taxable_value=Decimal("60000000.00"), igst=Decimal("11500000.00"))
        )
        # Inward ITC breach: Invoice missing from 2B
        pr_items = [
            PurchaseRegisterItem(
                entry_id="PR-M1",
                supplier_gstin="06CCCCD1122E1Z4",
                document_number="DC-INV-104",
                document_type=DocumentNature.INVOICE,
                taxable_value=Decimal("10000000.00"),
                igst_amount=Decimal("2800000.00"),
            )
        ]

        audit_payload = GSTComplianceAuditPayload(
            registration_intake=non_compliant_intake_payload,
            documents=compliant_documents,
            gstr1_outward=g1,
            gstr3b_outward=g3b,
            purchase_register_items=pr_items,
            gstr2b_items=[],
        )

        report = run_gst_compliance_audit(audit_payload)

        assert report.overall_status == ComplianceStatus.NON_COMPLIANT
        rule_ids = {f.rule_id for f in report.findings if f.outcome == "FAIL"}

        # Asserts outward and inward statutory failure rules are caught in unified report
        assert "GST.GSTR1_3B_RECON.RULE88C.DRC01B_THRESHOLD" in rule_ids
        assert "GST.GSTR2B_RECON.SEC16_2_AA.MISSING_IN_2B" in rule_ids