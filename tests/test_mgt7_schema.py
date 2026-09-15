import json
from dataclasses import asdict, FrozenInstanceError
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from domains.mca.compliance.mgt7 import AnnualReturnContext
from domains.mca.compliance.mgt7.schema import (
    AGMState, AnnualReturnForm, Completeness, DataState, EvidenceSchedule, Fact,
    LegalGateID, Money, MovementKind, Schedule, SecurityMovement, Truth,
)
from core.models import ExtractedField
from mgt7_fixtures import FACTORIES, multiple_share_classes, partly_paid_shares, director_changes


@pytest.mark.parametrize('factory', FACTORIES.values(), ids=FACTORIES.keys())
def test_fixture_contract_leaves_decisions_unevaluated(factory):
    context = factory()
    assert isinstance(context, AnnualReturnContext)
    assert context.applicability.expected_form is AnnualReturnForm.UNRESOLVED
    assert context.applicability.implementation_status == 'NOT_IMPLEMENTED'
    assert context.deadline.statutory_due_date is None
    assert context.deadline.late is Truth.UNKNOWN
    assert context.deadline.legal_filing_possibility == 'UNKNOWN'
    assert {g.gate_id for g in context.legal.gates} == set(LegalGateID)
    assert all(g.status == 'NEEDS_LEGAL_REVIEW' and g.future_outcome_if_material == 'REVIEW'
               for g in context.legal.gates)


@pytest.mark.parametrize('enum,value', [(Truth, 'UNKNOWN'), (AGMState, 'NOT_REQUIRED'),
                                       (AnnualReturnForm, 'UNRESOLVED')])
def test_explicit_enum_values(enum, value):
    assert enum(value).value == value
    with pytest.raises(ValueError):
        enum('invented')


def test_money_precision_and_date_preserved():
    value = Money(Decimal('12345678901234567890.0100'))
    assert asdict(value)['amount'].as_tuple() == Decimal('12345678901234567890.0100').as_tuple()
    assert value.currency == 'INR' and value.unit == 'RUPEES'
    with pytest.raises(TypeError):
        Money(0.1)
    assert isinstance(FACTORIES['ordinary_mgt7']().evaluation_date, date)


def test_zero_missing_unknown_and_not_applicable_are_distinct():
    facts = [Fact(DataState.PROVIDED, Money(Decimal('0'))), Fact(),
             Fact(DataState.UNKNOWN), Fact(DataState.NOT_APPLICABLE)]
    assert len({f.state for f in facts}) == 4
    assert facts[0].value.amount == 0
    assert all(f.value is None for f in facts[1:])
    nil = Schedule([], DataState.PROVIDED, Completeness.COMPLETE, 0)
    missing = Schedule()
    assert nil.rows == missing.rows
    assert nil.state != missing.state and nil.completeness != missing.completeness


def test_multiple_classes_and_joint_holding_are_not_flattened():
    facts = multiple_share_classes().declared
    assert {s.class_id for s in facts.capital.classes.rows} == {'EQ', 'PREF'}
    assert facts.holdings.rows[1].member_ids == ['M1', 'M2']
    assert facts.holdings.rows[1].closing_shares == 100


def test_partly_paid_and_transfer_representation_has_no_automatic_capital_effect():
    facts = partly_paid_shares().declared
    assert facts.holdings.rows[0].paid_up_per_share.value.amount == Decimal('4.50')
    assert facts.capital.classes.rows[0].nominal_value_per_share.value.amount == Decimal('10')
    before = asdict(facts.capital.classes)
    facts.capital.movements.rows.append(SecurityMovement('T1', 'EQ', MovementKind.TRANSFER,
                                                         share_count=10, from_holding_id='H1',
                                                         to_holding_id='H2'))
    assert asdict(facts.capital.classes) == before
    assert {'ALLOTMENT', 'TRANSFER', 'TRANSMISSION', 'CANCELLATION', 'OTHER'} <= {v.value for v in MovementKind}


def test_director_changes_and_kmp_without_din():
    facts = director_changes().declared
    assert facts.directors.rows[0].present_at_closing is Truth.NO
    assert facts.directors.rows[1].present_at_opening is Truth.NO
    assert len(facts.personnel_changes.rows) == 2
    assert facts.kmp.rows[0].din is None


