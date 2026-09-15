"""ADT-only document/form and traceability validators."""
from collections import Counter
from datetime import date
from .document_intake import DocumentType as D, IntakeStatus
from .schema import Truth


def validate_documents(a):
    results=[]
    for rule, role, requirement in (
        ('ADT1-DOC-001',D.COMPANY_INTIMATION,'FORM_ATTACHMENT_AND_ORDINARY_STATUTORY_INTIMATION'),
        ('ADT1-DOC-002',D.AUDITOR_CONSENT,'FORM_ATTACHMENT_AND_ORDINARY_STATUTORY_CONSENT'),
        ('ADT1-DOC-003',D.MEMBER_AGM_RESOLUTION,'PRODUCT_EVIDENCE_NOT_MANDATORY_MCA_UPLOAD')):
        parts=[a.required_document(role)]
        if rule == 'ADT1-DOC-001' and parts[0][0]=='PASS':
            parts.append(a.compare('intimation.sent','yes',roles={D.COMPANY_INTIMATION}))
            parts.append(a.compare('event.decision_date',a.context.declared.event.decision_date,roles={D.COMPANY_INTIMATION}))
        results.append(a.excluded(rule) or a.outcome(rule,parts,requirement=requirement))
    results.append(a.excluded('ADT1-DOC-004') or a.finding('ADT1-DOC-004',
        'REVIEW' if a.context.declared.event.previous_auditors.rows or a.context.declared.event.orders.rows else 'NOT_APPLICABLE',
        'Conditional resignation/order uploads remain review-gated; no universal attachment demand.'))
    ids=Counter(d.document_id for d in a.context.documents)
    paths=Counter(i.file_path for i in a.intakes if i.file_path)
    texts=Counter(tuple(p['text'] for p in i.pages) for i in a.intakes if i.pages)
    for index,(d,i) in enumerate(zip(a.context.documents,a.intakes)):
        subject=f'document/{index}/{d.document_id}'
        excluded=a.excluded('ADT1-STRUCT-001',subject)
        if excluded:
            results.append(excluded)
            continue
        if ids[d.document_id]>1 or (i.file_path and paths[i.file_path]>1) or (i.pages and texts[tuple(p['text'] for p in i.pages)]>1):
            status, message='REVIEW','Duplicate document identity/path; evidence cannot count twice.'
        elif i.status==IntakeStatus.ACCEPTED:
            status,message='PASS','Readable ADT evidence independently identified.'
        elif i.status in {IntakeStatus.OCR_REQUIRED,IntakeStatus.IDENTITY_REVIEW_REQUIRED}:
            status,message='REVIEW','OCR or document identity/content review required.'
        else:
            status,message='FAIL','Supplied evidence is missing, corrupt, wrong type or reliably wrong identity.'
        results.append(a.finding('ADT1-STRUCT-001',status,message,subject,intake=i))
    parts=[]
    accepted={i.document_id:i for i in a.intakes if i.status==IntakeStatus.ACCEPTED}
    seen=set()
    for o in a.evidence.observations:
        x=o.extracted
        key=(o.document_id,o.field_path,o.event_id,o.auditor_id,x.page_number,repr(x.value),x.raw_text,x.extraction_method)
        if key in seen:
            parts.append(('REVIEW','Duplicate independent observation; no confidence boost.'))
        seen.add(key)
        intake=accepted.get(o.document_id)
        valid_page=next((p for p in intake.pages if p['page_number']==x.page_number),None) if intake else None
        if (not valid_page or not x.raw_text or x.raw_text not in valid_page['text']
                or x.source_document!=o.document_id or x.field_name!=o.field_path
                or not x.extraction_method or not x.candidate_values):
            parts.append(('REVIEW','Observation provenance cannot be tied to accepted page text.'))
        if not isinstance(x.confidence,(int,float)) or not .8<=x.confidence<=1:
            parts.append(('REVIEW','Low or invalid extraction confidence.'))
        if x.candidate_values and any(v!=x.value for v in x.candidate_values):
            parts.append(('REVIEW','Competing candidate values require review.'))
        if o.event_id not in (None,a.context.declared.event.event_id):
            parts.append(('REVIEW','Evidence belongs to another event.'))
        if o.auditor_id is not None and o.auditor_id not in {r.auditor.auditor_id for r in a.context.declared.event.auditors.rows}:
            parts.append(('REVIEW','Evidence belongs to an unknown auditor subject.'))
    if a.evidence.conflicts:
        parts.append(('REVIEW','Extraction conflicts retained; no silent overwrite or hard mismatch.'))
    if not a.evidence.observations:
        parts.append(('REVIEW','No independent extracted evidence.'))
    if len(a.context.declared.event.auditors.rows)>1:
        parts.append(('REVIEW','Joint-auditor subject assignment is outside the bounded extraction layout.'))
    results.append(a.excluded('ADT1-STRUCT-002') or a.outcome('ADT1-STRUCT-002',
        parts or [('PASS','All observations traceable; no weak or competing evidence.')],
        conflicts=a.evidence.conflicts))
    return results


