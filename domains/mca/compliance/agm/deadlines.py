"""Phase 3 timing foundations. No findings, document validators or readiness.

Dates are baseline calculations under retained section 96 text, never current-law
clearance. Calendar arithmetic uses corresponding day, clamped at month end;
AGM-LR-07 remains visible. Special and disputed branches retain REVIEW.
"""
import calendar
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import date, time

from .applicability import assess_applicability, provided
from .schema import (
    AGMContext, ApplicabilityStatus, DataState, DeadlineAssessment,
    LegalGateID as Gate, MeetingKind, MeetingState, Truth,
)


def add_calendar_months(anchor: date, months: int) -> date:
    index = anchor.year * 12 + anchor.month - 1 + months
    year, month0 = divmod(index, 12)
    return date(year, month0 + 1, min(anchor.day, calendar.monthrange(year, month0 + 1)[1]))


def _date(fact):
    value = provided(fact)
    return value if type(value) is date else None


def assess_deadlines(context: AGMContext) -> DeadlineAssessment:
    d = context.declared
    e, req, fy = d.meeting.event, d.requirement, d.financial_year
    app = assess_applicability(context)
    r = DeadlineAssessment(
        implementation_status='IMPLEMENTED', event_id=e.event_id,
        source_ids=['AGM-S01'], review_gate_ids=list(app.review_gate_ids),
        input_snapshot=deepcopy(d), financial_year_end=_date(fy.end),
        evaluation_date=context.evaluation_date, legal_regime_date=context.legal_regime_date,
        incorporation_date=_date(d.company.incorporation_date),
        prior_agm_date=_date(req.prior_agm_date), actual_meeting_date=_date(e.actual_date),
        extension_order=deepcopy(req.extension.order))

    def review(reason, gate=Gate.TIME_COMPUTATION):
        r.status, r.reason = 'REVIEW', reason
        if gate not in r.review_gate_ids:
            r.review_gate_ids.append(gate)
        return r

    if app.status == ApplicabilityStatus.NOT_REQUIRED:
        r.status, r.reason = 'NOT_APPLICABLE', app.reason
        r.extension_status = 'NOT_APPLICABLE'
        r.fifteen_month_gap_status = 'NOT_APPLICABLE'
        return r
    if app.status != ApplicabilityStatus.REQUIRED:
        return review(app.reason, app.review_gate_ids[-1])
    if Gate.TIME_COMPUTATION not in r.review_gate_ids:
        r.review_gate_ids.append(Gate.TIME_COMPUTATION)
    end, inc, prior = r.financial_year_end, r.incorporation_date, r.prior_agm_date
    if not end or not inc or end < inc:
        return review('Valid explicit financial-year end and incorporation date required.')
    start = _date(fy.start)
    if start is None or not inc <= start <= end:
        return review('Explicit coherent financial-year start is required.')
    if (end.month, end.day) != (3, 31) or fy.nonstandard_approved == Truth.YES:
        return review('Nonstandard financial year and approval scope require legal review.')
    first = req.first_agm == Truth.YES and e.kind == MeetingKind.FIRST_AGM
    subsequent = req.first_agm == Truth.NO and e.kind == MeetingKind.SUBSEQUENT_AGM
    if first:
        expected_end = date(inc.year + 1, 3, 31)
        # Incorporation in April-December closes in the next March; January-March
        # also closes in the following year's March under section 2(41).
        if (fy.first_financial_year != Truth.YES or start != inc or end != expected_end
                or req.prior_agm_date.state != DataState.NOT_APPLICABLE):
            return review('First AGM requires coherent first FY and no contradictory prior AGM.')
        r.first_agm_due_date = r.financial_year_limit = add_calendar_months(end, 9)
        r.statutory_due_date = r.financial_year_limit
        r.controlling_basis = ['FIRST_FY_NINE_MONTHS']
        r.extension_available = Truth.NO
        r.fifteen_month_gap_status = 'NOT_APPLICABLE'
    elif subsequent:
        if (fy.first_financial_year != Truth.NO or start != date(end.year - 1, 4, 1)
                or end <= date(inc.year + 1, 3, 31)):
            return review('Subsequent AGM requires a coherent subsequent ordinary financial year.')
        r.financial_year_limit = add_calendar_months(end, 6)
        if (not prior or prior < inc or prior >= date(end.year + 1, 1, 1)
                or (type(context.evaluation_date) is date and prior > context.evaluation_date)):
            return review('A coherent prior AGM date is required to calculate the separate gap constraint.')
        r.gap_limit = add_calendar_months(prior, 15)
        r.annual_year_limit = date(end.year, 12, 31)
        constraints = {'FY_SIX_MONTHS': r.financial_year_limit,
                       'PRIOR_AGM_FIFTEEN_MONTHS': r.gap_limit,
                       'ANNUAL_CALENDAR_YEAR': r.annual_year_limit}
        r.statutory_due_date = min(constraints.values())
        r.controlling_basis = [k for k, v in constraints.items() if v == r.statutory_due_date]
        r.extension_available = Truth.YES
    else:
        return review('First/subsequent declarations are missing or contradictory; branches are not interchangeable.')

    r.effective_due_date = r.statutory_due_date
    ext = req.extension
    r.extension_months = provided(ext.order.period_months)
    if first:
        r.extension_status = ('UNAVAILABLE_FOR_FIRST_AGM' if ext.applied == Truth.YES or ext.granted == Truth.YES
                              else 'NOT_AVAILABLE')
    elif ext.granted == Truth.YES:
        order = ext.order
        months, until, issued = r.extension_months, _date(order.period_end), _date(order.issued_date)
        if type(months) is int and (months <= 0 or months > 3):
            r.effective_due_date = None
            r.extension_status = 'INVALID_DURATION'
            return review('Ordinary Registrar extension must be positive and at most three calendar months.')
        identity = (provided(order.authority) or '').strip().casefold()
        cin = provided(d.company.cin)
        if (type(months) is not int or not until or not issued or not provided(order.reference)
                or identity not in ('registrar', 'registrar of companies', 'roc')
                or not cin or provided(order.company_cin) != cin or _date(order.financial_year_end) != end
                or not provided(order.scope) or not order.evidence_refs
                or any(ref.event_id != e.event_id or not ref.document_id for ref in order.evidence_refs)):
            r.effective_due_date = None
            r.extension_status = 'GRANT_REQUIRES_REVIEW'
            return review('Grant requires bound Registrar order, company/FY scope, duration, dates and evidence references.')
        if (until != add_calendar_months(r.financial_year_limit, months)
                or until <= r.statutory_due_date or issued > until
                or (_date(ext.declared_extended_due_date) is not None and _date(ext.declared_extended_due_date) != until)):
            r.effective_due_date = None
            r.extension_status = 'INCONSISTENT_ORDER'
            return review('Order dates/duration or declared extended date are inconsistent; no extension inferred.')
        r.extended_due_date = until
        if until > r.gap_limit or until > r.annual_year_limit or r.gap_limit < r.financial_year_limit:
            r.effective_due_date = None
            r.extension_status = 'INTERACTION_REVIEW'
            return review('Order overlaps the gap/calendar-year constraint; Phase 1 did not clear that interpretation.')
        r.effective_due_date, r.extension_status = until, 'GRANTED_BASELINE'
    elif ext.granted == Truth.NO:
        r.extension_status = 'REQUEST_NOT_GRANTED' if ext.applied == Truth.YES else 'NOT_GRANTED'
    elif ext.applied == Truth.YES:
        r.extension_status = 'REQUEST_UNVERIFIED'
        return review('Application is not a grant; statutory baseline preserved, order status unresolved.')
    else:
        r.extension_status = 'UNRESOLVED'
        return review('Extension facts are unknown; statutory baseline preserved.')

    if (e.state == MeetingState.ADJOURNED or e.adjourned != Truth.NO
            or e.parent_event_id.state == DataState.PROVIDED or e.kind == MeetingKind.TRIBUNAL_DIRECTED):
        return review('Adjournment/completion interpretation is outside this timing baseline.', Gate.ADJOURNMENT)
    actual = r.actual_meeting_date
    evaluation = context.evaluation_date if type(context.evaluation_date) is date else None
    if ((e.state == MeetingState.HELD and not actual)
            or (actual is not None and e.state != MeetingState.HELD)
            or (actual is not None and (actual < end or (prior is not None and actual <= prior)
                                       or (evaluation is not None and actual > evaluation)))):
        return review('Actual date and meeting state/chronology conflict.', Gate.DISPUTED_FACTS)
    if e.state not in (MeetingState.HELD, MeetingState.PLANNED, MeetingState.NOT_HELD):
        return review('Meeting state is unresolved.', Gate.DISPUTED_FACTS)
    anchor = actual or evaluation
    if anchor is None:
        return review('Evaluation date or actual meeting date is required for relative timing.')
    delta = (r.effective_due_date - anchor).days
    r.days_remaining = max(delta, 0)
    r.days_late = max(-delta, 0)
    r.late_flag = Truth.YES if delta < 0 else Truth.NO
    r.historical_breach = r.late_flag
    if r.gap_limit:
        r.fifteen_month_gap_status = 'EXCEEDED' if anchor > r.gap_limit else 'WITHIN_BASELINE'
    r.meeting_still_possible = Truth.YES if actual is None else Truth.NOT_APPLICABLE
    r.legal_cure_status = 'LATER_MEETING_DOES_NOT_ERASE_DEFAULT' if delta < 0 else 'NOT_ASSESSED'
    r.status = 'BASELINE_CALCULATED'
    r.reason = 'Ordinary retained-law timing baseline; open legal gates and independent evidence still require review.'
    return r


