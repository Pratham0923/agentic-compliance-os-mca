"""Bounded statutory AGM checks; every evaluation emits a project Finding."""
from datetime import date, time, timedelta
from dataclasses import asdict

from .applicability import provided
from .assessment import RULES, norm
from .schema import CompanyClass, MeetingKind, MeetingState, Truth, Completeness
from .document_intake import DocumentType as D

NOTICE = {D.AGM_NOTICE}
MINUTES = {D.AGM_MINUTES}
ATTENDANCE = {D.ATTENDANCE_REGISTER, D.AGM_MINUTES}
ORDER = {D.EXTENSION_ORDER}
CONSENT = {D.SHORTER_NOTICE_CONSENT}
REVIEW = [('REVIEW', 'Law, factual scope or independent evidence is unresolved.')]


def _timing(a, rid):
    first = a.event.kind == MeetingKind.FIRST_AGM
    if (rid == 'AGM-TIME-001' and not first) or (rid in ('AGM-TIME-002', 'AGM-GAP-001') and first):
        return [('NOT_APPLICABLE', 'Different first/subsequent timing branch.')]
    r = a.deadline
    if r.status != 'BASELINE_CALCULATED':
        return [('REVIEW', r.reason)]
    if a.event.state != MeetingState.HELD:
        if r.late_flag == Truth.YES:
            check = a.yes('meeting.not_held')
            return [check, ('FAIL', 'Holding deadline breached; later AGM remains possible.')] if check[0] == 'PASS' else [check]
        return [('REVIEW', 'Planned event cannot yet be certified as a compliant held AGM.')]
    anchor = a.compare('meeting.date', r.actual_meeting_date, MINUTES)
    if anchor[0] != 'PASS':
        return [('REVIEW', 'Actual AGM date is not independently established.')]
    if rid == 'AGM-TIME-003':
        if first:
            return [('NOT_APPLICABLE', 'First-AGM incorporation-year proviso; timing evaluated separately.')]
        return [a.yes('meeting.annual_history_complete', MINUTES),
                ('PASS' if r.actual_meeting_date.year == r.financial_year_end.year else 'FAIL', 'Annual holding year compared.')]
    due = r.gap_limit if rid == 'AGM-GAP-001' else r.effective_due_date
    return [('PASS' if r.actual_meeting_date <= due else 'FAIL',
             f'Actual AGM {r.actual_meeting_date}; controlling applicable deadline {due}. Lateness is not impossibility.')]


def _extension(a, rid):
    ext = a.context.declared.requirement.extension
    first = a.event.kind == MeetingKind.FIRST_AGM
    if rid == 'AGM-EXT-002':
        if not first:
            return [('NOT_APPLICABLE', 'Subsequent AGM.')]
        if ext.applied == Truth.YES or ext.granted == Truth.YES:
            return [('FAIL', 'Ordinary Registrar extension is unavailable for first AGM; reliance is invalid.')]
        return [('PASS', 'No first-AGM extension relied upon.')]
    if first or (ext.applied == Truth.NO and ext.granted == Truth.NO):
        return [('NOT_APPLICABLE', 'No ordinary extension relied upon in this branch.')]
    r = a.deadline
    if r.extension_status != 'GRANTED_BASELINE':
        return [('REVIEW', r.extension_status + ': extension not established from a cleared order.')]
    return [a.yes('extension.granted', ORDER),
            a.compare('extension.months', r.extension_months, ORDER),
            a.compare('extension.original_due_date', r.statutory_due_date, ORDER),
            a.compare('extension.extended_date', r.extended_due_date, ORDER),
            a.compare('extension.order_reference', provided(ext.order.reference), ORDER),
            a.compare('extension.order_date', provided(ext.order.issued_date), ORDER),
            a.check('extension.authority', lambda v: norm(v) in ('registrar', 'registrar of companies', 'roc'), ORDER)]


