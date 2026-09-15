"""Storage contracts only; no legal outcome assertions or schema calculations."""
from dataclasses import is_dataclass
from decimal import Decimal
from typing import get_type_hints

import pytest
from domains.mca.compliance.moa import schema as s
from moa_fixtures import FACTORIES, valid_private, objects_alteration, interstate_alteration


@pytest.mark.parametrize('factory', FACTORIES.values(), ids=FACTORIES.keys())
def test_construction_is_inert(factory):
    c = factory()
    assert c.applicability.status == s.ApplicabilityStatus.UNRESOLVED
    assert c.applicability.assessed_model == s.ScheduleModel.UNKNOWN
    assert c.applicability.implementation_status == 'NOT_IMPLEMENTED'
    assert c.alteration_assessment.implementation_status == 'NOT_IMPLEMENTED'
    assert c.alteration_assessment.effective_date is None
    assert not c.findings and not c.evidence.observations and not c.evidence.conflicts
    assert {g.gate_id for g in c.legal_gates} == set(s.LegalGateID)
    assert all(g.status == 'NEEDS_LEGAL_REVIEW' and g.future_outcome_if_material == 'REVIEW' for g in c.legal_gates)


@pytest.mark.parametrize('fixture,structure,model', [
    ('valid_private_shares', s.LegalStructure.LIMITED_BY_SHARES, s.ScheduleModel.TABLE_A),
    ('guarantee_without_capital', s.LegalStructure.GUARANTEE_WITHOUT_SHARE_CAPITAL, s.ScheduleModel.TABLE_B),
    ('guarantee_with_capital', s.LegalStructure.GUARANTEE_WITH_SHARE_CAPITAL, s.ScheduleModel.TABLE_C),
    ('unlimited_without_capital', s.LegalStructure.UNLIMITED_WITHOUT_SHARE_CAPITAL, s.ScheduleModel.TABLE_D),
    ('unlimited_with_capital', s.LegalStructure.UNLIMITED_WITH_SHARE_CAPITAL, s.ScheduleModel.TABLE_E),
])
def test_model_selection_is_declared_fact_only(fixture, structure, model):
    c = FACTORIES[fixture]()
    assert c.declared.company.legal_structure == structure
    assert c.declared.memorandum.declared_model == model
    assert c.applicability.assessed_model == s.ScheduleModel.UNKNOWN


def test_annotations_resolve():
    for cls in vars(s).values():
        if isinstance(cls, type) and is_dataclass(cls) and cls.__module__ == s.__name__:
            get_type_hints(cls)


def test_company_types_and_legal_structure_are_independent():
    c = s.Company(company_class=s.CompanyClass.OPC)
    assert c.legal_structure == s.LegalStructure.UNKNOWN
    assert c.opc == c.section8 == s.Truth.UNKNOWN
    assert s.Company().stage == s.CompanyStage.UNKNOWN


def test_missing_unknown_nil_and_not_applicable_are_distinct():
    assert s.Fact().state == s.DataState.UNKNOWN
    assert s.Fact(s.DataState.MISSING).state != s.DataState.UNKNOWN
    assert s.Fact(s.DataState.PROVIDED, 0).value == 0
    assert s.Schedule().completeness == s.Completeness.UNKNOWN
    assert s.Schedule(completeness=s.Completeness.COMPLETE).rows == []
    assert s.Fact(s.DataState.NOT_APPLICABLE).state != s.DataState.MISSING


def test_capital_mismatch_is_preserved_without_calculation():
    c = FACTORIES['capital_mismatch']()
    cap = c.declared.memorandum.capital
    assert cap.authorised_capital.value.amount == Decimal('99999')
    assert cap.share_classes.rows[0].stated_class_capital.value.amount == Decimal('100000')
    assert cap.share_classes.rows[0].number_of_shares.value == 10000
    assert cap.share_classes.rows[0].face_value.value.amount == Decimal('10')
    assert cap.declared_arithmetic_consistent == s.Truth.UNKNOWN


def test_subscribers_witness_and_nominee_are_distinct():
    c = FACTORIES['valid_opc']()
    sub = c.declared.memorandum.subscription
    assert len(sub.subscribers.rows) == 1
    assert sub.witnesses.rows[0].subscriber_ids == ['subscriber-1']
    assert sub.opc_nominee.name.value == 'Synthetic Nominee'
    assert sub.subscribers.rows[0].authentication.mode == s.AuthenticationMode.DIGITAL_SIGNATURE


