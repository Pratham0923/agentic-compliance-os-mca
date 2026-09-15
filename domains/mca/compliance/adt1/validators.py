"""Bounded ADT-1 legal and internal-control validators returning Findings."""
from datetime import date
from .assessment import ORDINARY, combine
from .schema import (Authority, AuditorType, Completeness, DataState, EndCondition,
                     Truth, VacancyCause)
from .document_intake import DocumentType as D


def validate_applicability(a):
    app = a.applicability
    status = {'REQUIRED': 'PASS', 'NOT_REQUIRED': 'NOT_APPLICABLE', 'UNRESOLVED': 'REVIEW'}[app.status]
    findings = [a.finding('ADT1-APP-001', status, app.decision_reason or 'Unresolved applicability',
                          assessment=app)]
    gates = a.gate_findings()
    if app.status == 'NOT_REQUIRED':
        findings.append(a.finding('ADT1-APP-002', 'REVIEW',
            'No filing action. Existing readiness vocabulary conservatively routes this workflow to review.',
            filing_action='NONE', legal_gates=gates))
    else:
        findings.append(a.finding('ADT1-APP-002', 'PASS' if all(g['case_review_accepted'] for g in gates) else 'REVIEW',
            'Case-bound ordinary prototype scope review; global legal gates remain open.', legal_gates=gates))
    return findings


def validate_authority(a):
    e = a.context.declared.event
    excluded = a.excluded('ADT1-AUTH-001')
    if excluded:
        findings = [excluded]
    else:
        status, observed, message = a.value('event.appointing_authority', roles={D.MEMBER_AGM_RESOLUTION}, kind='authority')
        from .assessment import canonical
        if status == 'PASS':
            observed = canonical(observed, 'authority')
            if observed == 'board':
                status, message = 'FAIL', 'Reliable operative evidence identifies Board appointment; cleared ordinary regime requires members.'
            elif observed != 'members':
                status, message = 'REVIEW', 'Authority is missing, exceptional or unsupported.'
            elif a.applicability.appointing_authority != Authority.MEMBERS:
                status, message = 'REVIEW', 'Declared operative authority is missing or conflicts with member evidence.'
            else:
                message = 'Members appoint under the cleared ordinary appointment/reappointment branch.'
        findings = [a.finding('ADT1-AUTH-001', status, message)]
    findings.append(a.excluded('ADT1-AUTH-002') or a.finding('ADT1-AUTH-002', 'NOT_APPLICABLE',
        'Ordinary event positively excludes first-auditor/vacancy sequence.'))
    excluded = a.excluded('ADT1-AUTH-003')
    if excluded:
        findings.append(excluded)
    elif e.audit_committee.required == Truth.NO:
        findings.append(a.finding('ADT1-AUTH-003','NOT_APPLICABLE','Case declares no Audit Committee requirement; subject to case legal review.'))
    else:
        findings.append(a.finding('ADT1-AUTH-003','REVIEW','Audit Committee applicability/selection evidence requires legal review; no class threshold inferred.'))
    return findings


def validate_deadline(a):
    r = a.deadline
    results = []
    for rule in ('ADT1-DEAD-001','ADT1-DEAD-002','ADT1-DEAD-003'):
        excluded = a.excluded(rule)
        if excluded:
            results.append(excluded)
            continue
        if r.status != 'RESOLVED':
            status, text = 'REVIEW', 'Unresolved appointing meeting or time-counting/holiday review; no guessed deadline.'
        elif rule == 'ADT1-DEAD-001':
            status, text = 'PASS', 'Verified appointing meeting plus case-cleared 15-day computation.'
        elif r.late_flag == Truth.UNKNOWN:
            status, text = 'REVIEW', 'Evaluation date missing; timeliness cannot be determined.'
        elif r.late_flag == Truth.YES:
            status = 'FAIL'
            text = ('Verified late filing; filing remains legally possible under the retained section 403 proposition. '
                    + ('Internal policy blocks readiness; fees/portal availability are not assessed.' if rule.endswith('003')
                       else 'Statutory timeliness breach; lateness is not legal impossibility.'))
        else:
            status, text = 'PASS', 'Due today.' if r.due_today else 'Within the verified filing deadline.'
        results.append(a.finding(rule,status,text,deadline=r, filing_still_possible=r.filing_still_possible,
                                 internal_policy=rule.endswith('003')))
    return results


