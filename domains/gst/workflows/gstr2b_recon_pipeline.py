"""
domains/gst/workflows/gstr2b_recon_pipeline.py

End-to-end execution pipeline for Inward Input Tax Credit (ITC) reconciliation.
Coordinates:
1. Taxpayer applicability check (Section 16(2)(aa) auto-drafted reflection mandate)
2. Document intake & verification (Purchase Register vs Form GSTR-2B JSON/PDF)
3. Adapter conversion to generic multi-pass matching engine (Exact, Normalized, Fuzzy)
4. Fact assembly across matched pairs, value variances, ineligible credits, and unfiled supplier returns
5. Execution of deterministic statutory validators:
   - Section 16(2)(aa) & Rule 36(4): Missing in GSTR-2B ITC disallowance
   - Value mismatches exceeding statutory tolerances
   - Section 16(4) time limitations & Section 17(5) blocked credit flags
   - Supplier filing status verification (Form GSTR-1 / IFF filing compliance)
   - Unavailed eligible credit detection
6. Mandatory evaluation slot coverage verification
"""

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from core.models import DocumentRecord, Finding
from core.orchestration_models import ApplicabilityResult, ApplicabilityStatus
from domains.gst.compliance.gstr2b_recon.applicability import (
    assess_gstr2b_recon_applicability,
)
from domains.gst.compliance.gstr2b_recon.document_intake import (
    validate_gstr2b_intake_documents,
)
from domains.gst.compliance.gstr2b_recon.mandatory import (
    verify_mandatory_gstr2b_recon_coverage,
)
from domains.gst.compliance.gstr2b_recon.schema import (
    GSTR2BItem,
    GSTR2BReconContext,
    GSTR2BReconEvidence,
    GSTR2BReconFacts,
    GSTR2BReconSummary,
    MatchStatus,
    PurchaseRegisterItem,
    ReconciledItemPair,
)
from domains.gst.compliance.gstr2b_recon.validators import (
    run_gstr2b_recon_validators,
)
from domains.gst.context import GSTPeriod, GSTRegistrationProfile
from domains.gst.evidence.adapters import (
    adapt_raw_portal_b2b_to_gstr2b_items,
    build_inward_reconciliation_pipeline,
)
from domains.gst.evidence.reconciliation import (
    MatchTier,
    ReconciliationOutcome,
)

TOLERANCE = Decimal("1.00")


@dataclass
class GSTR2BReconPipelinePayload:
    """Intake payload for inward ITC reconciliation."""

    profile: GSTRegistrationProfile
    period: GSTPeriod
    documents: List[DocumentRecord] = field(default_factory=list)
    purchase_register_items: List[PurchaseRegisterItem] = field(default_factory=list)
    raw_gstr2b_b2b: Optional[List[Dict[str, Any]]] = None
    gstr2b_items: List[GSTR2BItem] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class GSTR2BReconPipelineResult:
    """Execution output and diagnostic report for inward ITC reconciliation."""

    is_success: bool
    context: GSTR2BReconContext
    findings: List[Finding] = field(default_factory=list)
    coverage_complete: bool = False
    coverage_findings: List[Finding] = field(default_factory=list)
    summary: Optional[GSTR2BReconSummary] = None


def _map_recon_outcome_to_domain_status(
    outcome: ReconciliationOutcome,
    pr_item: Optional[PurchaseRegisterItem],
    b2b_item: Optional[GSTR2BItem],
    tax_diff: Decimal,
) -> MatchStatus:
    """Maps low-level matching engine outcomes to statutory GSTR-2B compliance statuses."""
    if outcome == ReconciliationOutcome.SINGLE_SIDED_SOURCE_A:
        return MatchStatus.IN_PR_NOT_IN_2B
    if outcome == ReconciliationOutcome.SINGLE_SIDED_SOURCE_B:
        return MatchStatus.IN_2B_NOT_IN_PR

    # Inspect auto-drafted eligibility flags
    if b2b_item and str(b2b_item.itc_availability).upper() in ("N", "NO", "FALSE"):
        return MatchStatus.ITC_INELIGIBLE_IN_2B

    # Inspect supplier filing status
    if outcome == ReconciliationOutcome.TAX_MISMATCH or tax_diff > TOLERANCE:
        return MatchStatus.TAX_VALUE_MISMATCH

    if b2b_item and str(b2b_item.supplier_filing_status).upper() not in ("Y", "YES", "TRUE"):
        return MatchStatus.SUPPLIER_GSTR1_NOT_FILED

    return MatchStatus.EXACT_MATCH


