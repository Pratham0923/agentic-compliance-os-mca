"""MGT-specific declared/evidence and schedule reconciliation checks."""

from datetime import date
from decimal import Decimal
from core.models import Finding
from .schema import (
    AnnualReturnContext, DataState, Truth, Completeness, PersonnelRole,
)
from .validators import finding, _field_for


def _evidence(context, name):
    values = _field_for(context, name)
    if not values:
        return None, []
    values = sorted(values, key=lambda x: x.confidence, reverse=True)
    distinct = []
    for item in values:
        for candidate in ([item.value] + list(item.candidate_values or [])):
            if candidate not in distinct: distinct.append(candidate)
    return values[0], distinct


def _compare(context, rule, label, declared, field_name, normalizer=lambda x: x):
    observed, candidates = _evidence(context, field_name)
    if observed is None:
        return finding(rule, "REVIEW", f"{label} evidence missing", f"No extracted {label} evidence is available.")
    if len(candidates) > 1:
        return finding(rule, "REVIEW", f"{label} evidence conflicts", "Competing extracted candidates are retained for review.", {"candidates": candidates, "pages": [v.page_number for v in _field_for(context, field_name)]}, .6)
    if declared is None:
        return finding(rule, "REVIEW", f"{label} declaration missing", f"No declared {label} is available.")
    if normalizer(observed.value) != normalizer(declared):
        return finding(rule, "FAIL", f"{label} mismatch", f"Declared and extracted {label} differ.", {"declared": declared, "extracted": observed.value}, observed.confidence)
    if observed.confidence < .75:
        return finding(rule, "REVIEW", f"{label} low confidence", f"{label} matches but extraction confidence is low.", confidence=observed.confidence)
    return finding(rule, "PASS", f"{label} matches", f"Declared and extracted {label} agree.", confidence=observed.confidence)


def validate_identity(context):
    c = context.declared
    fy = c.financial_year.period
    findings = [
        _compare(context, "MGT7-ID-CIN-001", "CIN", c.company.cin, "cin", lambda x: str(x).strip().upper()),
        _compare(context, "MGT7-ID-NAME-OFFICE-001", "company name", c.company.name_at_fy_end, "company_name", lambda x: str(x).strip().casefold()),
        _compare(context, "MGT7-XVAL-FY-001", "financial year", ({"start_year": fy.start.year, "end_year": fy.end.year} if fy.start and fy.end else None), "financial_year"),
        _compare(context, "MGT7-XVAL-AGM-001", "AGM date", c.agm.actual_date, "agm_date"),
    ]
    form, candidates = _evidence(context, "form_type")
    if not form: findings.append(finding("MGT7-STRUCT-FORM-001", "REVIEW", "Form evidence missing", "The draft form type was not independently extracted."))
    elif len(candidates) > 1: findings.append(finding("MGT7-STRUCT-FORM-001", "REVIEW", "Form evidence conflicts", "Competing form identities were extracted.", {"candidates": candidates}))
    elif context.requested_form.value != form.value: findings.append(finding("MGT7-STRUCT-FORM-001", "FAIL", "Extracted form mismatch", "The independently extracted form differs from the requested form."))
    else: findings.append(finding("MGT7-STRUCT-FORM-001", "PASS", "Extracted form matches", "The extracted form matches the requested form."))
    return findings


def _money_fact(fact):
    return fact.value.amount if fact.state is DataState.PROVIDED and fact.value else None


