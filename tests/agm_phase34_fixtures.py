"""Synthetic Phase 3 facts and independently authored Phase 4 PDF text."""
from datetime import date
from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from domains.mca.compliance.agm.schema import (
    AGMContext, CompanyClass, DataState, EvidenceRef, Fact, MeetingKind, MeetingMode,
    MeetingState, Truth,
)


def fact(value):
    return Fact(DataState.PROVIDED, value)


def ordinary(public=False, first=False):
    c = AGMContext(context_id='agm-synthetic', evaluation_date=date(2026, 9, 8),
                   legal_regime_date=date(2026, 9, 8))
    company = c.declared.company
    company.cin = fact('U62000KA2020PTC000001')
    company.company_class = CompanyClass.PUBLIC if public else CompanyClass.PRIVATE
    company.private, company.public = (Truth.NO, Truth.YES) if public else (Truth.YES, Truth.NO)
    company.incorporated_in_india = Truth.YES
    for name in ('opc', 'deemed_public', 'government_company', 'section8', 'producer_company',
                 'nidhi', 'ifsc', 'special_act', 'exemption_claimed', 'listed', 'equity_listed'):
        setattr(company, name, Truth.NO)
    company.other_special_regime = Fact(DataState.NOT_APPLICABLE)
    company.incorporation_date = fact(date(2025, 4, 1) if first else date(2020, 4, 1))
    fy = c.declared.financial_year
    fy.start, fy.end = fact(date(2025, 4, 1)), fact(date(2026, 3, 31))
    fy.first_financial_year = Truth.YES if first else Truth.NO
    req = c.declared.requirement
    req.first_agm = Truth.YES if first else Truth.NO
    req.historical_relief_claimed = Truth.NO
    req.prior_agm_date = Fact(DataState.NOT_APPLICABLE) if first else fact(date(2025, 9, 30))
    req.extension.applied = req.extension.granted = Truth.NO
    e = c.declared.meeting.event
    e.event_id = 'agm-2026'
    e.kind = MeetingKind.FIRST_AGM if first else MeetingKind.SUBSEQUENT_AGM
    e.mode, e.state, e.adjourned = MeetingMode.PHYSICAL, MeetingState.PLANNED, Truth.NO
    e.scheduled_date = fact(date(2026, 9, 25))
    return c


def granted_extension():
    c = ordinary()
    ext = c.declared.requirement.extension
    ext.applied = ext.granted = Truth.YES
    order = ext.order
    order.reference, order.authority = fact('ROC/AGM/42'), fact('Registrar of Companies')
    order.company_cin = fact('U62000KA2020PTC000001')
    order.financial_year_end = fact(date(2026, 3, 31))
    order.scope = fact('AGM for financial year ending 31 March 2026')
    order.issued_date, order.period_end = fact(date(2026, 9, 1)), fact(date(2026, 11, 30))
    order.period_months = fact(2)
    order.evidence_refs = [EvidenceRef('order-1', 'agm-2026', 1)]
    return c


COMPANY = 'Company name: Independent Example Private Limited\nCIN: U62000KA2020PTC000001\n'
TEXTS = {
    'AGM_NOTICE': 'Notice of the annual general meeting\n' + COMPANY +
        'Financial year: 2025-2026\nAGM date: 2026-09-25\nMeeting time: 10:30 AM\n'
        'Venue: 12 Lake Road, Bengaluru\nRegistered office city: Bengaluru\n'
        'Notice date: 2026-09-01\nNotice period: 21 clear days\n'
        'Recipients: members, directors, auditor\nSpecial business\n'
        'Explanatory statement pursuant to section 102\nResolution type: special\n'
        'Resolution text: RESOLVED THAT the proposal be approved.\n',
    'AGM_MINUTES': 'AGM minutes\n' + COMPANY +
        'Meeting date: 2026-09-25\nMinutes date: 2026-09-28\n'
        'Signing date: 2026-10-01\nSigned by: Independent Chair\n'
        'Quorum: present throughout\nDirectors present: Director A, Director B\n'
        'Auditor present: yes\nKMP present: Secretary C\nSecretarial auditor present: no\n'
        'The meeting was adjourned to 2 October 2026.\n',
    'ATTENDANCE_REGISTER': 'AGM attendance register\n' + COMPANY +
        'Members personally present: 5\nProxies: 2\nCorporate representatives: 1\n'
        'Chairman: Independent Chair\nQuorum statement: quorum was present\n',
    'SHORTER_NOTICE_CONSENT': 'Consent to shorter notice\n' + COMPANY +
        'Shorter notice: yes\nConsenting members: 95\nEligible members: 100\nConsent percentage: 95%\n',
    'EXTENSION_ORDER': 'Registrar AGM extension order\n' + COMPANY +
        'Extension granted: yes\nExtension period: two months\nExtension months: 2\n'
        'Original due date: 2026-09-30\nExtended due date: 2026-11-30\n'
        'Authority: Registrar of Companies\nOrder reference: ROC/AGM/42\nOrder date: 2026-09-01\n',
    'VOTING_SCRUTINIZER_REPORT': 'Scrutinizer report\n' + COMPANY +
        'Voting mode: e-voting\nScrutinizer report reference: SCR/2026/1\n'
        'Resolution result: passed\n',
    'NOTICE_DISPATCH_PROOF': 'AGM notice dispatch report\n' + COMPANY + 'Dispatch date: 2026-09-02\n',
    'PROXY_EVIDENCE': 'Proxy form\n' + COMPANY + 'Proxies: 2\n',
    'BOARD_NOTICE_APPROVAL': 'Board resolution approving AGM notice\n' + COMPANY +
        'Resolution text: RESOLVED THAT the AGM notice be approved.\n',
}


def write_pdf(path: Path, page_texts: list[str]):
    """Small real, selectable-text PDF fixture; no other compliance fixtures reused."""
    writer = PdfWriter()
    for text in page_texts:
        page = writer.add_blank_page(800, 900)
        font = DictionaryObject({NameObject('/Type'): NameObject('/Font'),
                                 NameObject('/Subtype'): NameObject('/Type1'),
                                 NameObject('/BaseFont'): NameObject('/Helvetica')})
        page[NameObject('/Resources')] = DictionaryObject({NameObject('/Font'):
            DictionaryObject({NameObject('/F1'): writer._add_object(font)})})
        commands = ['BT /F1 10 Tf 20 860 Td']
        for line in text.splitlines():
            escaped = line.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')
            commands.append(f'({escaped}) Tj 0 -20 Td')
        commands.append('ET')
        stream = DecodedStreamObject()
        stream.set_data('\n'.join(commands).encode('ascii'))
        page[NameObject('/Contents')] = writer._add_object(stream)
    writer.write(path)
    return path
