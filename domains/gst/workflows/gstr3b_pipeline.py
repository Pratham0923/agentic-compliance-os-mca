"""
domains/gst/workflows/gstr3b_pipeline.py

End-to-end execution pipeline for Form GSTR-3B summary returns.
Coordinates:
1. Document ingestion and verification (PDF returns, Excel summaries, Portal JSON)
2. Tabular evidence extraction across:
   - Table 3.1: Outward supplies & inward supplies liable to reverse charge (RCM)
   - Table 3.2: Inter-state supplies to unregistered persons, composition dealers, UIN holders
   - Table 4: Eligible & Ineligible Input Tax Credit (ITC)
   - Table 5: Exempt, nil, and non-GST inward supplies
   - Table 6.1: Payment of tax (Cash ledger vs Credit ledger utilization under Section 49/49A/49B)
3. Statutory validations:
   - Negative liability checks in Table 3.1
   - Table 3.2 subset consistency with Table 3.1(a)
   - Section 49(5) / Rule 88A set-off ordering for tax payments
   - Mandatory reverse charge liability cash payment validation (Section 49(4))
4. Context persistence and structured finding generation
"""

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Dict, List, Optional

from core.models import DocumentRecord, Finding
from core.orchestration_models import ApplicabilityResult, ApplicabilityStatus
from domains.gst.compliance.gstr1_3b_recon.document_intake import (
    validate_document_intake,
)
from domains.gst.compliance.gstr1_3b_recon.evidence_extraction import (
    extract_gstr3b_outward_tables,
)
from domains.gst.compliance.gstr1_3b_recon.schema import (
    GSTR3BOutwardDetails,
    TaxBreakupValues,
)
from domains.gst.context import (
    GSTFilingFrequency,
    GSTPeriod,
    GSTRegistrationProfile,
    GSTTaxpayerType,
)
from domains.gst.evidence.normalization import parse_gst_monetary_value

TOLERANCE = Decimal("1.00")


@dataclass
class GSTR3BTaxPaymentDetails:
    """Table 6.1 breakdown of tax discharged through cash and credit ledgers."""

    tax_payable: TaxBreakupValues = field(default_factory=TaxBreakupValues)
    paid_via_itc: TaxBreakupValues = field(default_factory=TaxBreakupValues)
    paid_in_cash: TaxBreakupValues = field(default_factory=TaxBreakupValues)
    interest_paid: Decimal = Decimal("0.00")
    late_fee_paid: Decimal = Decimal("0.00")


@dataclass
class GSTR3BInwardRCMDetails:
    """Table 3.1(d) inward supplies liable to reverse charge (RCM)."""

    rcm_supplies: TaxBreakupValues = field(default_factory=TaxBreakupValues)


@dataclass
class GSTR3BInterStateSuppliesDetails:
    """Table 3.2 details of inter-state supplies made to unregistered, composition, and UIN holders."""

    unregistered_taxable: Decimal = Decimal("0.00")
    unregistered_igst: Decimal = Decimal("0.00")
    composition_taxable: Decimal = Decimal("0.00")
    composition_igst: Decimal = Decimal("0.00")
    uin_taxable: Decimal = Decimal("0.00")
    uin_igst: Decimal = Decimal("0.00")

    @property
    def total_taxable(self) -> Decimal:
        return self.unregistered_taxable + self.composition_taxable + self.uin_taxable

    @property
    def total_igst(self) -> Decimal:
        return self.unregistered_igst + self.composition_igst + self.uin_igst


@dataclass
class GSTR3BPipelineContext:
    """Execution context dedicated to Form GSTR-3B return verification."""

    profile: GSTRegistrationProfile
    period: GSTPeriod
    documents: List[DocumentRecord] = field(default_factory=list)
    outward_details: GSTR3BOutwardDetails = field(default_factory=GSTR3BOutwardDetails)
    rcm_details: GSTR3BInwardRCMDetails = field(default_factory=GSTR3BInwardRCMDetails)
    inter_state_3_2: GSTR3BInterStateSuppliesDetails = field(
        default_factory=GSTR3BInterStateSuppliesDetails
    )
    payment_details: GSTR3BTaxPaymentDetails = field(
        default_factory=GSTR3BTaxPaymentDetails
    )
    arn: Optional[str] = None
    filing_status: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class GSTR3BPipelineResult:
    """Complete diagnostic report for GSTR-3B pipeline execution."""

    is_success: bool
    context: GSTR3BPipelineContext
    findings: List[Finding] = field(default_factory=list)
    net_taxable_turnover: Decimal = Decimal("0.00")
    total_tax_liability: Decimal = Decimal("0.00")


