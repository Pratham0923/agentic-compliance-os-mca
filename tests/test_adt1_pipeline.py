"""ADT-1 end-to-end and adversarial freeze tests."""
from copy import deepcopy
from dataclasses import replace
from datetime import date
import pytest
from core.models import DocumentRecord, ExtractedField
from domains.mca.compliance.adt1.schema import (AppointmentType, Authority, CompanyClass, Truth,
    ADT1Evidence, EvidenceObservation, Resolution, EndCondition, LegalReviewGate, LegalGateID,
    PreviousAuditorTransition, AuditorIdentity, AuditorPerson, AuditorType)
from domains.mca.compliance.adt1.assessment import CaseReview, GateReview, fingerprint
from domains.mca.compliance.adt1.document_intake import DocumentType, identify_document
from domains.mca.compliance.adt1.evidence_extraction import extract_evidence
from domains.mca.compliance.adt1.mandatory import evaluate_mandatory_completeness, expected_slots
from domains.mca.compliance.adt1.validators import validate_adt1
from domains.mca.compliance.adt1.document_validators import validate_documents, validate_form
from domains.mca.compliance.adt1.cross_validators import validate_cross_documents
from domains.mca.workflows.adt1_pipeline import run_adt1_pipeline, prepare_assessment
from tests.adt1_pipeline_fixtures import ready_case, case_review, write_pdf, TEXTS, COMPANY
from tests.adt1_fixtures import complete


def run(args,renew=False):
    c,b,t,r=args
    return run_adt1_pipeline(c,b,t,case_review(c) if renew else r)


def nonpassing(result):
    return [(f.rule_id,f.status,f.message) for f in result.findings if f.status in {'FAIL','REVIEW'}]


def test_valid_ordinary_pdf_pipeline_ready(tmp_path):
    args=ready_case(tmp_path)
    result=run(args)
    assert result.readiness=='READY_FOR_FILING',nonpassing(result)
    assert result.metadata['mandatory_rules_complete']
    assert len({f.rule_id for f in result.findings})==34
    assert not result.metadata['external_eligibility_verified']
    assert all(g['status']=='NEEDS_LEGAL_REVIEW' for g in result.metadata['legal_review_gates'])


def test_explicit_reappointment_ready(tmp_path):
    args=ready_case(tmp_path,{k:v.replace('AGM appointment','AGM reappointment') for k,v in TEXTS.items()})
    args[0].declared.event.appointment_type=AppointmentType.AGM_REAPPOINTMENT
    assert run(args,True).readiness=='READY_FOR_FILING'


def test_no_new_appointment_routes_no_filing_action(tmp_path):
    c,b,t,r=ready_case(tmp_path)
    c.declared.event.appointment_type=AppointmentType.CONTINUATION
    c.declared.event.agm_resolution=Resolution()
    c.documents=[]
    b.no_new_appointment_verified=True
    result=run_adt1_pipeline(c,b,t,case_review(c))
    assert result.readiness=='REVIEW_REQUIRED'
    assert result.metadata['filing_action']=='NONE'
    assert result.metadata['applicability'].status=='NOT_REQUIRED'
    assert not any(f.status=='FAIL' for f in result.findings)


@pytest.mark.parametrize('role',['AUDITOR_CONSENT','ELIGIBILITY_CERTIFICATE','COMPANY_INTIMATION','MEMBER_AGM_RESOLUTION','ADT1_DRAFT'])
def test_missing_required_evidence_fails(tmp_path,role):
    result=run(ready_case(tmp_path,{role:None}))
    assert result.readiness=='NOT_READY_FOR_FILING'


def test_wrong_authority_separate_failure(tmp_path):
    args=ready_case(tmp_path,{k:v.replace('Appointing authority: members','Appointing authority: board') for k,v in TEXTS.items()})
    args[0].declared.event.appointing_authority=Authority.BOARD
    args[0].declared.event.agm_resolution.authority=Authority.BOARD
    result=run(args,True)
    assert result.metadata['applicability'].status=='UNRESOLVED'
    assert result.readiness=='NOT_READY_FOR_FILING'
    assert any(f.rule_id=='ADT1-AUTH-001' and f.status=='FAIL' for f in result.findings)


