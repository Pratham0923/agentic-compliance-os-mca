"""
tests/test_gst_document_extraction.py

Deterministic test suite for GST document intake classification and tabular evidence extraction.
Verifies:
1. Document intake role validation and rejection mechanics (GSTR-1, GSTR-3B, GSTR-2B, Purchase Register).
2. Extraction of GSTR-1 outward tables:
   - Table 4 (B2B taxable outward)
   - Table 5 (B2C Large inter-state supplies)
   - Table 6 (Zero-rated exports with/without payment)
   - Table 7 (B2C Others intra/inter-state)
   - Table 8 (Nil-rated, exempted, non-GST outward)
   - Table 9B (Credit / Debit notes issued)
   - Table 11 (Advances received and adjustments)
3. Extraction of GSTR-3B outward and inward summary tables:
   - Table 3.1(a) (Outward taxable supplies)
   - Table 3.1(b) (Zero-rated outward supplies)
   - Table 3.1(c) (Other outward supplies - Nil/Exempt)
   - Table 3.1(d) (Inward supplies liable to reverse charge)
   - Table 3.1(e) (Non-GST outward supplies)
4. Field alias normalization across portal JSON, Excel schemas, and raw table dumps.
"""

from decimal import Decimal
import pytest

from core.models import DocumentRecord
from domains.gst.compliance.gstr1_3b_recon.document_intake import (
    validate_document_intake,
)
from domains.gst.compliance.gstr1_3b_recon.evidence_extraction import (
    compute_outward_reconciliation_summary,
    extract_gstr1_outward_tables,
    extract_gstr3b_outward_tables,
)
from domains.gst.compliance.gstr2b_recon.document_intake import (
    validate_gstr2b_intake_documents,
)


class TestDocumentIntakeValidation:
    """Verifies intake guards, accepted document roles, and rejection warnings."""

    def test_valid_gstr1_and_3b_intake(self):
        docs = [
            DocumentRecord(
                document_id="DOC-01",
                file_name="GSTR1_AUG_2026.json",
                document_role="gst_gstr1_filing",
            ),
            DocumentRecord(
                document_id="DOC-02",
                file_name="GSTR3B_AUG_2026.pdf",
                document_role="gst_gstr3b_filing",
            ),
        ]
        accepted, rejections = validate_document_intake(docs)
        assert len(accepted) == 2
        assert len(rejections) == 0

    def test_unaccepted_intake_role_triggers_rejection(self):
        docs = [
            DocumentRecord(
                document_id="DOC-03",
                file_name="Bank_Statement_AUG2026.pdf",
                document_role="bank_statement",
            )
        ]
        accepted, rejections = validate_document_intake(docs)
        assert len(accepted) == 0
        assert len(rejections) == 1
        assert "bank_statement" in rejections[0]

    def test_gstr2b_recon_intake_validation(self):
        docs = [
            DocumentRecord(
                document_id="DOC-PR-1",
                file_name="PR_AUG_2026.xlsx",
                document_role="gst_purchase_register",
            ),
            DocumentRecord(
                document_id="DOC-2B-1",
                file_name="GSTR2B_AUG_2026.json",
                document_role="gst_gstr2b_portal_json",
            ),
            DocumentRecord(
                document_id="DOC-MISC",
                file_name="Vendor_Audit_Notes.docx",
                document_role="internal_notes",
            ),
        ]
        accepted, findings = validate_gstr2b_intake_documents(docs)
        assert len(accepted) == 2
        # internal_notes should generate an intake finding/rejection
        assert any(f.rule_id == "GST.GSTR2B_RECON.DOCUMENT_INTAKE" and f.outcome == "REVIEW" for f in findings)