def _venue(a):
    s, city, _ = a.value('meeting.city', {D.AGM_NOTICE, D.AGM_MINUTES})
    t, office, _ = a.value('company.registered_office_city')
    if s != 'PASS' or t != 'PASS':
        return REVIEW
    if norm(city) == norm(office):
        return [('PASS', 'Independent locality references agree.')]
    s, consent, _ = a.value('venue.advance_consent')
    if s != 'PASS':
        return REVIEW
    if norm(consent) == 'no':
        return [('FAIL', 'Different locality with explicit absence of unanimous alternate-venue consent.')]
    if norm(consent) != 'yes':
        return REVIEW
    return [a.check('venue.country', lambda v: norm(v) == 'india'),
            a.yes('venue.consent_written'),
            a.check('venue.consent_date', lambda v: v < provided(a.event.actual_date) if type(v) is date else None)]


def _shorter(a):
    if a.inactive('notice.shorter_notice', NOTICE):
        return [('NOT_APPLICABLE', 'Normal notice route explicitly evidenced.')]
    s, route, _ = a.value('notice.shorter_notice', NOTICE)
    if s != 'PASS' or norm(route) != 'yes':
        return REVIEW
    values = [a.value(p, CONSENT) for p in ('notice.eligible_members', 'notice.consenting_members')]
    if any(v[0] != 'PASS' or type(v[1]) is not int for v in values):
        return REVIEW
    eligible, consenting = [v[1] for v in values]
    if eligible <= 0 or not 0 <= consenting <= eligible:
        return REVIEW
    ps, percent, _ = a.value('notice.consent_percent', CONSENT)
    if a.observations('notice.consent_percent', CONSENT) and (ps != 'PASS' or percent * eligible != consenting * 100):
        return [('REVIEW', 'Consent percentage/count evidence is missing or contradictory.')]
    return [a.yes('notice.consent_written', CONSENT),
            a.check('notice.consent_date', lambda v: v <= provided(a.event.actual_date) if type(v) is date else None, CONSENT),
            ('PASS' if consenting * 100 >= eligible * 95 else 'FAIL', '95% entitled-member headcount threshold.')]


def _notice(a, rid):
    if rid == 'AGM-SHORT-001':
        return _shorter(a)
    if rid == 'AGM-NOTICE-002':
        complete = a.yes('notice.recipient_coverage_complete', {D.NOTICE_DISPATCH_PROOF})
        if complete[0] != 'PASS':
            return [('REVIEW', 'Recipient narrative or incomplete coverage cannot prove statutory omission.')]
        if a.yes('notice.omission_deliberate', {D.NOTICE_DISPATCH_PROOF})[0] == 'PASS':
            return [('FAIL', 'Complete dispatch evidence explicitly establishes deliberate required-recipient omission.')]
        s, recipients, _ = a.value('notice.recipients', {D.NOTICE_DISPATCH_PROOF})
        if s != 'PASS' or not all(word in norm(recipients) for word in ('member', 'director', 'auditor', 'legal representative', 'assignee')):
            return REVIEW
        return [a.check('notice.omission_deliberate', lambda v: norm(v) == 'no', {D.NOTICE_DISPATCH_PROOF}), complete]
    if rid == 'AGM-NOTICE-003':
        mode = a.context.declared.meeting.notice.mode
        if mode in ('HAND', 'POST', 'COURIER'):
            return [('NOT_APPLICABLE', 'Declared non-electronic dispatch; service timing checked separately.')]
        if mode != 'ELECTRONIC':
            return REVIEW
        return [a.yes('notice.electronic_records_complete', {D.NOTICE_DISPATCH_PROOF})]
    s, service, _ = a.value('notice.service_date', {D.NOTICE_DISPATCH_PROOF})
    t, meeting, _ = a.value('meeting.date', NOTICE)
    if s != 'PASS' or t != 'PASS' or type(service) is not date or type(meeting) is not date:
        return REVIEW
    basics = [a.check('notice.date', lambda v: v <= service if type(v) is date else None, NOTICE),
              a.check('notice.dispatch_date', lambda v: v <= service if type(v) is date else None, {D.NOTICE_DISPATCH_PROOF}),
              a.check('meeting.time', lambda v: type(v) is time, NOTICE),
              a.check('meeting.venue', lambda v: bool(v.strip()), NOTICE)]
    days = (meeting - service).days - 1
    if days >= 21:
        return basics + [('PASS', f'{days} intervening days under case-reviewed counting convention.')]
    if a.inactive('notice.shorter_notice', NOTICE):
        return basics + [('FAIL', f'{days} clear days; no shorter-notice route evidenced.')]
    return basics + _shorter(a)