@pytest.mark.parametrize('old,new,rule',[
    ('Synthetic Audit LLP','Different Audit LLP','ADT1-AUD-001'),
    ('FRN: 000001N','FRN: 888888N','ADT1-AUD-002'),
    ('Synthetic Signing Partner','Different Partner','ADT1-AUD-003'),
    ('Membership number: 000001','Membership number: 999999','ADT1-AUD-003'),
    ('Person PAN: ABCDE0001F','Person PAN: ABCDE9999F','ADT1-AUD-004'),
    ('CIN: U62000KA2020PTC000001','CIN: U62000KA2020PTC999999','ADT1-XDOC-001'),
    ('Appointment category: AGM appointment','Appointment category: AGM reappointment','ADT1-FORM-002'),
])
def test_reliable_mismatches_fail(tmp_path,old,new,rule):
    args=ready_case(tmp_path,{k:v.replace(old,new) for k,v in TEXTS.items()})
    result=run(args)
    assert result.readiness=='NOT_READY_FOR_FILING'
    assert any(f.rule_id==rule and f.status=='FAIL' for f in result.findings),nonpassing(result)


@pytest.mark.parametrize('field,label,value',[('auditor.firm_name','Firm name','Different LLP'),
    ('auditor.frn','FRN','888888N'),('event.decision_date','Appointment date','2026-09-02')])
def test_equal_confidence_document_conflicts_review(tmp_path,field,label,value):
    changed=TEXTS['AUDITOR_CONSENT']+f'{label}: {value}\n'
    result=run(ready_case(tmp_path,{'AUDITOR_CONSENT':changed}))
    assert result.readiness=='REVIEW_REQUIRED',nonpassing(result)
    assert result.metadata['independent_evidence'].conflicts


def test_low_confidence_contradiction_not_hard_mismatch(tmp_path):
    args=ready_case(tmp_path)
    c=args[0]
    path=c.documents[1].file_path
    write_pdf(path,TEXTS['AUDITOR_CONSENT']+'Comment: Maybe Different LLP\n')
    c.evidence.observations.append(EvidenceObservation('AUDITOR_CONSENT','auditor.firm_name',
        ExtractedField('auditor.firm_name','Different LLP','AUDITOR_CONSENT',.3,1,
                       'Comment: Maybe Different LLP','independent manual observation',['Different LLP'])))
    result=run(args,True)
    assert result.readiness=='REVIEW_REQUIRED',nonpassing(result)
    assert not any(f.rule_id.startswith('ADT1-AUD') and f.status=='FAIL' for f in result.findings)


def test_late_remains_legally_fileable_with_policy_failure(tmp_path):
    args=ready_case(tmp_path)
    args[0].evaluation_date=date(2026,9,17)
    result=run(args,True)
    assert result.readiness=='NOT_READY_FOR_FILING'
    assert result.metadata['filing_still_possible']=='POSSIBLE'
    policy=next(f for f in result.findings if f.rule_id=='ADT1-DEAD-003')
    assert policy.status=='FAIL' and policy.evidence['internal_policy']
    assert 'legally possible' in policy.message


@pytest.mark.parametrize('evaluation',[date(2026,9,15),date(2026,9,16)])
def test_timely_and_due_today_ready(tmp_path,evaluation):
    args=ready_case(tmp_path); args[0].evaluation_date=evaluation
    result=run(args,True)
    assert result.readiness=='READY_FOR_FILING',nonpassing(result)
    assert result.metadata['deadline'].due_today==(evaluation.day==16)