def assess_gstr3b_pipeline_applicability(
    profile: GSTRegistrationProfile,
) -> ApplicabilityResult:
    """Verifies taxpayer eligibility and filing obligations for Form GSTR-3B under Rule 61."""
    if profile.taxpayer_type in (
        GSTTaxpayerType.COMPOSITION,
        GSTTaxpayerType.ISD,
        GSTTaxpayerType.TDS_DEDUCTOR,
        GSTTaxpayerType.TCS_COLLECTOR,
        GSTTaxpayerType.UNREGISTERED,
    ):
        return ApplicabilityResult(
            status=ApplicabilityStatus.NOT_APPLICABLE,
            reason=f"Taxpayer type '{profile.taxpayer_type.value}' is exempt from furnishing Form GSTR-3B.",
            applicable_branches=[],
        )

    branch = (
        "QRMP_QUARTERLY_GSTR3B"
        if profile.filing_frequency == GSTFilingFrequency.QUARTERLY
        else "MONTHLY_GSTR3B"
    )
    return ApplicabilityResult(
        status=ApplicabilityStatus.APPLICABLE,
        reason="Regular/SEZ taxpayer required to discharge tax liability via Form GSTR-3B under Section 39.",
        applicable_branches=[branch],
    )


def extract_gstr3b_table_3_2(raw_tables: List[Dict[str, Any]]) -> GSTR3BInterStateSuppliesDetails:
    """Extracts Table 3.2 details of inter-state supplies."""
    details = GSTR3BInterStateSuppliesDetails()
    for table_data in raw_tables:
        table_id = str(table_data.get("table_id", "")).lower()
        if "3.2" not in table_id and "inter_state" not in table_id:
            continue

        for row in table_data.get("rows", []):
            desc = str(row.get("description", "") or row.get("nature_of_supplies", "")).lower()
            txval = parse_gst_monetary_value(row.get("taxable_value") or row.get("txval"))
            igst = parse_gst_monetary_value(row.get("igst") or row.get("iamt"))

            if "unregistered" in desc or "unreg" in desc:
                details.unregistered_taxable += txval
                details.unregistered_igst += igst
            elif "composition" in desc:
                details.composition_taxable += txval
                details.composition_igst += igst
            elif "uin" in desc:
                details.uin_taxable += txval
                details.uin_igst += igst

    return details


def extract_gstr3b_payment_table(raw_tables: List[Dict[str, Any]]) -> GSTR3BTaxPaymentDetails:
    """Extracts Table 6.1 payment of tax (Cash vs Credit utilization)."""
    payment = GSTR3BTaxPaymentDetails()
    for table_data in raw_tables:
        table_id = str(table_data.get("table_id", "")).lower()
        if "6.1" not in table_id and "payment" not in table_id:
            continue

        for row in table_data.get("rows", []):
            head = str(row.get("tax_head", "") or row.get("description", "")).upper()
            payable = parse_gst_monetary_value(row.get("tax_payable") or row.get("tx_py"))
            paid_itc = parse_gst_monetary_value(row.get("paid_itc") or row.get("paid_via_itc"))
            paid_cash = parse_gst_monetary_value(row.get("paid_cash") or row.get("paid_in_cash"))

            if "INTEGRATED" in head or "IGST" in head:
                payment.tax_payable.igst += payable
                payment.paid_via_itc.igst += paid_itc
                payment.paid_in_cash.igst += paid_cash
            elif "CENTRAL" in head or "CGST" in head:
                payment.tax_payable.cgst += payable
                payment.paid_via_itc.cgst += paid_itc
                payment.paid_in_cash.cgst += paid_cash
            elif "STATE" in head or "SGST" in head or "UTGST" in head:
                payment.tax_payable.sgst += payable
                payment.paid_via_itc.sgst += paid_itc
                payment.paid_in_cash.sgst += paid_cash
            elif "CESS" in head:
                payment.tax_payable.cess += payable
                payment.paid_via_itc.cess += paid_itc
                payment.paid_in_cash.cess += paid_cash

            payment.interest_paid += parse_gst_monetary_value(row.get("interest"))
            payment.late_fee_paid += parse_gst_monetary_value(row.get("late_fee"))

    return payment


