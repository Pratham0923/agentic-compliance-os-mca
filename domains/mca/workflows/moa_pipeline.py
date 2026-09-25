"""MOA Phase 5/6 pipeline; deliberately MOA-specific, not a generic framework."""
from copy import deepcopy
from dataclasses import dataclass, field
from uuid import uuid4
from core.models import Finding
from core.readiness_engine import build_compliance_result
from domains.mca.compliance.moa.applicability import assess_applicability
from domains.mca.compliance.moa.document_intake import intake_document
from domains.mca.compliance.moa.evidence_extraction import extract_evidence
from domains.mca.compliance.moa import validators, document_validators, cross_validators
from domains.mca.compliance.moa.mandatory import evaluate_mandatory_completeness
from services.document_ai_integration import attach_shared_extraction

@dataclass
class MOAAssessment:
    context: object
    applicability: object
    intakes: list = field(default_factory=list)
    evidence: object = None
    evaluation_id: str = field(default_factory=lambda: uuid4().hex)
    expected_slots: list = field(default_factory=list)
    def finding(self, rule_id,status,message,subject='event',**evidence):
        key=f'{rule_id}:{subject}'
        return Finding(key,'MOA',rule_id,'DERIVED_VALIDATION',status,'ERROR' if status=='FAIL' else 'REVIEW' if status=='REVIEW' else 'INFO',rule_id,message,{'evaluation_key':key,'evaluation_id':self.evaluation_id,**evidence})

def _prepare(context):
    c=deepcopy(context); app=assess_applicability(c); intakes=[]; sets=[]
    for doc in c.documents.rows:
        path=doc.file_path.value if hasattr(doc.file_path,'value') else None
        intake=intake_document(path,doc.document_id,doc.declared_type)
        intakes.append(intake)
        if intake.pages: sets.append(extract_evidence(intake.pages,doc.document_id,memorandum_id=doc.memorandum_ids[0] if doc.memorandum_ids else ''))
    from domains.mca.compliance.moa.evidence_extraction import merge_evidence
    evidence=merge_evidence(*sets)
    a=MOAAssessment(c,app,intakes,evidence)
    a.expected_slots=[('MOA-APP-001','event'),('MOA-MOD-001','event'),('MOA-CAP-002','event'),('MOA-AUT-001','event'),('MOA-NAM-001','event'),('MOA-STA-001','event'),('MOA-OBJ-001','event'),('MOA-LIA-001','event'),('MOA-SUB-001','subscription')]
    a.expected_slots.extend(('MOA-DOC-001',i.document_id) for i in c.documents.rows)
    return a

def run_moa_pipeline(context):
    if not hasattr(context,'declared'):
        return build_compliance_result('MOA',[Finding('MOA-CONTEXT','MOA','MOA-CONTEXT','INTERNAL_CONTROL','REVIEW','REVIEW','Typed context required','A typed MOAContext is required.')],False)
    a=_prepare(context)
    findings=validators.validate_moa(a)+document_validators.validate_documents(a)+cross_validators.validate_cross_documents(a)
    complete,coverage=evaluate_mandatory_completeness(a,findings)
    if not complete: findings.append(a.finding('MOA-MAN-001','REVIEW','Mandatory evaluations are incomplete or legal gates remain unresolved.',missing=coverage['missing'],duplicates=coverage['duplicates'],unresolved_gates=coverage['unresolved_gates']))
    result=build_compliance_result('MOA',findings,complete)
    attach_shared_extraction(
        result,
        [doc.file_path for doc in a.context.documents.rows],
        document_ids={getattr(doc.file_path, 'value', doc.file_path): doc.document_id for doc in a.context.documents.rows},
    )
    result.metadata.update(applicability=a.applicability,document_intakes=a.intakes,independent_evidence=a.evidence,evaluation_id=a.evaluation_id,mandatory_rules_complete=complete,coverage=coverage,pipeline_phases=['CONTEXT','APPLICABILITY','INTAKE','EXTRACTION','STRUCTURE_ALTERATION','VALIDATORS','CROSS_VALIDATION','MANDATORY_COMPLETENESS','READINESS'],readiness_scope='MOA document/compliance ready within supported scope',global_legal_clearance='PARTIAL')
    return result
