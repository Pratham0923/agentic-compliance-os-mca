"""Baseline structure classification, never a current-law or readiness verdict."""
from dataclasses import dataclass
from datetime import date
from enum import Enum

from . import schema as s


class Decision(str, Enum):
    SUPPORTED = 'SUPPORTED'
    UNRESOLVED = 'UNRESOLVED'
    REVIEW = 'REVIEW'
    NOT_APPLICABLE = 'NOT_APPLICABLE'


MODELS = {
    s.LegalStructure.LIMITED_BY_SHARES: (s.ScheduleModel.TABLE_F, s.Truth.YES),
    s.LegalStructure.GUARANTEE_WITH_SHARE_CAPITAL: (s.ScheduleModel.TABLE_G, s.Truth.YES),
    s.LegalStructure.GUARANTEE_WITHOUT_SHARE_CAPITAL: (s.ScheduleModel.TABLE_H, s.Truth.NO),
    s.LegalStructure.UNLIMITED_WITH_SHARE_CAPITAL: (s.ScheduleModel.TABLE_I, s.Truth.YES),
    s.LegalStructure.UNLIMITED_WITHOUT_SHARE_CAPITAL: (s.ScheduleModel.TABLE_J, s.Truth.NO),
}


@dataclass(frozen=True)
class ApplicabilityResult:
    decision: Decision
    schedule_model: s.ScheduleModel
    model_matches: s.Truth
    private_restrictions_apply: s.Truth
    member_limit_applies: s.Truth
    share_capital_applies: s.Truth
    reason: str
    review_gate_ids: tuple[str, ...]
    legal_status: str = 'NEEDS_LEGAL_REVIEW'
    future_outcome_if_material: str = 'REVIEW'


def provided(fact):
    return fact.state == s.DataState.PROVIDED and fact.value is not None


def assess_applicability(case: s.AOACase) -> ApplicabilityResult:
    """SUPPORTED means the baseline classification is supported, not legal PASS.

    Unknown applicability never becomes NA. Gate records in the input are not
    consulted for clearance: deleting/changing a declaration cannot clear law.
    """
    c, a = case.declared.company, case.declared.articles
    model, capital = MODELS.get(c.legal_structure, (s.ScheduleModel.UNKNOWN, s.Truth.UNKNOWN))
    match = s.Truth.UNKNOWN
    if model != s.ScheduleModel.UNKNOWN and a.declared_model != s.ScheduleModel.UNKNOWN:
        match = s.Truth.YES if model == a.declared_model else s.Truth.NO
    private = {s.CompanyClass.PRIVATE: s.Truth.YES, s.CompanyClass.PUBLIC: s.Truth.NO}.get(c.company_class, s.Truth.UNKNOWN)
    members = private if c.opc == s.Truth.NO else s.Truth.NO if c.opc == s.Truth.YES else s.Truth.UNKNOWN
    gates = [s.LegalGateID.CURRENT_LAW.value]
    missing, review = [], []
    if model == s.ScheduleModel.UNKNOWN:
        missing.append('Legal structure is unknown or unsupported')
    if c.company_class not in (s.CompanyClass.PRIVATE, s.CompanyClass.PUBLIC):
        missing.append('Company class is unknown or unsupported')
    for label, flag in [('share capital', c.has_share_capital), ('OPC', c.opc), ('Section 8', c.section8),
                        ('special Act/exemption', c.special_act_or_exemption),
                        ('deemed-public subsidiary', c.subsidiary_of_nonprivate_company)]:
        if flag not in (s.Truth.YES, s.Truth.NO):
            missing.append(label + ' status is unresolved')
    if a.regime == s.AOARegime.UNKNOWN or not provided(a.legal_regime_date):
        missing.append('Legal regime/date is unresolved')
    elif a.regime != s.AOARegime.COMPANIES_ACT_2013 or a.legal_regime_date.value < date(2014, 4, 1):
        review.append('Historical/special regime')
        gates.append(s.LegalGateID.HISTORICAL.value)
    if a.purpose == s.AOAPurpose.UNKNOWN:
        missing.append('Incorporation/existing/alteration purpose is unknown')
    if c.has_share_capital in (s.Truth.YES, s.Truth.NO) and capital not in (s.Truth.UNKNOWN, c.has_share_capital):
        review.append('Legal structure and share-capital flag conflict')
    if match == s.Truth.NO:
        review.append('Declared table differs from baseline structure mapping')
    if c.opc != s.Truth.NO:
        gates.append(s.LegalGateID.OPC.value)
        if c.opc == s.Truth.YES:
            review.append('OPC mechanics require legal review')
    if c.section8 != s.Truth.NO:
        gates.append(s.LegalGateID.SECTION8.value)
        if c.section8 == s.Truth.YES:
            review.append('Section 8 special articles require legal review')
    if c.special_act_or_exemption != s.Truth.NO or c.subsidiary_of_nonprivate_company != s.Truth.NO:
        gates.append(s.LegalGateID.COMPANY_CLASS_EXEMPTIONS.value)
        private = members = s.Truth.UNKNOWN
        if s.Truth.YES in (c.special_act_or_exemption, c.subsidiary_of_nonprivate_company):
            review.append('Special/deemed-public classification requires review')
    if c.company_class == s.CompanyClass.PRIVATE and capital == s.Truth.NO:
        review.append('Private company without share capital requires restriction review')
        gates.append(s.LegalGateID.COMPANY_CLASS_EXEMPTIONS.value)
    if a.document_form in (s.DocumentForm.EAOA_INC34, s.DocumentForm.SECTION8_EAOA_INC31):
        gates.append(s.LegalGateID.EAOA_PORTAL.value)
    # Explicit special branches stay REVIEW even if other facts are also missing.
    decision = Decision.REVIEW if review else Decision.UNRESOLVED if missing else Decision.SUPPORTED
    return ApplicabilityResult(decision, model, match, private, members, capital,
        '; '.join(review + missing) or 'Baseline structure classified; current-law clearance remains unresolved.',
        tuple(dict.fromkeys(gates)))