def validate_consent(a, auditor, subject):
    excluded = a.excluded('ADT1-CONS-001', subject)
    if excluded:
        return excluded
    aid = auditor.auditor.auditor_id
    parts = [a.required_document(D.AUDITOR_CONSENT)]
    if parts[0][0] == 'PASS':
        status, value, message = a.value('consent.written', aid, {D.AUDITOR_CONSENT})
        if status == 'PASS':
            if str(value).casefold() in {'yes', 'true'}:
                message = 'Affirmative written consent evidenced.'
            elif str(value).casefold() in {'no', 'false'}:
                status, message = 'FAIL', 'Written consent explicitly denied.'
            else:
                status, message = 'REVIEW', 'Consent wording is not an unambiguous affirmative.'
        parts.append((status,message))
        if auditor.consent.received == Truth.NO or auditor.consent.written == Truth.NO:
            parts.append(('REVIEW','Declared absence of consent conflicts with supplied consent evidence.'))
        issued = a.value('consent.date',aid,{D.AUDITOR_CONSENT})
        received = a.value('consent.received_date',aid,{D.AUDITOR_CONSENT})
        for status, value, message in (issued,received):
            if status == 'PASS':
                if not isinstance(value,date) or e_date(a) is None:
                    status, message = 'REVIEW', 'Consent chronology lacks a reliable date.'
                elif value > e_date(a):
                    status, message = 'FAIL', 'Consent issued/received after appointment.'
                elif value == e_date(a):
                    status, message = 'REVIEW', 'Same-day consent requires evidence of pre-appointment sequence.'
                else:
                    message = 'Consent predates appointment.'
            parts.append((status,message))
        if issued[0] == received[0] == 'PASS' and isinstance(issued[1],date) and isinstance(received[1],date) and received[1] < issued[1]:
            parts.append(('FAIL','Consent receipt precedes its issue date.'))
    return a.outcome('ADT1-CONS-001',parts,subject)


def e_date(a):
    return a.context.declared.event.decision_date


def validate_eligibility(a, auditor, subject):
    excluded = a.excluded('ADT1-ELIG-001',subject)
    if excluded:
        return [excluded, a.excluded('ADT1-ELIG-002',subject)]
    parts = [a.required_document(D.ELIGIBILITY_CERTIFICATE)]
    if parts[0][0] == 'PASS' and auditor.eligibility.certificate_received == Truth.NO:
        parts.append(('REVIEW','Declared missing certificate conflicts with supplied evidence.'))
    if parts[0][0] == 'PASS':
        for path in ('eligibility.section_141_assertion','eligibility.act_ca_act',
                     'eligibility.term_compliant','eligibility.appointment_limits',
                     'eligibility.proceedings_disclosure'):
            status, value, message = a.value(path,auditor.auditor.auditor_id,{D.ELIGIBILITY_CERTIFICATE})
            if status == 'PASS':
                if str(value).strip().casefold() not in {'yes','eligible and not disqualified','true'}:
                    status, message = 'REVIEW', f'{path}: vague, negative or incomplete assertion requires review'
                else:
                    message = f'{path}: explicit assertion recorded, not externally verified'
            parts.append((status,message))
        for path in ('eligibility.date','eligibility.received_date'):
            status, value, message = a.value(path,auditor.auditor.auditor_id,{D.ELIGIBILITY_CERTIFICATE})
            if status == 'PASS':
                if not isinstance(value,date) or e_date(a) is None or value == e_date(a):
                    status, message = 'REVIEW', 'Certificate pre-appointment chronology unresolved.'
                elif value > e_date(a):
                    status, message = 'FAIL', 'Required certificate issued/received after appointment.'
                else:
                    message = 'Certificate predates appointment.'
            parts.append((status,message))
    results = [a.outcome('ADT1-ELIG-001',parts,subject,requirement='STATUTORY_APPOINTMENT_EVIDENCE',
                          mandatory_separate_mca_upload=False,external_eligibility_verified=False)]
    known = auditor.eligibility.known_disqualifications
    # No statutory disqualification truth is inferred from a certificate alone.
    excluded_checks = (known.state == DataState.PROVIDED and known.completeness == Completeness.COMPLETE
                       and not known.rows and known.declared_count == 0
                       and auditor.within_twenty_company_limit_declared == Truth.YES
                       and auditor.eligibility.pending_professional_proceedings.state == DataState.PROVIDED
                       and auditor.eligibility.pending_professional_proceedings.completeness == Completeness.COMPLETE
                       and not auditor.eligibility.pending_professional_proceedings.rows
                       and auditor.eligibility.pending_professional_proceedings.declared_count == 0)
    results.append(a.finding('ADT1-ELIG-002','NOT_APPLICABLE' if excluded_checks else 'REVIEW',
        'External eligibility assurance is outside this evidence prototype; known issues/limits require review when not explicitly excluded.',
        subject,external_eligibility_verified=False))
    return results