def _business(a, rid):
    business = a.context.declared.meeting.business
    if business.completeness != Completeness.COMPLETE or len(business.rows) != 1:
        return [('REVIEW', 'Only one fully identified business item is currently deterministically supported.')]
    item = business.rows[0]
    s, kind, _ = a.value('business.classification', NOTICE)
    if s != 'PASS' or norm(kind) not in ('ordinary', 'special'):
        return REVIEW
    if rid == 'AGM-BUS-001':
        parts = [a.compare('business.classification', item.kind, NOTICE)]
        if norm(kind) == 'ordinary':
            categories = {'financial_statements_and_reports', 'dividend', 'replacing_retiring_director', 'auditor_appointment_remuneration'}
            parts += [a.compare('business.ordinary_category', item.ordinary_category, NOTICE),
                      a.check('business.ordinary_category', lambda v: norm(v) in categories, NOTICE)]
        return parts
    if norm(kind) == 'ordinary':
        return [('NOT_APPLICABLE', 'Identified ordinary business; section 102 special-business branch not triggered.')]
    return [a.yes('business.explanatory_statement', NOTICE)]


def _quorum(a, rid):
    private = a.context.declared.company.company_class == CompanyClass.PRIVATE
    if (rid == 'AGM-QUOR-001') != private:
        return [('NOT_APPLICABLE', 'Other company quorum branch.')]
    complete = a.yes('attendance.complete', ATTENDANCE)
    if complete[0] != 'PASS':
        return [('REVIEW', 'Incomplete attendance evidence cannot establish personally-present quorum.')]
    values = [a.value(p, ATTENDANCE) for p in ('attendance.members_present', 'company.member_count', 'company.articles_quorum')]
    if any(v[0] != 'PASS' or type(v[1]) is not int or v[1] < 0 for v in values):
        return REVIEW
    present, members, articles = [v[1] for v in values]
    if members < present or members == 0:
        return REVIEW
    basis = 2 if private else 5 if members <= 1000 else 15 if members <= 5000 else 30
    return [a.compare('company.member_count_date', provided(a.event.actual_date), ATTENDANCE),
            ('PASS' if present >= max(basis, articles) else 'FAIL',
             f'Personally present {present}; threshold {max(basis, articles)}. Proxies are not added.')]


def _attendance(a, rid):
    if rid == 'AGM-ATT-001':
        return [a.check('attendance.chairman', lambda v: bool(v.strip()), MINUTES),
                a.check('attendance.chairman_selection', lambda v: norm(v) == 'show of hands' or None, MINUTES)]
    if rid == 'AGM-ATT-003':
        if a.inactive('governance.committee_chairs_required', MINUTES):
            return [('NOT_APPLICABLE', 'No applicable statutory committee-chair duty evidenced; SS-2 assurance excluded from scoped prototype.')]
        return REVIEW
    if a.yes('governance.auditor_present', MINUTES)[0] == 'PASS':
        return [('PASS', 'Auditor presence evidenced under section 146.')]
    if a.yes('governance.auditor_exempted', MINUTES)[0] == 'PASS' or a.yes('governance.auditor_representative_qualified', MINUTES)[0] == 'PASS':
        return [('PASS', 'Company exemption or qualified auditor representative evidenced.')]
    paths = ('governance.auditor_present', 'governance.auditor_exempted', 'governance.auditor_representative_qualified')
    if all(a.inactive(p, MINUTES) for p in paths):
        return [('FAIL', 'Explicit auditor absence without exemption or qualified representative.')]
    return REVIEW


def _representatives(a, rid):
    path = 'attendance.corporate_representatives' if rid == 'AGM-REP-003' else 'attendance.proxies'
    if a.inactive(path, ATTENDANCE):
        return [('NOT_APPLICABLE', 'Complete explicit zero for this representation branch.')]
    s, count, _ = a.value(path, ATTENDANCE)
    if s != 'PASS' or type(count) is not int or count <= 0:
        return REVIEW
    if rid == 'AGM-REP-003':
        return [a.yes('representative.authority', ATTENDANCE), a.yes('representative.distinct_members', ATTENDANCE)]
    # Multi-holder entitlement/capital aggregation and deposit-time law remain gated.
    if count != 1:
        return REVIEW
    if rid == 'AGM-REP-001':
        signed = a.yes('proxy.signed', {D.PROXY_EVIDENCE})
        return [signed, ('REVIEW', 'Proxy deposit timing and rights require procedural review.')]
    return [a.check('proxy.member_count', lambda v: 0 < v <= 50 if type(v) is int else None, {D.PROXY_EVIDENCE}),
            ('REVIEW', 'Voting-capital and single-member exceptions require entitlement review.')]