def run_gstr2b_recon_pipeline(
    payload: GSTR2BReconPipelinePayload,
) -> GSTR2BReconPipelineResult:
    """
    Executes the deterministic GSTR-2B vs Purchase Register inward reconciliation pipeline.
    """
    all_findings: List[Finding] = []

    # 1. Applicability Assessment
    applicability_context = GSTR2BReconContext(
        profile=payload.profile,
        current_period=payload.period,
        facts=GSTR2BReconFacts(
            gstin=payload.profile.gstin,
            tax_period=payload.period,
        ),
    )
    app_result = assess_gstr2b_recon_applicability(applicability_context)
    if app_result.status != ApplicabilityStatus.APPLICABLE:
        context = GSTR2BReconContext(
            profile=payload.profile,
            current_period=payload.period,
            facts=GSTR2BReconFacts(),
        )
        all_findings.append(
            Finding(
                finding_id="GST-2BRECON-APP-001",
                domain="GST",
                compliance_id="GST.GSTR2B_RECON",
                rule_id="GST.GSTR2B_RECON.APPLICABILITY",
                severity="INFO",
                outcome="PASS",
                message=app_result.reason,
            )
        )
        return GSTR2BReconPipelineResult(
            is_success=False,
            context=context,
            findings=all_findings,
            coverage_complete=False,
        )

    # 2. Document Intake Validation
    accepted_docs, intake_findings = validate_gstr2b_intake_documents(payload.documents)
    all_findings.extend(intake_findings)

    # 3. Ingest and Normalize Inward Supplies
    gstr2b_items = list(payload.gstr2b_items)
    if payload.raw_gstr2b_b2b:
        gstr2b_items.extend(adapt_raw_portal_b2b_to_gstr2b_items(payload.raw_gstr2b_b2b))

    pr_items = payload.purchase_register_items

    # 4. Multi-Pass Reconciliation Execution
    engine = build_inward_reconciliation_pipeline(
        pr_items=pr_items,
        gstr2b_items=gstr2b_items,
        tolerance=TOLERANCE,
    )
    raw_pairs, metrics = engine.execute()

    # 5. Transform Pairs into Domain Schema & Compute Summaries
    reconciled_pairs: List[ReconciledItemPair] = []
    total_pr_tax = Decimal("0.00")
    total_2b_tax = Decimal("0.00")
    matched_eligible_tax = Decimal("0.00")
    missing_in_2b_tax = Decimal("0.00")
    unclaimed_in_pr_tax = Decimal("0.00")
    ineligible_2b_tax = Decimal("0.00")
    unfiled_supplier_tax = Decimal("0.00")

    for pair in raw_pairs:
        pr = pair.item_a
        b2 = pair.item_b
        tax_diff = pair.tax_diff

        status = _map_recon_outcome_to_domain_status(pair.outcome, pr, b2, tax_diff)

        # Calculate head breakup differences
        igst_diff = abs((pr.igst_amount if pr else Decimal("0.00")) - (b2.igst_amount if b2 else Decimal("0.00")))
        cgst_diff = abs((pr.cgst_amount if pr else Decimal("0.00")) - (b2.cgst_amount if b2 else Decimal("0.00")))
        sgst_diff = abs((pr.sgst_amount if pr else Decimal("0.00")) - (b2.sgst_amount if b2 else Decimal("0.00")))
        cess_diff = abs((pr.cess_amount if pr else Decimal("0.00")) - (b2.cess_amount if b2 else Decimal("0.00")))

        item_pair = ReconciledItemPair(
            pair_id=pair.pair_id,
            match_status=status,
            purchase_item=pr,
            gstr2b_item=b2,
            taxable_variance=pair.taxable_diff,
            tax_variance=pair.tax_diff,
            igst_variance=igst_diff,
            cgst_variance=cgst_diff,
            sgst_variance=sgst_diff,
            cess_variance=cess_diff,
            remarks=pair.explanation,
        )
        reconciled_pairs.append(item_pair)

        # Aggregate financial risk metrics
        if pr:
            pr_tax = pr.igst_amount + pr.cgst_amount + pr.sgst_amount + pr.cess_amount
            total_pr_tax += pr_tax

        if b2:
            b2_tax = b2.igst_amount + b2.cgst_amount + b2.sgst_amount + b2.cess_amount
            total_2b_tax += b2_tax

        if status in (MatchStatus.EXACT_MATCH, MatchStatus.NORMALIZED_MATCH, MatchStatus.FUZZY_MATCH):
            matched_eligible_tax += (b2.igst_amount + b2.cgst_amount + b2.sgst_amount + b2.cess_amount) if b2 else Decimal("0.00")
        elif status == MatchStatus.IN_PR_NOT_IN_2B and pr:
            missing_in_2b_tax += pr.igst_amount + pr.cgst_amount + pr.sgst_amount + pr.cess_amount
        elif status == MatchStatus.IN_2B_NOT_IN_PR and b2:
            unclaimed_in_pr_tax += b2.igst_amount + b2.cgst_amount + b2.sgst_amount + b2.cess_amount
        elif status == MatchStatus.ITC_INELIGIBLE_IN_2B and b2:
            ineligible_2b_tax += b2.igst_amount + b2.cgst_amount + b2.sgst_amount + b2.cess_amount
        if b2 and str(b2.supplier_filing_status).upper() not in ("Y", "YES", "TRUE"):
            unfiled_supplier_tax += b2.igst_amount + b2.cgst_amount + b2.sgst_amount + b2.cess_amount

    summary = GSTR2BReconSummary(
        total_pr_invoices=len(pr_items),
        total_gstr2b_invoices=len(gstr2b_items),
        matched_invoices_count=metrics.exact_matches_count + metrics.normalized_matches_count + metrics.fuzzy_matches_count,
        missing_in_2b_count=metrics.unmatched_a_count,
        unclaimed_in_pr_count=metrics.unmatched_b_count,
        total_pr_tax_claimed=total_pr_tax,
        total_gstr2b_tax_available=total_2b_tax,
        eligible_matched_itc=matched_eligible_tax,
        itc_at_risk_missing_in_2b=missing_in_2b_tax,
        unclaimed_itc_in_2b_not_in_pr=unclaimed_in_pr_tax,
        ineligible_itc_in_2b=ineligible_2b_tax,
        supplier_unfiled_itc=unfiled_supplier_tax,
    )

    facts = GSTR2BReconFacts(
        gstin=payload.profile.gstin,
        tax_period=payload.period,
        purchase_register_items=pr_items,
        gstr2b_items=gstr2b_items,
        reconciled_items=reconciled_pairs,
        summary=summary,
    )

    evidence = GSTR2BReconEvidence(documents=accepted_docs)
    context = GSTR2BReconContext(
        profile=payload.profile,
        current_period=payload.period,
        facts=facts,
        evidence=evidence,
    )

    # 6. Run Deterministic Statutory Validators
    validator_findings = run_gstr2b_recon_validators(context)
    all_findings.extend(validator_findings)

    # 7. Verify Mandatory Slot Coverage
    is_complete, coverage_findings = verify_mandatory_gstr2b_recon_coverage(all_findings)
    all_findings.extend(coverage_findings)

    has_blocking_failures = any(f.outcome == "FAIL" for f in all_findings)

    return GSTR2BReconPipelineResult(
        is_success=(not has_blocking_failures) and is_complete,
        context=context,
        findings=all_findings,
        coverage_complete=is_complete,
        coverage_findings=coverage_findings,
        summary=summary,
    )