def validate_form(a):
    parts=[a.required_document(D.ADT1_DRAFT)]
    if parts[0][0]=='PASS':
        parts.append(a.compare('form.identity','ADT-1',roles={D.ADT1_DRAFT}))
        status, version, message=a.value('form.version',roles={D.ADT1_DRAFT})
        if status=='PASS':
            if version!='GSR359E-2025':
                status,message='REVIEW','Unsupported form version; no live kit equivalence inferred.'
            elif a.context.form_version.identifier!=version:
                status,message='REVIEW','Declared and independently identified form versions disagree.'
            elif (a.context.legal_regime_date is None or a.context.legal_regime_date<date(2025,7,14)
                  or a.context.form_version.effective_from!=date(2025,7,14)
                  or (a.context.form_version.effective_to is not None and a.context.legal_regime_date>a.context.form_version.effective_to)):
                status,message='REVIEW','Form version is not established for the legal regime date.'
            else:
                message='Retained prescribed 2025 form identified; live conditional mechanics not verified.'
        parts.append((status,message))
    findings=[a.excluded('ADT1-FORM-001') or a.outcome('ADT1-FORM-001',parts,live_kit_verified=False)]
    findings.append(a.excluded('ADT1-FORM-002') or a.outcome('ADT1-FORM-002',
        [a.compare('event.appointment_type',a.context.declared.event.appointment_type,roles={D.ADT1_DRAFT},kind='category')]))
    s=a.context.declared.signatory
    parts=[]
    for path,value in [('signatory.name',s.name),('signatory.designation',s.designation),
                       ('signatory.din',s.din),('signatory.resolution_number',s.authorisation_resolution.number),
                       ('signatory.resolution_date',s.authorisation_resolution.date)]:
        parts.append(a.compare(path,value,roles={D.ADT1_DRAFT}))
    if s.designation!='DIRECTOR':
        parts.append(('REVIEW','Special signatory mechanics outside bounded director path.'))
    if s.authority_established!=Truth.YES:
        parts.append(('REVIEW','Signatory authorisation is not established.'))
    # Printed fields are checked; supporting authorisation remains separate from appointment authority.
    parts.append(a.compare('signatory.resolution_number',s.authorisation_resolution.number,roles={D.BOARD_RESOLUTION}))
    parts.append(a.compare('signatory.resolution_date',s.authorisation_resolution.date,roles={D.BOARD_RESOLUTION}))
    findings.append(a.excluded('ADT1-FORM-003') or a.outcome('ADT1-FORM-003',parts,
        scope='PRESCRIBED_DIRECTOR_FIELDS; NO_DSC_OR_LIVE_PORTAL_CHECK'))
    return findings
