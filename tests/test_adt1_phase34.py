from datetime import date, timedelta
from copy import deepcopy
import pytest
from pypdf import PdfWriter
from tests.adt1_fixtures import ordinary_agm_appointment
from domains.mca.compliance.adt1.applicability import OrdinaryBranchClearance, assess_applicability, classify_authority
from domains.mca.compliance.adt1.deadlines import TimeComputationClearance, assess_deadline
from domains.mca.compliance.adt1.schema import AppointmentType, Authority, Truth, Resolution, CompanyClass
from domains.mca.compliance.adt1.document_intake import identify_document, intake_document, DocumentType
from domains.mca.compliance.adt1.evidence_extraction import extract_evidence, merge_evidence


def cleared():
    c = ordinary_agm_appointment()
    c.declared.classification.special_regime_claimed = Truth.NO
    c.declared.classification.exemption_claimed = Truth.NO
    c.declared.event.meetings.disputed_or_order_directed = Truth.NO
    b = OrdinaryBranchClearance('synthetic case review', ['ADT-S01', 'ADT-S02'], c.legal_regime_date, True)
    t = TimeComputationClearance('synthetic time review', ['ADT-S01'], 'AGM-7', True, True)
    return c, b, t


@pytest.mark.parametrize('kind,status', [(AppointmentType.AGM_APPOINTMENT, 'REQUIRED'),
    (AppointmentType.AGM_REAPPOINTMENT, 'REQUIRED'),
    *[(kind, 'UNRESOLVED') for kind in AppointmentType if kind not in
      {AppointmentType.AGM_APPOINTMENT, AppointmentType.AGM_REAPPOINTMENT}]])
def test_applicability_branches(kind, status):
    c, b, _ = cleared()
    c.declared.event.appointment_type = kind
    assert assess_applicability(c, b).status == status


def test_continuation_requires_explicit_nonconflicting_facts():
    c, b, _ = cleared()
    c.declared.event.appointment_type = AppointmentType.CONTINUATION
    c.declared.event.agm_resolution = Resolution()
    b.no_new_appointment_verified = True
    assert assess_applicability(c, b).status == 'NOT_REQUIRED'
    c.declared.event.meetings.disputed_or_order_directed = Truth.YES
    assert assess_applicability(c, b).status == 'UNRESOLVED'


@pytest.mark.parametrize('authority', [Authority.BOARD, Authority.UNKNOWN, Authority.CAG, Authority.SOLE_MEMBER])
def test_wrong_authority_never_not_required(authority):
    c, b, _ = cleared()
    c.declared.event.appointing_authority = authority
    c.declared.event.agm_resolution.authority = authority
    assert assess_applicability(c, b).status == 'UNRESOLVED'


def test_dates_do_not_classify_authority_or_clear_regime():
    c, b, _ = cleared()
    assert assess_applicability(c).status == 'UNRESOLVED'
    c.declared.event.agm_resolution = Resolution()
    c.declared.event.appointing_authority = Authority.UNKNOWN
    assert classify_authority(c.declared.event) == Authority.UNKNOWN
    assert assess_applicability(c, b).status == 'UNRESOLVED'


@pytest.mark.parametrize('field', ['opc', 'government', 'exemption', 'order'])
def test_exceptional_facts_gate_ordinary_category(field):
    c, b, t = cleared()
    if field == 'opc': c.declared.classification.company_class = CompanyClass.OPC
    if field == 'government': c.declared.government.government_company = Truth.YES
    if field == 'exemption': c.declared.classification.exemption_claimed = Truth.YES
    if field == 'order': c.declared.event.meetings.disputed_or_order_directed = Truth.YES
    assert assess_applicability(c, b).status == 'UNRESOLVED'
    assert assess_deadline(c, b, t).statutory_due_date is None


@pytest.mark.parametrize('anchor', [date(2026,9,1), date(2026,1,25), date(2026,12,25), date(2028,2,20)])
@pytest.mark.parametrize('offset', [-1, 0, 1])
def test_deadline_boundaries(anchor, offset):
    c, b, t = cleared()
    c.declared.event.agm_resolution.date = anchor
    c.declared.event.meetings.agm_date = anchor
    c.evaluation_date = anchor + timedelta(days=15 + offset)
    r = assess_deadline(c, b, t)
    assert r.statutory_due_date == anchor + timedelta(days=15)
    assert r.due_today == (offset == 0)
    assert r.days_remaining == max(-offset, 0)
    assert r.days_late == max(offset, 0)
    assert r.late_flag == (Truth.YES if offset > 0 else Truth.NO)
    assert r.filing_still_possible == 'POSSIBLE'
    assert r.readiness_policy_effect == 'NOT_EVALUATED'


