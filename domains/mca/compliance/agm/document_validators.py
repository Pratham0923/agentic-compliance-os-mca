"""AGM evidence usability, with product roles separate from statutory duties."""
from .assessment import norm
from .applicability import provided
from .document_intake import DocumentType as D, IntakeStatus


def required_roles(a):
    """None means applicability unknown, not a missing statutory attachment."""
    if a.applicability.status == 'NOT_REQUIRED':
        return {d: False for d in D if d != D.UNKNOWN}
    held = True if a.event.state == 'HELD' else False if a.event.state in ('PLANNED', 'NOT_HELD') else None
    granted = a.context.declared.requirement.extension.granted
    roles = {D.AGM_NOTICE: True, D.NOTICE_DISPATCH_PROOF: True,
             D.ATTENDANCE_REGISTER: held,
             D.AGM_MINUTES: held,
             D.BOARD_NOTICE_APPROVAL: None,
             D.EXTENSION_ORDER: True if granted == 'YES' else False if granted == 'NO' else None}
    for role, path in ((D.SHORTER_NOTICE_CONSENT, 'notice.shorter_notice'),
                       (D.PROXY_EVIDENCE, 'attendance.proxies')):
        s, value, _ = a.value(path)
        roles[role] = None if s != 'PASS' else (norm(value) == 'yes' if role == D.SHORTER_NOTICE_CONSENT else value != 0)
    s, mode, _ = a.value('voting.mode')
    roles[D.VOTING_SCRUTINIZER_REPORT] = (None if s != 'PASS' else False if norm(mode) == 'show of hands'
                                        else True if norm(mode) in ('poll', 'e-voting', 'electronic', 'mixed') else None)
    # Board approval is product evidence, not a universal statutory attachment.
    if a.context.declared.meeting.notice.board_approved == 'YES':
        roles[D.BOARD_NOTICE_APPROVAL] = True
    elif a.context.declared.meeting.notice.board_approved == 'NOT_APPLICABLE':
        roles[D.BOARD_NOTICE_APPROVAL] = False
    return roles


def validate_documents(a):
    findings = []
    for role, required in required_roles(a).items():
        subject = 'role:' + role.value
        if required is False:
            findings.append(a.finding('AGM-STRUCT-001', 'NOT_APPLICABLE', 'Role not required by this bounded branch.', subject))
            continue
        docs = [i for i in a.intakes if i.document_type == role or role in i.candidate_types]
        if required is None:
            status, message = 'REVIEW', 'Conditional evidence applicability unresolved.'
        elif not docs or any(i.status != IntakeStatus.ACCEPTED for i in docs):
            status, message = 'REVIEW', 'Reliable role evidence absent or unusable; this is not proof of a statutory omission.'
        else:
            status, message = 'PASS', 'Evidence role independently identified; no statutory upload requirement asserted.'
        findings.append(a.finding('AGM-STRUCT-001', status, message, subject,
                                 evidence_basis='PRODUCT_EVIDENCE_ROLE', statutory_attachment=False))
    for doc, intake in zip(a.context.documents.rows, a.intakes):
        parts = []
        if intake.status != IntakeStatus.ACCEPTED:
            parts.append(('REVIEW', f'{intake.status.value}: identity/usability needs review.'))
        if doc.event_ids != [a.event.event_id] or not a.event.event_id:
            parts.append(('REVIEW', 'Document is not uniquely bound to this event.'))
        if not parts:
            parts.append(('PASS', 'Usable evidence; event binding declared and checked by cross-validation.'))
        findings.append(a.outcome('AGM-STRUCT-002', parts, 'document:' + doc.document_id,
                                  document_id=doc.document_id, intake_status=intake.status.value))
    return findings