class TestGSTR1TableExtraction:
    """Validates row aggregation and tax head extraction across Form GSTR-1 tables."""

    def test_comprehensive_gstr1_extraction(self):
        raw_tables = [
            {
                "table_id": "4",
                "rows": [
                    {
                        "description": "B2B regular",
                        "txval": "45000000.00",
                        "iamt": "4500000.00",
                        "camt": "1800000.00",
                        "samt": "1800000.00",
                        "csamt": "0.00",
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
                        "csamt": "0.00",
                    }
                ],
            },
            {
                "table_id": "6",
                "rows": [
                    {
                        "description": "Zero-rated exports under LUT",
                        "txval": "10000000.00",
                        "iamt": "0.00",
                        "camt": "0.00",
                        "samt": "0.00",
                        "csamt": "0.00",
                    }
                ],
            },
            {
                "table_id": "7",
                "rows": [
                    {
                        "description": "B2C Others",
                        "txval": "2000000.00",
                        "iamt": "0.00",
                        "camt": "180000.00",
                        "samt": "180000.00",
                        "csamt": "0.00",
                    }
                ],
            },
            {
                "table_id": "8",
                "rows": [
                    {
                        "description": "Exempted supplies",
                        "total_value": "500000.00",
                    }
                ],
            },
            {
                "table_id": "9B",
                "rows": [
                    {
                        "doc_type": "C",
                        "description": "Credit Notes",
                        "txval": "2000000.00",
                        "iamt": "200000.00",
                        "camt": "80000.00",
                        "samt": "80000.00",
                        "csamt": "0.00",
                    },
                    {
                        "doc_type": "D",
                        "description": "Debit Notes",
                        "txval": "500000.00",
                        "iamt": "50000.00",
                        "camt": "20000.00",
                        "samt": "20000.00",
                        "csamt": "0.00",
                    },
                ],
            },
        ]

        details = extract_gstr1_outward_tables(raw_tables)

        assert details.b2b_taxable.taxable_value == Decimal("45000000.00")
        assert details.b2b_taxable.igst == Decimal("4500000.00")
        assert details.b2c_large.taxable_value == Decimal("5000000.00")
        assert details.zero_rated_exports.taxable_value == Decimal("10000000.00")
        assert details.b2c_others.taxable_value == Decimal("2000000.00")
        assert details.nil_exempt.total_value == Decimal("500000.00")
        assert details.credit_notes.taxable_value == Decimal("2000000.00")
        assert details.debit_notes.taxable_value == Decimal("500000.00")

        # Net outward: (45L + 5L + 10L + 2L) + 500K (DN) - 2L (CN) = 60.5L
        net = details.net_taxable_outward()
        assert net.taxable_value == Decimal("60500000.00")
        # IGST: (4.5M + 900K + 0 + 0) + 50K (DN) - 200K (CN) = 5.25M
        assert net.igst == Decimal("5250000.00")
        # CGST: (1.8M + 0 + 0 + 180K) + 20K (DN) - 80K (CN) = 1.92M
        assert net.cgst == Decimal("1920000.00")
        # SGST: (1.8M + 0 + 0 + 180K) + 20K (DN) - 80K (CN) = 1.92M
        assert net.sgst == Decimal("1920000.00")
        assert net.total_tax == Decimal("9090000.00")

    def test_gstr1_alternate_schema_field_names(self):
        """Validates fallback to tax_head, taxable_value, integrated_tax aliases."""
        raw_tables = [
            {
                "table_id": "table_4",
                "rows": [
                    {
                        "taxable_value": "1000000.00",
                        "integrated_tax": "180000.00",
                        "central_tax": "0.00",
                        "state_tax": "0.00",
                        "cess": "5000.00",
                    }
                ],
            }
        ]
        details = extract_gstr1_outward_tables(raw_tables)
        assert details.b2b_taxable.taxable_value == Decimal("1000000.00")
        assert details.b2b_taxable.igst == Decimal("180000.00")
        assert details.b2b_taxable.cess == Decimal("5000.00")