def _voting(a, rid):
    s, mode, _ = a.value('voting.mode', MINUTES)
    if s != 'PASS':
        return REVIEW
    if rid == 'AGM-VOTE-004':
        return [('NOT_APPLICABLE', 'No special-notice matter evidenced.')] if a.inactive('resolution.special_notice', NOTICE) else REVIEW
    if rid == 'AGM-VOTE-002':
        ms, members, _ = a.value('company.member_count', ATTENDANCE)
        if ms != 'PASS' or type(members) is not int:
            return REVIEW
        if norm(mode) == 'show of hands' and members < 1000 and a.inactive('voting.poll_demanded', MINUTES):
            return [('NOT_APPLICABLE', 'Unlisted sub-1000-member show-of-hands branch without demanded poll.')]
        return [('REVIEW', 'Poll/e-voting scrutiny and entitlements need mode-specific review.')]
    if rid == 'AGM-VOTE-001':
        if norm(mode) == 'show of hands' and a.inactive('voting.poll_demanded', MINUTES):
            return [a.compare('voting.mode', a.context.declared.meeting.voting.mode.value.replace('_', ' '), MINUTES)]
        return REVIEW
    resolutions = a.context.declared.meeting.voting.resolutions
    if resolutions.completeness != Completeness.COMPLETE or len(resolutions.rows) != 1:
        return REVIEW
    values = [a.value(p, MINUTES) for p in ('resolution.type', 'resolution.votes_for', 'resolution.votes_against')]
    if any(v[0] != 'PASS' for v in values):
        return REVIEW
    kind, votes_for, against = [v[1] for v in values]
    if type(votes_for) is not int or type(against) is not int or min(votes_for, against) < 0:
        return REVIEW
    if norm(kind) not in ('ordinary', 'special'):
        return REVIEW
    passed = votes_for > against if norm(kind) == 'ordinary' else votes_for > 0 and votes_for >= 3 * against
    rs, recorded, _ = a.value('resolution.result', MINUTES)
    if rs != 'PASS' or norm(recorded) not in ('passed', 'not passed', 'rejected'):
        return [('REVIEW', 'Recorded resolution outcome is missing or unresolved.')]
    consistent = passed == (norm(recorded) == 'passed')
    parts = [a.compare('resolution.type', resolutions.rows[0].kind, MINUTES),
             ('PASS' if consistent else 'FAIL', 'Recorded outcome versus vote arithmetic; a properly rejected resolution is not an invalid AGM.')]
    if norm(kind) == 'special':
        parts.append(a.yes('resolution.special_intention', NOTICE))
    return parts