@pytest.mark.parametrize('kind',[AppointmentType.FIRST_AUDITOR,AppointmentType.CASUAL_VACANCY,
    AppointmentType.CAG_APPOINTMENT,AppointmentType.OPC_MEMBER_APPOINTMENT,
    AppointmentType.REMOVAL_REPLACEMENT,AppointmentType.TRIBUNAL,AppointmentType.CENTRAL_GOVERNMENT,
    AppointmentType.RESIGNATION_REPLACEMENT,AppointmentType.UNKNOWN])
def test_exceptional_branches_always_review_even_with_case_review(tmp_path,kind):
    args=ready_case(tmp_path)
    args[0].declared.event.appointment_type=kind
    result=run(args,True)
    assert result.readiness=='REVIEW_REQUIRED',nonpassing(result)
    assert result.metadata['deadline'].statutory_due_date is None


@pytest.mark.parametrize('government,opc',[(True,False),(False,True)])
def test_exceptional_company_cannot_hide_behind_ordinary_category(tmp_path,government,opc):
    args=ready_case(tmp_path)
    if government: args[0].declared.government.government_company=Truth.YES
    if opc: args[0].declared.classification.company_class=CompanyClass.OPC
    assert run(args,True).readiness=='REVIEW_REQUIRED'


def test_ocr_required_evidence_review(tmp_path):
    args=ready_case(tmp_path)
    from pypdf import PdfWriter
    writer=PdfWriter(); writer.add_blank_page(100,100); writer.write(args[0].documents[1].file_path)
    assert run(args,True).readiness=='REVIEW_REQUIRED'


@pytest.mark.parametrize('role,text,status',[
    ('ADT1_DRAFT','Form AOC-4\n'+COMPANY,'NOT_READY_FOR_FILING'),
    ('AUDITOR_CONSENT','Board resolution\n'+COMPANY,'NOT_READY_FOR_FILING'),
    ('AUDITOR_CONSENT','Random readable letter\n'+COMPANY,'REVIEW_REQUIRED'),
    ('ADT1_DRAFT',TEXTS['ADT1_DRAFT'].replace('GSR359E-2025','unknown-v3'),'REVIEW_REQUIRED'),
    ('ELIGIBILITY_CERTIFICATE','Eligibility certificate\n'+COMPANY,'REVIEW_REQUIRED'),
])
def test_wrong_unknown_vague_or_unsupported_documents(tmp_path,role,text,status):
    assert run(ready_case(tmp_path,{role:text})).readiness==status


def test_malformed_required_pdf_fails(tmp_path):
    args=ready_case(tmp_path)
    open(args[0].documents[1].file_path,'wb').write(b'%PDF-1.4\n corrupt')
    result=run(args,True)
    assert result.readiness=='NOT_READY_FOR_FILING'
    assert any(i.status=='PDF_READ_ERROR' for i in result.metadata['document_intakes'])


@pytest.mark.parametrize('new,status',[('no','NOT_READY_FOR_FILING'),('maybe','REVIEW_REQUIRED')])
def test_written_consent_content(tmp_path,new,status):
    args=ready_case(tmp_path,{'AUDITOR_CONSENT':TEXTS['AUDITOR_CONSENT'].replace('Written consent: yes','Written consent: '+new)})
    assert run(args).readiness==status


@pytest.mark.parametrize('new,status',[('2026-09-02','NOT_READY_FOR_FILING'),('2026-09-01','REVIEW_REQUIRED'),('03/04/2026','REVIEW_REQUIRED')])
def test_consent_chronology(tmp_path,new,status):
    text=TEXTS['AUDITOR_CONSENT'].replace('2026-08-15',new).replace('2026-08-16',new)
    assert run(ready_case(tmp_path,{'AUDITOR_CONSENT':text})).readiness==status


def findings_for(a):
    return validate_adt1(a)+validate_documents(a)+validate_form(a)+validate_cross_documents(a)