@pytest.mark.parametrize('issue', ['no_time_review', 'holiday', 'anchor', 'conflict', 'adjourned'])
def test_unresolved_deadline(issue):
    c, b, t = cleared()
    if issue == 'no_time_review': t = None
    if issue == 'holiday': t.holiday_and_relief_issues_resolved = False
    if issue == 'anchor': c.declared.event.agm_resolution.date = None
    if issue == 'conflict': c.declared.event.meetings.agm_date = date(2026,9,2)
    if issue == 'adjourned': c.declared.event.meetings.adjourned_agm_date = date(2026,9,3)
    r = assess_deadline(c,b,t)
    assert r.status == 'UNRESOLVED'
    assert r.effective_due_date is None and r.days_late is None


def pages(text):
    return [{'page_number': 1, 'text': text}]


@pytest.mark.parametrize('heading,kind', [
    ('Form ADT-1', DocumentType.ADT1_DRAFT), ('Auditor consent', DocumentType.AUDITOR_CONSENT),
    ('Company intimation', DocumentType.COMPANY_INTIMATION), ('Appointment letter', DocumentType.COMPANY_INTIMATION),
    ('Eligibility certificate', DocumentType.ELIGIBILITY_CERTIFICATE),
    ('AGM resolution', DocumentType.MEMBER_AGM_RESOLUTION), ('Members minutes', DocumentType.MEMBER_AGM_RESOLUTION),
    ('Board resolution', DocumentType.BOARD_RESOLUTION), ('Resignation letter', DocumentType.RESIGNATION_VACANCY),
    ('CAG order', DocumentType.GOVERNMENT_ORDER), ('Tribunal order', DocumentType.GOVERNMENT_ORDER)])
def test_document_types(heading,kind):
    r = identify_document(pages(heading))
    assert r.status == 'ACCEPTED' and r.document_type == kind


@pytest.mark.parametrize('text,status', [('Form ADT-1\nForm AOC-4','IDENTITY_REVIEW_REQUIRED'),
    ('Form AOC-4','DOCUMENT_TYPE_MISMATCH'), ('unclassified letter','IDENTITY_REVIEW_REQUIRED'),
    ('','OCR_REQUIRED'), ('Auditor consent\nEligibility certificate','IDENTITY_REVIEW_REQUIRED')])
def test_ambiguous_unknown_and_ocr(text,status):
    assert identify_document(pages(text)).status == status


def test_intake_files(tmp_path):
    assert intake_document(tmp_path/'absent.pdf','D').status == 'FILE_NOT_FOUND'
    p = tmp_path/'text.txt'; p.write_text('hello')
    assert intake_document(p,'D').status == 'INVALID_FILE_TYPE'
    p = tmp_path/'bad.pdf'; p.write_text('bad')
    assert intake_document(p,'D').status == 'PDF_READ_ERROR'
    p = tmp_path/'blank.pdf'
    writer = PdfWriter(); writer.add_blank_page(100,100); writer.write(p)
    assert intake_document(p,'D').status == 'OCR_REQUIRED'
    assert identify_document(pages('Board resolution'), expected_type=DocumentType.ADT1_DRAFT).status == 'DOCUMENT_TYPE_MISMATCH'


@pytest.mark.parametrize('label,path,value', [
    ('CIN','company.cin','U62000KA2020PTC000001'), ('Company name','company.name','Example Limited'),
    ('Auditor type','auditor.category','individual'), ('Auditor type','auditor.category','firm'),
    ('Auditor name','auditor.name','Jane Doe'), ('Firm name','auditor.firm_name','Example LLP'),
    ('FRN','auditor.frn','123456N'), ('Membership number','auditor.membership_number','012345'),
    ('Appointment category','event.appointment_type','AGM reappointment'),
    ('Appointment date','event.decision_date','2026-09-01'),
    ('AGM resolution date','event.agm_resolution_date','2026-09-02'),
    ('Board resolution date','event.board_resolution_date','2026-08-20'),
    ('Consent date','consent.date','2026-08-01'),
    ('Section 141','eligibility.section_141_assertion','not disqualified'),
    ('Previous auditor','previous_auditor.name','Old Audit LLP'),
    ('Resignation date','previous_auditor.resignation_date','2026-07-01'),
    ('Auditor PAN','auditor.pan','ABCDE1234F'), ('Joint auditors','event.joint_auditors','Yes'),
    ('Registered office','company.registered_office','1 Example Road')])
