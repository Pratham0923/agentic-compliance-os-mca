from copy import deepcopy
from dataclasses import asdict
from datetime import date
from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys

from domains.mca.compliance.aoa import schema as s
from domains.mca.compliance.aoa.mandatory import evaluate_mandatory_completeness, expected_slots
from domains.mca.compliance.aoa.validators import finding
from domains.mca.workflows.case_assessment import assess_case, safe_value
from domains.mca.workflows.aoa_pipeline import run_aoa_pipeline
from tests.aoa_fixtures import (altered_aoa, conversion, entrenchment, guarantee, inconsistent_model,
                                missing_private_restriction, ordinary_private,
                                ordinary_public, ready_ordinary, section8, unlimited)
from tests.aoa_phase34_fixtures import ORDINARY, write_pdf


def valid(factory=ordinary_private):
    case = factory()
    company, articles = case.declared.company, case.declared.articles
    company.special_act_or_exemption = s.Truth.NO
    company.subsidiary_of_nonprivate_company = s.Truth.NO
    articles.adoption = s.ModelAdoption.WHOLLY
    if articles.entrenchment.present == s.Truth.UNKNOWN:
        articles.entrenchment.present = s.Truth.NO
    articles.groups.state = s.DataState.PROVIDED
    articles.groups.completeness = s.Completeness.COMPLETE
    for row in articles.groups.rows:
        row.present = s.Truth.YES
    document = case.documents.rows[0]
    document.identified = s.Truth.YES
    document.identified_type = document.declared_type
    document.completeness = s.Completeness.COMPLETE
    case.documents.state = s.DataState.PROVIDED
    case.documents.completeness = s.Completeness.COMPLETE
    return case


def outcome(case):
    return run_aoa_pipeline(case)


def statuses(result):
    return {item.rule_id: item.status for item in result.findings}


def test_valid_ordinary_private_and_public_are_ready():
    for factory in (ordinary_private, ordinary_public):
        result = outcome(valid(factory))
        assert result.readiness == 'READY_FOR_FILING'
        assert len(result.findings) == 42
        assert set(result.metadata['legal_review_gates']) == {x.value for x in s.LegalGateID}


def test_wrong_model_and_missing_private_restriction_are_not_ready():
    wrong = valid(inconsistent_model)
    missing = valid(missing_private_restriction)
    assert outcome(wrong).readiness == 'NOT_READY_FOR_FILING'
    assert statuses(outcome(wrong))['AOA-MODEL-001'] == 'FAIL'
    assert outcome(missing).readiness == 'NOT_READY_FOR_FILING'
    assert statuses(outcome(missing))['AOA-PRIVATE-003'] == 'FAIL'


def test_moa_conflict_is_fail_when_comparable_and_review_when_not():
    certain = valid()
    c = certain.declared.company
    common = dict(document_version=s.Fact(s.DataState.PROVIDED, 'operative'),
                  as_of=s.Fact(s.DataState.PROVIDED, date(2026, 9, 1)),
                  cin=deepcopy(c.cin), name=deepcopy(c.name), company_class=c.company_class,
                  legal_structure=c.legal_structure, has_share_capital=c.has_share_capital)
    certain.declared.moa_consistency = s.MOAConsistency(
        moa_reference=s.Fact(s.DataState.PROVIDED, 'doc-moa'),
        comparison_scope=s.Fact(s.DataState.PROVIDED, 'operative capital'),
        moa=s.ComparableLegalFacts(document_id='doc-moa', authorised_capital=s.Fact(s.DataState.PROVIDED, s.Money(Decimal('100000'), 'INR')), **common),
        aoa=s.ComparableLegalFacts(document_id='doc-aoa', authorised_capital=s.Fact(s.DataState.PROVIDED, s.Money(Decimal('200000'), 'INR')), **common))
    assert outcome(certain).readiness == 'NOT_READY_FOR_FILING'
    uncertain = deepcopy(certain)
    uncertain.declared.moa_consistency.comparison_scope = s.Fact(s.DataState.UNKNOWN)
    assert outcome(uncertain).readiness == 'REVIEW_REQUIRED'


def test_entrenchment_opc_section8_and_alteration_are_review_gated():
    entrenched = valid(entrenchment)
    entrenched_result = outcome(entrenched)
    assert entrenched_result.readiness == 'REVIEW_REQUIRED'
    assert statuses(entrenched_result)['AOA-ENTRENCH-001'] == 'REVIEW'
    opc = valid()
    opc.declared.company.opc = s.Truth.YES
    assert outcome(opc).readiness == 'REVIEW_REQUIRED'
    special = valid(section8)
    assert outcome(special).readiness == 'REVIEW_REQUIRED'
    altered = valid(altered_aoa)
    assert outcome(altered).readiness == 'REVIEW_REQUIRED'
    assert statuses(outcome(altered))['AOA-ALTER-002'] == 'REVIEW'