@pytest.mark.parametrize('problem',['missing','duplicate','stale','wrong_key','wrong_rule','bad_status','wrong_severity'])
def test_mandatory_coverage_detects_invalid_evaluations(tmp_path,problem):
    a=prepare_assessment(*ready_case(tmp_path))
    findings=findings_for(a)
    if problem=='missing': findings.pop(0)
    if problem=='duplicate': findings.append(deepcopy(findings[0]))
    if problem=='stale': findings[0].evidence['evaluation_id']='old'
    if problem=='wrong_key': findings[0].evidence['evaluation_key']='ADT1-APP-001:other'
    if problem=='wrong_rule': findings[0].rule_id='ADT1-BOGUS'
    if problem=='bad_status': findings[0].status='READY'
    if problem=='wrong_severity': findings[0].status='FAIL'; findings[0].severity='INFO'
    complete,coverage=evaluate_mandatory_completeness(a,findings)
    assert not complete and coverage[0].status=='REVIEW'


def test_pipeline_missing_slot_and_duplicate_cannot_be_ready(tmp_path,monkeypatch):
    import domains.mca.workflows.adt1_pipeline as pipeline
    original=pipeline.validate_adt1
    args=ready_case(tmp_path)
    monkeypatch.setattr(pipeline,'validate_adt1',lambda a:original(a)[1:])
    assert run(args).readiness=='REVIEW_REQUIRED'
    monkeypatch.setattr(pipeline,'validate_adt1',lambda a:original(a)+original(a)[:1])
    assert run(args).readiness=='REVIEW_REQUIRED'


def test_rule_ids_can_repeat_for_distinct_documents(tmp_path):
    a=prepare_assessment(*ready_case(tmp_path))
    findings=findings_for(a)
    structure=[f for f in findings if f.rule_id=='ADT1-STRUCT-001']
    assert len(structure)==6 and len({f.evidence['evaluation_key'] for f in structure})==6
    assert evaluate_mandatory_completeness(a,findings)[0]


def test_multiple_failures_precede_reviews(tmp_path):
    args=ready_case(tmp_path,{'AUDITOR_CONSENT':None,'ELIGIBILITY_CERTIFICATE':None})
    args[0].evaluation_date=date(2026,9,17)
    result=run(args,True)
    assert result.readiness=='NOT_READY_FOR_FILING'
    assert sum(f.status=='FAIL' for f in result.findings)>=3


def test_duplicate_evidence_and_documents_review(tmp_path):
    args=ready_case(tmp_path)
    args[0].documents.append(deepcopy(args[0].documents[1]))
    result=run(args,True)
    assert result.readiness=='REVIEW_REQUIRED',nonpassing(result)


def test_frn_never_filled_by_membership(tmp_path):
    replacements={k:'\n'.join(line for line in v.splitlines() if not line.startswith('FRN:')) for k,v in TEXTS.items()}
    result=run(ready_case(tmp_path,replacements))
    assert result.readiness=='REVIEW_REQUIRED'
    assert not any(o.field_path=='auditor.frn' for o in result.metadata['independent_evidence'].observations)


def test_independent_extraction_and_repeated_pipeline_do_not_leak_context(tmp_path):
    args=ready_case(tmp_path)
    original=deepcopy(args[0])
    one=run(args); two=run(args)
    assert one==two and args[0]==original
    args[0].declared.company.name='Changed company'
    args[0].declared.event.auditors.rows[0].auditor.firm.name='Changed firm'
    three=run(args)
    assert one.metadata['independent_evidence']==three.metadata['independent_evidence']
    assert three.readiness=='NOT_READY_FOR_FILING'
    assert one.metadata['evaluation_id']!=three.metadata['evaluation_id']
    assert any(not g['case_review_accepted'] for g in three.metadata['legal_review_gates'])


def test_cached_ready_placeholders_and_fields_are_ignored(tmp_path):
    args=ready_case(tmp_path,{'AUDITOR_CONSENT':None})
    args[0].documents[0].metadata['intake_status']='ACCEPTED'
    args[0].documents[0].extracted_fields['written_consent']=ExtractedField('written_consent',True,'draft')
    assert run(args,True).readiness=='NOT_READY_FOR_FILING'