def test_independent_fields(label,path,value):
    evidence = extract_evidence(pages(f'{label}: {value}'),'D')
    o = evidence.observations[0]
    assert o.field_path == path and str(o.extracted.value) == value
    assert o.extracted.raw_text == f'{label}: {value}'
    assert o.extracted.candidate_values and o.extracted.source_document == 'D'


def test_multipage_and_indicators():
    e = extract_evidence([{'page_number':1,'text':'Form ADT-1\nAuditor consent'},
                         {'page_number':2,'text':'Eligibility certificate\nConsent date: 2026-08-01'}], 'D')
    assert {o.extracted.page_number for o in e.observations} == {1,2}
    assert {'form.identity','consent.present','eligibility.certificate_indicator'} <= {o.field_path for o in e.observations}


@pytest.mark.parametrize('label,a,b', [('Auditor name','Alpha LLP','Beta LLP'),
    ('Appointment date','2026-09-01','2026-09-02')])
@pytest.mark.parametrize('weaker', [True,False])
def test_conflicts_and_strength(label,a,b,weaker):
    one = extract_evidence(pages(f'{label}: {a}'),'A')
    two = extract_evidence(pages(f'{label}: {b}'),'B')
    if weaker: two.observations[0].extracted.confidence = .2
    before = deepcopy(one)
    merged = merge_evidence(one,two)
    assert next(iter(merged.selected.values())).document_id == 'A'
    assert len(merged.conflicts) == 1 and len(merged.observations) == 2
    assert merged.conflicts[0].future_outcome_if_material == 'REVIEW'
    assert one == before
    if weaker:
        assert next(iter(merge_evidence(two,one).selected.values())).document_id == 'A'


def test_ambiguous_date_is_low_confidence_with_candidates():
    o = extract_evidence(pages('Appointment date: 03/04/2026'),'D').observations[0]
    assert o.extracted.confidence < .5 and len(o.extracted.candidate_values) == 2


def test_joint_auditor_subjects_do_not_conflict():
    a = extract_evidence(pages('Auditor name: Alpha'),'D',auditor_id='A')
    b = extract_evidence(pages('Auditor name: Beta'),'D',auditor_id='B')
    assert not merge_evidence(a,b).conflicts

def test_real_machine_readable_pdf_intake_and_extraction(tmp_path):
    from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
    writer = PdfWriter()
    page = writer.add_blank_page(600, 800)
    font = DictionaryObject({NameObject('/Type'): NameObject('/Font'),
                             NameObject('/Subtype'): NameObject('/Type1'),
                             NameObject('/BaseFont'): NameObject('/Helvetica')})
    page[NameObject('/Resources')] = DictionaryObject({NameObject('/Font'):
        DictionaryObject({NameObject('/F1'): writer._add_object(font)})})
    stream = DecodedStreamObject()
    stream.set_data(b'BT /F1 12 Tf 40 750 Td (Form ADT-1) Tj 0 -20 Td (Company name: Example Limited) Tj ET')
    page[NameObject('/Contents')] = writer._add_object(stream)
    path = tmp_path/'draft.pdf'
    writer.write(path)
    result = intake_document(path,'draft',DocumentType.ADT1_DRAFT)
    assert result.status == 'ACCEPTED'
    evidence = extract_evidence(result.pages,result.document_id)
    assert any(o.field_path == 'company.name' and o.extracted.value == 'Example Limited'
               for o in evidence.observations)


def test_partial_blank_pdf_requires_review_even_with_known_heading():
    result = identify_document(pages('Form ADT-1') + [{'page_number':2,'text':''}])
    assert result.status == 'OCR_REQUIRED'
    assert len(result.pages) == 2
