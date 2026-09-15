"""Synthetic meeting declarations, never compliance decisions or extracted facts."""
from datetime import date
from decimal import Decimal

from domains.mca.compliance.agm import AGMContext
from domains.mca.compliance.agm.schema import (
    CompanyClass, DataState, DeclaredMeeting, Fact, MeetingKind, MeetingMode,
    MeetingState, Truth,
)


def ordinary_meeting():
    c = AGMContext(context_id='synthetic-agm')
    c.declared.company.company_class = CompanyClass.PRIVATE
    c.declared.company.opc = Truth.NO
    c.declared.financial_year.end = Fact(DataState.PROVIDED, date(2026, 3, 31))
    e = c.declared.meeting.event
    e.event_id = 'agm-2026'
    e.kind = MeetingKind.SUBSEQUENT_AGM
    e.mode = MeetingMode.PHYSICAL
    e.state = MeetingState.PLANNED
    e.scheduled_date = Fact(DataState.PROVIDED, date(2026, 9, 25))
    return c


def first_agm():
    c = ordinary_meeting()
    c.declared.requirement.first_agm = Truth.YES
    c.declared.meeting.event.kind = MeetingKind.FIRST_AGM
    return c


def opc_action():
    c = AGMContext()
    c.declared.company.company_class = CompanyClass.OPC
    c.declared.company.opc = Truth.YES
    c.declared.meeting.event.kind = MeetingKind.OPC_MEMBER_ACTION
    return c


def extension_application():
    c = ordinary_meeting()
    c.declared.requirement.extension.applied = Truth.YES
    return c


def shorter_notice():
    c = ordinary_meeting()
    n = c.declared.meeting.notice
    n.shorter_notice = Truth.YES
    n.consent.eligible_members = Fact(DataState.PROVIDED, 100)
    n.consent.consenting_members = Fact(DataState.PROVIDED, 94)
    n.consent.declared_percent = Fact(DataState.PROVIDED, Decimal('95'))
    return c


def adjourned_meeting():
    c = ordinary_meeting()
    c.declared.meeting.event.state = MeetingState.ADJOURNED
    c.declared.meeting.event.actual_date = Fact(DataState.PROVIDED, date(2026, 9, 25))
    child = DeclaredMeeting()
    child.event.event_id = 'agm-2026-adjourned'
    child.event.parent_event_id = Fact(DataState.PROVIDED, 'agm-2026')
    child.event.scheduled_date = Fact(DataState.PROVIDED, date(2026, 10, 2))
    c.declared.related_meetings.rows.append(child)
    return c


def not_held():
    c = ordinary_meeting()
    c.declared.meeting.event.state = MeetingState.NOT_HELD
    return c


def virtual_meeting():
    c = ordinary_meeting()
    c.declared.meeting.event.mode = MeetingMode.VC_OAVM
    return c


FACTORIES = {f.__name__: f for f in (
    ordinary_meeting, first_agm, opc_action, extension_application,
    shorter_notice, adjourned_meeting, not_held, virtual_meeting, AGMContext,
)}
