"""
tests/test_gst_sample_cases.py

Deterministic end-to-end test harness executing the full Agentic Compliance OS
pipelines against the curated sample case fixtures:
- `gst/sample_cases/compliant_case/context.json`
- `gst/sample_cases/non_compliant_case/context.json`
- `gst/sample_cases/review_required/context.json`

Verifies:
1. Exact financial reconciliation parity (net tax variance, percentage, and DRC-01B trigger state).
2. Head-wise outward tax variances (IGST, CGST, SGST, Cess).
3. Inward ITC risk metrics (missing in 2B, value mismatch, time-barred, unfiled supplier).
4. Deterministic evaluator verdicts (PASS, FAIL, REVIEW, INFO) matching fixture expectations.
5. 100% completion of mandatory coverage evaluation slots.
"""

from decimal import Decimal
import json
from pathlib import Path
from typing import Any, Dict

import pytest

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
from domains.gst.workflows.gstr1_3b_recon_pipeline import (
    GSTR1To3BReconPipelinePayload,
    run_gstr1_3b_recon_pipeline,
)
from domains.gst.workflows.gstr2b_recon_pipeline import (
    GSTR2BReconPipelinePayload,
    run_gstr2b_recon_pipeline,
)

ROOT_DIR = Path(__file__).resolve().parents[1]
SAMPLE_CASES_DIR = ROOT_DIR / "domains" / "gst" / "sample_cases"

FIXTURE_PATHS = [
    SAMPLE_CASES_DIR / "compliant_case" / "context.json",
    SAMPLE_CASES_DIR / "non_compliant_case" / "context.json",
    SAMPLE_CASES_DIR / "review_required" / "context.json",
]


def _load_case_fixture(path: Path) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _build_tax_breakup(data: Dict[str, Any]) -> TaxBreakupValues:
    return TaxBreakupValues(
        taxable_value=Decimal(str(data.get("taxable_value", "0.00"))),
        igst=Decimal(str(data.get("igst", "0.00"))),
        cgst=Decimal(str(data.get("cgst", "0.00"))),
        sgst=Decimal(str(data.get("sgst", "0.00"))),
        cess=Decimal(str(data.get("cess", "0.00"))),
    )


def _build_registration_profile(data: Dict[str, Any]) -> GSTRegistrationProfile:
    return GSTRegistrationProfile(
        gstin=data["gstin"],
        legal_name=data["legal_name"],
        trade_name=data.get("trade_name", data["legal_name"]),
        state_code=data["state_code"],
        taxpayer_type=GSTTaxpayerType(data.get("taxpayer_type", "REGULAR")),
        filing_frequency=GSTFilingFrequency(data.get("filing_frequency", "MONTHLY")),
        is_e_invoicing_applicable=bool(data.get("is_e_invoicing_applicable", False)),
    )


def _build_gst_period(data: Dict[str, Any]) -> GSTPeriod:
    return GSTPeriod(
        period_code=data["period_code"],
        financial_year=data["financial_year"],
        month=int(data["month"]),
        year=int(data["year"]),
    )


def _parse_doc_nature(raw_nature: str) -> DocumentNature:
    clean = (raw_nature or "").upper()
    if "CREDIT" in clean or clean == "C":
        return DocumentNature.CREDIT_NOTE
    if "DEBIT" in clean or clean == "D":
        return DocumentNature.DEBIT_NOTE
    return DocumentNature.INVOICE


