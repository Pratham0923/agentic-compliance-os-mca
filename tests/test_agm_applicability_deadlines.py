from copy import deepcopy
from datetime import date, time

import pytest

from domains.mca.compliance.agm.applicability import assess_applicability
from domains.mca.compliance.agm.deadlines import (
    add_calendar_months, assess_deadlines, assess_day_time_place, assess_notice_timing,
)
from domains.mca.compliance.agm.schema import (
    AGMContext, ApplicabilityStatus, CompanyClass, DataState, Fact, LegalGateID as Gate,
    MeetingKind, MeetingMode, MeetingState, Truth,
)
from agm_phase34_fixtures import fact, granted_extension, ordinary


@pytest.mark.parametrize('public', [False, True])
def test_explicit_ordinary_company_requires_agm_without_mutation(public):
    c = ordinary(public)
    before = deepcopy(c)
    r = assess_applicability(c)
    assert r.status == ApplicabilityStatus.REQUIRED
    assert r.source_ids == ['AGM-S01'] and r.reason
    assert r.input_snapshot == c.declared
    assert r.review_required and Gate.CURRENT_LAW in r.review_gate_ids
    assert c == before
    c.declared.company.company_type = fact('changed')
    assert r.input_snapshot.company.company_type.value is None


def test_opc_exclusion_never_manufactures_meeting_or_deadline():
    c = ordinary()
    c.declared.company.company_class = CompanyClass.OPC
    c.declared.company.opc = Truth.YES
    c.declared.meeting.event.kind = MeetingKind.OPC_MEMBER_ACTION
    assert assess_applicability(c).status == ApplicabilityStatus.NOT_REQUIRED
    r = assess_deadlines(c)
    assert r.status == 'NOT_APPLICABLE'
    assert r.statutory_due_date is None and r.actual_meeting_date is None


@pytest.mark.parametrize('context', [AGMContext(), ordinary()])
def test_missing_opc_cannot_be_inferred_from_type(context):
    context.declared.company.opc = Truth.UNKNOWN
    assert assess_applicability(context).status == ApplicabilityStatus.UNRESOLVED


@pytest.mark.parametrize('flag', ['government_company', 'section8', 'producer_company', 'nidhi',
                                 'ifsc', 'special_act', 'exemption_claimed', 'deemed_public', 'listed'])
def test_special_company_or_unknown_fact_requires_review(flag):
    c = ordinary()
    setattr(c.declared.company, flag, Truth.YES)
    assert assess_applicability(c).status == ApplicabilityStatus.UNRESOLVED
    r = assess_deadlines(c)
    assert r.status == 'REVIEW' and Gate.SPECIAL_CLASSES in r.review_gate_ids
    assert r.effective_due_date is None


@pytest.mark.parametrize('mode', [MeetingMode.VC_OAVM, MeetingMode.HYBRID, MeetingMode.UNKNOWN])
def test_uncleared_mode_is_review(mode):
    c = ordinary()
    c.declared.meeting.event.mode = mode
    assert Gate.VIRTUAL_HYBRID in assess_deadlines(c).review_gate_ids
    assert assess_deadlines(c).status == 'REVIEW'


def test_historical_relief_and_class_contradictions_remain_review():
    c = ordinary()
    c.declared.requirement.historical_relief_claimed = Truth.YES
    r = assess_deadlines(c)
    assert Gate.HISTORICAL_RELIEF in r.review_gate_ids and r.status == 'REVIEW'
    c = ordinary()
    c.declared.company.public = Truth.YES
    assert assess_applicability(c).status == ApplicabilityStatus.UNRESOLVED


def test_first_agm_nine_months_separate_anchors():
    c = ordinary(first=True)
    r = assess_deadlines(c)
    assert r.first_agm_due_date == r.statutory_due_date == date(2026, 12, 31)
    assert r.financial_year_end == date(2026, 3, 31)
    assert r.incorporation_date == date(2025, 4, 1)
    assert r.gap_limit is None and r.actual_meeting_date is None
    assert r.extension_available == Truth.NO
    assert r.controlling_basis == ['FIRST_FY_NINE_MONTHS']


