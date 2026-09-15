"""Source traceability and inert Phase 2 contracts, not legal outcome tests."""
import ast
from datetime import date, datetime
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlparse

import pytest

from domains.mca.compliance.moa import schema as s

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / 'domains/mca/compliance/moa'
LEGAL = ROOT / 'domains/mca/legal/moa'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


REGISTRY = read(MODULE / 'sources.json')
MANIFEST = read(LEGAL / 'source_manifest.json')
INVENTORY = read(MODULE / 'rule_inventory.json')
PROFILES = read(MODULE / 'document_profiles.json')
SOURCE_IDS = {entry['source_id'] for entry in REGISTRY['sources']}
GATE_IDS = {gate.value for gate in s.LegalGateID}


def retained_path(relative):
    path = (LEGAL / relative).resolve()
    assert path.is_relative_to((LEGAL / 'sources').resolve())
    assert path.is_file()
    return path


def test_registries_mirror_manifest_without_promoting_clearance():
    assert REGISTRY['sources'] == MANIFEST['sources']
    assert REGISTRY['legal_review_gates'] == MANIFEST['legal_review_gates']
    assert REGISTRY['model_mappings'] == MANIFEST['model_mappings']
    assert REGISTRY['legal_clearance'] == MANIFEST['legal_clearance'] == 'PARTIAL'
    assert len(SOURCE_IDS) == len(REGISTRY['sources'])


@pytest.mark.parametrize('entry', REGISTRY['sources'], ids=lambda e: e['source_id'])
def test_official_source_is_retained_and_traceable(entry):
    assert re.fullmatch(r'MOA-S\d{2}', entry['source_id'])
    assert entry['authority'] and entry['title'] and entry['verified_propositions']
    assert urlparse(entry['source_url']).scheme == 'https'
    host = urlparse(entry['source_url']).hostname
    assert any(host == allowed or host.endswith('.' + allowed)
               for allowed in ('indiacode.nic.in', 'indiacode.gov.in', 'egazette.gov.in', 'mca.gov.in'))
    path = retained_path(entry['local_file'])
    data = path.read_bytes()
    assert data.startswith(b'%PDF')
    assert hashlib.sha256(data).hexdigest() == entry['sha256']
    assert len(data) == entry['bytes']
    assert datetime.fromisoformat(entry['retrieved_at']).tzinfo is not None
    assert date.fromisoformat(entry['retrieved_on']) <= date.fromisoformat(MANIFEST['verification_date'])
    for key in ('publication_date', 'notification_date', 'effective_from', 'electronic_gazette_identifier_date'):
        if entry[key] is not None:
            date.fromisoformat(entry[key])
    assert entry['publication_date_basis'] and entry['supersession_amendment_notes']
    assert entry['status'] == 'VERIFIED_WITH_LIMITS'
    assert entry['review_status'] == 'NEEDS_LEGAL_REVIEW'
    assert entry['locators'] and all(p > 0 for pages in entry['locators'].values() for p in pages)


def test_capture_index_covers_actual_bytes_and_separates_unused_material():
    entries = MANIFEST['captured_artifacts']
    assert len({e['local_file'] for e in entries}) == len(entries)
    assert {retained_path(e['local_file']) for e in entries} == {
        p.resolve() for p in (LEGAL / 'sources').iterdir() if p.is_file()}
    for entry in entries:
        data = retained_path(entry['local_file']).read_bytes()
        assert hashlib.sha256(data).hexdigest() == entry['sha256']
        assert len(data) == entry['bytes']
    unused = [e for e in entries if e['review_status'] != 'SEE_CURATED_SOURCE']
    assert unused and all(e['review_status'] == 'NOT_USED_AS_OPERATIVE_LEGAL_AUTHORITY' for e in unused)
    assert MANIFEST['unavailable_retrievals']
    assert all(e['retrieval_status'] == 'UNAVAILABLE' and e['error'] for e in MANIFEST['unavailable_retrievals'])
    assert all('NOT_' in e['status'] for e in MANIFEST['nonoperative_observations'])


def test_schedule_mapping_records_all_five_structures_without_form_conflation():
    mappings = REGISTRY['model_mappings']
    assert {m['schedule_model'] for m in mappings} == {'TABLE_A', 'TABLE_B', 'TABLE_C', 'TABLE_D', 'TABLE_E'}
    assert len({m['legal_structure'] for m in mappings}) == len(mappings) == 5
    for mapping in mappings:
        s.LegalStructure(mapping['legal_structure'])
        s.ScheduleModel(mapping['schedule_model'])
        s.LiabilityType(mapping['liability'])
        assert set(mapping['source_ids']) <= SOURCE_IDS
    assert 'SECTION8_INC13' not in {m.value for m in s.ScheduleModel}
    assert s.DocumentForm.SECTION8_INC13.value == 'SECTION8_INC13'


