from copy import deepcopy
from datetime import date
from decimal import Decimal

import pytest

from domains.mca.compliance.aoa import schema as s
from domains.mca.compliance.aoa.applicability import Decision, assess_applicability
from domains.mca.compliance.aoa.structure import assess_structure, expected_article_groups, compare_moa_facts
from domains.mca.compliance.aoa.alterations import classify_alteration, classify_entrenchment
from aoa_fixtures import FACTORIES, fact


def ordinary(key='ordinary_private_shares'):
    case = FACTORIES[key]()
    case.declared.company.special_act_or_exemption = s.Truth.NO
    case.declared.company.subsidiary_of_nonprivate_company = s.Truth.NO
    case.declared.articles.adoption = s.ModelAdoption.WHOLLY
    return case


@pytest.mark.parametrize('key,model', [
    ('ordinary_private_shares','TABLE_F'), ('ordinary_public','TABLE_F'),
    ('guarantee_with_capital','TABLE_G'), ('guarantee_without_capital','TABLE_H'),
    ('unlimited_with_capital','TABLE_I'), ('unlimited_without_capital','TABLE_J')])
def test_baseline_mapping_and_legal_gate_are_separate(key, model):
    result = assess_applicability(ordinary(key))
    assert result.schedule_model.value == model
    assert result.model_matches == s.Truth.YES
    assert result.decision == Decision.SUPPORTED
    assert result.legal_status == 'NEEDS_LEGAL_REVIEW'
    assert 'AOA-LR-01' in result.review_gate_ids


def test_wrong_model_is_a_fact_not_a_legal_failure():
    result = assess_applicability(ordinary('inconsistent_model'))
    assert result.schedule_model == s.ScheduleModel.TABLE_F
    assert result.model_matches == s.Truth.NO and result.decision == Decision.REVIEW


@pytest.mark.parametrize('field', ['opc','section8','has_share_capital','special_act_or_exemption','subsidiary_of_nonprivate_company'])
def test_unknown_company_flags_remain_unresolved(field):
    case = ordinary()
    setattr(case.declared.company, field, s.Truth.UNKNOWN)
    assert assess_applicability(case).decision == Decision.UNRESOLVED


@pytest.mark.parametrize('field', ['regime','legal_regime_date','purpose'])
def test_unknown_legal_facts_are_unresolved(field):
    case = ordinary()
    setattr(case.declared.articles, field, getattr(s.Articles(), field))
    assert assess_applicability(case).decision == Decision.UNRESOLVED


def test_capital_contradiction_keeps_candidate_mapping_for_review():
    case = ordinary()
    case.declared.company.has_share_capital = s.Truth.NO
    result = assess_applicability(case)
    assert result.schedule_model == s.ScheduleModel.TABLE_F
    assert result.decision == Decision.REVIEW


def test_private_public_and_opc_member_exception():
    private = assess_applicability(ordinary())
    public = assess_applicability(ordinary('ordinary_public'))
    opc = assess_applicability(ordinary('opc'))
    assert private.private_restrictions_apply == private.member_limit_applies == s.Truth.YES
    assert public.private_restrictions_apply == public.member_limit_applies == s.Truth.NO
    assert opc.member_limit_applies == s.Truth.NO and opc.decision == Decision.REVIEW
    assert 'AOA-LR-03' in opc.review_gate_ids


@pytest.mark.parametrize('key,gate', [('opc','AOA-LR-03'),('section8_review','AOA-LR-02'),('historical','AOA-LR-06')])
def test_special_branches_do_not_gain_clearance(key, gate):
    case = ordinary(key)
    case.legal_gates.clear()
    result = assess_applicability(case)
    assert result.decision == Decision.REVIEW and gate in result.review_gate_ids


def test_deemed_public_does_not_silently_reclassify_private():
    case = ordinary()
    case.declared.company.subsidiary_of_nonprivate_company = s.Truth.YES
    result = assess_applicability(case)
    assert result.decision == Decision.REVIEW and result.private_restrictions_apply == s.Truth.UNKNOWN
    assert case.declared.company.company_class == s.CompanyClass.PRIVATE


@pytest.mark.parametrize('adoption', list(s.ModelAdoption))
def test_adoption_modes_do_not_decide_default_adoption(adoption):
    case = ordinary()
    case.declared.articles.adoption = adoption
    result = assess_structure(case)
    assert result.adoption == adoption and result.effective_model_adoption == 'UNRESOLVED'
    assert 'AOA-LR-10' in result.review_gate_ids
    assert all(not group.mandatory for group in result.groups)


def test_share_groups_not_required_for_noncapital_models():
    shares = expected_article_groups(s.ScheduleModel.TABLE_F)
    guarantee = expected_article_groups(s.ScheduleModel.TABLE_H)
    assert s.ArticleGroup.SHARE_CAPITAL_CLASSES in shares
    assert s.ArticleGroup.SHARE_CAPITAL_CLASSES not in guarantee
    assert s.ArticleGroup.MEMBERS in guarantee
    assert expected_article_groups(s.ScheduleModel.TABLE_J) == guarantee
    assert expected_article_groups(s.ScheduleModel.UNKNOWN) == ()


def test_explicit_restriction_absence_separate_from_member_count():
    case = ordinary('missing_private_restriction')
    result = assess_structure(case)
    assert result.missing_restriction_facts == ('public_invitation_securities',)
    assert result.company_facts.member_count.value == 2
    assert result.decision == Decision.REVIEW
    result.company_facts.member_count.value = 999
    assert case.declared.company.member_count.value == 2


