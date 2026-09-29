"""
domains/gst/workflows/gstr1_3b_recon_pipeline.py

End-to-end execution pipeline for Outward Supply & Liability Reconciliation (GSTR-1 / IFF vs GSTR-3B).
Coordinates:
1. Taxpayer applicability check (Monthly vs QRMP Quarterly filing, composition exclusion)
2. Document intake validation across GSTR-1, IFF, GSTR-3B returns (PDF, Excel, JSON exports)
3. Extraction of outward disclosures:
   - GSTR-1 Tables 4, 5, 6, 7, 8, 9B, and 11
   - GSTR-3B Table 3.1 outward taxable, zero-rated, nil/exempt, and non-GST supplies
4. Variance calculation & Rule 88C statutory evaluation:
   - Head-wise parity (IGST, CGST, SGST, Cess)
   - Rule 88C threshold verification (> ₹25,00,000 AND > 20% variance for automated Form GST DRC-01B)
5. Execution of deterministic statutory validators:
   - Rule 88C DRC-01B / Rule 59(6) portal filing block alerts
   - Section 75(12) self-assessed tax recovery checks on head-wise unpaid liability
   - Net taxable outward turnover discrepancies
   - Form GSTR-3B excess tax deposit detection
6. Mandatory evaluation slot coverage verification
"""

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Dict, List, Optional

from core.models import DocumentRecord, Finding
from core.orchestration_models import ApplicabilityResult, ApplicabilityStatus
from domains.gst.compliance.gstr1_3b_recon.applicability import (
    assess_gstr1_3b_recon_applicability,
)
from domains.gst.compliance.gstr1_3b_recon.document_intake import (
    validate_document_intake,
)
from domains.gst.compliance.gstr1_3b_recon.evidence_extraction import (
    compute_outward_reconciliation_summary,
    extract_gstr1_outward_tables,
    extract_gstr3b_outward_tables,
)
from domains.gst.compliance.gstr1_3b_recon.mandatory import (
    verify_mandatory_gstr1_3b_recon_coverage,
)
from domains.gst.compliance.gstr1_3b_recon.reconciliation import (
    reconcile_gstr1_with_gstr3b,
)
from domains.gst.compliance.gstr1_3b_recon.schema import (
    GSTR1OutwardDetails,
    GSTR1To3BReconContext,
    GSTR1To3BReconEvidence,
    GSTR1To3BReconFacts,
    GSTR1To3BVarianceSummary,
    GSTR3BOutwardDetails,
)
from domains.gst.compliance.gstr1_3b_recon.validators import (
    run_gstr1_3b_recon_validators,
)
from domains.gst.context import GSTPeriod, GSTRegistrationProfile

TOLERANCE = Decimal("1.00")


@dataclass
class GSTR1To3BReconPipelinePayload:
    """Intake payload for outward liability reconciliation."""

    profile: GSTRegistrationProfile
    period: GSTPeriod
    documents: List[DocumentRecord] = field(default_factory=list)
    raw_tables: Optional[List[Dict[str, Any]]] = None
    gstr1_outward: Optional[GSTR1OutwardDetails] = None
    gstr3b_outward: Optional[GSTR3BOutwardDetails] = None
    arn_gstr1: Optional[str] = None
    arn_gstr3b: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class GSTR1To3BReconPipelineResult:
    """Execution report and diagnostic outcome for outward liability reconciliation."""

    is_success: bool
    context: GSTR1To3BReconContext
    findings: List[Finding] = field(default_factory=list)
    coverage_complete: bool = False
    coverage_findings: List[Finding] = field(default_factory=list)
    summary: Optional[GSTR1To3BVarianceSummary] = None
    drc_01b_mandated: bool = False