@dataclass
class TimingHelperResult:
    status: str = 'REVIEW'
    values: dict = field(default_factory=dict)
    reason: str = ''
    source_ids: list[str] = field(default_factory=lambda: ['AGM-S01'])
    review_gate_ids: list[Gate] = field(default_factory=list)
    future_outcome_if_material: str = 'REVIEW'


def assess_day_time_place(context: AGMContext) -> TimingHelperResult:
    """Compare declared facts only; no holiday lookup, geocoding or final validation."""
    e, c = context.declared.meeting.event, context.declared.company
    v = e.venue
    r = TimingHelperResult(review_gate_ids=[Gate.CURRENT_LAW, Gate.SS2])
    r.values = {'event': deepcopy(e), 'company': deepcopy(c), 'business_hours': Truth.UNKNOWN,
                'permitted_day': Truth.UNKNOWN, 'venue_route': 'REVIEW'}
    if assess_applicability(context).status != ApplicabilityStatus.REQUIRED:
        r.review_gate_ids += [Gate.SPECIAL_CLASSES, Gate.VIRTUAL_HYBRID]
        r.reason = 'Ordinary physical scope not established.'
        return r
    called = provided(e.start_time)
    if type(called) is time and called.tzinfo is None and provided(e.timezone) in ('Asia/Kolkata', 'Asia/Calcutta'):
        r.values['business_hours'] = Truth.YES if time(9) <= called <= time(18) else Truth.NO
    if e.national_holiday in (Truth.YES, Truth.NO):
        r.values['permitted_day'] = Truth.NO if e.national_holiday == Truth.YES else Truth.YES
    # The declared holiday assertion is not an authoritative holiday calendar.
    r.review_gate_ids.append(Gate.HISTORICAL_RELIEF)
    if v.at_registered_office == Truth.YES or v.same_city_town_village == Truth.YES:
        r.values['venue_route'] = 'DECLARED_LOCALITY'
    else:
        city, office = provided(v.city_town_village), provided(v.registered_office_city_town_village)
        if city and office and city.strip().casefold() == office.strip().casefold():
            r.values['venue_route'] = 'MATCHING_LOCALITY_TEXT'
        elif (c.listed == Truth.NO and (provided(v.country) or '').casefold() == 'india'
              and v.all_members_advance_consent == Truth.YES):
            r.values['venue_route'] = 'UNLISTED_CONSENT_REQUIRES_REVIEW'
    r.review_gate_ids.append(Gate.SPECIAL_VENUE)
    meeting_date = _date(e.actual_date) or _date(e.scheduled_date)
    consent_date = _date(v.consent_date)
    r.values['consent_before_meeting'] = (Truth.YES if consent_date < meeting_date else Truth.NO) if consent_date and meeting_date else Truth.UNKNOWN
    r.values['consent_evidence_present'] = bool(v.consent_evidence)
    r.reason = 'Deterministic comparisons only; holiday, venue authority and consent evidence remain reviewable.'
    return r