@pytest.mark.parametrize('problem',['none','partial','wrong_fingerprint','material','bad_source'])
def test_open_material_or_unreviewed_legal_gate_blocks_ready(tmp_path,problem):
    c,b,t,r=ready_case(tmp_path)
    if problem=='none': r=None
    if problem=='partial': r.gates.pop('ADT-LR-08')
    if problem=='wrong_fingerprint': r.context_fingerprint='old'
    if problem=='material':
        c.legal.gates=[LegalReviewGate(g.gate_id,Truth.YES if g.gate_id==LegalGateID.CURRENT_KIT else g.relevance) for g in c.legal.gates]
        r=case_review(c)
    if problem=='bad_source': r.gates['ADT-LR-08']=GateReview('CASE_CLEARED','reason','review',('ADT-S06',))
    assert run_adt1_pipeline(c,b,t,r).readiness=='REVIEW_REQUIRED'


def test_changed_file_invalidates_case_review(tmp_path):
    args=ready_case(tmp_path)
    write_pdf(args[0].documents[0].file_path,TEXTS['ADT1_DRAFT']+'Extra note\n')
    assert run(args).readiness=='REVIEW_REQUIRED'


@pytest.mark.parametrize('issue',['unknown_end','calendar_end','bad_ordinal','calendar_wording'])
def test_agm_tenure_is_not_five_calendar_years(tmp_path,issue):
    args=ready_case(tmp_path)
    office=args[0].declared.event.auditors.rows[0].office
    if issue=='unknown_end': office.end_condition=EndCondition.UNKNOWN
    if issue=='calendar_end': office.declared_end_date=date(2031,9,1)
    if issue=='bad_ordinal': office.end_agm_ordinal=13
    if issue=='calendar_wording':
        for d in args[0].documents:
            write_pdf(d.file_path,TEXTS[d.document_type].replace('from conclusion of this AGM to conclusion of the sixth AGM','five calendar years'))
    result=run(args,True)
    assert result.readiness==('NOT_READY_FOR_FILING' if issue=='bad_ordinal' else 'REVIEW_REQUIRED')


def test_unresolved_time_gate_no_deadline(tmp_path):
    c,b,t,r=ready_case(tmp_path)
    t.holiday_and_relief_issues_resolved=False
    result=run_adt1_pipeline(c,b,t,r)
    assert result.readiness=='REVIEW_REQUIRED'
    assert result.metadata['deadline'].statutory_due_date is None


def test_conflicting_anchor_cannot_produce_verified_lateness(tmp_path):
    args=ready_case(tmp_path,{'MEMBER_AGM_RESOLUTION':TEXTS['MEMBER_AGM_RESOLUTION'].replace('AGM resolution date: 2026-09-01','AGM resolution date: 2026-09-02')})
    args[0].evaluation_date=date(2026,9,17)
    result=run(args,True)
    assert result.readiness=='REVIEW_REQUIRED',nonpassing(result)
    assert result.metadata['deadline'].statutory_due_date is None


def test_resignation_evidence_does_not_fabricate_appointment(tmp_path):
    args=ready_case(tmp_path)
    c=args[0]; c.declared.event.appointment_type=AppointmentType.UNKNOWN
    c.declared.event.agm_resolution=Resolution()
    p=tmp_path/'resignation.pdf'
    write_pdf(p,'Resignation letter\n'+COMPANY+'Previous auditor: Old Auditor\nResignation date: 2026-08-01')
    c.documents=[DocumentRecord('resignation','RESIGNATION_VACANCY',file_path=str(p))]
    result=run(args,True)
    assert result.readiness=='REVIEW_REQUIRED'
    assert result.metadata['filing_action']=='REVIEW_EVENT'
    assert result.metadata['applicability'].status=='UNRESOLVED'


