"""Synthetic case-reviewed statutory-subset examples, not live legal clearance."""
from datetime import date, time, timedelta
from pathlib import Path

from domains.mca.compliance.agm.assessment import CaseReview, GateReview, fingerprint
from domains.mca.compliance.agm.schema import (
    BusinessItem, BusinessKind, Completeness, DataState, DocumentType, EvidenceDocument,
    LegalGateID, MeetingState, OrdinaryBusiness, Resolution, ResolutionKind, Schedule,
    Truth, VotingMode, DispatchMode,
)
from tests.agm_phase34_fixtures import ordinary, granted_extension, fact, write_pdf


def synthetic_review(context):
    review = CaseReview(context_fingerprint=fingerprint(context), reviewer='Synthetic test reviewer',
                        reviewed_on=context.evaluation_date)
    for gate in LegalGateID:
        excluded = gate in (LegalGateID.SS2, LegalGateID.VIRTUAL_HYBRID)
        review.gates[gate.value] = GateReview(
            'NOT_MATERIAL' if excluded else 'CASE_CLEARED',
            'Synthetic physical statutory-subset review; not full SS-2 or live legal assurance.',
            'SYNTHETIC-REVIEW-' + gate.value, () if excluded else ('AGM-S01',))
    return review


def ready_case(directory, *, public=False, first=False, actual=date(2026, 9, 25), extension=False,
               shorter=False, special=False, replacements=None):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    c = granted_extension() if extension else ordinary(public=public, first=first)
    c.evaluation_date = actual + timedelta(days=40)
    c.legal_regime_date = c.evaluation_date
    company = c.declared.company
    company.name = fact('Independent Example Limited' if public else 'Independent Example Private Limited')
    company.member_count, company.member_count_as_of = fact(100 if shorter else 8 if public else 5), fact(actual)
    e = c.declared.meeting.event
    e.state = MeetingState.HELD
    e.actual_date = e.scheduled_date = e.conclusion_date = fact(actual)
    e.start_time, e.timezone = fact(time(10, 30)), fact('Asia/Kolkata')
    e.venue.address = fact('12 Lake Road, Bengaluru')
    e.venue.city_town_village = e.venue.registered_office_city_town_village = fact('Bengaluru')
    e.venue.country = fact('India')
    e.national_holiday = Truth.NO
    meeting = c.declared.meeting
    meeting.notice.notice_date = fact(date(2026, 9, 1))
    meeting.notice.dispatch_date, meeting.notice.service_date = fact(date(2026, 9, 2)), fact(date(2026, 9, 3))
    meeting.notice.shorter_notice = Truth.YES if shorter else Truth.NO
    meeting.notice.board_approved = Truth.YES
    meeting.notice.mode = DispatchMode.ELECTRONIC
    meeting.attendance.members_personally_present = fact(8 if public else 5)
    meeting.voting.mode = VotingMode.SHOW_OF_HANDS
    meeting.business = Schedule(rows=[BusinessItem(item_id='item-1', kind=BusinessKind.SPECIAL if special else BusinessKind.ORDINARY,
        ordinary_category=OrdinaryBusiness.NOT_APPLICABLE if special else OrdinaryBusiness.FINANCIAL_STATEMENTS_AND_REPORTS)],
        state=DataState.PROVIDED, completeness=Completeness.COMPLETE, declared_count=1)
    meeting.voting.resolutions = Schedule(rows=[Resolution(resolution_id='res-1', event_id=e.event_id,
        kind=ResolutionKind.SPECIAL if special else ResolutionKind.ORDINARY)],
        state=DataState.PROVIDED, completeness=Completeness.COMPLETE, declared_count=1)
    common = f'Company name: {company.name.value}\nCIN: U62000KA2020PTC000001\nFinancial year end: 2026-03-31\n'
    event = f'Meeting date: {actual}\nMeeting time: 10:30 AM\nVenue: 12 Lake Road, Bengaluru\nMeeting city: Bengaluru\nRegistered office city: Bengaluru\n'
    business = ('Business classification: special\nResolution type: special\nSpecial resolution intention in notice: yes\nExplanatory statement attached: yes\n' if special else
                'Business classification: ordinary\nOrdinary business category: FINANCIAL_STATEMENTS_AND_REPORTS\nResolution type: ordinary\n')
    texts = {
        'AGM_NOTICE': 'AGM notice\n' + common + event + business +
            'Notice date: 2026-09-01\nNational holiday: no\nSpecial notice required: no\n'
            + ('Shorter notice: yes\n' if shorter else 'Shorter notice: no\n'),
        'NOTICE_DISPATCH_PROOF': 'AGM notice dispatch report\n' + common +
            'Notice date: 2026-09-01\nDispatch date: 2026-09-02\nService date: '
            + (str(actual - timedelta(days=2)) if shorter else '2026-09-03') + '\n'
            'Recipients: members, directors, auditor, legal representatives, assignees\n'
            'Recipient coverage complete: yes\nDeliberate recipient omission: no\nElectronic sending records complete: yes\n',
        'AGM_MINUTES': 'AGM minutes\n' + common + event + business +
            f'Meeting conclusion date: {actual}\nMinutes date: {actual + timedelta(days=2)}\n'
            f'Minutes entered date: {actual + timedelta(days=2)}\nSigning date: {actual + timedelta(days=3)}\n'
            'Signed by: Independent Chair\nChairman: Independent Chair\nChairman selection: show of hands\n'
            'Minutes book reference: MB-01\nMinutes consecutively numbered: yes\nMinutes pages signed: yes\n'
            'Minutes permanent preservation: yes\nMinutes storage: registered office\nMinutes custody: company secretary\n'
            'Annual history complete: yes\nAuditor present: yes\nCommittee chairs required: no\n'
            'Voting mode: show of hands\nPoll demanded: no\nVotes for: 5\nVotes against: 0\nResolution result: passed\nMeeting adjourned: no\n',
        'ATTENDANCE_REGISTER': 'AGM attendance register\n' + common + event +
            f'Members personally present: {8 if public else 5}\nMember count: {company.member_count.value}\nMember count date: {actual}\n'
            'Articles quorum: 2\nAttendance coverage complete: yes\nProxies: 0\nCorporate representatives: 0\n',
        'BOARD_NOTICE_APPROVAL': 'Board resolution approving AGM notice\n' + common,
    }
    if shorter:
        texts['SHORTER_NOTICE_CONSENT'] = ('Consent to shorter notice\n' + common +
            f'Consent date: {actual - timedelta(days=1)}\nConsent written or electronic: yes\n'
            'Eligible members: 100\nConsenting members: 95\nConsent percentage: 95%\n')
    if extension:
        texts['EXTENSION_ORDER'] = ('Registrar AGM extension order\n' + common +
            'Extension granted: yes\nExtension months: 2\nOriginal due date: 2026-09-30\nExtended due date: 2026-11-30\n'
            'Order reference: ROC/AGM/42\nOrder date: 2026-09-01\nAuthority: Registrar of Companies\n')
    for role, text in texts.items():
        text = (replacements or {}).get(role, text)
        path = write_pdf(directory / (role + '.pdf'), [text])
        doc_id = 'order-1' if role == 'EXTENSION_ORDER' else role
        c.documents.rows.append(EvidenceDocument(document_id=doc_id, document_type=DocumentType(role),
            file_path=fact(str(path)), event_ids=[e.event_id], supplied=Truth.YES))
    c.documents.completeness = Completeness.COMPLETE
    return c, synthetic_review(c)


def replace_text(context, role, old, new):
    from domains.mca.compliance.agm.document_intake import intake_document
    doc = next(d for d in context.documents.rows if d.document_type == role)
    intake = intake_document(doc.file_path.value, doc.document_id)
    texts = [p['text'].replace(old, new) for p in intake.pages]
    write_pdf(Path(doc.file_path.value), texts)
    return synthetic_review(context)
