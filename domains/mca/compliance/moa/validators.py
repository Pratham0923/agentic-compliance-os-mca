"""MOA clause validators. Scope is structural/document readiness, not legal certification."""
from .applicability import Decision, assess_applicability
from .schema import Truth, DataState
from .structure import capital_arithmetic


def validate_structure(assessment):
    c = assessment.context
    m = c.declared.memorandum
    app = assess_applicability(c)
    out=[]
    out.append(assessment.finding('MOA-APP-001', 'REVIEW' if app.decision is not Decision.SUPPORTED else 'PASS', app.reason, schedule_model=app.schedule_model.value, expected_model=app.schedule_model.value))
    if app.decision is Decision.REVIEW or app.decision is Decision.UNRESOLVED:
        return out
    declared=m.declared_model
    status='PASS' if declared is app.schedule_model else 'FAIL'
    out.append(assessment.finding('MOA-MOD-001', status, 'Schedule I model agrees with legal structure.' if status=='PASS' else 'Declared Schedule I model conflicts with the verified company structure.', declared_model=declared.value, expected_model=app.schedule_model.value))
    required=set(app.required_clauses)
    fields={'name':m.name.present,'registered_office_state':m.office.present,'objects':m.objects.present,'liability':m.liability.present,'capital':m.capital.present,'subscription':m.subscription.present}
    for name in sorted(required & fields.keys()):
        value=fields[name]
        status='PASS' if value is Truth.YES else 'FAIL' if value is Truth.NO else 'REVIEW'
        rule = {'name':'MOA-NAM-001','registered_office_state':'MOA-STA-001','objects':'MOA-OBJ-001','liability':'MOA-LIA-001','subscription':'MOA-SUB-001','capital':'MOA-CAP-001'}[name]
        out.append(assessment.finding(rule,status,f'{name} clause presence: {value.value}.',subject=name, clause=name))
    arith=capital_arithmetic(m.capital) if app.capital_clause_applies is Truth.YES else Truth.NOT_APPLICABLE
    out.append(assessment.finding('MOA-CAP-002',arith.value if arith in (Truth.YES,Truth.NO) else 'REVIEW','Capital arithmetic is consistent.' if arith is Truth.YES else 'Capital arithmetic mismatch.' if arith is Truth.NO else 'Capital arithmetic cannot be determined.', capital_arithmetic=arith.value))
    count=m.subscription.subscribers
    count_status='PASS' if count.completeness.value=='COMPLETE' and app.minimum_subscribers is not None and len(count.rows)>=app.minimum_subscribers else 'FAIL' if count.completeness.value=='COMPLETE' else 'REVIEW'
    out.append(assessment.finding('MOA-AUT-001',count_status,f'Subscriber count {len(count.rows)}; minimum {app.minimum_subscribers}.', subscriber_count=len(count.rows), minimum=app.minimum_subscribers))
    return out


def validate_clauses(assessment):
    c=assessment.context; m=c.declared.memorandum; company=c.declared.company; out=[]
    expected=company.proposed_name.value if company.stage.value=='PROPOSED' else company.existing_name.value
    if m.name.present is Truth.NO: name_status='FAIL'; msg='Name clause is absent.'
    elif m.name.present is not Truth.YES or m.name.stated_name.state is DataState.UNKNOWN: name_status='REVIEW'; msg='Name clause evidence is unresolved.'
    elif expected and m.name.stated_name.value != expected: name_status='FAIL'; msg='Name clause conflicts with company name fact.'
    else: name_status='PASS'; msg='Name clause present and consistent with company fact.'
    out.append(assessment.finding('MOA-NAM-001',name_status,msg))
    state=m.office.stated_state
    out.append(assessment.finding('MOA-STA-001','PASS' if m.office.present is Truth.YES and state.state is DataState.PROVIDED else 'FAIL' if m.office.present is Truth.NO else 'REVIEW','State clause presence assessed.'))
    out.append(assessment.finding('MOA-OBJ-001','PASS' if m.objects.present is Truth.YES else 'FAIL' if m.objects.present is Truth.NO else 'REVIEW','Objects clause presence assessed.'))
    out.append(assessment.finding('MOA-LIA-001','PASS' if m.liability.present is Truth.YES else 'FAIL' if m.liability.present is Truth.NO else 'REVIEW','Liability clause presence assessed.'))
    return out


def validate_moa(assessment):
    return validate_structure(assessment)+validate_clauses(assessment)
