"""Deterministic MOA scope and Schedule I applicability facts.

This module does not validate clauses or decide filing readiness. Unknown or
legally gated structures remain reviewable.
"""
from dataclasses import dataclass, field
from enum import Enum

from .schema import CompanyClass, LegalStructure, ScheduleModel, Truth, MOAContext


class Decision(str, Enum):
    SUPPORTED = 'SUPPORTED'
    NOT_APPLICABLE = 'NOT_APPLICABLE'
    UNRESOLVED = 'UNRESOLVED'
    REVIEW = 'REVIEW'


@dataclass(frozen=True)
class ApplicabilityResult:
    decision: Decision
    schedule_model: ScheduleModel = ScheduleModel.UNKNOWN
    required_clauses: tuple[str, ...] = ()
    capital_clause_applies: Truth = Truth.UNKNOWN
    guarantee_wording_applies: Truth = Truth.UNKNOWN
    minimum_subscribers: int | None = None
    reason: str = ''
    review_gate_ids: tuple[str, ...] = ()


_MODELS = {
    LegalStructure.LIMITED_BY_SHARES: (ScheduleModel.TABLE_A, True, False),
    LegalStructure.GUARANTEE_WITHOUT_SHARE_CAPITAL: (ScheduleModel.TABLE_B, False, True),
    LegalStructure.GUARANTEE_WITH_SHARE_CAPITAL: (ScheduleModel.TABLE_C, True, True),
    LegalStructure.UNLIMITED_WITHOUT_SHARE_CAPITAL: (ScheduleModel.TABLE_D, False, False),
    LegalStructure.UNLIMITED_WITH_SHARE_CAPITAL: (ScheduleModel.TABLE_E, True, False),
}


def _minimum(company_class):
    return {CompanyClass.PRIVATE: 2, CompanyClass.PUBLIC: 7, CompanyClass.OPC: 1}.get(company_class)


def assess_applicability(context: MOAContext) -> ApplicabilityResult:
    company = context.declared.company
    if company.legal_structure in (LegalStructure.UNKNOWN, LegalStructure.OTHER):
        return ApplicabilityResult(Decision.UNRESOLVED, reason='Legal structure is missing or unsupported.', review_gate_ids=('MOA-LR-01', 'MOA-LR-09'))
    if company.special_act_or_exemption is not Truth.NO:
        return ApplicabilityResult(Decision.REVIEW, reason='Special Act or exemption is not cleared.', review_gate_ids=('MOA-LR-01', 'MOA-LR-09'))
    if company.section8 is Truth.YES:
        # INC-13 is a form overlay; the underlying A/B/C model still follows
        # the legal structure. Approval and wording remain unresolved.
        if company.legal_structure not in (LegalStructure.LIMITED_BY_SHARES, LegalStructure.GUARANTEE_WITHOUT_SHARE_CAPITAL, LegalStructure.GUARANTEE_WITH_SHARE_CAPITAL):
            return ApplicabilityResult(Decision.REVIEW, reason='Section 8 structure is outside the cleared INC-13 A/B/C overlay.', review_gate_ids=('MOA-LR-03',))
        model, capital, guarantee = _MODELS[company.legal_structure]
        return ApplicabilityResult(Decision.REVIEW, model, _clauses(capital, guarantee), Truth.YES if capital else Truth.NO, Truth.YES if guarantee else Truth.NO, _minimum(company.company_class), 'Section 8 form and statutory approval wording require legal review.', ('MOA-LR-03', 'MOA-LR-08'))
    if company.opc is Truth.YES and company.company_class is not CompanyClass.OPC:
        return ApplicabilityResult(Decision.REVIEW, reason='OPC declaration conflicts with company class.', review_gate_ids=('MOA-LR-04',))
    if company.opc is Truth.UNKNOWN or company.section8 is Truth.UNKNOWN:
        return ApplicabilityResult(Decision.UNRESOLVED, reason='OPC/Section 8 status is unknown.', review_gate_ids=('MOA-LR-03', 'MOA-LR-04'))
    model, capital, guarantee = _MODELS[company.legal_structure]
    if company.company_class is CompanyClass.UNKNOWN:
        return ApplicabilityResult(Decision.UNRESOLVED, model, _clauses(capital, guarantee), Truth.YES if capital else Truth.NO, Truth.YES if guarantee else Truth.NO, None, 'Company class is missing.', ('MOA-LR-01',))
    if company.domestic is not Truth.YES:
        return ApplicabilityResult(Decision.REVIEW, model, _clauses(capital, guarantee), Truth.YES if capital else Truth.NO, Truth.YES if guarantee else Truth.NO, _minimum(company.company_class), 'Domestic/foreign applicability is not cleared.', ('MOA-LR-09', 'MOA-LR-12'))
    return ApplicabilityResult(Decision.SUPPORTED, model, _clauses(capital, guarantee), Truth.YES if capital else Truth.NO, Truth.YES if guarantee else Truth.NO, _minimum(company.company_class), 'Structure maps to a Schedule I model under the verified baseline.')


def _clauses(capital, guarantee):
    result = ['name', 'registered_office_state', 'objects', 'liability', 'subscription']
    if capital:
        result.append('capital')
    if guarantee:
        result.append('guarantee_undertaking')
    return tuple(result)


def required_clause_matrix(context: MOAContext):
    result = assess_applicability(context)
    return {'decision': result.decision.value, 'schedule_model': result.schedule_model.value,
            'required_clauses': result.required_clauses, 'capital_clause_applies': result.capital_clause_applies.value,
            'guarantee_wording_applies': result.guarantee_wording_applies.value,
            'minimum_subscribers': result.minimum_subscribers, 'review_gate_ids': result.review_gate_ids}
