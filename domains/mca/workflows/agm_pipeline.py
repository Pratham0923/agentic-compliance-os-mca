"""Fresh AGM-specific pipeline using the shared readiness contract."""
from copy import deepcopy
from uuid import uuid4

from core.models import Finding
from core.readiness_engine import build_compliance_result
from domains.mca.compliance.agm.schema import AGMContext
from domains.mca.compliance.agm.applicability import assess_applicability, provided
from domains.mca.compliance.agm.deadlines import assess_deadlines
from domains.mca.compliance.agm.document_intake import intake_document
from domains.mca.compliance.agm.evidence_extraction import extract_evidence, merge_evidence
from domains.mca.compliance.agm.assessment import Assessment, fingerprint, SCOPE
from services.document_ai_integration import attach_shared_extraction


def prepare_assessment(context, case_review=None):
    c = deepcopy(context)
    digest = fingerprint(c)
    app = assess_applicability(c)
    intakes, evidence_sets = [], []
    for doc in c.documents.rows:
        intake = intake_document(provided(doc.file_path), doc.document_id, doc.document_type)
        intakes.append(intake)
        binding = doc.event_ids[0] if len(doc.event_ids) == 1 else ''
        if intake.pages:
            evidence_sets.append(extract_evidence(intake.pages, doc.document_id, event_id=binding))
    # Never trust context.evidence, cached findings, extracted fields or assessments.
    evidence = merge_evidence(*evidence_sets)
    return Assessment(c, app, assess_deadlines(c), intakes, evidence, uuid4().hex, digest, deepcopy(case_review))


def run_agm_pipeline(context, case_review=None):
    from domains.mca.compliance.agm.validators import validate_agm
    from domains.mca.compliance.agm.document_validators import validate_documents
    from domains.mca.compliance.agm.cross_validators import validate_cross_documents
    from domains.mca.compliance.agm.mandatory import evaluate_mandatory_completeness
    if not isinstance(context, AGMContext):
        finding = Finding('AGM-CONTEXT', 'AGM', 'AGM-CONTEXT', 'INTERNAL_CONTROL', 'REVIEW', 'REVIEW',
                          'Typed context required', 'A typed AGMContext is required.')
        return build_compliance_result('AGM', [finding], False)
    a = prepare_assessment(context, case_review)
    findings = validate_agm(a) + validate_documents(a) + validate_cross_documents(a)
    complete, coverage = evaluate_mandatory_completeness(a, findings)
    findings.extend(coverage)
    result = build_compliance_result('AGM', findings, complete)
    attach_shared_extraction(
        result,
        [provided(document.file_path) for document in a.context.documents.rows],
        document_ids={provided(document.file_path): document.document_id for document in a.context.documents.rows},
    )
    action = ('NO_AGM_ACTION' if a.applicability.status == 'NOT_REQUIRED' else
              {'READY_FOR_FILING': 'MEETING_COMPLIANT', 'NOT_READY_FOR_FILING': 'MEETING_NOT_COMPLIANT',
               'REVIEW_REQUIRED': 'REVIEW_REQUIRED'}[result.readiness])
    result.metadata.update(
        applicability=a.applicability, deadline=a.deadline, document_intakes=a.intakes,
        independent_evidence=a.evidence, evaluation_id=a.evaluation_id, input_fingerprint=a.input_fingerprint,
        mandatory_rules_complete=complete, coverage=coverage[0].evidence, legal_review_gates=a.gates(),
        readiness_scope=SCOPE, agm_action=action, filing_action=action,
        readiness_vocabulary_note='Shared filing vocabulary describes bounded AGM event compliance; no AGM form is filed.',
        post_meeting_minutes_separate=True, late_is_not_legal_impossibility=True,
        global_legal_clearance='PARTIAL',
        pipeline_phases=['CONTEXT', 'APPLICABILITY', 'INTAKE', 'EXTRACTION', 'DEADLINE',
                         'VALIDATORS', 'CROSS_VALIDATION', 'MANDATORY_COMPLETENESS', 'READINESS'])
    return result