def test_evidence_is_independent_and_keeps_conflicts_and_completeness():
    context = FACTORIES['ordinary_mgt7']()
    original = context.declared.company.cin
    candidates = [ExtractedField('cin', 'different-A', 'draft', 0.9),
                  ExtractedField('cin', 'different-B', 'register', 0.4)]
    context.evidence.observations['company.cin'] = candidates
    context.evidence.schedules.append(EvidenceSchedule('draft', 'members',
        Schedule([{'cin': candidates[0]}], DataState.PROVIDED, Completeness.INCOMPLETE)))
    assert context.declared.company.cin == original
    assert len(context.evidence.observations['company.cin']) == 2
    assert context.evidence.schedules[0].rows.completeness is Completeness.INCOMPLETE
    other = AnnualReturnContext()
    assert not other.evidence.observations and not other.declared.members.rows
    with pytest.raises(FrozenInstanceError):
        context.legal.gates[0].status = 'LEGAL_VERIFIED'


def test_meeting_population_and_counts_are_separate():
    facts = FACTORIES['ordinary_mgt7']().declared
    meeting = facts.meetings.rows[0]
    assert meeting.eligible_participant_ids.rows == ['D1']
    assert meeting.attendance.rows[0].attended is Truth.YES
    assert facts.meetings.declared_count == 1
    assert meeting.declared_attendance_count is None


def test_opc_and_ambiguous_classification_keep_material_legal_gates():
    opc = FACTORIES['opc_unresolved_deadline']()
    assert opc.declared.agm.state is AGMState.NOT_REQUIRED
    assert opc.declared.agm.actual_date is None
    assert opc.deadline.review_gate_ids == [LegalGateID.OPC_DEADLINE]
    ambiguous = FACTORIES['threshold_ambiguous']()
    assert ambiguous.declared.classification.classification_date is None
    assert ambiguous.declared.classification.declared_small_company is Truth.UNKNOWN
    assert next(g for g in ambiguous.legal.gates if g.gate_id == LegalGateID.THRESHOLD_TIMING).relevance is Truth.YES


def test_json_integrity_and_phase1_provenance():
    root = Path(__file__).resolve().parents[1]
    module = root / 'domains/mca/compliance/mgt7'
    sources = json.loads((module / 'sources.json').read_text())
    phase1 = json.loads((root / 'domains/mca/legal/mgt7/source_manifest.json').read_text())
    source_ids = {s['source_id'] for s in sources['sources']}
    assert len(source_ids) == len(sources['sources'])
    expected = {s['source_id']: s for s in phase1['sources']}
    for source in sources['sources']:
        original = expected[source['source_id']]
        assert source['sha256'] == original['sha256']
        assert source['url'] == original['url']
        assert (root / source['local_file']).is_file()
    gate_ids = {g['gate_id'] for g in sources['legal_review_gates']}
    assert gate_ids == {g.value for g in LegalGateID} and len(gate_ids) == 12
    legal_text = (root / 'domains/mca/legal/mgt7/phase1_legal_verification.md').read_text()
    phase1_gate_ids = {line.split('|')[1].strip() for line in legal_text.splitlines()
                      if line.startswith('| LR-')}
    assert gate_ids == phase1_gate_ids
    assert all(g['status'] == 'NEEDS_LEGAL_REVIEW' and g['future_outcome_if_material'] == 'REVIEW'
               for g in sources['legal_review_gates'])
    rules = json.loads((module / 'rule_inventory.json').read_text())['rules']
    profiles = json.loads((module / 'document_profiles.json').read_text())['profiles']
    assert len({r['rule_id'] for r in rules}) == len(rules) == 36
    for record in rules + profiles:
        assert set(record['source_ids']) <= source_ids
        assert set(record['review_gate_ids']) <= gate_ids
        assert record['implementation_status'] in {'NOT_IMPLEMENTED', 'IMPLEMENTED'}
    assert all(not r['operational'] for r in rules)
    assert all(r['legal_status'] in {'NEEDS_LEGAL_REVIEW', 'LEGAL_VERIFIED'}
               for r in rules if r['review_gate_ids'])
    mandatory = [p['profile_id'] for p in profiles if p['legal_attachment_requirement'] == 'MANDATORY']
    assert mandatory == ['REGISTERED_OFFICE_PHOTOGRAPH']