def validate_capital(context):
    cap = context.declared.capital
    if cap.classes.completeness is not Completeness.COMPLETE:
        return [finding("MGT7-CAP-CLASS-001", "REVIEW", "Capital table incomplete", "Class-level capital evidence is not complete enough for reconciliation.")]
    findings = []
    classes = cap.classes.rows
    ids = [cls.class_id for cls in classes]
    if len(ids) != len(set(ids)):
        findings.append(finding("MGT7-CAP-CLASS-001", "FAIL", "Duplicate share class", "Share-class identifiers are duplicated in the complete capital schedule."))
    class_results = []
    for side in ("opening", "closing"):
        balances = [getattr(cls, side) for cls in classes]
        total_shares = [b.issued_shares for b in balances]
        nominal_values = [_money_fact(cls.nominal_value_per_share) for cls in classes]
        if all(s is not None and n is not None for s, n in zip(total_shares, nominal_values)):
            calculated = sum(Decimal(s) * n for s, n in zip(total_shares, nominal_values))
            declared = _money_fact(getattr(cap, side).issued)
            if declared is not None and calculated != declared:
                class_results.append(("FAIL", f"{side.title()} class shares × nominal value do not equal declared issued capital.", {"calculated": calculated, "declared": declared}))
            else: class_results.append(("PASS", f"{side.title()} class arithmetic is consistent.", {}))
        else: class_results.append(("REVIEW", f"{side.title()} share counts or nominal values are missing.", {}))
    if any(status == "FAIL" for status, _, _ in class_results):
        findings.append(finding("MGT7-CAP-CLASS-001", "FAIL", "Class capital mismatch", "One or more class-level capital calculations contradict the declared total.", {"checks": class_results}))
    elif any(status == "REVIEW" for status, _, _ in class_results):
        findings.append(finding("MGT7-CAP-CLASS-001", "REVIEW", "Class capital incomplete", "One or more class-level capital calculations lack required facts.", {"checks": class_results}))
    else:
        findings.append(finding("MGT7-CAP-CLASS-001", "PASS", "Class capital reconciles", "All class-level capital calculations are consistent."))
    if cap.movements.completeness is Completeness.COMPLETE and cap.opening.issued_shares is not None and cap.closing.issued_shares is not None:
        change = cap.closing.issued_shares - cap.opening.issued_shares
        movement = 0
        complete = True
        for row in cap.movements.rows:
            if row.share_count is None: complete = False; continue
            movement += row.share_count if row.kind.value in {"ALLOTMENT"} else -row.share_count if row.kind.value in {"CANCELLATION", "BUYBACK"} else 0
        if complete and movement == change: findings.append(finding("MGT7-CAP-MOVEMENT-001", "PASS", "Capital movements reconcile", "Opening balance plus allotments less cancellations equals closing balance; transfers are neutral."))
        elif complete: findings.append(finding("MGT7-CAP-MOVEMENT-001", "FAIL", "Capital movement mismatch", "Opening balance and movement arithmetic do not equal closing issued shares.", {"movement": movement, "change": change}))
        else: findings.append(finding("MGT7-CAP-MOVEMENT-001", "REVIEW", "Capital movements incomplete", "A movement row lacks a share quantity."))
    return findings


def validate_members(context):
    d = context.declared
    if d.members.completeness is not Completeness.COMPLETE or d.holdings.completeness is not Completeness.COMPLETE or d.capital.classes.completeness is not Completeness.COMPLETE:
        return [finding("MGT7-MEM-TOTAL-001", "REVIEW", "Holding population incomplete", "Member or class schedules are not complete enough for reconciliation.")]
    by_class = {}
    for holding in d.holdings.rows:
        if holding.closing_shares is None: return [finding("MGT7-MEM-TOTAL-001", "REVIEW", "Holding quantity missing", "A closing holding quantity is unavailable.")]
        by_class[holding.class_id] = by_class.get(holding.class_id, 0) + holding.closing_shares
    findings = []
    for cls in d.capital.classes.rows:
        expected = cls.closing.issued_shares
        if expected is None or by_class.get(cls.class_id, 0) != expected:
            findings.append(finding("MGT7-MEM-TOTAL-001", "FAIL", "Holding total mismatch", f"Closing holdings for class {cls.class_id} do not equal outstanding shares.", {"holding_total": by_class.get(cls.class_id, 0), "expected": expected}))
        else: findings.append(finding("MGT7-MEM-TOTAL-001", "PASS", "Holding totals reconcile", f"Class {cls.class_id} holdings reconcile."))
    if d.promoters.completeness is Completeness.COMPLETE:
        for promoter in d.promoters.rows:
            if not set(promoter.holding_ids) <= {h.holding_id for h in d.holdings.rows}:
                findings.append(finding("MGT7-MEM-PROMOTER-001", "FAIL", "Promoter holding missing", "A declared promoter references an unavailable holding."))
    return findings