def _minutes(a, rid):
    if a.event.state != MeetingState.HELD:
        return [('NOT_APPLICABLE', 'Post-meeting minutes duty has not arisen for an unheld event.')]
    s, conclusion, _ = a.value('meeting.conclusion_date', MINUTES)
    if s != 'PASS' or type(conclusion) is not date or type(a.context.evaluation_date) is not date:
        return REVIEW
    if conclusion > a.context.evaluation_date or (type(provided(a.event.actual_date)) is date and conclusion < provided(a.event.actual_date)):
        return [('REVIEW', 'Minutes conclusion chronology is inconsistent.')]
    due = conclusion + timedelta(days=30)
    field = 'minutes.entered_date' if rid == 'AGM-MIN-001' else 'minutes.signing_date'
    s, completed, _ = a.value(field, MINUTES)
    if s != 'PASS':
        return [('NOT_APPLICABLE', 'Minutes compliance window remains open; no premature failure.')] if a.context.evaluation_date <= due else REVIEW
    if type(completed) is not date:
        return REVIEW
    if completed > a.context.evaluation_date:
        return [('REVIEW', 'Future entry/signature is not completed compliance as of assessment date.')]
    parts = [('PASS' if conclusion <= completed <= due else 'FAIL', f'{field} compared with 30-day conclusion anchor {due}.')]
    if rid == 'AGM-MIN-001':
        parts += [a.yes('minutes.numbered', MINUTES), a.check('minutes.book_reference', lambda v: bool(v.strip()), MINUTES)]
    else:
        chair_status, chair, _ = a.value('attendance.chairman', MINUTES)
        signer_status, signer, _ = a.value('minutes.signatory', MINUTES)
        signing = (('PASS', 'Meeting chairman signed the minutes.') if signer_status == chair_status == 'PASS' and norm(signer) == norm(chair)
                   else ('REVIEW', 'Missing or alternative signatory requires exceptional-authority review.'))
        parts += [signing,
                  a.yes('minutes.pages_signed', MINUTES), a.yes('minutes.permanent', MINUTES),
                  a.check('minutes.storage', lambda v: norm(v) == 'registered office', MINUTES),
                  a.check('minutes.custody', lambda v: bool(v.strip()), MINUTES)]
    return parts


EVENT_RULES = [rid for rid in RULES if not rid.startswith(('AGM-STRUCT-', 'AGM-XDOC-', 'AGM-COMP-'))]


def validate_agm(a):
    findings = []
    for rid in EVENT_RULES:
        excluded = a.excluded(rid)
        if excluded:
            findings.append(excluded)
            continue
        if (a.event.adjourned == Truth.YES or a.yes('meeting.adjourned', MINUTES)[0] == 'PASS'):
            findings.append(a.finding(rid, 'REVIEW', 'Adjournment interpretation is unresolved; no ordinary procedural conclusion.'))
            continue
        if rid.startswith('AGM-APP-'):
            parts = [('PASS', a.applicability.reason)] if rid.endswith('001') else [('NOT_APPLICABLE', 'Non-OPC branch.')]
        elif rid.startswith(('AGM-TIME-', 'AGM-GAP-')):
            parts = _timing(a, rid)
        elif rid.startswith('AGM-EXT-'):
            parts = _extension(a, rid)
        elif rid == 'AGM-PLACE-001':
            parts = ([a.check('meeting.time', lambda v: time(9) <= v <= time(18) if type(v) is time and v.tzinfo is None else None, NOTICE)]
                     if provided(a.event.timezone) in ('Asia/Kolkata', 'Asia/Calcutta') else REVIEW)
        elif rid == 'AGM-PLACE-002':
            parts = [a.check('meeting.national_holiday', lambda v: norm(v) == 'no' if norm(v) in ('yes', 'no') else None)]
        elif rid == 'AGM-PLACE-003':
            parts = _venue(a)
        elif rid == 'AGM-PLACE-004':
            parts = [('NOT_APPLICABLE', 'Ordinary physical mode only.')]
        elif rid.startswith(('AGM-NOTICE-', 'AGM-SHORT-')):
            parts = _notice(a, rid)
        elif rid.startswith('AGM-BUS-'):
            parts = _business(a, rid)
        elif rid.startswith('AGM-QUOR-'):
            parts = _quorum(a, rid)
        elif rid.startswith('AGM-ATT-'):
            parts = _attendance(a, rid)
        elif rid.startswith('AGM-REP-'):
            parts = _representatives(a, rid)
        elif rid.startswith('AGM-VOTE-'):
            parts = _voting(a, rid)
        elif rid.startswith('AGM-MIN-'):
            parts = _minutes(a, rid)
        else:
            parts = [('NOT_APPLICABLE', 'No adjournment evidenced.')] if a.inactive('meeting.adjourned', MINUTES) else REVIEW
        findings.append(a.outcome(rid, parts, timing=asdict(a.deadline) if rid.startswith(('AGM-TIME', 'AGM-GAP', 'AGM-EXT')) else None))
    gates = a.gates()
    findings.append(a.finding('AGM-COMP-002', 'PASS' if all(g['case_review_accepted'] for g in gates) else 'REVIEW',
                              'Case-bound review coverage; source gates remain globally unresolved.', gates=gates))
    return findings
