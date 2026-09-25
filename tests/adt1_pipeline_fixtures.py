"""Synthetic independently authored PDFs; not legal clearance or live MCA evidence."""
from datetime import date
from pathlib import Path
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
from core.models import DocumentRecord
from tests.adt1_fixtures import ordinary_agm_appointment, complete
from domains.mca.compliance.adt1.schema import Truth, DataState, Fact
from domains.mca.compliance.adt1.applicability import OrdinaryBranchClearance
from domains.mca.compliance.adt1.deadlines import TimeComputationClearance
from domains.mca.compliance.adt1.assessment import CaseReview, GateReview, fingerprint

COMPANY='Company name: Synthetic Example Private Limited\nCIN: U62000KA2020PTC000001\n'
AUDITOR=('Auditor type: firm\nFirm name: Synthetic Audit LLP\nFRN: 000001N\n'
         'Auditor name: Synthetic Signing Partner\nSigning person: Synthetic Signing Partner\n'
         'Membership number: 000001\n')
EVENT=('Appointment category: AGM appointment\nAppointing authority: members\n'
       'Appointment date: 2026-09-01\nAGM resolution date: 2026-09-01\n'
       'Appointment start date: 2026-09-01\n'
       'Tenure: from conclusion of this AGM to conclusion of the sixth AGM\n')
SIGNING=('Signing authorisation resolution number: AUTH-01\n'
         'Signing authorisation resolution date: 2026-09-03\n')
TEXTS={
 'ADT1_DRAFT':'Form ADT-1\nForm version: GSR359E-2025\n'+COMPANY+AUDITOR+EVENT+
    'Person PAN: ABCDE0001F\nFirm PAN: AAAAA0001A\n'
    'Account period start date: 2026-04-01\nAccount period end date: 2031-03-31\n'
    'Number of financial years: 5\nSignatory name: Synthetic Director\n'
    'Signatory designation: DIRECTOR\nSignatory DIN: 00000001\n'+SIGNING,
 'AUDITOR_CONSENT':'Auditor consent\n'+COMPANY+AUDITOR+
    'Written consent: yes\nConsent date: 2026-08-15\nConsent received date: 2026-08-16\n',
 'COMPANY_INTIMATION':'Company intimation\n'+COMPANY+AUDITOR+
    'Intimation sent: yes\nAppointment date: 2026-09-01\n',
 'ELIGIBILITY_CERTIFICATE':'Eligibility certificate\n'+COMPANY+AUDITOR+
    'Section 141: eligible and not disqualified\nAct and CA Act eligibility: yes\n'
    'Statutory term compliant: yes\nAppointment limits compliant: yes\n'
    'Proceedings disclosure true: yes\nCertificate date: 2026-08-15\nCertificate received date: 2026-08-16\n',
 'MEMBER_AGM_RESOLUTION':'AGM resolution\n'+COMPANY+AUDITOR+EVENT,
 'BOARD_RESOLUTION':'Board resolution\n'+COMPANY+SIGNING,
}


def write_pdf(path,text):
    writer=PdfWriter()
    lines=text.splitlines()
    for start in range(0,len(lines),35):
        page=writer.add_blank_page(800,900)
        font=DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),
                               NameObject('/BaseFont'):NameObject('/Helvetica')})
        page[NameObject('/Resources')]=DictionaryObject({NameObject('/Font'):
            DictionaryObject({NameObject('/F1'):writer._add_object(font)})})
        commands=['BT /F1 10 Tf 20 860 Td']
        for line in lines[start:start+35]:
            escaped=line.replace('\\','\\\\').replace('(','\\(').replace(')','\\)')
            commands.append(f'({escaped}) Tj 0 -20 Td')
        commands.append('ET')
        stream=DecodedStreamObject(); stream.set_data('\n'.join(commands).encode('ascii'))
        page[NameObject('/Contents')]=writer._add_object(stream)
    writer.write(path)


def case_review(c):
    gates={}
    for i in range(1,12):
        cleared=i in {5,7,8}
        gates[f'ADT-LR-{i:02}']=GateReview('CASE_CLEARED' if cleared else 'NOT_MATERIAL',
            'Synthetic reviewed ordinary single-auditor prescribed-form evidence scope; exceptional/live/external mechanics excluded.',
            f'synthetic-review-{i}',('ADT-S01','ADT-S02','ADT-S04') if cleared else ())
    return CaseReview(fingerprint(c),gates)


def ready_case(tmp_path, replacements=None):
    c=ordinary_agm_appointment()
    c.declared.classification.special_regime_claimed=Truth.NO
    c.declared.classification.exemption_claimed=Truth.NO
    c.declared.classification.rotation_class_declared=Truth.NO
    e=c.declared.event
    e.meetings.disputed_or_order_directed=Truth.NO
    e.previous_auditors=complete([])
    e.orders=complete([])
    e.audit_committee.required=Truth.NO
    c.declared.signatory.authority_established=Truth.YES
    a=e.auditors.rows[0]
    a.within_twenty_company_limit_declared=Truth.YES
    a.eligibility.known_disqualifications=complete([])
    a.eligibility.pending_professional_proceedings=complete([])
    replacements=replacements or {}
    for role,text in TEXTS.items():
        text=replacements.get(role,text)
        if text is None:
            continue
        path=Path(tmp_path)/(role+'.pdf')
        write_pdf(path,text)
        c.documents.append(DocumentRecord(role,role,file_name=path.name,file_path=str(path),uploaded=True))
    branch=OrdinaryBranchClearance('synthetic ordinary review',['ADT-S01','ADT-S02'],c.legal_regime_date,True)
    time=TimeComputationClearance('synthetic counting review',['ADT-S01'],'AGM-7',True,True)
    return c,branch,time,case_review(c)