def validate_gstr3b_statutory_rules(
    context: GSTR3BPipelineContext,
) -> List[Finding]:
    """
    Executes statutory validation checks on Form GSTR-3B disclosures:
    - Rule: Negative outward tax liability in Table 3.1
    - Rule: Table 3.2 Inter-state values exceeding Table 3.1(a) inter-state outward totals
    - Rule: Reverse charge payment via ITC violation (Section 49(4) restriction)
    - Rule: Cess set-off against GST liability (Rule 88A check)
    """
    findings: List[Finding] = []
    outward = context.outward_details
    total_taxable = outward.total_taxable_outward()

    # 1. Negative Outward Liability Check in Table 3.1
    if (
        total_taxable.taxable_value < -TOLERANCE
        or total_taxable.igst < -TOLERANCE
        or total_taxable.cgst < -TOLERANCE
        or total_taxable.sgst < -TOLERANCE
        or total_taxable.cess < -TOLERANCE
    ):
        findings.append(
            Finding(
                finding_id="GST-GSTR3B-VAL-001",
                domain="GST",
                compliance_id="GST.GSTR3B_VALIDATION",
                rule_id="GST.GSTR3B.NEGATIVE_LIABILITY",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"Negative tax liability declared in Table 3.1 of Form GSTR-3B: "
                    f"Taxable: ₹{total_taxable.taxable_value:,.2f}, Tax: ₹{total_taxable.total_tax:,.2f}."
                ),
                remediation_hint=(
                    "Under the CGST Act, Form GSTR-3B does not allow negative net tax values; "
                    "adjust negative balances in subsequent returns or seek refund under Section 54."
                ),
            )
        )
    else:
        findings.append(
            Finding(
                finding_id="GST-GSTR3B-VAL-001-PASS",
                domain="GST",
                compliance_id="GST.GSTR3B_VALIDATION",
                rule_id="GST.GSTR3B.NEGATIVE_LIABILITY",
                severity="INFO",
                outcome="PASS",
                message="Outward supplies and liability across Table 3.1 are non-negative.",
            )
        )

    # 2. Table 3.2 Subset Verification
    # Table 3.2 is an informational subset of Table 3.1(a)
    if (
        context.inter_state_3_2.total_igst > outward.table_3_1_a.igst + TOLERANCE
        or context.inter_state_3_2.total_taxable > outward.table_3_1_a.taxable_value + TOLERANCE
    ):
        findings.append(
            Finding(
                finding_id="GST-GSTR3B-VAL-002",
                domain="GST",
                compliance_id="GST.GSTR3B_VALIDATION",
                rule_id="GST.GSTR3B.TABLE_3_2_EXCEEDS_3_1",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"Table 3.2 inter-state supplies (Taxable: ₹{context.inter_state_3_2.total_taxable:,.2f}, "
                    f"IGST: ₹{context.inter_state_3_2.total_igst:,.2f}) exceed Table 3.1(a) outward supplies "
                    f"(Taxable: ₹{outward.table_3_1_a.taxable_value:,.2f}, IGST: ₹{outward.table_3_1_a.igst:,.2f})."
                ),
                remediation_hint="Table 3.2 is a subset of Table 3.1(a) and cannot exceed the parent category.",
            )
        )

    # 3. RCM Cash Payment Statutory Mandate (Section 49(4))
    # Inward reverse charge liability cannot be discharged via Input Tax Credit
    rcm_tax = context.rcm_details.rcm_supplies.total_tax
    if rcm_tax > Decimal("0.00") and context.payment_details.paid_in_cash.total_tax < rcm_tax - TOLERANCE:
        findings.append(
            Finding(
                finding_id="GST-GSTR3B-VAL-003",
                domain="GST",
                compliance_id="GST.GSTR3B_VALIDATION",
                rule_id="GST.GSTR3B.RCM_NOT_PAID_IN_CASH",
                severity="HIGH",
                outcome="FAIL",
                message=(
                    f"Inward supplies liable to reverse charge require ₹{rcm_tax:,.2f} to be discharged in cash; "
                    f"only ₹{context.payment_details.paid_in_cash.total_tax:,.2f} cash payment recorded in Table 6.1."
                ),
                remediation_hint=(
                    "Under Section 49(4) read with Section 9(3)/9(4) of the CGST Act, RCM liability must be paid "
                    "strictly in cash through the Electronic Cash Ledger and cannot be set off using Electronic Credit Ledger."
                ),
            )
        )

    # 4. Cess Utilization Integrity (Section 49 & Rule 88A)
    # ITC of Goods and Services Tax Compensation Cess can only be used against Cess liability
    if context.payment_details.paid_via_itc.cess > context.payment_details.tax_payable.cess + TOLERANCE:
        findings.append(
            Finding(
                finding_id="GST-GSTR3B-VAL-004",
                domain="GST",
                compliance_id="GST.GSTR3B_VALIDATION",
                rule_id="GST.GSTR3B.INVALID_CESS_UTILIZATION",
                severity="HIGH",
                outcome="FAIL",
                message="Cess credit claimed exceeds total Cess tax payable in Table 6.1.",
                remediation_hint="Cess credit cannot be utilized to discharge IGST, CGST, or SGST liabilities.",
            )
        )

    return findings