def test_previous_auditor_factual_check_and_transition_review(tmp_path):
    args=ready_case(tmp_path)
    c=args[0]
    c.declared.event.previous_auditors=complete([PreviousAuditorTransition(
        previous_auditor=AuditorIdentity(category=AuditorType.INDIVIDUAL,person=AuditorPerson(name='Old Auditor')),
        cessation_date=date(2026,8,1),resignation_effective_date=date(2026,8,1),
        successor_auditor_ids=['A1'])])
    p=tmp_path/'resignation.pdf'
    write_pdf(p,'Resignation letter\n'+COMPANY+'Previous auditor: Old Auditor\nResignation date: 2026-08-01\nCessation date: 2026-08-01')
    c.documents.append(DocumentRecord('resignation','RESIGNATION_VACANCY',file_path=str(p)))
    result=run(args,True)
    assert result.readiness=='REVIEW_REQUIRED',nonpassing(result)
    assert any(f.rule_id=='ADT1-PREV-001' and f.status=='PASS' for f in result.findings)


def test_date_labels_are_not_document_headings():
    result=identify_document([{'page_number':1,'text':'Form ADT-1\nAGM resolution date: 2026-09-01\nBoard resolution date: 2026-08-01'}])
    assert result.status=='ACCEPTED' and result.document_type==DocumentType.ADT1_DRAFT

def test_continuation_with_appointment_evidence_cannot_hide_event(tmp_path):
    args=ready_case(tmp_path)
    args[0].declared.event.appointment_type=AppointmentType.CONTINUATION
    args[0].declared.event.agm_resolution=Resolution()
    args[1].no_new_appointment_verified=True
    result=run(args,True)
    assert result.readiness=='REVIEW_REQUIRED'
    assert result.metadata['filing_action']=='REVIEW_EVENT'


@pytest.mark.parametrize('issue',['count','joint_flag','empty_auditors','missing_id','incomplete','unknown_orders','listed_rotation'])
def test_incomplete_or_unbounded_subject_scope_prevents_ready(tmp_path,issue):
    args=ready_case(tmp_path)
    e=args[0].declared.event
    if issue=='count': e.number_of_auditors.value=2
    if issue=='joint_flag': e.joint_auditors=Truth.YES
    if issue=='empty_auditors': e.auditors.rows=[]
    if issue=='missing_id': e.auditors.rows[0].auditor.auditor_id=None
    if issue=='incomplete': e.auditors.completeness='UNKNOWN'
    if issue=='unknown_orders': e.orders.state='UNKNOWN'
    if issue=='listed_rotation': args[0].declared.classification.listed=Truth.YES
    assert run(args,True).readiness=='REVIEW_REQUIRED'


def test_mandatory_not_applicable_cannot_bypass_core_check(tmp_path):
    a=prepare_assessment(*ready_case(tmp_path))
    findings=findings_for(a)
    finding=next(f for f in findings if f.rule_id=='ADT1-CONS-001')
    finding.status='NOT_APPLICABLE'
    assert not evaluate_mandatory_completeness(a,findings)[0]


def test_same_pdf_under_different_document_identity_is_duplicate(tmp_path):
    args=ready_case(tmp_path)
    p=tmp_path/'duplicate.pdf'
    write_pdf(p,TEXTS['AUDITOR_CONSENT'])
    args[0].documents.append(DocumentRecord('copy','AUDITOR_CONSENT',file_path=str(p)))
    assert run(args,True).readiness=='REVIEW_REQUIRED'


def test_untraceable_observation_cannot_create_hard_mismatch(tmp_path):
    args=ready_case(tmp_path)
    args[0].evidence.observations.append(EvidenceObservation('AUDITOR_CONSENT','auditor.firm_name',
        ExtractedField('auditor.firm_name','Bogus','AUDITOR_CONSENT',1,999,'fabricated','manual',['Bogus'])))
    assert run(args,True).readiness=='REVIEW_REQUIRED'