def assess_notice_timing(context: AGMContext) -> TimingHelperResult:
    n, e = context.declared.meeting.notice, context.declared.meeting.event
    meeting = _date(e.actual_date) or _date(e.scheduled_date)
    service, dispatch = _date(n.service_date), _date(n.dispatch_date)
    r = TimingHelperResult(review_gate_ids=[Gate.SS2, Gate.TIME_COMPUTATION,
                                           Gate.CURRENT_LAW, Gate.PRIVATE_ARTICLES, Gate.DISPUTED_FACTS])
    r.values = {'notice': deepcopy(n), 'meeting_date': meeting, 'notice_date': _date(n.notice_date),
                'dispatch_date': dispatch, 'service_date': service, 'statutory_clear_days': None,
                'intervening_calendar_days': None, 'count_anchor': service,
                'shorter_notice_route': n.shorter_notice, 'consent_headcount_threshold_met': Truth.UNKNOWN}
    if assess_applicability(context).status != ApplicabilityStatus.REQUIRED:
        r.review_gate_ids.append(Gate.SPECIAL_CLASSES)
        r.reason = 'Ordinary notice baseline not established.'
        return r
    r.values['statutory_clear_days'] = 21
    if meeting and service:
        r.values['intervening_calendar_days'] = (meeting - service).days - 1
    # No service date is invented from dispatch, printed notice or delivery mode.
    eligible, consenting = provided(n.consent.eligible_members), provided(n.consent.consenting_members)
    if type(eligible) is int and type(consenting) is int and eligible > 0 and 0 <= consenting <= eligible:
        r.values['consent_headcount_threshold_met'] = Truth.YES if 100 * consenting >= 95 * eligible else Truth.NO
    r.reason = 'Raw intervening days and consent headcount only; delivery/counting, entitlement and articles gates remain open.'
    return r