def test_january_incorporation_requires_following_march_year():
    c = ordinary(first=True)
    c.declared.company.incorporation_date = c.declared.financial_year.start = fact(date(2025, 1, 3))
    assert assess_deadlines(c).first_agm_due_date == date(2026, 12, 31)
    c.declared.financial_year.end = fact(date(2025, 3, 31))
    assert assess_deadlines(c).status == 'REVIEW'


@pytest.mark.parametrize('prior,expected,basis', [
    (date(2025, 5, 31), date(2026, 8, 31), 'PRIOR_AGM_FIFTEEN_MONTHS'),
    (date(2025, 9, 30), date(2026, 9, 30), 'FY_SIX_MONTHS'),
])
def test_separate_subsequent_constraints_select_earlier(prior, expected, basis):
    c = ordinary()
    c.declared.requirement.prior_agm_date = fact(prior)
    r = assess_deadlines(c)
    assert r.financial_year_limit == date(2026, 9, 30)
    assert r.gap_limit == add_calendar_months(prior, 15)
    assert r.statutory_due_date == r.effective_due_date == expected
    assert basis in r.controlling_basis
    assert r.first_agm_due_date is None


@pytest.mark.parametrize('day,remaining,late,flag', [
    (date(2026, 9, 29), 1, 0, Truth.NO),
    (date(2026, 9, 30), 0, 0, Truth.NO),
    (date(2026, 10, 1), 0, 1, Truth.YES),
])
def test_relative_timing_and_late_is_not_impossible(day, remaining, late, flag):
    c = ordinary()
    c.evaluation_date = day
    r = assess_deadlines(c)
    assert (r.days_remaining, r.days_late, r.late_flag) == (remaining, late, flag)
    assert r.meeting_still_possible == Truth.YES
    if late:
        assert r.legal_cure_status == 'LATER_MEETING_DOES_NOT_ERASE_DEFAULT'


def test_actual_agm_not_scheduled_date_controls_lateness():
    c = ordinary()
    c.evaluation_date = date(2026, 11, 1)
    c.declared.meeting.event.state = MeetingState.HELD
    c.declared.meeting.event.actual_date = fact(date(2026, 10, 1))
    r = assess_deadlines(c)
    assert r.days_late == 1 and r.actual_meeting_date == date(2026, 10, 1)
    assert r.historical_breach == Truth.YES


@pytest.mark.parametrize('anchor,months,expected', [
    (date(2024, 1, 31), 1, date(2024, 2, 29)),
    (date(2023, 1, 31), 1, date(2023, 2, 28)),
    (date(2024, 2, 29), 12, date(2025, 2, 28)),
    (date(2025, 11, 30), 15, date(2027, 2, 28)),
])
def test_calendar_month_boundary(anchor, months, expected):
    assert add_calendar_months(anchor, months) == expected


def test_bound_nonoverlapping_extension_preserves_both_dates():
    c = granted_extension()
    r = assess_deadlines(c)
    assert r.extension_status == 'GRANTED_BASELINE'
    assert r.statutory_due_date == date(2026, 9, 30)
    assert r.effective_due_date == r.extended_due_date == date(2026, 11, 30)
    assert r.extension_months == 2
    assert r.extension_order.reference.value == 'ROC/AGM/42'
    assert r.review_required and Gate.TIME_COMPUTATION in r.review_gate_ids


def test_first_extension_never_changes_first_deadline():
    c = ordinary(first=True)
    c.declared.requirement.extension = granted_extension().declared.requirement.extension
    r = assess_deadlines(c)
    assert r.extension_status == 'UNAVAILABLE_FOR_FIRST_AGM'
    assert r.effective_due_date == date(2026, 12, 31)
    assert r.extended_due_date is None and r.extension_available == Truth.NO


@pytest.mark.parametrize('variant', ['duration', 'missing_order', 'wrong_company', 'overlap', 'inconsistent'])
def test_uncleared_or_invalid_extension_has_no_effective_deadline(variant):
    c = granted_extension()
    ext = c.declared.requirement.extension
    if variant == 'duration':
        ext.order.period_months = fact(4)
    elif variant == 'missing_order':
        ext.order.evidence_refs = []
    elif variant == 'wrong_company':
        ext.order.company_cin = fact('OTHER')
    elif variant == 'overlap':
        c.declared.requirement.prior_agm_date = fact(date(2025, 5, 31))
    else:
        ext.order.period_end = fact(date(2026, 11, 29))
    r = assess_deadlines(c)
    assert r.status == 'REVIEW' and r.effective_due_date is None
    assert r.statutory_due_date is not None


