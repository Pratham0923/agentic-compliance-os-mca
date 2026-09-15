"""Role-aware consistency; no resolution of ambiguous competing evidence."""
from .applicability import provided
from .assessment import norm
from .document_intake import DocumentType as D


ROLE_FIELDS = {
    'company.cin': None, 'company.name': None, 'financial_year.end': None,
    'meeting.date': {D.AGM_NOTICE, D.AGM_MINUTES, D.ATTENDANCE_REGISTER, D.NOTICE_DISPATCH_PROOF},
    'meeting.time': {D.AGM_NOTICE, D.AGM_MINUTES},
    'meeting.venue': {D.AGM_NOTICE, D.AGM_MINUTES},
    'notice.date': {D.AGM_NOTICE, D.NOTICE_DISPATCH_PROOF},
    'extension.extended_date': {D.EXTENSION_ORDER, D.AGM_MINUTES},
    'extension.order_reference': {D.EXTENSION_ORDER, D.AGM_MINUTES},
    'attendance.members_present': {D.ATTENDANCE_REGISTER, D.AGM_MINUTES},
    'business.classification': {D.AGM_NOTICE, D.AGM_MINUTES},
    'business.ordinary_category': {D.AGM_NOTICE, D.AGM_MINUTES},
    'resolution.type': {D.AGM_NOTICE, D.AGM_MINUTES},
    'minutes.date': {D.AGM_MINUTES}, 'minutes.signatory': {D.AGM_MINUTES},
}


def validate_cross_documents(a):
    excluded = a.excluded('AGM-XDOC-001')
    if excluded:
        return [excluded, a.excluded('AGM-XDOC-002')]
    parts = []
    for path, roles in ROLE_FIELDS.items():
        obs = a.observations(path, roles)
        values = {str(norm(o.value.value)) for o in obs}
        if len(values) < 2:
            continue
        high = [o for o in obs if o.confidence >= .8]
        # Equal-strength conflicts and any weak contradiction are always REVIEW.
        high_values = {str(norm(o.value.value)) for o in high}
        unequal = len({o.confidence for o in high}) > 1
        status = 'FAIL' if len(high_values) > 1 and unequal and len(high) == len(obs) else 'REVIEW'
        parts.append((status, path + ': cross-document candidates disagree; all retained.'))
    if not parts:
        parts = [('PASS', 'No contradiction among comparable independently observed role fields; completeness checked separately.')]
    cross = a.outcome('AGM-XDOC-001', parts, candidate_values=a.evidence.candidate_values)
    d = a.context.declared
    expected = {
        'company.cin': provided(d.company.cin), 'company.name': provided(d.company.name),
        'financial_year.end': provided(d.financial_year.end),
        'meeting.date': provided(a.event.actual_date) if a.event.state == 'HELD' else provided(a.event.scheduled_date),
        'meeting.time': provided(a.event.start_time), 'meeting.venue': provided(a.event.venue.address),
        'notice.date': provided(d.meeting.notice.notice_date),
        'attendance.members_present': provided(d.meeting.attendance.members_personally_present),
    }
    comparisons = [a.compare(path, value, ROLE_FIELDS[path]) for path, value in expected.items()]
    # Every accepted document must independently identify the same company. A
    # matching company in one file cannot mask an unidentified/wrong second file.
    for intake in a.intakes:
        if intake.status != 'ACCEPTED':
            continue
        for path in ('company.cin', 'company.name'):
            observations = [o for o in a.observations(path) if o.reference.document_id == intake.document_id]
            if not observations:
                comparisons.append(('REVIEW', f'{intake.document_id}: {path} binding absent.'))
            elif any(o.confidence < .8 for o in observations):
                comparisons.append(('REVIEW', f'{intake.document_id}: weak company binding.'))
    return [cross, a.outcome('AGM-XDOC-002', comparisons)]
