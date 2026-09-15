from datetime import date
from decimal import Decimal

import pytest

from domains.mca.compliance.mgt7.applicability import (
    THRESHOLD_REGIMES, compare_requested_form, determine_applicability,
)
from domains.mca.compliance.mgt7.deadlines import assess_deadline
from domains.mca.compliance.mgt7.schema import (
    AGMState, AnnualReturnForm, CompanyClass, DataState, Fact, FormComparison,
    LegalGateID, Money, Scope, Truth,
)
from mgt7_fixtures import ordinary_mgt7, small_company_mgt7a


def configure(context, on='2026-03-31', capital='1000000', turnover='10000000'):
    c = context.declared.classification
    c.classification_date = date.fromisoformat(on)
    c.paid_up_capital = Fact(DataState.PROVIDED, Money(Decimal(capital)))
    c.turnover = Fact(DataState.PROVIDED, Money(Decimal(turnover)))
    c.turnover_reference_period.start = date(2025, 4, 1)
    c.turnover_reference_period.end = date(2026, 3, 31)
    return context


def test_ordinary_non_small_selects_mgt7():
    decision = determine_applicability(configure(ordinary_mgt7(), capital='40000001'))
    assert decision.expected_form is AnnualReturnForm.MGT7
    assert decision.small_company is Truth.NO


def test_small_company_selects_mgt7a_at_inclusive_thresholds():
    decision = determine_applicability(configure(small_company_mgt7a(), capital='100000000', turnover='1000000000'))
    assert decision.expected_form is AnnualReturnForm.MGT7A
    assert decision.small_company is Truth.YES


@pytest.mark.parametrize('field,value', [('capital', '100000001'), ('turnover', '1000000001')])
def test_one_unit_above_threshold_is_not_small(field, value):
    kwargs = {'capital': '100000000', 'turnover': '1000000000'}
    kwargs[field] = value
    assert determine_applicability(configure(small_company_mgt7a(), **kwargs)).small_company is Truth.NO


@pytest.mark.parametrize('attr', ['holding_company', 'subsidiary_company', 'section_8', 'special_act'])
def test_statutory_exclusions_are_not_small(attr):
    context = configure(small_company_mgt7a())
    setattr(context.declared.classification, attr, Truth.YES)
    decision = determine_applicability(context)
    assert decision.small_company is Truth.NO and decision.expected_form is AnnualReturnForm.MGT7


def test_opc_form_is_resolved_but_deadline_is_not():
    context = configure(small_company_mgt7a())
    context.declared.classification.opc = Truth.YES
    context.declared.classification.company_class = CompanyClass.OPC
    decision = determine_applicability(context)
    assert decision.expected_form is AnnualReturnForm.MGT7A
    deadline = assess_deadline(context, date(2026, 9, 5))
    assert deadline.statutory_due_date is None
    assert deadline.legal_filing_possibility == 'UNKNOWN'
    assert deadline.review_gate_ids == [LegalGateID.OPC_DEADLINE]


def test_missing_material_facts_and_transition_are_unresolved():
    context = small_company_mgt7a()
    context.declared.classification.turnover = Fact()
    decision = determine_applicability(context)
    assert decision.expected_form is AnnualReturnForm.UNRESOLVED
    assert 'turnover' in decision.unresolved_facts
    transition = configure(small_company_mgt7a(), on='2022-09-15')
    assert determine_applicability(transition).threshold_regime == '2022'
    historical = configure(small_company_mgt7a(), on='2021-04-01')
    assert determine_applicability(historical).threshold_regime == '2021'


def test_form_comparison_and_declared_conflict():
    context = configure(small_company_mgt7a())
    decision = determine_applicability(context)
    assert compare_requested_form(context, decision) is FormComparison.MATCH
    context.requested_form = AnnualReturnForm.MGT7
    assert compare_requested_form(context, decision) is FormComparison.MISMATCH
    context.requested_form = AnnualReturnForm.UNRESOLVED
    assert compare_requested_form(context, decision) is FormComparison.UNRESOLVED


def test_ordinary_held_deadline_due_today_and_one_day_late():
    context = configure(ordinary_mgt7())
    context.declared.classification.opc = Truth.NO
    context.declared.agm.state = AGMState.HELD
    context.declared.agm.actual_date = date(2026, 7, 7)
    due = assess_deadline(context, date(2026, 9, 5))
    assert due.statutory_due_date == date(2026, 9, 5)
    assert due.days_remaining == 0 and due.days_late == 0 and due.late is Truth.NO
    late = assess_deadline(context, date(2026, 9, 6))
    assert late.days_late == 1 and late.late is Truth.YES
    assert late.legal_filing_possibility == 'POSSIBLE'


def test_no_agm_uses_declared_due_date_and_preserves_reasons():
    context = configure(ordinary_mgt7())
    context.declared.agm.state = AGMState.NOT_HELD
    context.declared.agm.declared_due_date = date(2026, 3, 31)
    context.declared.agm.due_date_basis = 'officially evidenced due date'
    result = assess_deadline(context, date(2026, 6, 1))
    assert result.reference_date == date(2026, 3, 31)
    assert result.statutory_due_date == date(2026, 5, 30)
    assert result.late is Truth.YES and result.legal_filing_possibility == 'POSSIBLE'


def test_leap_year_boundary_and_unsupported_relief():
    context = configure(ordinary_mgt7())
    context.declared.agm.state = AGMState.HELD
    context.declared.agm.actual_date = date(2024, 2, 29)
    result = assess_deadline(context, date(2024, 4, 29))
    assert result.statutory_due_date == date(2024, 4, 29) and result.late is Truth.NO
    context.declared.agm.extension.granted = Truth.YES
    unresolved = assess_deadline(context, date(2024, 4, 29))
    assert unresolved.effective_due_date == unresolved.statutory_due_date
    assert unresolved.review_gate_ids == [LegalGateID.EXCEPTIONAL_AGM]
    assert unresolved.legal_filing_possibility == 'POSSIBLE'
