"""Independent role-aware ADT-1 identity/date consistency checks."""
from .schema import AuditorType
from .document_intake import DocumentType as D, IntakeStatus


def validate_auditor(a, auditor, subject):
    identity=auditor.auditor
    aid=identity.auditor_id
    findings=[]
    parts=[a.compare('auditor.category',identity.category,aid)]
    if identity.category==AuditorType.INDIVIDUAL:
        parts.append(a.compare('auditor.name',identity.person.name,aid))
    elif identity.category==AuditorType.FIRM:
        parts.append(a.compare('auditor.firm_name',identity.firm.name,aid))
    else:
        parts.append(('REVIEW','Unknown auditor category.'))
    for d,i in zip(a.context.documents,a.intakes):
        if i.status==IntakeStatus.ACCEPTED and i.document_type in {
                D.ADT1_DRAFT,D.AUDITOR_CONSENT,D.COMPANY_INTIMATION,D.ELIGIBILITY_CERTIFICATE,D.MEMBER_AGM_RESOLUTION}:
            name_path='auditor.firm_name' if identity.category==AuditorType.FIRM else 'auditor.name'
            expected_name=identity.firm.name if identity.category==AuditorType.FIRM else identity.person.name
            parts.append(a.compare(name_path,expected_name,aid,document_id=d.document_id))
    findings.append(a.excluded('ADT1-AUD-001',subject) or a.outcome('ADT1-AUD-001',parts,subject))
    if identity.category==AuditorType.INDIVIDUAL:
        parts=[('NOT_APPLICABLE','Individual appointment positively excludes firm FRN requirement.')]
        if a.observations('auditor.frn',aid) or a.observations('auditor.firm_name',aid):
            parts=[('REVIEW','Firm evidence in declared individual appointment requires identity review.')]
    else:
        parts=[a.compare('auditor.firm_name',identity.firm.name,aid),a.compare('auditor.frn',identity.firm.frn,aid)]
    findings.append(a.excluded('ADT1-AUD-002',subject) or a.outcome('ADT1-AUD-002',parts,subject))
    # Named auditor/signing CA is distinct from the appointed firm.
    parts=[a.compare('auditor.name',identity.person.name,aid),
           a.compare('auditor.membership_number',identity.person.membership_number,aid)]
    if identity.category==AuditorType.FIRM:
        parts.append(a.compare('auditor.signing_person',identity.person.name,aid))
    findings.append(a.excluded('ADT1-AUD-003',subject) or a.outcome('ADT1-AUD-003',parts,subject,
        frn_is_not_membership=True))
    parts=[a.compare('auditor.person_pan',identity.person.pan,aid,{D.ADT1_DRAFT})]
    if identity.category==AuditorType.FIRM:
        parts.append(a.compare('auditor.firm_pan',identity.firm.pan,aid,{D.ADT1_DRAFT}))
    if a.observations('auditor.pan',aid):
        parts.append(('REVIEW','Unscoped PAN cannot be assigned to firm versus signing individual.'))
    findings.append(a.excluded('ADT1-AUD-004',subject) or a.outcome('ADT1-AUD-004',parts,subject,
        scope='PRESCRIBED_2025_PRINTED_IDENTITY_FIELDS',live_conditional_requirements_verified=False))
    return findings


def validate_cross_documents(a):
    findings=[]
    for index,auditor in enumerate(a.context.declared.event.auditors.rows):
        subject=f'auditor/{index}/{auditor.auditor.auditor_id or "UNKNOWN"}'
        findings.extend(validate_auditor(a,auditor,subject))
    e=a.context.declared.event
    parts=[a.compare('event.decision_date',e.decision_date),
           a.compare('event.agm_resolution_date',e.agm_resolution.date)]
    if e.decision_date is None or e.agm_resolution.date is None:
        parts.append(('REVIEW','Decision/operative meeting date unresolved.'))
    elif e.decision_date!=e.agm_resolution.date:
        parts.append(('REVIEW','Decision and appointing meeting dates differ; anchor requires reconciliation.'))
    findings.append(a.excluded('ADT1-DATE-001') or a.outcome('ADT1-DATE-001',parts))
    parts=[]
    for d,i in zip(a.context.documents,a.intakes):
        if i.status==IntakeStatus.ACCEPTED:
            parts.extend([a.compare('company.cin',a.context.declared.company.cin,document_id=d.document_id),
                          a.compare('company.name',a.context.declared.company.name,document_id=d.document_id)])
    findings.append(a.excluded('ADT1-XDOC-001') or a.outcome('ADT1-XDOC-001',parts or [('REVIEW','No identified company evidence.')]))
    parts=[a.compare('event.appointment_type',e.appointment_type,kind='category'),
           a.compare('event.appointing_authority',e.appointing_authority,kind='authority'),
           a.compare('event.decision_date',e.decision_date),
           a.compare('event.agm_resolution_date',e.agm_resolution.date)]
    if a.observations('event.board_resolution_date'):
        # Explicitly operative Board appointment date only; signatory dates have their own paths.
        parts.append(a.compare('event.board_resolution_date',e.board_appointment_resolution.date))
    for auditor in e.auditors.rows:
        parts.append(a.compare('event.start_date',auditor.office.start_date,auditor.auditor.auditor_id))
        status,_,message=a.value('event.tenure_wording',auditor.auditor.auditor_id)
        parts.append((status,message))
    findings.append(a.excluded('ADT1-XDOC-002') or a.outcome('ADT1-XDOC-002',parts))
    return findings