def run_gstr1_3b_recon_pipeline(
    payload: GSTR1To3BReconPipelinePayload,
) -> GSTR1To3BReconPipelineResult:
    """
    Executes the deterministic Form GSTR-1 vs Form GSTR-3B outward liability reconciliation workflow.
    """
    all_findings: List[Finding] = []

    # 1. Statutory Applicability Assessment
    applicability_context = GSTR1To3BReconContext(
        profile=payload.profile,
        current_period=payload.period,
        facts=GSTR1To3BReconFacts(
            gstin=payload.profile.gstin,
            tax_period=payload.period,
        ),
    )
    app_result = assess_gstr1_3b_recon_applicability(applicability_context)
    if app_result.status != ApplicabilityStatus.APPLICABLE:
        context = GSTR1To3BReconContext(
            profile=payload.profile,
            current_period=payload.period,
            facts=GSTR1To3BReconFacts(),
        )
        all_findings.append(
            Finding(
                finding_id="GST-13BRECON-APP-001",
                domain="GST",
                compliance_id="GST.GSTR1_3B_RECON",
                rule_id="GST.GSTR1_3B_RECON.APPLICABILITY",
                severity="INFO",
                outcome="PASS",
                message=app_result.reason,
            )
        )
        return GSTR1To3BReconPipelineResult(
            is_success=False,
            context=context,
            findings=all_findings,
            coverage_complete=False,
            summary=None,
            drc_01b_mandated=False,
        )

    # 2. Document Intake Validation
    accepted_docs, intake_rejections = validate_document_intake(payload.documents)
    for rej in intake_rejections:
        all_findings.append(
            Finding(
                finding_id="GST-13BRECON-INTAKE-REJ",
                domain="GST",
                compliance_id="GST.GSTR1_3B_RECON",
                rule_id="GST.GSTR1_3B_RECON.DOCUMENT_INTAKE",
                severity="MEDIUM",
                outcome="REVIEW",
                message=rej,
                remediation_hint="Upload valid Form GSTR-1/IFF and Form GSTR-3B filings (PDF, Excel, or JSON export).",
            )
        )

    # 3. Evidence Extraction (or adoption of pre-parsed details)
    tables = payload.raw_tables or []
    gstr1_outward = payload.gstr1_outward or extract_gstr1_outward_tables(tables)
    gstr3b_outward = payload.gstr3b_outward or extract_gstr3b_outward_tables(tables)

    # 4. Multi-Tier Reconciliation & Rule 88C Threshold Computation
    summary = reconcile_gstr1_with_gstr3b(
        gstr1_outward=gstr1_outward,
        gstr3b_outward=gstr3b_outward,
        tolerance=TOLERANCE,
    )

    # 5. Context & Fact Graph Instantiation
    facts = GSTR1To3BReconFacts(
        gstin=payload.profile.gstin,
        tax_period=payload.period,
        gstr1_outward=gstr1_outward,
        gstr3b_outward=gstr3b_outward,
        summary=summary,
        gstr1_arn=payload.arn_gstr1,
        gstr3b_arn=payload.arn_gstr3b,
    )

    evidence = GSTR1To3BReconEvidence(
        documents=accepted_docs,
        raw_tables=tables,
    )

    context = GSTR1To3BReconContext(
        profile=payload.profile,
        current_period=payload.period,
        facts=facts,
        evidence=evidence,
    )

    # 6. Execute Deterministic Statutory Validators
    validator_findings = run_gstr1_3b_recon_validators(context)
    all_findings.extend(validator_findings)

    # 7. Verify Mandatory Slot Coverage
    is_complete, coverage_findings = verify_mandatory_gstr1_3b_recon_coverage(all_findings)
    all_findings.extend(coverage_findings)

    has_blocking_failures = any(f.outcome == "FAIL" for f in all_findings)

    return GSTR1To3BReconPipelineResult(
        is_success=(not has_blocking_failures) and is_complete,
        context=context,
        findings=all_findings,
        coverage_complete=is_complete,
        coverage_findings=coverage_findings,
        summary=summary,
        drc_01b_mandated=summary.drc_01b_triggered,
    )