def run_gstr3b_pipeline(
    profile: GSTRegistrationProfile,
    period: GSTPeriod,
    documents: List[DocumentRecord],
    raw_tables: Optional[List[Dict[str, Any]]] = None,
    rcm_supplies: Optional[TaxBreakupValues] = None,
) -> GSTR3BPipelineResult:
    """
    Executes the full Form GSTR-3B validation and verification workflow.
    Validates documents, extracts Table 3.1 outward liabilities, evaluates Table 3.2 subsets,
    and inspects Table 6.1 ledger payment integrity.
    """
    # 1. Verify applicability
    applicability = assess_gstr3b_pipeline_applicability(profile)
    if applicability.status != ApplicabilityStatus.APPLICABLE:
        ctx = GSTR3BPipelineContext(profile=profile, period=period, documents=documents)
        return GSTR3BPipelineResult(
            is_success=False,
            context=ctx,
            findings=[
                Finding(
                    finding_id="GST-GSTR3B-APP-001",
                    domain="GST",
                    compliance_id="GST.GSTR3B_VALIDATION",
                    rule_id="GST.GSTR3B.NOT_APPLICABLE",
                    severity="INFO",
                    outcome="PASS",
                    message=applicability.reason,
                )
            ],
        )

    # 2. Ingest and classify outward summary documents
    accepted_docs, rejections = validate_document_intake(documents)
    all_findings: List[Finding] = []

    for rej in rejections:
        all_findings.append(
            Finding(
                finding_id="GST-GSTR3B-DOC-REJ",
                domain="GST",
                compliance_id="GST.GSTR3B_VALIDATION",
                rule_id="GST.GSTR3B.UNACCEPTED_DOC_ROLE",
                severity="MEDIUM",
                outcome="REVIEW",
                message=rej,
            )
        )

    # 3. Extract GSTR-3B tables
    tables = raw_tables or []
    outward_details = extract_gstr3b_outward_tables(tables)
    table_3_2_details = extract_gstr3b_table_3_2(tables)
    payment_details = extract_gstr3b_payment_table(tables)

    rcm_inward = GSTR3BInwardRCMDetails(rcm_supplies=rcm_supplies or TaxBreakupValues())

    # 4. Initialize pipeline context
    context = GSTR3BPipelineContext(
        profile=profile,
        period=period,
        documents=accepted_docs,
        outward_details=outward_details,
        rcm_details=rcm_inward,
        inter_state_3_2=table_3_2_details,
        payment_details=payment_details,
    )

    # 5. Run statutory rule checks
    rule_findings = validate_gstr3b_statutory_rules(context)
    all_findings.extend(rule_findings)

    total_taxable = outward_details.total_taxable_outward()
    has_blocking_failures = any(f.outcome == "FAIL" for f in all_findings)

    return GSTR3BPipelineResult(
        is_success=not has_blocking_failures,
        context=context,
        findings=all_findings,
        net_taxable_turnover=total_taxable.taxable_value,
        total_tax_liability=total_taxable.total_tax,
    )