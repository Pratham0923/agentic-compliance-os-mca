"""Top-level deterministic coordinator for the GST compliance workflows."""

from dataclasses import dataclass, field
from typing import Dict, List

from core.models import DocumentRecord, Finding
from core.orchestration_models import ComplianceStatus
from domains.gst.compliance.gstr1_3b_recon.schema import GSTR1OutwardDetails, GSTR3BOutwardDetails
from domains.gst.compliance.gstr2b_recon.schema import GSTR2BItem, PurchaseRegisterItem
from domains.gst.workflows.gstr1_3b_recon_pipeline import (
    GSTR1To3BReconPipelinePayload,
    GSTR1To3BReconPipelineResult,
    run_gstr1_3b_recon_pipeline,
)
from domains.gst.workflows.gstr2b_recon_pipeline import (
    GSTR2BReconPipelinePayload,
    GSTR2BReconPipelineResult,
    run_gstr2b_recon_pipeline,
)
from domains.gst.workflows.registration_pipeline import (
    RegistrationIntakePayload,
    TaxpayerContextInitResult,
    initialize_taxpayer_context,
)
from domains.gst.orchestration import normalize_gst_document_type


@dataclass
class GSTComplianceAuditPayload:
    registration_intake: RegistrationIntakePayload
    documents: List[DocumentRecord] = field(default_factory=list)
    gstr1_outward: GSTR1OutwardDetails | None = None
    gstr3b_outward: GSTR3BOutwardDetails | None = None
    purchase_register_items: List[PurchaseRegisterItem] = field(default_factory=list)
    gstr2b_items: List[GSTR2BItem] = field(default_factory=list)
    arn_gstr1: str | None = None
    arn_gstr3b: str | None = None


@dataclass
class GSTComplianceAuditReport:
    overall_status: ComplianceStatus
    registration_result: TaxpayerContextInitResult
    module_results: Dict[str, object] = field(default_factory=dict)
    findings: List[Finding] = field(default_factory=list)


def run_gst_compliance_audit(payload: GSTComplianceAuditPayload) -> GSTComplianceAuditReport:
    registration_result = initialize_taxpayer_context(payload.registration_intake)
    findings = list(registration_result.validation_findings)
    if not registration_result.is_valid:
        return GSTComplianceAuditReport(
            overall_status=(ComplianceStatus.NON_COMPLIANT
                            if any(f.outcome == "FAIL" for f in findings)
                            else ComplianceStatus.REVIEW_REQUIRED),
            registration_result=registration_result,
            findings=findings,
        )

    profile = registration_result.profile
    period = registration_result.period
    assert profile is not None and period is not None
    module_results: Dict[str, object] = {}

    if registration_result.applicability_summary["GST.GSTR1_3B_RECON"].status.value == "APPLICABLE":
        outward_document_types = {
            "GSTR1_RETURN",
            "GSTR1_JSON",
            "GSTR1_SUMMARY",
            "GSTR3B_RETURN",
            "GSTR3B_SUMMARY",
            "GSTR3B_JSON",
        }
        outward_documents = [
            document for document in payload.documents
            if normalize_gst_document_type(document.document_type) in outward_document_types
        ]
        if not outward_documents and (payload.gstr1_outward is None or payload.gstr3b_outward is None):
            findings.append(Finding(
                finding_id="GST-AUDIT-OUTWARD-EVIDENCE", domain="GST",
                compliance_id="GST.GSTR1_3B_RECON", rule_id="GST.AUDIT.OUTWARD_EVIDENCE_REQUIRED",
                severity="REVIEW", outcome="REVIEW",
                message="Independent outward return evidence is missing; zero defaults are not evidence."))
        outward = run_gstr1_3b_recon_pipeline(
            GSTR1To3BReconPipelinePayload(
                profile=profile,
                period=period,
                documents=outward_documents,
                gstr1_outward=payload.gstr1_outward,
                gstr3b_outward=payload.gstr3b_outward,
                arn_gstr1=payload.arn_gstr1,
                arn_gstr3b=payload.arn_gstr3b,
            )
        )
        module_results["GST.GSTR1_3B_RECON"] = outward
        findings.extend(outward.findings)

    if registration_result.applicability_summary["GST.GSTR2B_RECON"].status.value == "APPLICABLE":
        inward_document_types = {
            "GSTR2B_STATEMENT",
            "GSTR2B_JSON",
            "PURCHASE_REGISTER",
            "INWARD_INVOICE_REGISTER",
        }
        inward_documents = [
            document for document in payload.documents
            if normalize_gst_document_type(document.document_type) in inward_document_types
        ]
        if not inward_documents and (not payload.purchase_register_items or not payload.gstr2b_items):
            findings.append(Finding(
                finding_id="GST-AUDIT-INWARD-EVIDENCE", domain="GST",
                compliance_id="GST.GSTR2B_RECON", rule_id="GST.AUDIT.INWARD_EVIDENCE_REQUIRED",
                severity="REVIEW", outcome="REVIEW",
                message="Independent inward records are missing; an empty collection does not prove a nil return."))
        inward = run_gstr2b_recon_pipeline(
            GSTR2BReconPipelinePayload(
                profile=profile,
                period=period,
                documents=inward_documents,
                purchase_register_items=payload.purchase_register_items,
                gstr2b_items=payload.gstr2b_items,
            )
        )
        module_results["GST.GSTR2B_RECON"] = inward
        findings.extend(inward.findings)

    status = (
        ComplianceStatus.NON_COMPLIANT
        if any(f.outcome == "FAIL" for f in findings)
        else ComplianceStatus.REVIEW_REQUIRED
        if any(f.outcome == "REVIEW" for f in findings)
        else ComplianceStatus.COMPLIANT
    )
    return GSTComplianceAuditReport(status, registration_result, module_results, findings)