def test_ocr_or_conflicting_evidence_requires_review():
    case = valid()
    case.documents.rows[0].completeness = s.Completeness.UNKNOWN
    assert outcome(case).readiness == 'REVIEW_REQUIRED'
    case = valid()
    case.evidence.conflicts.append(s.EvidenceConflict(field_path='company.name', reason='OCR candidates disagree'))
    assert outcome(case).readiness == 'REVIEW_REQUIRED'


def test_missing_mandatory_slot_requires_review():
    rows = [finding(rule, 'PASS', rule, 'evaluated') for rule in expected_slots()][1:]
    controls = evaluate_mandatory_completeness(rows)
    assert controls[0].status == 'REVIEW'
    assert controls[0].evidence['missing_slots']


def test_fail_precedes_review_and_pipeline_does_not_mutate_case():
    case = valid(inconsistent_model)
    case.declared.articles.entrenchment.present = s.Truth.UNKNOWN
    before = deepcopy(case)
    result = outcome(case)
    assert result.readiness == 'NOT_READY_FOR_FILING'
    assert case == before


def test_guarantee_and_unlimited_structure_mismatches_are_not_ready():
    cases = [ready_ordinary(lambda: guarantee(False)), ready_ordinary(lambda: guarantee(True)),
             ready_ordinary(lambda: unlimited(False)), ready_ordinary(lambda: unlimited(True))]
    wrong = [s.ScheduleModel.TABLE_G, s.ScheduleModel.TABLE_H,
             s.ScheduleModel.TABLE_I, s.ScheduleModel.TABLE_J]
    for case, model in zip(cases, wrong):
        case.declared.articles.declared_model = model
        assert outcome(case).readiness == 'NOT_READY_FOR_FILING'
        assert statuses(outcome(case))['AOA-MODEL-001'] == 'FAIL'


def test_both_conversion_directions_remain_review_required():
    for direction in (True, False):
        result = outcome(ready_ordinary(lambda: conversion(direction)))
        assert result.readiness == 'REVIEW_REQUIRED'
        assert any(x.status == 'REVIEW' and x.rule_id.startswith('AOA-CONVERT-') for x in result.findings)


def test_wrong_document_identity_is_not_ready():
    case = valid()
    case.documents.rows[0].identified_type = s.DocumentType.MOA
    assert outcome(case).readiness == 'NOT_READY_FOR_FILING'
    assert statuses(outcome(case))['AOA-FORM-001'] == 'FAIL'


def test_duplicate_mandatory_slot_requires_review():
    rows = [finding(rule, 'PASS', rule, 'evaluated') for rule in expected_slots()]
    controls = evaluate_mandatory_completeness(rows + rows[:1])
    assert controls[0].status == 'REVIEW'
    assert controls[0].evidence['duplicate_slots'] == [rows[0].rule_id]


def test_repeated_pipeline_execution_is_fresh_and_stable():
    case = valid()
    evidence_before = deepcopy(case.evidence)
    first = outcome(case)
    repeated = outcome(case)
    assert first == repeated and first.readiness == 'READY_FOR_FILING'
    case.declared.articles.declared_model = s.ScheduleModel.TABLE_H
    changed = outcome(case)
    assert changed.readiness == 'NOT_READY_FOR_FILING'
    assert first.readiness == 'READY_FOR_FILING'
    assert case.evidence == evidence_before


def test_lower_confidence_contradiction_is_review_not_failure():
    case = valid()
    case.evidence.conflicts.append(s.EvidenceConflict(
        field_path='company.name', observation_ids=['strong', 'weak'],
        reason='Lower-confidence contradiction'))
    assert outcome(case).readiness == 'REVIEW_REQUIRED'


def test_case_runner_aoa_smoke(tmp_path):
    case = ready_ordinary()
    documents = tmp_path / 'documents'
    documents.mkdir()
    write_pdf(documents / 'aoa.pdf', ORDINARY)
    declaration = safe_value(asdict(case.declared))
    declaration['moa_consistency'].pop('comparability')
    payload = {'context': {'case_id': case.case_id, 'declared': declaration},
               'documents': [{'path': 'documents/aoa.pdf', 'document_id': 'doc-aoa',
                              'document_type': 'AOA'}]}
    (tmp_path / 'context.json').write_text(json.dumps(payload), encoding='utf-8')
    report = assess_case(tmp_path, 'aoa')
    assert report['status'] == 'READY_FOR_FILING'
    assert report['mandatory_rules_complete'] is True
    assert report['intake_results'][0]['status'] == 'ACCEPTED'
    assert report['extracted_evidence']
    script = Path(__file__).resolve().parents[1] / 'scripts' / 'run_case.py'
    completed = subprocess.run([sys.executable, str(script), '--compliance', 'aoa',
                                '--case', str(tmp_path)], cwd=tmp_path,
                               capture_output=True, text=True, check=True)
    assert 'AOA COMPLIANCE ASSESSMENT' in completed.stdout
    assert 'READY_FOR_FILING' in completed.stdout
