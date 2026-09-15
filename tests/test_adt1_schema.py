"""Phase 2 contract tests: no legal evaluator or readiness expectations."""

from dataclasses import FrozenInstanceError, asdict, is_dataclass
from datetime import date
from decimal import Decimal
from typing import get_type_hints

import pytest
import domains.mca.compliance.adt1.schema as schema

from core.models import DocumentRecord, ExtractedField
from domains.mca.compliance.adt1 import ADT1Context
from domains.mca.compliance.adt1.schema import (
    AGMStatus, ApplicabilityStatus, AppointmentType, Authority, Completeness,
    DataState, EndCondition, EvidenceObservation, Fact, FilingEvidence,
    FilingPossibility, LegalGateID, OrderFacts, Schedule, Truth,
)
from adt1_fixtures import (
    FACTORIES, cag_government_uncertainty, first_auditor_unresolved,
    individual_auditor, joint_auditors, missing_legal_facts, opc_member_appointment,
    ordinary_agm_appointment, reappointment, resignation_replacement, unknown_legal_facts,
)


def test_type_annotations_resolve_for_consumers_including_resolution_date():
    for value in vars(schema).values():
        if isinstance(value, type) and is_dataclass(value) and value.__module__ == schema.__name__:
            get_type_hints(value)
    assert get_type_hints(schema.Resolution)["date"] == date | None


@pytest.mark.parametrize("factory", FACTORIES.values(), ids=FACTORIES.keys())
def test_scenarios_never_evaluate_applicability_or_deadlines(factory):
    c = factory()
    assert isinstance(c, ADT1Context)
    assert c.applicability.status is ApplicabilityStatus.UNRESOLVED
    assert c.applicability.implementation_status == "NOT_IMPLEMENTED"
    assert c.applicability.triggering_event_id is None
    assert c.applicability.source_ids == []
    assert c.deadline.implementation_status == "NOT_IMPLEMENTED"
    assert c.deadline.anchor_date is None
    assert c.deadline.statutory_period_days is None
    assert c.deadline.statutory_due_date is None
    assert c.deadline.effective_due_date is None
    assert c.deadline.days_remaining is None
    assert c.deadline.days_late is None
    assert c.deadline.late_flag is Truth.UNKNOWN
    assert c.deadline.filing_still_possible is FilingPossibility.UNKNOWN
    assert c.deadline.readiness_policy_effect is None
    assert c.evidence.observations == []
    assert c.legal.clearance == "PARTIAL"
    assert {g.gate_id for g in c.legal.gates} == set(LegalGateID)
    assert all(g.status == "NEEDS_LEGAL_REVIEW" and g.future_outcome_if_material == "REVIEW"
               and g.relevance is Truth.UNKNOWN for g in c.legal.gates)


def test_missing_unknown_no_and_explicit_nil_do_not_collapse():
    missing = missing_legal_facts()
    unknown = unknown_legal_facts()
    assert missing.declared.event.number_of_auditors.state is DataState.MISSING
    assert unknown.declared.event.number_of_auditors.state is DataState.UNKNOWN
    assert missing.declared.government.government_company is Truth.UNKNOWN
    assert Truth.UNKNOWN != Truth.NO
    assert Fact(DataState.PROVIDED, 0).value == 0
    assert Fact(DataState.NOT_APPLICABLE).state is DataState.NOT_APPLICABLE
    nil = Schedule([], DataState.PROVIDED, Completeness.COMPLETE, 0)
    absent = Schedule()
    assert nil.rows == absent.rows
    assert nil.state != absent.state and nil.completeness != absent.completeness


def test_office_account_resolution_and_filing_dates_are_independent():
    c = ordinary_agm_appointment()
    e = c.declared.event
    a = e.auditors.rows[0]
    assert isinstance(e.decision_date, date)
    assert a.account_periods.rows[0].start < a.office.start_date
    assert e.board_recommendation.date < e.agm_resolution.date
    assert e.agm_resolution.date < c.declared.signatory.authorisation_resolution.date
    assert c.evaluation_date != c.requested_filing_date
    assert a.office.end_condition is EndCondition.SIXTH_AGM_CONCLUSION
    assert a.office.declared_end_date is None
    before = asdict(c.deadline)
    e.decision_date = date(2020, 1, 1)
    c.evaluation_date = date(2040, 1, 1)
    assert asdict(c.deadline) == before  # Even an obviously late-looking date is just stored.


def test_firm_signing_person_and_identifiers_are_separate_strings():
    c = ordinary_agm_appointment()
    identity = c.declared.event.auditors.rows[0].auditor
    assert identity.firm.name != identity.person.name
    assert identity.firm.frn == "000001N"
    assert identity.person.membership_number == "000001"
    assert identity.firm.pan != identity.person.pan
    assert c.declared.signatory.din == "00000001"
    assert c.declared.company.registered_office.postal_code == "000001"
    c.declared.classification.paid_up_capital_inr = Fact(DataState.PROVIDED, Decimal("0.00"))
    assert asdict(c.declared.classification)["paid_up_capital_inr"]["value"] == Decimal("0.00")
    individual = individual_auditor().declared.event.auditors.rows[0].auditor
    assert individual.firm.frn is None
    assert individual.person.membership_number == "000001"


