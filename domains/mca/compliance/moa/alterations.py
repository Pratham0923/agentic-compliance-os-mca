"""Bounded MOA alteration classification, preserving effectiveness uncertainty."""
from dataclasses import dataclass
from .schema import Alteration, AlterationType, Truth


@dataclass(frozen=True)
class AlterationAssessment:
    kind: AlterationType
    decision: str
    resolution_date: object = None
    approval_reference: object = None
    filing_reference: object = None
    registration_reference: object = None
    effective_date: object = None
    reason: str = ''


def classify_alteration(alteration: Alteration) -> AlterationAssessment:
    if alteration.kind is AlterationType.UNKNOWN:
        return AlterationAssessment(alteration.kind, 'REVIEW', reason='Alteration branch is unknown.')
    if alteration.kind in (AlterationType.NAME, AlterationType.NAME_RECTIFICATION, AlterationType.INTERSTATE_OFFICE,
                           AlterationType.OBJECTS, AlterationType.LIABILITY_OR_CONVERSION, AlterationType.OTHER):
        decision = 'REVIEW'
    elif alteration.kind is AlterationType.CAPITAL:
        decision = 'SUPPORTED' if alteration.articles_authorise_capital_change is Truth.YES else 'REVIEW'
    else:
        decision = 'REVIEW'
    approvals = alteration.approvals.rows
    approval = approvals[0].reference.value if approvals and approvals[0].reference.state.value == 'PROVIDED' else None
    return AlterationAssessment(alteration.kind, decision, alteration.special_resolution_date.value,
        approval, alteration.filing_reference.value, alteration.registration_reference.value,
        alteration.claimed_effective_date.value if alteration.registered is Truth.YES else None,
        'Filing and approval are retained separately; effectiveness is never inferred from filing alone.')
