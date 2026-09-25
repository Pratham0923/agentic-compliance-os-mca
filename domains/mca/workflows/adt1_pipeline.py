"""Deterministic ADT-1 prototype pipeline; no shared framework or external checks."""
from copy import deepcopy
from dataclasses import asdict
from hashlib import sha256
import json
from core.readiness_engine import build_compliance_result
from core.models import Finding
from domains.mca.compliance.adt1.schema import ADT1Context, ADT1Evidence, FilingPossibility, Truth, ApplicabilityStatus
from domains.mca.compliance.adt1.applicability import assess_applicability
from domains.mca.compliance.adt1.deadlines import assess_deadline
from domains.mca.compliance.adt1.document_intake import intake_document, IntakeResult, IntakeStatus, DocumentType
from domains.mca.compliance.adt1.evidence_extraction import extract_evidence, merge_evidence
from domains.mca.compliance.adt1.assessment import Assessment, fingerprint
from domains.mca.compliance.adt1.validators import validate_adt1
from domains.mca.compliance.adt1.document_validators import validate_documents, validate_form
from domains.mca.compliance.adt1.cross_validators import validate_cross_documents
from domains.mca.compliance.adt1.mandatory import evaluate_mandatory_completeness
from services.document_ai_integration import attach_shared_extraction


def prepare_assessment(context, branch_clearance=None, time_clearance=None, case_review=None):
    """Fresh isolated evaluation; never append evidence/findings to input context."""
    c=deepcopy(context)
    before=fingerprint(c)
    app=assess_applicability(c,branch_clearance)
    intakes=[]
    evidence_sets=[]
    for d in c.documents:
        if d.file_path:
            try:
                expected=DocumentType(d.document_type)
                if expected==DocumentType.UNKNOWN:
                    expected=None
            except ValueError:
                expected=None
            intake=intake_document(d.file_path,d.document_id,expected)
        else:
            intake=IntakeResult(d.document_id,None,IntakeStatus.FILE_NOT_FOUND)
        intakes.append(intake)
        if intake.pages:
            evidence_sets.append(extract_evidence(intake.pages,d.document_id))
    # Supplied independent observations are retained, not declared-value searched.
    # Provenance validator verifies them against freshly read pages; cached fields
    # and context applicability/deadline placeholders are never trusted.
    evidence_sets.append(c.evidence)
    merged=merge_evidence(*evidence_sets)
    if app.status=='NOT_REQUIRED' and any(o.field_path in {'event.appointment_type','event.decision_date'}
            for o in merged.observations):
        app.status=ApplicabilityStatus.UNRESOLVED
        app.unresolved_facts.append('Independent evidence of an appointment conflicts with declared continuation')
        app.decision_reason=app.unresolved_facts[-1]
    deadline=assess_deadline(c,branch_clearance,time_clearance)
    ordinary=(app.status=='REQUIRED' or app.unresolved_facts==["Verified members' appointing authority"])
    eval_data=[before,asdict(branch_clearance) if branch_clearance else None,
               asdict(time_clearance) if time_clearance else None,
               asdict(case_review) if case_review else None, [asdict(i) for i in intakes]]
    evaluation_id=sha256(json.dumps(eval_data,sort_keys=True,default=str).encode()).hexdigest()
    a=Assessment(c,app,deadline,intakes,merged,evaluation_id,ordinary,deepcopy(case_review),before)
    if deadline.status=='RESOLVED':
        anchor=a.compare('event.agm_resolution_date',deadline.anchor_date,roles={DocumentType.MEMBER_AGM_RESOLUTION})
        if anchor[0]!='PASS':
            deadline.status='UNRESOLVED'
            deadline.unresolved_facts.append('Independent appointing meeting evidence not consistent and strong')
            deadline.statutory_due_date=deadline.effective_due_date=None
            deadline.days_remaining=deadline.days_late=deadline.due_today=None
            deadline.late_flag=Truth.UNKNOWN
            deadline.filing_still_possible=FilingPossibility.UNKNOWN
    deadline.readiness_policy_effect=('BLOCK_VERIFIED_LATENESS' if deadline.late_flag==Truth.YES
                                      else 'NO_LATE_BLOCK' if deadline.late_flag==Truth.NO else 'REVIEW_TIMELINESS')
    return a


def run_adt1_pipeline(context, branch_clearance=None, time_clearance=None, case_review=None):
    if not isinstance(context,ADT1Context):
        f=Finding('ADT1-CONTEXT','ADT-1','ADT1-CONTEXT','INTERNAL_CONTROL','REVIEW','REVIEW',
                  'Context required','A typed ADT1Context is required; no filing action inferred.')
        return build_compliance_result('ADT-1',[f],all_mandatory_rules_evaluated=False)
    a=prepare_assessment(context,branch_clearance,time_clearance,case_review)
    findings=validate_adt1(a)+validate_documents(a)+validate_form(a)+validate_cross_documents(a)
    complete,coverage=evaluate_mandatory_completeness(a,findings)
    findings.extend(coverage)
    result=build_compliance_result('ADT-1',findings,all_mandatory_rules_evaluated=complete)
    attach_shared_extraction(
        result,
        [document.file_path for document in a.context.documents if document.file_path],
        document_ids={document.file_path: document.document_id for document in a.context.documents if document.file_path},
    )
    result.metadata.update({
        'pipeline_phases':['CONTEXT','APPLICABILITY','INTAKE','EXTRACTION','DEADLINE',
                           'VALIDATORS','CROSS_VALIDATION','MANDATORY_COMPLETENESS','READINESS'],
        'evaluation_id':a.evaluation_id,'input_fingerprint':a.input_fingerprint,
        'applicability':a.applicability,'deadline':a.deadline,
        'filing_action':'NONE' if a.applicability.status=='NOT_REQUIRED' else
                        'REVIEW_EVENT' if a.applicability.status=='UNRESOLVED' else 'PREPARE_ADT1',
        'readiness_scope':'ORDINARY_PRESCRIBED_FORM_PROTOTYPE',
        'mandatory_rules_complete':complete,'coverage':coverage[0].evidence,
        'legal_review_gates':a.gate_findings(),'late_is_not_legal_impossibility':True,
        'filing_still_possible':a.deadline.filing_still_possible,
        'external_eligibility_verified':False,'live_mca_mechanics_verified':False,
        'independent_evidence':a.evidence,'document_intakes':a.intakes,
    })
    return result
