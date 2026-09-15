"""Storage boundaries only: no applicability, deadline or readiness engine."""
from dataclasses import is_dataclass
from datetime import date
from typing import get_type_hints

import pytest
import domains.mca.compliance.agm.schema as s
from agm_fixtures import FACTORIES, adjourned_meeting, extension_application, shorter_notice


@pytest.mark.parametrize('factory', FACTORIES.values(), ids=FACTORIES.keys())
def test_declarations_never_evaluate_or_extract(factory):
    c = factory()
    assert c.applicability.status == s.ApplicabilityStatus.UNRESOLVED
    assert c.applicability.implementation_status == 'NOT_IMPLEMENTED'
    assert c.deadline.implementation_status == 'NOT_IMPLEMENTED'
    assert c.deadline.statutory_due_date is None
    assert c.deadline.extended_due_date is None
    assert c.deadline.historical_breach == s.Truth.UNKNOWN
    assert c.evidence.observations == []
    assert c.findings == []
    assert {g.gate_id for g in c.legal_gates} == set(s.LegalGateID)
    assert all(g.status == 'NEEDS_LEGAL_REVIEW' and g.relevance == s.Truth.UNKNOWN
               and g.future_outcome_if_material == 'REVIEW' for g in c.legal_gates)


def test_all_storage_annotations_resolve():
    for cls in vars(s).values():
        if isinstance(cls, type) and is_dataclass(cls) and cls.__module__ == s.__name__:
            get_type_hints(cls)


def test_unknown_missing_nil_and_complete_empty_are_distinct():
    assert s.Fact().state == s.DataState.UNKNOWN
    assert s.Fact(s.DataState.MISSING).state != s.DataState.UNKNOWN
    assert s.Fact(s.DataState.PROVIDED, 0).value == 0
    assert s.Fact(s.DataState.NOT_APPLICABLE).state != s.DataState.MISSING
    assert s.Schedule().completeness == s.Completeness.UNKNOWN
    assert s.Schedule(completeness=s.Completeness.COMPLETE).rows == []


def test_contexts_and_adjournment_records_do_not_share_mutable_state():
    a, b = adjourned_meeting(), adjourned_meeting()
    child = a.declared.related_meetings.rows[0]
    child.notice.recipients.rows.append(s.NoticeRecipient())
    assert a.declared.meeting.notice.recipients.rows == []
    assert b.declared.related_meetings.rows[0].notice.recipients.rows == []
    assert child.event.parent_event_id.value == a.declared.meeting.event.event_id
    assert child.event.actual_date.value is None
    assert a.declared.meeting.event.actual_date.value == date(2026, 9, 25)


def test_conflicting_evidence_does_not_overwrite_declaration():
    c = adjourned_meeting()
    ref = s.EvidenceRef('minutes-1', 'agm-2026', 2, 'meeting date')
    c.evidence.observations.append(s.EvidenceObservation(
        field_path='meeting.event.actual_date',
        value=s.Fact(s.DataState.PROVIDED, date(2026, 9, 26)), reference=ref))
    c.documents.rows.append(s.EvidenceDocument(document_id='minutes-1',
        event_ids=['agm-2026'], supplied=s.Truth.YES))
    assert c.declared.meeting.event.actual_date.value == date(2026, 9, 25)
    assert c.documents.rows[0].identified == s.Truth.UNKNOWN
    assert c.findings == []


def test_application_is_not_grant_and_consent_is_not_recalculated():
    assert extension_application().declared.requirement.extension.granted == s.Truth.UNKNOWN
    c = shorter_notice()
    assert c.declared.meeting.notice.consent.consenting_members.value == 94
    assert c.declared.meeting.notice.consent.declared_percent.value == 95
    assert c.findings == []
