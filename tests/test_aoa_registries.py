"""AOA registry integrity and phase-boundary tests, not legal validators."""
import ast
from datetime import date, datetime
import hashlib
import json
import importlib
from pathlib import Path
import re
from urllib.parse import urlparse

import pytest
from pypdf import PdfReader

from domains.mca.compliance.aoa import schema as s

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / 'domains/mca/compliance/aoa'
LEGAL = ROOT / 'domains/mca/legal/aoa'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


REGISTRY = read(MODULE / 'sources.json')
MANIFEST = read(LEGAL / 'source_manifest.json')
INVENTORY = read(MODULE / 'rule_inventory.json')
PROFILES = read(MODULE / 'document_profiles.json')['profiles']
SOURCE_IDS = {v['source_id'] for v in REGISTRY['sources']}
GATE_IDS = {v.value for v in s.LegalGateID}


def retained(relative):
    path = (LEGAL / relative).resolve()
    assert path.is_relative_to((LEGAL / 'sources').resolve())
    assert path.is_file()
    return path


def test_mirrors_do_not_promote_legal_clearance():
    for key in ('sources', 'model_mappings', 'legal_review_gates', 'legal_clearance', 'current_law_certified'):
        assert REGISTRY[key] == MANIFEST[key]
    assert MANIFEST['legal_clearance'] == 'PARTIAL'
    assert MANIFEST['current_law_certified'] is False
    assert len(SOURCE_IDS) == len(REGISTRY['sources'])


@pytest.mark.parametrize('entry', REGISTRY['sources'], ids=lambda e: e['source_id'])
def test_official_authority_integrity_and_provenance(entry):
    assert re.fullmatch(r'AOA-S\d{2}', entry['source_id'])
    for key in ('authority','title','verified_propositions','locators','supersession_amendment_notes','publication_date_basis'):
        assert entry[key]
    host = urlparse(entry['source_url']).hostname
    assert any(host == d or host.endswith('.' + d) for d in
               ('indiacode.nic.in', 'indiacode.gov.in', 'egazette.gov.in', 'mca.gov.in'))
    data = retained(entry['local_file']).read_bytes()
    assert data.startswith(b'%PDF')
    assert hashlib.sha256(data).hexdigest() == entry['sha256']
    assert len(data) == entry['bytes']
    assert datetime.fromisoformat(entry['retrieved_at']).tzinfo is not None
    assert date.fromisoformat(entry['retrieved_on']) <= date.fromisoformat(MANIFEST['verification_date'])
    for key in ('notification_date', 'publication_date', 'effective_from'):
        if entry[key] is not None:
            date.fromisoformat(entry[key])
    assert entry['status'] == 'VERIFIED_WITH_LIMITS'
    assert entry['review_status'] == 'NEEDS_LEGAL_REVIEW'
    page_count = len(PdfReader(retained(entry['local_file'])).pages)
    assert all(isinstance(p, int) and 1 <= p <= page_count
               for pages in entry['locators'].values() for p in pages)


def test_captured_artifacts_cover_every_source_file():
    artifacts = MANIFEST['captured_artifacts']
    assert len({a['local_file'] for a in artifacts}) == len(artifacts)
    assert {retained(a['local_file']) for a in artifacts} == {p.resolve() for p in (LEGAL / 'sources').iterdir() if p.is_file()}
    for a in artifacts:
        data = retained(a['local_file']).read_bytes()
        assert hashlib.sha256(data).hexdigest() == a['sha256']
        assert len(data) == a['bytes']
        assert set(a['source_ids']) <= SOURCE_IDS
    assert MANIFEST['unavailable_retrievals']
    assert all(r['error'] for r in MANIFEST['unavailable_retrievals'])


def test_mappings_reference_all_structures_and_separate_form_identity():
    mappings = REGISTRY['model_mappings']
    assert {v['schedule_model'] for v in mappings} == {v.value for v in s.ScheduleModel} - {'UNKNOWN','OTHER'}
    assert len({v['legal_structure'] for v in mappings}) == len(mappings) == 5
    for mapping in mappings:
        s.LegalStructure(mapping['legal_structure'])
        s.ScheduleModel(mapping['schedule_model'])
        assert set(mapping['source_ids']) <= SOURCE_IDS
        assert mapping['selection_implementation_status'] == 'NOT_IMPLEMENTED'
    assert 'SECTION8_EAOA_INC31' not in {v.value for v in s.ScheduleModel}


