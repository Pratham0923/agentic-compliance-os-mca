"""ADT-specific evaluation coverage derived from actual findings."""
from collections import Counter
from .assessment import RULES, fingerprint
from .schema import AuditorType, Truth, DataState, Completeness

AUDITOR_RULES={'ADT1-AUD-001','ADT1-AUD-002','ADT1-AUD-003','ADT1-AUD-004',
               'ADT1-DATE-002','ADT1-DATE-003','ADT1-TEN-001','ADT1-CONS-001',
               'ADT1-ELIG-001','ADT1-ELIG-002'}
SPECIAL={'ADT1-STRUCT-001','ADT1-STRUCT-003','ADT1-PREV-001'}


def expected_slots(a):
    """Stable rule IDs are distinct from document/auditor evaluation identities."""
    slots={f'{rule}:event' for rule in RULES if rule not in AUDITOR_RULES|SPECIAL}
    rows=a.context.declared.event.auditors.rows
    for index,auditor in enumerate(rows):
        subject=f'auditor/{index}/{auditor.auditor.auditor_id or "UNKNOWN"}'
        slots.update(f'{rule}:{subject}' for rule in AUDITOR_RULES)
    if not rows and a.applicability.status!='NOT_REQUIRED':
        slots.update(f'{rule}:auditor/0/UNKNOWN' for rule in AUDITOR_RULES)
    for index,d in enumerate(a.context.documents):
        slots.add(f'ADT1-STRUCT-001:document/{index}/{d.document_id}')
    if not a.context.documents and a.ordinary_scope:
        slots.add('ADT1-STRUCT-001:document/0/MISSING')
    if a.context.declared.event.previous_auditors.rows:
        slots.update(f'ADT1-PREV-001:previous/{i}' for i,_ in enumerate(a.context.declared.event.previous_auditors.rows))
    else:
        slots.add('ADT1-PREV-001:event')
    return slots


def evaluate_mandatory_completeness(a, findings):
    expected=expected_slots(a)
    keys=[f.evidence.get('evaluation_key') for f in findings]
    counts=Counter(keys)
    missing=sorted(expected-set(keys))
    duplicates=sorted(str(k) for k,v in counts.items() if v>1)
    unexpected=sorted(str(k) for k in set(keys)-expected)
    invalid=[]
    for f in findings:
        key=f.evidence.get('evaluation_key')
        if (f.evidence.get('evaluation_id')!=a.evaluation_id or f.status not in
                {'PASS','FAIL','REVIEW','NOT_APPLICABLE'} or f.compliance!='ADT-1'
                or not isinstance(key,str) or not key.startswith(f.rule_id+':')
                or f.finding_id!=key or f.rule_id not in RULES
                or (f.status=='FAIL' and f.severity!='ERROR')
                or (f.status=='REVIEW' and f.severity!='REVIEW')):
            invalid.append(str(key))
    input_issues=[]
    if fingerprint(a.context)!=a.input_fingerprint:
        input_issues.append('Assessment inputs or file contents changed after evaluation snapshot')
    e=a.context.declared.event
    if a.ordinary_scope:
        ids=[r.auditor.auditor_id for r in e.auditors.rows]
        if not ids or any(not aid for aid in ids) or len(set(ids))!=len(ids):
            input_issues.append('Missing or duplicate auditor subject identities')
        for name, schedule in [('auditors',e.auditors),('previous_auditors',e.previous_auditors),('orders',e.orders)]:
            if (schedule.state!=DataState.PROVIDED or schedule.completeness!=Completeness.COMPLETE
                    or schedule.declared_count!=len(schedule.rows)):
                input_issues.append(f'{name}: incomplete or contradictory schedule')
        if (e.number_of_auditors.state!=DataState.PROVIDED or e.number_of_auditors.value!=len(ids)
                or e.joint_auditors!=Truth.NO or len(ids)!=1):
            input_issues.append('Single-auditor scope/count not positively established')
    # NOT_APPLICABLE must not bypass an ordinary mandatory substantive check.
    optional={'ADT1-AUTH-002','ADT1-AUTH-003','ADT1-DOC-004','ADT1-TEN-001',
              'ADT1-ELIG-002','ADT1-PREV-001','ADT1-PREV-002','ADT1-PREV-003'}
    for f in findings:
        individual_frn=(f.rule_id=='ADT1-AUD-002' and any(
            f.evidence.get('evaluation_key')==f'ADT1-AUD-002:auditor/{i}/{r.auditor.auditor_id or "UNKNOWN"}'
            and r.auditor.category==AuditorType.INDIVIDUAL for i,r in enumerate(e.auditors.rows)))
        if a.ordinary_scope and f.status=='NOT_APPLICABLE' and f.rule_id not in optional and not individual_frn:
            invalid.append(str(f.evidence.get('evaluation_key')))
    gates=a.gate_findings()
    unresolved=[g['gate_id'] for g in gates if not g['case_review_accepted']]
    complete=not (missing or duplicates or unexpected or invalid or input_issues)
    finding=a.finding('ADT1-STRUCT-003','PASS' if complete and not unresolved else 'REVIEW',
        'Actual mandatory evaluation slots complete.' if complete and not unresolved else
        'Missing, duplicate, stale/invalid evaluations or unresolved material case gates prevent readiness.',
        missing_slots=missing,duplicate_evaluation_keys=duplicates,unexpected_slots=unexpected,
        stale_or_invalid_slots=invalid,input_issues=input_issues,unresolved_gate_ids=unresolved,
        evaluated_rule_ids=sorted({f.rule_id for f in findings}),
        expected_slots=sorted(expected),coverage_complete=complete)
    return complete and not unresolved, [finding]