@pytest.mark.parametrize(
    "fixture_path",
    FIXTURE_PATHS,
    ids=["compliant_case", "non_compliant_case", "review_required"],
)
class TestGSTSampleCases:
    """Matrix tests executing reconciliation pipelines against stored context fixtures."""

    def test_outward_gstr1_3b_reconciliation(self, fixture_path: Path):
        case_data = _load_case_fixture(fixture_path)
        profile = _build_registration_profile(case_data["profile"])
        period = _build_gst_period(case_data["period"])
        expected = case_data["expected_outcomes"]["gstr1_3b_recon"]

        outward_cfg = case_data["outward_supplies"]
        g1_tables = outward_cfg["gstr1"]["tables"]
        g3b_tables = outward_cfg["gstr3b"]["tables"]

        g1_outward = GSTR1OutwardDetails(
            b2b_taxable=_build_tax_breakup(g1_tables.get("table_4_b2b", {})),
            b2c_large=_build_tax_breakup(g1_tables.get("table_5_b2c_large", {})),
            zero_rated_exports=_build_tax_breakup(g1_tables.get("table_6_zero_rated", {})),
            b2c_others=_build_tax_breakup(g1_tables.get("table_7_b2c_others", {})),
            credit_notes=_build_tax_breakup(g1_tables.get("table_9b_credit_notes", {})),
            debit_notes=_build_tax_breakup(g1_tables.get("table_9b_debit_notes", {})),
        )

        g3b_outward = GSTR3BOutwardDetails(
            table_3_1_a=_build_tax_breakup(g3b_tables.get("table_3_1_a_taxable_outward", {})),
            table_3_1_b=_build_tax_breakup(g3b_tables.get("table_3_1_b_zero_rated", {})),
        )

        payload = GSTR1To3BReconPipelinePayload(
            profile=profile,
            period=period,
            gstr1_outward=g1_outward,
            gstr3b_outward=g3b_outward,
            arn_gstr1=outward_cfg["gstr1"].get("arn"),
            arn_gstr3b=outward_cfg["gstr3b"].get("arn"),
        )

        res = run_gstr1_3b_recon_pipeline(payload)
        summary = res.summary
        assert summary is not None, "Summary must be populated for applicable run"

        # 1. Metric Parity Checks
        assert summary.net_tax_variance == Decimal(str(expected["net_tax_variance"]))
        assert summary.variance_percentage == Decimal(str(expected["variance_percentage"]))
        assert summary.drc_01b_triggered is expected["drc_01b_triggered"]
        assert res.drc_01b_mandated is expected["drc_01b_triggered"]

        # Head variances
        head_exp = expected.get("head_variances", {})
        assert summary.igst_variance.variance == Decimal(str(head_exp.get("IGST", "0.00")))
        assert summary.cgst_variance.variance == Decimal(str(head_exp.get("CGST", "0.00")))
        assert summary.sgst_variance.variance == Decimal(str(head_exp.get("SGST", "0.00")))
        assert summary.cess_variance.variance == Decimal(str(head_exp.get("CESS", "0.00")))

        # 2. Rule Outcome Assertions
        expected_rules = expected.get("expected_validator_outcomes", {})
        findings_map = {f.rule_id: f.outcome for f in res.findings}

        for rule_id, exp_outcome in expected_rules.items():
            actual = findings_map.get(rule_id, "PASS")
            assert actual == exp_outcome, (
                f"Rule '{rule_id}' in case '{case_data['case_id']}' expected '{exp_outcome}', got '{actual}'"
            )

        # 3. Mandatory Coverage Check
        assert res.coverage_complete is True

    def test_inward_gstr2b_reconciliation(self, fixture_path: Path):
        case_data = _load_case_fixture(fixture_path)
        profile = _build_registration_profile(case_data["profile"])
        period = _build_gst_period(case_data["period"])
        expected = case_data["expected_outcomes"]["gstr2b_recon"]

        inward_cfg = case_data["inward_supplies"]
        pr_raw_items = inward_cfg["purchase_register"].get("items", [])
        g2b_raw_items = inward_cfg["gstr2b"].get("items", [])

        pr_items = [
            PurchaseRegisterItem(
                entry_id=item["entry_id"],
                supplier_gstin=item["supplier_gstin"],
                supplier_name=item.get("supplier_name", ""),
                document_number=item["document_number"],
                document_type=_parse_doc_nature(item.get("document_type", "INVOICE")),
                document_date=item.get("document_date", "2026-08-01"),
                taxable_value=Decimal(str(item.get("taxable_value", "0.00"))),
                igst_amount=Decimal(str(item.get("igst_amount", "0.00"))),
                cgst_amount=Decimal(str(item.get("cgst_amount", "0.00"))),
                sgst_amount=Decimal(str(item.get("sgst_amount", "0.00"))),
                cess_amount=Decimal(str(item.get("cess_amount", "0.00"))),
                total_value=Decimal(str(item.get("total_value", "0.00"))),
                is_itc_eligible=bool(item.get("is_itc_eligible", True)),
            )
            for item in pr_raw_items
        ]

        gstr2b_items = [
            GSTR2BItem(
                supplier_gstin=item["supplier_gstin"],
                supplier_name=item.get("supplier_name", ""),
                document_number=item["document_number"],
                document_type=_parse_doc_nature(item.get("document_type", "INVOICE")),
                document_date=item.get("document_date", "2026-08-01"),
                taxable_value=Decimal(str(item.get("taxable_value", "0.00"))),
                igst_amount=Decimal(str(item.get("igst_amount", "0.00"))),
                cgst_amount=Decimal(str(item.get("cgst_amount", "0.00"))),
                sgst_amount=Decimal(str(item.get("sgst_amount", "0.00"))),
                cess_amount=Decimal(str(item.get("cess_amount", "0.00"))),
                total_value=Decimal(str(item.get("total_value", "0.00"))),
                itc_availability=item.get("itc_availability", "Y"),
                itc_ineligibility_reason=item.get("itc_ineligibility_reason"),
                supplier_filing_status=item.get("supplier_filing_status", "Y"),
            )
            for item in g2b_raw_items
        ]

        payload = GSTR2BReconPipelinePayload(
            profile=profile,
            period=period,
            purchase_register_items=pr_items,
            gstr2b_items=gstr2b_items,
        )

        res = run_gstr2b_recon_pipeline(payload)
        summary = res.summary
        assert summary is not None, "Summary must be populated for applicable inward recon"

        # 1. Metric Parity Checks
        if "missing_in_2b_tax" in expected:
            assert summary.itc_at_risk_missing_in_2b == Decimal(str(expected["missing_in_2b_tax"]))
        if "unclaimed_in_pr_tax" in expected:
            assert summary.unclaimed_itc_in_2b_not_in_pr == Decimal(str(expected["unclaimed_in_pr_tax"]))
        if "ineligible_claimed_tax" in expected:
            assert summary.ineligible_itc_in_2b == Decimal(str(expected["ineligible_claimed_tax"]))
        if "supplier_unfiled_tax" in expected:
            assert summary.supplier_unfiled_itc == Decimal(str(expected["supplier_unfiled_tax"]))

        # 2. Rule Outcome Assertions
        expected_rules = expected.get("expected_validator_outcomes", {})
        findings_map = {f.rule_id: f.outcome for f in res.findings}

        for rule_id, exp_outcome in expected_rules.items():
            actual = findings_map.get(rule_id, "PASS")
            assert actual == exp_outcome, (
                f"Rule '{rule_id}' in case '{case_data['case_id']}' expected '{exp_outcome}', got '{actual}'"
            )

        # 3. Mandatory Coverage Check
        assert res.coverage_complete is True
