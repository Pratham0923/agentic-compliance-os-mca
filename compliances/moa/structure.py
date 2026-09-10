"""MOA structural facts and arithmetic helpers; no readiness decisions."""
from dataclasses import dataclass
from decimal import Decimal
from .schema import MOAContext, Truth, DataState, Money
from .applicability import assess_applicability, Decision


@dataclass(frozen=True)
class StructureAssessment:
    decision: Decision
    clause_status: dict[str, Truth]
    capital_arithmetic: Truth
    subscriber_count: Truth
    reason: str = ''


def capital_total(capital):
    """Return arithmetic total only when every amount is comparable and present."""
    if capital.share_classes.completeness.value != 'COMPLETE':
        return None
    amounts = []
    for item in capital.share_classes.rows:
        n, face = item.number_of_shares, item.face_value
        if n.state is not DataState.PROVIDED or face.state is not DataState.PROVIDED or face.value is None or face.value.amount is None:
            return None
        amounts.append(Decimal(n.value) * Decimal(face.value.amount))
    return sum(amounts, Decimal('0'))


def capital_arithmetic(capital):
    total = capital_total(capital)
    stated = capital.authorised_capital
    if total is None or stated.state is not DataState.PROVIDED or stated.value is None or stated.value.amount is None:
        return Truth.UNKNOWN
    if stated.value.currency and any(c.face_value.value and c.face_value.value.currency != stated.value.currency for c in capital.share_classes.rows):
        return Truth.UNKNOWN
    return Truth.YES if total == Decimal(stated.value.amount) else Truth.NO


def assess_structure(context: MOAContext) -> StructureAssessment:
    app = assess_applicability(context)
    m = context.declared.memorandum
    clause_status = {
        'name': m.name.present, 'registered_office_state': m.office.present,
        'objects': m.objects.present, 'liability': m.liability.present,
        'capital': m.capital.present, 'subscription': m.subscription.present,
    }
    if app.decision in (Decision.UNRESOLVED, Decision.REVIEW):
        return StructureAssessment(app.decision, clause_status, capital_arithmetic(m.capital), Truth.UNKNOWN, app.reason)
    count = m.subscription.subscribers
    subscriber_count = Truth.UNKNOWN if count.completeness.value != 'COMPLETE' else (Truth.YES if app.minimum_subscribers is not None and len(count.rows) >= app.minimum_subscribers else Truth.NO)
    required = {k for k in app.required_clauses}
    structural = all(clause_status.get(k) is Truth.YES for k in required if k in clause_status)
    arithmetic = capital_arithmetic(m.capital) if app.capital_clause_applies is Truth.YES else Truth.NOT_APPLICABLE
    decision = Decision.SUPPORTED if structural and subscriber_count is Truth.YES and arithmetic in (Truth.YES, Truth.NOT_APPLICABLE) else Decision.REVIEW
    return StructureAssessment(decision, clause_status, arithmetic, subscriber_count, 'Clause presence is assessed separately from clause content validity.')