def test_absent_unknown_and_conflicting_group_presence():
    case = ordinary()
    a = case.declared.articles
    a.groups = s.Schedule()
    get = lambda: next(g for g in assess_structure(case).groups if g.group == s.ArticleGroup.ACCOUNTS)
    assert get().present == s.Truth.UNKNOWN
    a.groups = s.Schedule([], s.DataState.PROVIDED, s.Completeness.COMPLETE)
    assert get().present == s.Truth.NO and not get().mandatory
    a.groups.rows = [s.Article('a', s.ArticleGroup.ACCOUNTS, present=s.Truth.YES),
                     s.Article('b', s.ArticleGroup.ACCOUNTS, present=s.Truth.NO)]
    assert get().present == s.Truth.UNKNOWN


@pytest.mark.parametrize('key', ['entrenchment_later', 'entrenchment_incorporation'])
def test_entrenchment_stage_and_approval_preserved(key):
    case = FACTORIES[key]()
    original = deepcopy(case)
    result = classify_entrenchment(case.declared.articles.entrenchment)
    assert result.record == original.declared.articles.entrenchment
    assert result.decision == Decision.REVIEW and 'AOA-LR-04' in result.review_gate_ids
    assert case == original


@pytest.mark.parametrize('key,kind', [('altered_aoa','GENERAL'),('public_to_private','PUBLIC_TO_PRIVATE'),('private_to_public','PRIVATE_TO_PUBLIC')])
def test_alteration_classifies_and_preserves_every_lifecycle_fact(key, kind):
    alteration = FACTORIES[key]().declared.alterations.rows[0]
    alteration.claimed_effective_date = fact(date(2026, 9, 1))
    result = classify_alteration(alteration)
    assert result.kind.value == kind and result.record == alteration
    assert result.effective_date is None and result.effectiveness_status == 'NEEDS_LEGAL_REVIEW'
    assert result.record.claimed_effective_date.value == date(2026, 9, 1)
    assert result.record.special_resolution_date.value == date(2026, 8, 1)
    assert result.decision == Decision.REVIEW


def test_unknown_alteration_and_case_remain_unresolved():
    assert classify_alteration(s.Alteration()).decision == Decision.UNRESOLVED
    assert assess_applicability(s.AOACase()).decision == Decision.UNRESOLVED


def comparable():
    snapshot = s.ComparableLegalFacts(document_id='aoa', document_version=fact('aoa-v2'),
        as_of=fact(date(2026, 8, 1)), cin=fact('U62000MH2024PTC123456'), name=fact('Synthetic Private Limited'),
        company_class=s.CompanyClass.PRIVATE, legal_structure=s.LegalStructure.LIMITED_BY_SHARES,
        has_share_capital=s.Truth.YES, authorised_capital=fact(s.Money(Decimal(100000), 'INR')))
    moa = deepcopy(snapshot)
    moa.document_id = 'moa'
    moa.document_version = fact('moa-v7')
    return s.MOAConsistency(fact('moa'), moa, snapshot, fact('same company and operative date'))


def test_comparable_capital_mismatch_is_a_fact_not_legal_outcome():
    context = comparable()
    assert compare_moa_facts(context).decision == Decision.SUPPORTED
    context.aoa.authorised_capital.value.amount = Decimal(200000)
    result = compare_moa_facts(context)
    cap = next(v for v in result.comparisons if v.field_path == 'authorised_capital')
    assert cap.equal == s.Truth.NO and cap.comparable == s.Truth.YES
    assert result.decision == Decision.REVIEW
    assert context.comparability == 'UNRESOLVED'


@pytest.mark.parametrize('change', ['date','cin','version','currency','scope'])
def test_noncomparable_snapshots_never_gain_clearance(change):
    context = comparable()
    if change == 'date': context.moa.as_of = fact(date(2025, 1, 1))
    if change == 'cin': context.moa.cin = fact('U62000MH2024PTC999999')
    if change == 'version': context.moa.document_version = s.Fact()
    if change == 'currency': context.moa.authorised_capital.value.currency = 'USD'
    if change == 'scope': context.comparison_scope = s.Fact()
    assert compare_moa_facts(context).decision == Decision.UNRESOLVED


def test_all_13_schema_gates_survive_helpers():
    case = ordinary()
    original = deepcopy(case)
    assess_applicability(case)
    assess_structure(case)
    compare_moa_facts(case.declared.moa_consistency)
    assert case == original
    assert len(case.legal_gates) == 13
    assert all(g.status == 'NEEDS_LEGAL_REVIEW' and g.future_outcome_if_material == 'REVIEW' for g in case.legal_gates)


def test_contradictory_conversion_facts_are_not_silently_repaired():
    alteration = FACTORIES['public_to_private']().declared.alterations.rows[0]
    alteration.kind = s.AlterationType.PRIVATE_TO_PUBLIC
    result = classify_alteration(alteration)
    assert result.classification_consistent == s.Truth.NO
    assert result.kind == s.AlterationType.PRIVATE_TO_PUBLIC
    assert result.conversion_kind == s.AlterationType.PUBLIC_TO_PRIVATE
    assert result.decision == Decision.REVIEW


def test_contradictory_entrenchment_absence_is_review():
    record = s.Entrenchment(present=s.Truth.NO, stage=s.EntrenchmentStage.LATER_INSERTION)
    assert classify_entrenchment(record).decision == Decision.REVIEW
