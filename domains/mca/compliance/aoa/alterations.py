"""Separate alteration lifecycle facts from unresolved legal effectiveness."""
from copy import deepcopy
from dataclasses import dataclass
from datetime import date

from . import schema as s
from .applicability import Decision


@dataclass
class AlterationResult:
    decision: Decision
    kind: s.AlterationType
    conversion_kind: s.AlterationType
    record: s.Alteration
    review_gate_ids: tuple[str, ...]
    effective_date: date | None = None
    effectiveness_status: str = 'NEEDS_LEGAL_REVIEW'
    future_outcome_if_material: str = 'REVIEW'
    classification_consistent: s.Truth = s.Truth.UNKNOWN


def classify_alteration(alteration: s.Alteration) -> AlterationResult:
    conversion = alteration.conversion
    direction = {
        (s.CompanyClass.PRIVATE, s.CompanyClass.PUBLIC): s.AlterationType.PRIVATE_TO_PUBLIC,
        (s.CompanyClass.PUBLIC, s.CompanyClass.PRIVATE): s.AlterationType.PUBLIC_TO_PRIVATE,
    }.get((conversion.from_class, conversion.to_class), s.AlterationType.UNKNOWN)
    gates = [s.LegalGateID.ALTERATION_EFFECTIVENESS.value]
    if conversion.present != s.Truth.NO or alteration.kind in (
            s.AlterationType.PRIVATE_TO_PUBLIC, s.AlterationType.PUBLIC_TO_PRIVATE,
            s.AlterationType.OPC_CONVERSION, s.AlterationType.LIABILITY_CONVERSION):
        gates.append(s.LegalGateID.CONVERSION.value)
    if alteration.kind == s.AlterationType.ENTRENCHMENT:
        gates.append(s.LegalGateID.ENTRENCHMENT.value)
    if alteration.kind == s.AlterationType.OPC_CONVERSION:
        gates.append(s.LegalGateID.OPC.value)
    if alteration.kind == s.AlterationType.SECTION8:
        gates.append(s.LegalGateID.SECTION8.value)
    consistency = s.Truth.UNKNOWN
    if direction != s.AlterationType.UNKNOWN:
        consistency = s.Truth.YES if direction == alteration.kind and conversion.present == s.Truth.YES else s.Truth.NO
    return AlterationResult(Decision.UNRESOLVED if alteration.kind == s.AlterationType.UNKNOWN else Decision.REVIEW,
        alteration.kind, direction, deepcopy(alteration), tuple(gates), classification_consistent=consistency)


@dataclass
class EntrenchmentResult:
    decision: Decision
    record: s.Entrenchment
    review_gate_ids: tuple[str, ...] = (s.LegalGateID.ENTRENCHMENT.value,)
    future_outcome_if_material: str = 'REVIEW'


def classify_entrenchment(entrenchment: s.Entrenchment) -> EntrenchmentResult:
    decision = Decision.UNRESOLVED
    if entrenchment.present == s.Truth.YES:
        decision = Decision.REVIEW
    elif entrenchment.present == s.Truth.NO and entrenchment.stage != s.EntrenchmentStage.UNKNOWN:
        decision = Decision.REVIEW
    elif entrenchment.present == s.Truth.NO:
        # Classification of an explicit declaration only, not evidence of absence.
        decision = Decision.NOT_APPLICABLE
    return EntrenchmentResult(decision, deepcopy(entrenchment))
