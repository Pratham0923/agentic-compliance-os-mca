"""Meeting-anchored deadlines with explicit case-specific time clearance."""
from dataclasses import dataclass, field
from datetime import timedelta
from .applicability import assess_applicability
from .schema import (DeadlinePlaceholder, ApplicabilityStatus, DataState, Authority,
                     FilingPossibility, LegalGateID, Truth)


@dataclass
class TimeComputationClearance:
    reference: str = ""
    source_ids: list[str] = field(default_factory=list)
    anchor_event_id: str | None = None
    exclude_anchor_calendar_days_verified: bool = False
    holiday_and_relief_issues_resolved: bool = False


@dataclass
class ADT1DeadlineAssessment(DeadlinePlaceholder):
    implementation_status: str = field(default="IMPLEMENTED", init=False)
    status: str = "UNRESOLVED"
    due_today: bool | None = None
    unresolved_facts: list[str] = field(default_factory=list)
    future_outcome_if_material: str = "REVIEW"


def assess_deadline(context, branch_clearance=None, time_clearance=None):
    app = assess_applicability(context, branch_clearance)
    e = context.declared.event
    r = ADT1DeadlineAssessment(evaluation_date=context.evaluation_date,
        source_ids=list(app.source_ids), legal_review_gate_ids=list(app.legal_review_gate_ids),
        readiness_policy_effect="NOT_EVALUATED")
    if app.status != ApplicabilityStatus.REQUIRED:
        r.unresolved_facts = app.unresolved_facts or ["No required filing event"]
        if app.status == ApplicabilityStatus.NOT_REQUIRED:
            r.status = "NOT_APPLICABLE"
        return r
    resolution = e.agm_resolution
    dates = [resolution.date, e.meetings.agm_date]
    if (resolution.state != DataState.PROVIDED or resolution.authority != Authority.MEMBERS
            or not resolution.meeting_id or any(v is None for v in dates)
            or len(set(dates)) != 1 or e.meetings.adjourned_agm_date is not None
            or (e.member_resolution.date and e.member_resolution.date != resolution.date)):
        r.unresolved_facts.append("Unresolved appointing meeting anchor")
    else:
        r.anchor_event_id = resolution.meeting_id
        r.anchor_date = resolution.date
        r.anchor_basis = "Verified appointing AGM; section 139(1)"
        r.statutory_period_days = 15
    t = time_clearance
    if not (t and t.reference and t.source_ids and t.anchor_event_id == r.anchor_event_id
            and t.exclude_anchor_calendar_days_verified and t.holiday_and_relief_issues_resolved):
        r.unresolved_facts.append("Day counting / holiday / relief clearance")
    r.legal_review_gate_ids = list(dict.fromkeys(r.legal_review_gate_ids + [LegalGateID.TIME_COMPUTATION, LegalGateID.FEES_RELIEF]))
    if r.unresolved_facts:
        return r
    r.source_ids = list(dict.fromkeys(r.source_ids + t.source_ids))
    r.statutory_due_date = r.anchor_date + timedelta(days=15)
    r.effective_due_date = r.statutory_due_date
    r.filing_still_possible = FilingPossibility.POSSIBLE
    r.status = "RESOLVED"
    if r.evaluation_date is not None:
        delta = (r.effective_due_date - r.evaluation_date).days
        r.days_remaining, r.days_late = max(delta, 0), max(-delta, 0)
        r.due_today = delta == 0
        r.late_flag = Truth.YES if delta < 0 else Truth.NO
    return r