def validate_tenure(a, auditor, subject):
    excluded = a.excluded('ADT1-DATE-002',subject)
    if excluded:
        return excluded
    office = auditor.office
    parts = [a.compare('event.start_date',office.start_date,auditor.auditor.auditor_id)]
    status, wording, message = a.value('event.tenure_wording',auditor.auditor.auditor_id)
    if status == 'PASS':
        # Match an explicit AGM-based endpoint, never a five-calendar-year date.
        import re
        if not re.fullmatch(r'(?i)from (?:the )?conclusion of (?:this|the appointing) (?:AGM|meeting) to (?:the )?conclusion of (?:the )?sixth (?:AGM|annual general meeting)', str(wording).strip()):
            status, message = 'REVIEW', 'Tenure endpoint wording cannot be resolved without interpretation.'
        elif office.end_condition != EndCondition.SIXTH_AGM_CONCLUSION:
            status, message = 'REVIEW', 'AGM-based evidence and declared end condition require reconciliation.'
        elif office.declared_end_date is not None:
            status, message = 'REVIEW', 'Future AGM endpoint has an unverified calendar date; no date inferred.'
        elif office.start_at_meeting_conclusion != Truth.YES:
            status, message = 'REVIEW', 'Meeting-conclusion start unresolved.'
        elif (office.start_meeting_id != a.context.declared.event.agm_resolution.meeting_id
              or office.start_date != a.context.declared.event.meetings.agm_date):
            status, message = 'FAIL', 'Declared office start contradicts the verified appointing meeting.'
        elif (office.end_agm_ordinal is not None and a.context.declared.event.meetings.agm_ordinal is not None
              and office.end_agm_ordinal != a.context.declared.event.meetings.agm_ordinal + 5):
            status, message = 'FAIL', 'Sixth AGM endpoint ordinal must count the appointing AGM first.'
        else:
            message = 'AGM-relative tenure supported; future calendar endpoint remains uncomputed.'
    parts.append((status,message))
    return a.outcome('ADT1-DATE-002',parts,subject,calendar_end_date_inferred=False)


def validate_periods(a, auditor, subject):
    excluded = a.excluded('ADT1-DATE-003',subject)
    if excluded:
        return excluded
    s = auditor.account_periods
    if s.state != DataState.PROVIDED or s.completeness != Completeness.COMPLETE or not s.rows:
        return a.finding('ADT1-DATE-003','REVIEW','Account-period schedule incomplete.',subject)
    parts=[]
    for p in s.rows:
        if p.start is None or p.end is None:
            parts.append(('REVIEW','Account-period endpoint missing.'))
        elif p.end < p.start:
            parts.append(('FAIL','Account period ends before it starts.'))
    if len(s.rows) != 1:
        parts.append(('REVIEW','Multi-row account-period extraction is outside bounded layout support.'))
    else:
        parts.extend([a.compare('account_period.start_date',s.rows[0].start,auditor.auditor.auditor_id,{D.ADT1_DRAFT}),
                      a.compare('account_period.end_date',s.rows[0].end,auditor.auditor.auditor_id,{D.ADT1_DRAFT}),
                      a.compare('account_period.number_of_years',str(auditor.number_of_financial_years.value),auditor.auditor.auditor_id,{D.ADT1_DRAFT})])
        p=s.rows[0]
        if p.start and p.end and p.start.month == 4 and p.start.day == 1 and p.end.month == 3 and p.end.day == 31:
            if auditor.number_of_financial_years.value != p.end.year-p.start.year:
                parts.append(('FAIL','Declared financial-year count contradicts complete April-March span.'))
        else:
            parts.append(('REVIEW','Nonstandard account-period year count requires review.'))
    return a.outcome('ADT1-DATE-003',parts,subject,office_tenure_inferred=False)


