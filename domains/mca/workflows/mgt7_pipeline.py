"""Ordered MGT-7/MGT-7A prototype pipeline; no generic pipeline abstraction."""

from core.readiness_engine import build_compliance_result
from domains.mca.compliance.mgt7.applicability import determine_applicability
from domains.mca.compliance.mgt7.deadlines import assess_deadline
from domains.mca.compliance.mgt7.document_intake import process_mgt_document_intake
from domains.mca.compliance.mgt7.evidence_extraction import extract_all_mgt_documents
from domains.mca.compliance.mgt7.validators import validate_applicability, validate_deadline
from domains.mca.compliance.mgt7.cross_validators import validate_cross_documents
from domains.mca.compliance.mgt7.document_validators import validate_mgt_documents
from domains.mca.compliance.mgt7.signing import validate_certification, validate_signing
from domains.mca.compliance.mgt7.mandatory import evaluate_mgt_mandatory_completeness
from core.models import Finding
from services.document_ai_integration import attach_shared_extraction


def _context_findings(context):
    if context is None:
        return [Finding("MGT7-CONTEXT-001", "MGT7", "MGT7-CONTEXT-001", "VALIDATION", "FAIL", "ERROR", "Context missing", "An MGT context is required.")]
    return []


def run_mgt7_pipeline(context):
    findings = _context_findings(context)
    if findings:
        return build_compliance_result("MGT-7/MGT-7A", findings, all_mandatory_rules_evaluated=False)
    determine_applicability(context)
    findings.extend(validate_applicability(context))
    process_mgt_document_intake(context)
    extract_all_mgt_documents(context)
    findings.extend(validate_mgt_documents(context))
    if context.deadline.implementation_status != "IMPLEMENTED" or context.deadline.statutory_due_date is None:
        assess_deadline(context)
    findings.extend(validate_deadline(context))
    findings.extend(validate_cross_documents(context))
    findings.extend(validate_signing(context))
    findings.extend(validate_certification(context))
    complete, missing, duplicates, coverage = evaluate_mgt_mandatory_completeness(findings)
    findings.extend(coverage)
    result = build_compliance_result("MGT-7/MGT-7A", findings, all_mandatory_rules_evaluated=complete)
    attach_shared_extraction(
        result,
        [document.file_path for document in context.documents if document.file_path],
        document_ids={document.file_path: document.document_id for document in context.documents if document.file_path},
    )
    result.metadata.update({
        "pipeline_phases": ["CONTEXT_VALIDATION", "APPLICABILITY", "DOCUMENT_INTAKE", "EVIDENCE_EXTRACTION", "DEADLINE", "VALIDATION", "CROSS_VALIDATION", "SIGNING", "CERTIFICATION", "MANDATORY_COMPLETENESS", "READINESS_AGGREGATION"],
        "mandatory_rules_complete": complete,
        "missing_rule_slots": missing,
        "duplicate_rule_ids": duplicates,
        "legal_review_gates": [g.gate_id.value for g in context.legal.gates if g.relevance.value in {"YES", "UNKNOWN"}],
        "late_is_not_legal_impossibility": True,
    })
    return result