def test_alteration_filing_is_not_registration_or_effectiveness():
    c = objects_alteration()
    a = c.declared.alterations.rows[0]
    assert a.filed_on.value is not None and a.registered == s.Truth.UNKNOWN
    assert a.registered_on.value is None and a.claimed_effective_date.value is None
    assert c.alteration_assessment.effective_date is None
    assert interstate_alteration().declared.alterations.rows[0].approvals.rows[0].granted == s.Truth.UNKNOWN


def test_evidence_provenance_and_conflicts_do_not_rewrite_declarations():
    c = valid_private()
    ref = s.EvidenceRef('doc-1', 'moa-original', 2, 'capital clause', 'equity-1')
    c.evidence.observations.extend([
        s.EvidenceObservation('obs-1', 'capital.authorised_capital', s.Fact(s.DataState.PROVIDED, s.Money(Decimal('50000'), 'INR')), ref,
                              'Capital 50000', 0.8, 'synthetic', [s.Money(Decimal('50000'), 'INR')]),
        s.EvidenceObservation(observation_id='obs-2', field_path='capital.authorised_capital', reference=ref)])
    c.evidence.conflicts.append(s.EvidenceConflict('capital.authorised_capital', 'moa-original', observation_ids=['obs-1', 'obs-2']))
    assert c.declared.memorandum.capital.authorised_capital.value.amount == Decimal('100000')
    assert c.evidence.conflicts[0].status == 'UNRESOLVED'
    assert c.documents.rows[0].identified == s.Truth.UNKNOWN
    assert not c.findings


def test_mutable_containers_are_isolated():
    a, b = valid_private(), valid_private()
    a.declared.memorandum.subscription.subscribers.rows[0].shares.rows.clear()
    a.legal_gates[0].source_ids.append('MOA-S01')
    assert b.declared.memorandum.subscription.subscribers.rows[0].shares.rows
    assert not b.legal_gates[0].source_ids
    assert not s.MOAContext().documents.rows


def test_section8_form_overlay_does_not_replace_schedule_table():
    c = FACTORIES['section8_review']()
    assert c.declared.company.section8 == s.Truth.YES
    assert c.declared.memorandum.declared_model == s.ScheduleModel.TABLE_A
    assert c.declared.memorandum.document_form == s.DocumentForm.SECTION8_INC13
    assert c.declared.company.section8_licence.granted == s.Truth.UNKNOWN


def test_guarantee_and_unlimited_clause_models_preserve_conditional_facts():
    guarantee = FACTORIES['guarantee_without_capital']().declared.memorandum
    assert guarantee.liability.guarantee.maximum_contribution.value.amount == Decimal('1000')
    assert guarantee.liability.guarantee.former_member_period_text.state == s.DataState.PROVIDED
    assert guarantee.capital.present == s.Truth.NOT_APPLICABLE
    assert all(sub.shares.completeness == s.Completeness.NOT_APPLICABLE for sub in guarantee.subscription.subscribers.rows)
    unlimited = FACTORIES['unlimited_with_capital']().declared.memorandum
    assert unlimited.liability.liability_type == s.LiabilityType.UNLIMITED
    assert unlimited.capital.authorised_capital.value.amount == Decimal('100000')


def test_multiple_classes_and_entity_authority_can_be_stored_without_assessment():
    c = valid_private()
    c.declared.memorandum.capital.share_classes.rows.append(s.ShareClass('preference-1', kind=s.ShareKind.PREFERENCE))
    subscriber = c.declared.memorandum.subscription.subscribers.rows[0]
    subscriber.kind = s.PersonKind.BODY_CORPORATE
    subscriber.representative_authority = s.AuthorityRecord('board-authority', reference=s.Fact(s.DataState.PROVIDED, 'SYNTHETIC-ORDER'))
    assert subscriber.representative_authority.granted == s.Truth.UNKNOWN
    assert c.declared.memorandum.capital.share_classes.rows[1].face_value.state == s.DataState.UNKNOWN
    assert not c.findings