def test_joint_auditors_keep_distinct_identity_tenure_and_recipient():
    c = joint_auditors()
    e = c.declared.event
    assert e.joint_auditors is Truth.YES
    assert e.number_of_auditors.value == 2
    a, b = e.auditors.rows
    assert a.auditor.auditor_id != b.auditor.auditor_id
    assert a.office.end_agm_ordinal != b.office.end_agm_ordinal
    assert a.intimation.recipient_auditor_id != b.intimation.recipient_auditor_id
    b.consent.received = Truth.NO
    assert a.consent.received is Truth.YES


def test_resignation_keeps_vacancy_board_and_member_events_distinct():
    e = resignation_replacement().declared.event
    transition = e.previous_auditors.rows[0]
    assert transition.resignation_letter_date < transition.resignation_effective_date
    assert transition.vacancy_date < transition.board_recommendation.date
    assert transition.board_recommendation.date < transition.member_approval.date
    assert e.decision_date != transition.member_approval.date
    assert transition.successor_auditor_ids == [e.auditors.rows[0].auditor.auditor_id]
    transition.resignation_adt3 = FilingEvidence("ADT-3", "00001234", date(2026, 9, 4))
    assert transition.previous_adt1.srn is None
    assert transition.resignation_adt3.accepted is Truth.UNKNOWN


def test_first_cag_and_opc_facts_do_not_imply_legal_decisions():
    first = first_auditor_unresolved()
    assert first.declared.event.appointing_authority is Authority.BOARD
    assert first.declared.event.auditors.rows[0].office.end_condition is EndCondition.FIRST_AGM_CONCLUSION
    cag = cag_government_uncertainty()
    assert cag.declared.government.government_company is Truth.YES
    assert cag.declared.government.accounts_subject_to_cag_appointed_audit is Truth.UNKNOWN
    assert cag.declared.event.appointing_authority is Authority.UNKNOWN
    opc = opc_member_appointment()
    meetings = opc.declared.event.meetings
    assert meetings.agm_status is AGMStatus.NOT_REQUIRED
    assert meetings.agm_date is None
    assert meetings.opc_member_signed_date == date(2026, 9, 1)
    assert meetings.opc_member_communication_date != meetings.opc_member_signed_date
    assert opc.deadline.anchor_date is None


def test_reappointment_history_is_not_a_new_tenure_calculation():
    c = reappointment()
    e = c.declared.event
    assert e.appointment_type is AppointmentType.AGM_REAPPOINTMENT
    a = e.auditors.rows[0]
    assert len(a.prior_tenures.rows) == 1
    assert a.previously_audited_company is Truth.YES
    assert a.office.declared_end_date is None
    assert a.eligibility.external_qualification_verified is Truth.UNKNOWN


def test_evidence_conflicts_do_not_overwrite_declarations_or_each_other():
    c = ordinary_agm_appointment()
    original = asdict(c.declared)
    c.documents.append(DocumentRecord("consent", "AUDITOR_CONSENT", uploaded=True))
    observations = [ExtractedField("cin", "different-A", "consent", .95, 1, "CIN A", "fixture"),
                    ExtractedField("cin", "different-B", "resolution", .40, 2, "CIN B", "fixture")]
    for item in observations:
        c.evidence.observations.append(EvidenceObservation(item.source_document, "company.cin", item,
                                                           c.declared.event.event_id, "A1"))
    assert asdict(c.declared) == original
    assert len(c.evidence.observations) == 2
    assert c.evidence.observations[1].extracted.confidence == .40
    assert c.evidence.observations[0].extracted.raw_text == "CIN A"
    assert c.documents[0].identified is False
    assert c.applicability.status is ApplicabilityStatus.UNRESOLVED


def test_order_filing_evidence_and_receipt_do_not_create_deadline():
    c = ADT1Context()
    c.declared.event.orders = Schedule([OrderFacts(
        "order-1", Authority.TRIBUNAL, date(2026, 8, 1), date(2026, 8, 3),
        date(2026, 8, 5), inc28=FilingEvidence("INC-28", "00009876", date(2026, 8, 6)),
    )], DataState.PROVIDED, Completeness.COMPLETE, 1)
    order = c.declared.event.orders.rows[0]
    assert order.dated != order.received_on != order.effective_on
    assert order.inc28.srn == "00009876"
    assert c.deadline.statutory_due_date is None


def test_instances_do_not_share_mutable_storage_and_gate_labels_are_fixed():
    a, b = ADT1Context(), ADT1Context()
    a.declared.event.orders.rows.append(OrderFacts("one"))
    a.applicability.unresolved_facts.append("authority")
    a.documents.append(DocumentRecord("d", "ADT1_DRAFT"))
    assert not b.declared.event.orders.rows and not b.applicability.unresolved_facts and not b.documents
    with pytest.raises(FrozenInstanceError):
        a.legal.gates[0].status = "CLEARED"
    with pytest.raises(ValueError):
        Authority("invented")