def test_request_does_not_grant_and_missing_prior_does_not_hide_gap():
    c = ordinary()
    c.declared.requirement.extension.applied = Truth.YES
    c.declared.requirement.extension.granted = Truth.UNKNOWN
    r = assess_deadlines(c)
    assert r.extension_status == 'REQUEST_UNVERIFIED'
    assert r.effective_due_date == r.statutory_due_date and r.status == 'REVIEW'
    c = ordinary()
    c.declared.requirement.prior_agm_date = Fact(DataState.MISSING, date(2025, 9, 30))
    r = assess_deadlines(c)
    assert r.financial_year_limit == date(2026, 9, 30)
    assert r.statutory_due_date is None


def test_missing_first_classification_nonstandard_fy_and_adjournment_review():
    c = ordinary()
    c.declared.requirement.first_agm = Truth.UNKNOWN
    assert assess_deadlines(c).status == 'REVIEW'
    c = ordinary()
    c.declared.financial_year.end = fact(date(2026, 12, 31))
    assert assess_deadlines(c).status == 'REVIEW'
    c = ordinary()
    c.declared.meeting.event.adjourned = Truth.YES
    assert Gate.ADJOURNMENT in assess_deadlines(c).review_gate_ids


def test_future_prior_meeting_and_first_fy_mislabeled_subsequent_are_reviewed():
    c = ordinary()
    c.declared.requirement.prior_agm_date = fact(date(2026, 10, 1))
    assert assess_deadlines(c).status == 'REVIEW'
    c = ordinary()
    c.declared.company.incorporation_date = fact(date(2025, 4, 1))
    assert assess_deadlines(c).status == 'REVIEW'


def test_first_prior_unknown_is_not_no_prior_meeting():
    c = ordinary(first=True)
    c.declared.requirement.prior_agm_date = Fact()
    assert assess_deadlines(c).status == 'REVIEW'


def test_order_bound_to_other_event_is_not_accepted():
    from domains.mca.compliance.agm.schema import EvidenceRef
    c = granted_extension()
    c.declared.requirement.extension.order.evidence_refs = [EvidenceRef('order', 'other-event', 1)]
    assert assess_deadlines(c).extension_status == 'GRANT_REQUIRES_REVIEW'


@pytest.mark.parametrize('called,expected', [(time(8, 59), Truth.NO), (time(9), Truth.YES),
                                           (time(18), Truth.YES), (time(18, 1), Truth.NO)])
def test_business_hours_compare_start_not_end(called, expected):
    c = ordinary()
    e = c.declared.meeting.event
    e.start_time, e.end_time, e.timezone = fact(called), fact(time(23)), fact('Asia/Kolkata')
    assert assess_day_time_place(c).values['business_hours'] == expected


def test_day_place_and_unlisted_consent_stay_reviewable():
    c = ordinary()
    e = c.declared.meeting.event
    e.national_holiday = Truth.YES
    e.venue.country, e.venue.all_members_advance_consent = fact('India'), Truth.YES
    r = assess_day_time_place(c)
    assert r.values['permitted_day'] == Truth.NO
    assert r.values['venue_route'] == 'UNLISTED_CONSENT_REQUIRES_REVIEW'
    assert r.status == 'REVIEW' and Gate.SPECIAL_VENUE in r.review_gate_ids


def test_notice_preserves_dates_without_inventing_service_or_consent_validity():
    c = ordinary()
    n = c.declared.meeting.notice
    n.notice_date, n.dispatch_date = fact(date(2026, 9, 1)), fact(date(2026, 9, 2))
    assert assess_notice_timing(c).values['intervening_calendar_days'] is None
    n.service_date = fact(date(2026, 9, 3))
    n.consent.eligible_members, n.consent.consenting_members = fact(100), fact(95)
    r = assess_notice_timing(c)
    assert r.values['intervening_calendar_days'] == 21
    assert r.values['consent_headcount_threshold_met'] == Truth.YES
    assert r.status == 'REVIEW' and r.values['statutory_clear_days'] == 21
    assert c.findings == []