def validate_transitions(a):
    e=a.context.declared.event
    findings=[]
    previous=e.previous_auditors
    nil=(previous.state == DataState.PROVIDED and previous.completeness == Completeness.COMPLETE
         and previous.declared_count == 0 and not previous.rows)
    evidence_present=any(o.field_path.startswith('previous_auditor.') for o in a.evidence.observations)
    for rule in ('ADT1-PREV-002','ADT1-PREV-003'):
        findings.append(a.excluded(rule) or a.finding(rule,
            'NOT_APPLICABLE' if nil and not evidence_present else 'REVIEW',
            'No declared transition with complete nil schedule.' if nil and not evidence_present else
            'Resignation/removal/non-reappointment mechanics remain legal-review gated.'))
    if not previous.rows:
        findings.append(a.excluded('ADT1-PREV-001') or a.finding('ADT1-PREV-001',
            'NOT_APPLICABLE' if nil and not evidence_present else 'REVIEW',
            'No transition positively established.' if nil and not evidence_present else
            'Transition evidence or incomplete previous-auditor schedule requires review; resignation does not create an appointment.'))
    for index, p in enumerate(previous.rows):
        subject=f'previous/{index}'
        # Factual comparison is safe even when transition legal mechanics are not cleared.
        identity=p.previous_auditor
        name=identity.firm.name if identity.category == AuditorType.FIRM else identity.person.name
        parts=[a.compare('previous_auditor.name',name)] if len(previous.rows)==1 else [('REVIEW','Multiple previous auditors need explicit identity binding.')]
        for path, declared in [('previous_auditor.cessation_date',p.cessation_date),
                               ('previous_auditor.resignation_date',p.resignation_effective_date)]:
            if declared is not None or a.observations(path):
                parts.append(a.compare(path,declared))
        if p.resignation_effective_date and p.cessation_date and p.resignation_effective_date != p.cessation_date:
            parts.append(('REVIEW','Cessation and resignation dates need role-specific reconciliation.'))
        if p.cessation_date and p.vacancy_date and p.vacancy_date < p.cessation_date:
            parts.append(('FAIL','Declared vacancy precedes declared cessation.'))
        if p.successor_auditor_ids and not set(p.successor_auditor_ids) <= {x.auditor.auditor_id for x in e.auditors.rows}:
            parts.append(('FAIL','Transition references an absent successor auditor.'))
        findings.append(a.outcome('ADT1-PREV-001',parts,subject,legal_mechanics='NEEDS_LEGAL_REVIEW'))
    return findings


def validate_adt1(a):
    findings=validate_applicability(a)+validate_authority(a)+validate_deadline(a)
    for index, auditor in enumerate(a.context.declared.event.auditors.rows):
        subject=f'auditor/{index}/{auditor.auditor.auditor_id or "UNKNOWN"}'
        findings.append(validate_consent(a,auditor,subject))
        findings.extend(validate_eligibility(a,auditor,subject))
        findings.append(validate_tenure(a,auditor,subject))
        findings.append(validate_periods(a,auditor,subject))
        findings.append(a.excluded('ADT1-TEN-001',subject) or a.finding('ADT1-TEN-001',
            'NOT_APPLICABLE' if (a.context.declared.classification.rotation_class_declared == Truth.NO and a.context.declared.classification.listed != Truth.YES) else 'REVIEW',
            'Rotation excluded by reviewed class declaration.' if (a.context.declared.classification.rotation_class_declared == Truth.NO and a.context.declared.classification.listed != Truth.YES)
            else 'Rotation class, history and legal exceptions remain review-gated.',subject))
    findings.extend(validate_transitions(a))
    return findings
