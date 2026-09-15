"""Schema storage tests only. No Phase 3 legal outcomes."""
from dataclasses import fields, is_dataclass
from decimal import Decimal
from typing import get_type_hints

import pytest

from domains.mca.compliance.aoa import schema as s
from aoa_fixtures import FACTORIES, ordinary_private, altered_aoa, moa_inconsistency


@pytest.mark.parametrize('factory', FACTORIES.values(), ids=FACTORIES.keys())
def test_fixture_construction_does_not_decide_law(factory):
    c = factory()
    assert c.implementation_status == 'NOT_IMPLEMENTED'
    assert c.declared.moa_consistency.comparability == 'UNRESOLVED'
    assert not c.evidence.observations and not c.evidence.conflicts
    assert {g.gate_id for g in c.legal_gates} == set(s.LegalGateID)
    assert all(g.relevance == s.Truth.UNKNOWN and g.status == 'NEEDS_LEGAL_REVIEW'
               and g.future_outcome_if_material == 'REVIEW' for g in c.legal_gates)
    assert not hasattr(c, 'readiness') and not hasattr(c, 'findings')


def test_annotations_resolve_and_nested_defaults_are_independent():
    for cls in vars(s).values():
        if isinstance(cls, type) and is_dataclass(cls) and cls.__module__ == s.__name__:
            get_type_hints(cls)
    left, right = s.AOACase(), s.AOACase()
    left.declared.articles.groups.rows.append(s.Article())
    left.legal_gates[0].source_ids.append('synthetic-source')
    assert right.declared.articles.groups.rows == []
    assert right.legal_gates[0].source_ids == []


def test_fact_states_do_not_collapse_nil_missing_unknown_unresolved():
    assert s.Fact().state == s.DataState.UNKNOWN
    states = [s.Fact(state) for state in s.DataState]
    assert {f.state.value for f in states} == {'PROVIDED','MISSING','UNKNOWN','UNRESOLVED','NOT_APPLICABLE'}
    zero = s.Fact(s.DataState.PROVIDED, 0)
    assert zero.value == 0 and zero.state != s.DataState.MISSING
    assert s.Schedule().completeness == s.Completeness.UNKNOWN
    assert s.Schedule(completeness=s.Completeness.COMPLETE).rows == []


def test_company_model_adoption_and_groups_are_independent():
    c = s.Company(company_class=s.CompanyClass.PRIVATE, opc=s.Truth.YES)
    assert c.legal_structure == s.LegalStructure.UNKNOWN and c.section8 == s.Truth.UNKNOWN
    a = s.Articles(adoption=s.ModelAdoption.NOT_ADOPTED)
    assert a.declared_model == s.ScheduleModel.UNKNOWN
    assert a.groups.rows == [] and a.groups.completeness == s.Completeness.UNKNOWN
    assert 'mandatory' not in {f.name for f in fields(s.Article)}


def test_inconsistent_and_missing_inputs_are_preserved():
    mismatch = FACTORIES['inconsistent_model']()
    assert mismatch.declared.company.legal_structure == s.LegalStructure.LIMITED_BY_SHARES
    assert mismatch.declared.articles.declared_model == s.ScheduleModel.TABLE_H
    missing = FACTORIES['missing_private_restriction']()
    restriction = missing.declared.articles.private_restrictions.public_invitation_securities
    assert restriction.present == s.Truth.NO and restriction.text.state == s.DataState.MISSING
    assert missing.declared.company.member_count.value == 2


def test_filing_does_not_populate_registration_or_effectiveness():
    c = altered_aoa()
    a = c.declared.alterations.rows[0]
    assert a.filings.rows[0].submitted_on.value is not None
    assert a.filings.rows[0].registered == s.Truth.UNKNOWN
    assert a.filings.rows[0].registered_on.value is None
    assert a.claimed_effective_date.value is None
    assert c.declared.related_articles.rows[0].articles_id == a.previous_articles_id
    assert c.declared.articles.articles_id == a.amended_articles_id


def test_moa_snapshots_preserve_distinct_capital_without_comparing():
    c = moa_inconsistency()
    assert c.declared.moa_consistency.moa.authorised_capital.value.amount == Decimal('100000')
    assert c.declared.moa_consistency.aoa.authorised_capital.value.amount == Decimal('200000')
    assert c.declared.moa_consistency.comparability == 'UNRESOLVED'


def test_independent_observations_and_conflicts_do_not_rewrite_declarations():
    c = ordinary_private()
    ref = s.EvidenceRef('doc-aoa', 'aoa-original', 2, 'members article')
    c.evidence.observations.append(s.EvidenceObservation('obs-1', 'company.member_count',
        s.Fact(s.DataState.PROVIDED, 5, [ref]), ref, 'five members', 'synthetic'))
    c.evidence.conflicts.append(s.EvidenceConflict('company.member_count', 'aoa-original', ['obs-1']))
    assert c.declared.company.member_count.value == 2
    assert c.evidence.conflicts[0].status == 'UNRESOLVED'
    assert c.documents.rows[0].identified_type == s.DocumentType.UNKNOWN
    assert c.documents.rows[0].identified == s.Truth.UNKNOWN


def test_stage_and_approval_are_stored_without_inference():
    later = FACTORIES['entrenchment_later']().declared.articles.entrenchment
    formation = FACTORIES['entrenchment_incorporation']().declared.articles.entrenchment
    assert later.stage == s.EntrenchmentStage.LATER_INSERTION
    assert later.all_members_agreed == s.Truth.YES
    assert later.registrar_notice.registered == s.Truth.UNKNOWN
    assert formation.stage == s.EntrenchmentStage.INCORPORATION
    assert formation.all_members_agreed == s.Truth.UNKNOWN


def test_member_count_and_limit_remain_distinct():
    c = ordinary_private()
    c.declared.company.member_count.value = 201
    assert c.declared.company.section268_count.value == 2
    assert c.declared.articles.private_restrictions.stated_member_limit.value == 200
    assert c.declared.company.member_count_basis.state == s.DataState.UNKNOWN


def test_gate_and_phase_status_cannot_be_supplied_as_cleared():
    with pytest.raises(TypeError):
        s.LegalReviewGate(s.LegalGateID.OPC, status='CLEARED')
    with pytest.raises(TypeError):
        s.AOACase(implementation_status='IMPLEMENTED')