@pytest.mark.parametrize('confidence',[float('nan'),2,-1,'bad'])
def test_invalid_confidence_is_review_not_crash(tmp_path,confidence):
    args=ready_case(tmp_path)
    args[0].evidence.observations.append(EvidenceObservation('AUDITOR_CONSENT','auditor.firm_name',
        ExtractedField('auditor.firm_name','Synthetic Audit LLP','AUDITOR_CONSENT',confidence,1,
                       'Firm name: Synthetic Audit LLP','manual',['Synthetic Audit LLP'])))
    assert run(args,True).readiness=='REVIEW_REQUIRED'


def test_live_kit_material_gate_cannot_be_cleared_with_retained_static_form(tmp_path):
    c,b,t,r=ready_case(tmp_path)
    c.legal.gates=[LegalReviewGate(g.gate_id,Truth.YES if g.gate_id==LegalGateID.CURRENT_KIT else g.relevance) for g in c.legal.gates]
    r=case_review(c)
    r.gates['ADT-LR-06']=GateReview('CASE_CLEARED','attempt live clearance','review',('ADT-S04',))
    assert run_adt1_pipeline(c,b,t,r).readiness=='REVIEW_REQUIRED'


def test_individual_auditor_has_no_firm_requirement(tmp_path):
    replacements={}
    for key,text in TEXTS.items():
        text=text.replace('Auditor type: firm','Auditor type: individual')
        replacements[key]='\n'.join(line for line in text.splitlines()
            if not line.startswith(('FRN:','Firm name:','Firm PAN:','Signing person:')))
    args=ready_case(tmp_path,replacements)
    args[0].declared.event.auditors.rows[0].auditor.category=AuditorType.INDIVIDUAL
    result=run(args,True)
    assert result.readiness=='READY_FOR_FILING',nonpassing(result)
    assert any(f.rule_id=='ADT1-AUD-002' and f.status=='NOT_APPLICABLE' for f in result.findings)


def test_transition_chronology_detects_impossible_declared_vacancy(tmp_path):
    args=ready_case(tmp_path)
    p=PreviousAuditorTransition(previous_auditor=AuditorIdentity(category=AuditorType.INDIVIDUAL,
        person=AuditorPerson(name='Old Auditor')),cessation_date=date(2026,8,10),vacancy_date=date(2026,8,1))
    args[0].declared.event.previous_auditors=complete([p])
    result=run(args,True)
    assert result.readiness=='NOT_READY_FOR_FILING'
    assert any(f.rule_id=='ADT1-PREV-001' and f.status=='FAIL' for f in result.findings)

def test_unidentified_consent_recipient_does_not_borrow_identity_from_draft(tmp_path):
    text='\n'.join(line for line in TEXTS['AUDITOR_CONSENT'].splitlines() if not line.startswith('Firm name:'))
    assert run(ready_case(tmp_path,{'AUDITOR_CONSENT':text})).readiness=='REVIEW_REQUIRED'

def test_combined_consent_certificate_candidates_review_instead_of_missing_attachment_failure(tmp_path):
    text=TEXTS['AUDITOR_CONSENT']+'Eligibility certificate\nSection 141: eligible and not disqualified\n'
    result=run(ready_case(tmp_path,{'AUDITOR_CONSENT':text,'ELIGIBILITY_CERTIFICATE':None}))
    assert result.readiness=='REVIEW_REQUIRED',nonpassing(result)

def test_prepared_assessment_mutation_invalidates_old_findings(tmp_path):
    a=prepare_assessment(*ready_case(tmp_path))
    findings=findings_for(a)
    a.context.declared.company.name='Different context after evaluation'
    complete,coverage=evaluate_mandatory_completeness(a,findings)
    assert not complete and coverage[0].evidence['input_issues']

def test_blank_frn_label_cannot_capture_next_membership_line(tmp_path):
    replacements={k:v.replace('FRN: 000001N','FRN:   ') for k,v in TEXTS.items()}
    result=run(ready_case(tmp_path,replacements))
    assert result.readiness=='REVIEW_REQUIRED'
    assert not any(o.field_path=='auditor.frn' for o in result.metadata['independent_evidence'].observations)
    assert any(o.field_path=='auditor.membership_number' for o in result.metadata['independent_evidence'].observations)