def test_legal_gates_cover_schema_and_never_claim_executable_routing():
    gates = REGISTRY['legal_review_gates']
    assert len(gates) == len(GATE_IDS)
    assert {g['gate_id'] for g in gates} == GATE_IDS
    for gate in gates:
        assert gate['unresolved_issue'] and set(gate['source_ids']) <= SOURCE_IDS
        assert gate['status'] == 'NEEDS_LEGAL_REVIEW'
        assert gate['relevance_default'] == 'UNKNOWN'
        assert gate['future_outcome_if_material_unresolved'] == 'REVIEW'
        assert gate['routing_implementation_status'] == 'NOT_IMPLEMENTED'


def test_rule_inventory_has_unique_stable_ids_and_references():
    rules = INVENTORY['rules']
    assert INVENTORY['rule_count'] == len(rules) == len({r['rule_id'] for r in rules})
    assert INVENTORY['implementation_status'] == 'PARTIAL_PHASE5_6'
    assert {r['group'] for r in rules} == {'APP', 'MOD', 'NAM', 'STA', 'OBJ', 'LIA', 'CAP', 'SUB', 'AUT', 'ALT', 'S08', 'OPC', 'FRM', 'DOC', 'XDC', 'MAN'}
    categories = {'DIRECT_STATUTORY', 'DIRECT_RULE', 'FORM_REQUIREMENT', 'DERIVED_VALIDATION', 'INTERNAL_CONTROL', 'NEEDS_LEGAL_REVIEW'}
    consistency = {'LEGAL_MATCH', 'IMPLEMENTATION_TOO_STRICT', 'IMPLEMENTATION_TOO_LENIENT', 'LEGAL_AMBIGUITY', 'OUTDATED_SOURCE', 'INTERNAL_POLICY_ONLY'}
    for rule in rules:
        assert re.fullmatch(r'MOA-[A-Z0-9]{3}-\d{3}', rule['rule_id'])
        assert rule['rule_id'].split('-')[1] == rule['group']
        assert rule['purpose'] and rule['provenance_category'] in categories
        assert set(rule['source_ids']) <= SOURCE_IDS
        if rule['provenance_category'] != 'INTERNAL_CONTROL':
            assert rule['source_ids']
        if rule['implementation_status'] == 'IMPLEMENTED':
            assert rule['entry_point'] and rule['entry_point'].startswith('domains.mca.compliance.moa.')
        elif rule['implementation_status'] == 'REVIEW_GATED':
            assert rule['legal_review_required'] and rule['entry_point'] is None
        else:
            assert rule['implementation_status'] == 'NOT_IMPLEMENTED' and rule['entry_point'] is None
        assert set(rule['outcomes']) == {'PASS', 'FAIL', 'REVIEW', 'NOT_APPLICABLE'}
        assert all(rule['outcomes'].values())
        assert set(rule['legal_review_gate_ids']) <= GATE_IDS
        assert rule['legal_review_required'] == bool(rule['legal_review_gate_ids'])
        if rule['legal_review_required']:
            assert rule['legal_review_status'] == 'NEEDS_LEGAL_REVIEW'
        assert rule['future_outcome_if_material_unresolved'] == 'REVIEW'
        assert rule['consistency_status'] in consistency and rule['consistency_scope']


def test_every_rule_is_explained_and_mandatory_control_is_wired():
    assert not [r for r in INVENTORY['rules'] if r['implementation_status'] == 'NOT_IMPLEMENTED']
    mandatory = next(r for r in INVENTORY['rules'] if r['rule_id'] == 'MOA-MAN-001')
    assert mandatory['implementation_status'] == 'IMPLEMENTED'
    assert mandatory['entry_point'] == 'domains.mca.compliance.moa.mandatory.evaluate_mandatory_completeness'


def test_document_profiles_cover_evidence_types_without_executing_requirements():
    profiles = PROFILES['profiles']
    assert {p['profile_id'] for p in profiles} == {d.value for d in s.DocumentType}
    assert len(profiles) == len({p['profile_id'] for p in profiles})
    for profile in profiles:
        assert set(profile['source_ids']) <= SOURCE_IDS
        assert set(profile['legal_review_gate_ids']) <= GATE_IDS
        assert profile['condition'] and profile['statutory_document_requirement']
        assert profile['form_requirement'] and profile['product_evidence_requirement']
        assert profile['unconditionally_mandatory'] is False
        assert profile['intake_implementation_status'] == profile['extraction_implementation_status'] == 'NOT_IMPLEMENTED'


def test_phase_two_has_no_legal_evaluator_or_pipeline_entry_point():
    assert {'__init__.py', 'schema.py', 'applicability.py', 'structure.py', 'alterations.py', 'document_intake.py', 'evidence_extraction.py'} <= {p.name for p in MODULE.glob('*.py')}
    tree = ast.parse((MODULE / 'schema.py').read_text(encoding='utf-8'))
    # Prevent legal calculations hiding in dataclass post-init/property methods.
    assert not any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) for n in ast.walk(tree))
    assert (ROOT / 'domains/mca/workflows/moa_pipeline.py').exists()
    for runner in ('run_compliance_demo.py', 'run_case.py'):
        assert 'domains.mca.compliance.moa' not in (ROOT / 'scripts' / runner).read_text(encoding='utf-8')