def validate_directors_kmp(context):
    d = context.declared
    if d.directors.completeness is not Completeness.COMPLETE:
        return [finding("MGT7-DIR-MOVEMENT-001", "REVIEW", "Director population incomplete", "Opening/closing director population is incomplete.")]
    findings = []
    seen = {}
    for person in d.directors.rows:
        if person.din:
            if person.din in seen and person.present_at_closing is Truth.YES and seen[person.din].present_at_closing is Truth.YES:
                findings.append(finding("MGT7-DIR-IDENTITY-001", "FAIL", "Duplicate active DIN", f"DIN {person.din} is active for more than one director."))
            seen[person.din] = person
        if person.appointment_date and person.cessation_date and person.cessation_date < person.appointment_date:
            findings.append(finding("MGT7-DIR-MOVEMENT-001", "FAIL", "Impossible personnel chronology", f"Cessation precedes appointment for {person.name or person.person_id}."))
    if d.personnel_changes.completeness is not Completeness.COMPLETE:
        findings.append(finding("MGT7-DIR-MOVEMENT-001", "REVIEW", "Personnel changes incomplete", "Appointment/cessation rows are incomplete."))
    else: findings.append(finding("MGT7-DIR-MOVEMENT-001", "PASS", "Personnel chronology usable", "Director changes have complete schedule evidence."))
    if d.kmp.completeness is Completeness.COMPLETE:
        findings.append(finding("MGT7-DIR-KMP-001", "PASS", "KMP roles represented", "KMP role records are present; DIN is optional for KMP."))
    else: findings.append(finding("MGT7-DIR-KMP-001", "REVIEW", "KMP population incomplete", "KMP role evidence is incomplete."))
    return findings


def validate_meetings(context):
    d = context.declared
    if d.meetings.completeness is not Completeness.COMPLETE:
        return [finding("MGT7-MEET-COUNT-001", "REVIEW", "Meeting population incomplete", "Meeting rows are incomplete; absence cannot be inferred.")]
    findings = []
    for kind, count in d.declared_meeting_counts.items():
        actual = sum(1 for meeting in d.meetings.rows if meeting.kind is kind)
        findings.append(finding("MGT7-MEET-COUNT-001", "PASS" if actual == count else "FAIL", "Meeting count comparison", f"Declared {count}; extracted {actual} for {kind.value}.", {"declared": count, "extracted": actual}))
    period = d.financial_year.period
    for meeting in d.meetings.rows:
        if meeting.held_on and period.start and period.end and not (period.start <= meeting.held_on <= period.end):
            findings.append(finding("MGT7-MEET-ATTENDANCE-001", "FAIL", "Meeting outside period", f"Meeting {meeting.meeting_id} falls outside the financial year."))
        if meeting.attendance.completeness is not Completeness.COMPLETE:
            findings.append(finding("MGT7-MEET-ATTENDANCE-001", "REVIEW", "Attendance incomplete", "Attendance population is incomplete; absence is not inferred."))
        else:
            ids = {a.participant_id for a in meeting.attendance.rows}
            if meeting.eligible_participant_ids.completeness is Completeness.COMPLETE and not ids <= set(meeting.eligible_participant_ids.rows):
                findings.append(finding("MGT7-MEET-ATTENDANCE-001", "FAIL", "Attendance participant invalid", "An attendee is not in the eligible participant population."))
    return findings


def validate_disclosures(context):
    """Check only declared disclosure schedules whose presence is explicit.

    This does not infer a statutory obligation for a block that is absent from
    a form version; unresolved form-specific disclosure scope remains REVIEW.
    """
    findings = []
    for rule, label, schedule in (
        ("MGT7-DISC-COMPLETE-001", "remuneration", context.declared.remuneration),
        ("MGT7-DISC-COMPLETE-001", "penalties/orders", context.declared.penalties_and_orders),
    ):
        if schedule.completeness is Completeness.COMPLETE:
            findings.append(("PASS", label, f"The {label} schedule is explicitly complete, including an explicit nil schedule when empty."))
        elif schedule.completeness in {Completeness.INCOMPLETE, Completeness.UNKNOWN}:
            findings.append(("REVIEW", label, f"The {label} schedule is not complete enough for a disclosure conclusion."))
        else:
            findings.append(("NOT_APPLICABLE", label, f"The declaration explicitly marks {label} not applicable."))
    statuses = [item[0] for item in findings]
    status = "REVIEW" if "REVIEW" in statuses else "FAIL" if "FAIL" in statuses else "NOT_APPLICABLE" if all(s == "NOT_APPLICABLE" for s in statuses) else "PASS"
    return [finding("MGT7-DISC-COMPLETE-001", status, "Disclosure completeness", "; ".join(item[2] for item in findings))]


def validate_cross_documents(context):
    return validate_identity(context) + validate_capital(context) + validate_members(context) + validate_directors_kmp(context) + validate_meetings(context) + validate_disclosures(context)


reconcile_capital = validate_capital
reconcile_members = validate_members
validate_directors = validate_directors_kmp
validate_meeting_records = validate_meetings
validate_identity_cross_document = validate_identity