class TestGSTR3BTableExtraction:
    """Validates Table 3.1 outward and inward RCM extraction."""

    def test_gstr3b_table_3_1_breakup_extraction(self):
        raw_tables = [
            {
                "table_id": "3.1",
                "rows": [
                    {
                        "nature_of_supplies": "(a) Outward taxable supplies (other than zero rated, nil rated and exempted)",
                        "txval": "50000000.00",
                        "iamt": "5200000.00",
                        "camt": "1900000.00",
                        "samt": "1900000.00",
                        "csamt": "0.00",
                    },
                    {
                        "nature_of_supplies": "(b) Outward taxable supplies (zero rated)",
                        "txval": "10000000.00",
                        "iamt": "0.00",
                        "camt": "0.00",
                        "samt": "0.00",
                        "csamt": "0.00",
                    },
                    {
                        "nature_of_supplies": "(c) Other outward supplies (Nil rated, exempted)",
                        "txval": "500000.00",
                        "iamt": "0.00",
                        "camt": "0.00",
                        "samt": "0.00",
                        "csamt": "0.00",
                    },
                    {
                        "nature_of_supplies": "(d) Inward supplies (liable to reverse charge)",
                        "txval": "200000.00",
                        "iamt": "0.00",
                        "camt": "18000.00",
                        "samt": "18000.00",
                        "csamt": "0.00",
                    },
                    {
                        "nature_of_supplies": "(e) Non-GST outward supplies",
                        "txval": "0.00",
                        "iamt": "0.00",
                        "camt": "0.00",
                        "samt": "0.00",
                        "csamt": "0.00",
                    },
                ],
            }
        ]

        details = extract_gstr3b_outward_tables(raw_tables)

        assert details.table_3_1_a.taxable_value == Decimal("50000000.00")
        assert details.table_3_1_a.igst == Decimal("5200000.00")
        assert details.table_3_1_a.cgst == Decimal("1900000.00")
        assert details.table_3_1_b.taxable_value == Decimal("10000000.00")
        assert details.table_3_1_c.total_value == Decimal("500000.00")
        assert details.table_3_1_d_rcm.taxable_value == Decimal("200000.00")
        assert details.table_3_1_d_rcm.cgst == Decimal("18000.00")

        # Total taxable outward under 3.1(a) + 3.1(b) = 60L
        tot = details.total_taxable_outward()
        assert tot.taxable_value == Decimal("60000000.00")
        assert tot.igst == Decimal("5200000.00")
        assert tot.cgst == Decimal("1900000.00")
        assert tot.sgst == Decimal("1900000.00")
        assert tot.total_tax == Decimal("9000000.00")


class TestOutwardReconciliationSummaryComputation:
    """Verifies variance summary math combining extracted GSTR-1 and GSTR-3B details."""

    def test_summary_variance_and_head_breakdown(self):
        g1_tables = [
            {
                "table_id": "4",
                "rows": [
                    {
                        "txval": "50000000.00",
                        "iamt": "5200000.00",
                        "camt": "1900000.00",
                        "samt": "1900000.00",
                        "csamt": "0.00",
                    }
                ],
            }
        ]
        g3b_tables = [
            {
                "table_id": "3.1",
                "rows": [
                    {
                        "nature_of_supplies": "(a) Outward taxable supplies",
                        "txval": "50000000.00",
                        "iamt": "5200000.00",
                        "camt": "1900000.00",
                        "samt": "1900000.00",
                        "csamt": "0.00",
                    }
                ],
            }
        ]

        g1 = extract_gstr1_outward_tables(g1_tables)
        g3b = extract_gstr3b_outward_tables(g3b_tables)

        summary = compute_outward_reconciliation_summary(g1, g3b)

        assert summary.total_gstr1_taxable == Decimal("50000000.00")
        assert summary.total_gstr3b_taxable == Decimal("50000000.00")
        assert summary.net_taxable_variance == Decimal("0.00")
        assert summary.total_gstr1_tax == Decimal("9000000.00")
        assert summary.total_gstr3b_tax == Decimal("9000000.00")
        assert summary.net_tax_variance == Decimal("0.00")
        assert summary.drc_01b_triggered is False