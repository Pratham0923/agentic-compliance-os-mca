"""Offline source integrity and preliminary registry cross-reference contracts."""
import hashlib
import json
from pathlib import Path

from domains.mca.compliance.agm.schema import DocumentType, LegalGateID

ROOT = Path(__file__).resolve().parents[1]
LEGAL = ROOT / 'domains/mca/legal/agm'
MODULE = ROOT / 'domains/mca/compliance/agm'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def test_registry_references_and_review_gated_boundary():
    manifest = read(LEGAL / 'source_manifest.json')
    sources = read(MODULE / 'sources.json')
    assert sources['sources'] == manifest['sources']
    assert sources['legal_review_gates'] == manifest['legal_review_gates']
    source_ids = {r['source_id'] for r in sources['sources']}
    gates = {g['gate_id'] for g in sources['legal_review_gates']}
    assert gates == {g.value for g in LegalGateID}
    inventory = read(MODULE / 'rule_inventory.json')
    rules = inventory['rules']
    assert inventory['rule_count'] == len(rules) == 41
    assert len({r['rule_id'] for r in rules}) == len(rules)
    assert len({r['group'] for r in rules}) == 17
    assert inventory['implementation_status'] == 'IMPLEMENTED_WITH_REVIEW_GATES'
    assert sum(r['implementation_status'] == 'IMPLEMENTED' for r in rules) == 31
    assert sum(r['implementation_status'] == 'REVIEW_GATED' for r in rules) == 10
    assert all(r['validator_status'] == 'IMPLEMENTED' for r in rules)
    assert all(r['consistency_status'] in {'LEGAL_MATCH', 'LEGAL_AMBIGUITY', 'INTERNAL_POLICY_ONLY'} for r in rules)
    for row in rules + read(MODULE / 'document_profiles.json')['profiles']:
        assert row['implementation_status'] in {'IMPLEMENTED', 'REVIEW_GATED'}
        assert set(row['source_ids']) <= source_ids
        assert set(row['legal_review_gate_ids']) <= gates
    for row in rules:
        assert row['implementation_status'] == ('REVIEW_GATED' if row['review_gated_behavior'] else 'IMPLEMENTED')
        assert row['provenance_category'] in {'DIRECT_STATUTORY', 'DIRECT_RULE', 'DERIVED_VALIDATION',
                                             'INTERNAL_CONTROL', 'NEEDS_LEGAL_REVIEW'}
        assert isinstance(row['legal_review_required'], bool)
        if row['review_gated_behavior']:
            assert row['legal_review_required']
            assert row['legal_review_status'] == 'NEEDS_LEGAL_REVIEW'
            assert row['consistency_status'] == 'LEGAL_AMBIGUITY'
        assert set(row['outcomes']) == {'PASS', 'FAIL', 'REVIEW', 'NOT_APPLICABLE'}
        assert row['future_outcome_if_material_unresolved'] == 'REVIEW'
        for sid in row['source_ids']:
            source = next(s for s in sources['sources'] if s['source_id'] == sid)
            assert source['status'] == 'VERIFIED_WITH_LIMITS'


def test_profiles_match_schema_without_universal_document_mandates():
    profiles = read(MODULE / 'document_profiles.json')['profiles']
    assert {p['profile_id'] for p in profiles} == {d.value for d in DocumentType}
    assert all(p['unconditionally_mandatory'] is False for p in profiles)


def test_retained_source_hashes_and_rejected_authority():
    manifest = read(LEGAL / 'source_manifest.json')
    records = manifest['sources'] + manifest['supporting_artifacts']
    for record in records:
        if record.get('local_file'):
            path = LEGAL / record['local_file']
            data = path.read_bytes()
            assert hashlib.sha256(data).hexdigest() == record['sha256'], path
            assert len(data) == record['bytes'], path
            if path.suffix == '.pdf':
                assert data.startswith(b'%PDF'), path
        if record['status'].startswith('REJECTED'):
            assert record['verified_propositions'] == []
    shells = [r for r in records if r['status'] == 'REJECTED_APPLICATION_SHELL']
    assert len(shells) == 2
    assert all(g['status'] == 'NEEDS_LEGAL_REVIEW' for g in manifest['legal_review_gates'])