def test_legal_gates_are_complete_and_inert():
    gates = REGISTRY['legal_review_gates']
    assert {g['gate_id'] for g in gates} == GATE_IDS
    assert len(gates) == len(GATE_IDS)
    for gate in gates:
        assert gate['trigger'] and gate['clearance_required']
        assert gate['status'] == 'NEEDS_LEGAL_REVIEW'
        assert gate['future_outcome_if_material'] == 'REVIEW'
        assert gate['implementation_status'] == 'NOT_IMPLEMENTED'
        assert set(gate['source_ids']) <= SOURCE_IDS


def test_profiles_cover_document_types_without_implied_mandatory_status():
    assert {p['document_type'] for p in PROFILES} == {t.value for t in s.DocumentType}
    assert len({p['profile_id'] for p in PROFILES}) == len(PROFILES)
    for p in PROFILES:
        assert p['implementation_status'] == 'IMPLEMENTED'
        assert p['requirement_validation_status'] in ('IMPLEMENTED', 'REVIEW_GATED')
        assert p['required_when']
        assert p['identity_fields'] and p['evidence_fields'] and p['purpose']
        assert set(p['source_ids']) <= SOURCE_IDS


@pytest.mark.parametrize('rule', INVENTORY['rules'], ids=lambda r: r['rule_id'])
def test_rule_contract_and_references(rule):
    assert re.fullmatch(r'AOA-[A-Z][A-Z0-9]*-\d{3}', rule['rule_id'])
    assert rule['implementation_status'] in ('IMPLEMENTED', 'REVIEW_GATED')
    assert rule['validation_status'] == rule['implementation_status']
    module, name = rule['implementation_ref'].rsplit('.', 1)
    assert callable(getattr(importlib.import_module(module), name))
    assert rule['implementation_scope'] and rule['implementation_phase'] == 'PHASE_5_6'
    assert rule['purpose'] and rule['source_ids']
    assert set(rule['source_ids']) <= SOURCE_IDS
    assert set(rule['legal_gate_ids']) <= GATE_IDS
    assert rule['legal_review_required'] == bool(rule['legal_gate_ids'])
    assert rule['provenance_category'] in {'STATUTORY','PRESCRIBED_RULE','PRESCRIBED_FORM',
        'ADOPTED_MODEL','OPTIONAL','COMPANY_SPECIFIC','CROSS_DOCUMENT','DOCUMENT_READINESS'}
    assert rule['consistency_status'] in set(INVENTORY['consistency_status_values'])
    assert set(rule['intended_outcomes']) == {'PASS','FAIL','REVIEW','NA'}
    assert all(rule['intended_outcomes'].values())


def test_inventory_covers_requested_groups_and_has_unique_stable_ids():
    rules = INVENTORY['rules']
    assert len({r['rule_id'] for r in rules}) == len(rules) == INVENTORY['rule_count']
    assert {r['group'] for r in rules} == {'APP','MODEL','PRIVATE','CAPITAL','TRANSFER',
        'MEETING','BOARD','FINANCIAL','ENTRENCH','ALTER','CONVERT','OPC','SEC8','FORM','MOA','STRUCT','COMPLETE'}
    assert INVENTORY['implementation_status'] == 'COMPLETE_WITH_REVIEW_GATES'
    assert sum(r['implementation_status'] == 'IMPLEMENTED' for r in rules) == INVENTORY['implemented_rule_count']
    assert sum(r['implementation_status'] == 'REVIEW_GATED' for r in rules) == INVENTORY['review_gated_rule_count']
    assert INVENTORY['not_implemented_rule_count'] == 0
    assert not any(r['implementation_status'] == 'NOT_IMPLEMENTED' for r in rules)


def test_aoa_module_boundary_and_phase56_files():
    assert {p.name for p in MODULE.iterdir() if p.is_file()} == {
        '__init__.py','schema.py','document_profiles.json','rule_inventory.json','sources.json','README.md',
        'applicability.py','structure.py','alterations.py','document_intake.py','evidence_extraction.py',
        'validators.py','cross_validators.py','document_validators.py','mandatory.py'}
    for path in MODULE.glob('*.py'):
        tree = ast.parse(path.read_text(encoding='utf-8'))
        if path.name == 'schema.py':
            assert not any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) for n in ast.walk(tree))
        imports = [n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
        assert not any(m and m.startswith(('services.', 'agents.')) for m in imports)


def test_all_aoa_json_is_well_formed():
    paths = list(MODULE.glob('*.json')) + list(LEGAL.rglob('*.json'))
    for path in paths:
        assert isinstance(read(path), (dict, list))
