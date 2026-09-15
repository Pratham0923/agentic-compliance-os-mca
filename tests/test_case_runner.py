"""Case boundary and integration checks; no duplicated legal-rule assertions."""
from dataclasses import asdict
from datetime import date
from decimal import Decimal
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest
from pypdf import PdfWriter

from domains.mca.workflows import case_assessment
from domains.mca.workflows.case_assessment import assess_case, format_assessment, safe_value
from domains.mca.workflows.case_input import CaseInputError, INPUT_FIELDS, load_case
from domains.mca.compliance.mgt7.schema import AnnualReturnForm, Member, Money
from tests.aoc4_fixtures import valid_context
from tests.adt1_pipeline_fixtures import ready_case, write_pdf, TEXTS
from scripts.run_compliance_demo import annual_return_context
from scripts.run_case import main, ROOT


def write_case(folder, compliance):
    folder.mkdir(parents=True, exist_ok=True)
    documents = folder / 'documents'
    documents.mkdir(exist_ok=True)
    if compliance == 'aoc4':
        context = valid_context()
        for doc in context.documents:
            destination = documents / doc.file_name
            shutil.copyfile(doc.file_path, destination)
            doc.file_path = str(destination)
    elif compliance == 'mgt7':
        context = annual_return_context(documents, AnnualReturnForm.MGT7)
    else:
        context = ready_case(documents)[0]
    data = {'context': {k: safe_value(v) for k, v in asdict(context).items()
                        if k in INPUT_FIELDS[compliance]},
            'documents': [{'path': 'documents/' + doc.file_name, 'document_id': doc.document_id,
                           'document_type': doc.document_type} for doc in context.documents]}
    save(folder, data)
    return data


def save(folder, data):
    (folder / 'context.json').write_text(json.dumps(data), encoding='utf-8')


@pytest.mark.parametrize('compliance', ['aoc4', 'mgt7', 'adt1'])
def test_typed_loading_and_real_pipeline_invocation(tmp_path, monkeypatch, compliance):
    write_case(tmp_path, compliance)
    module = getattr(case_assessment, compliance + '_pipeline')
    name = 'run_' + compliance + '_pipeline'
    original = getattr(module, name)
    results = []

    def track(context):
        assert all(not d.extracted_fields and not d.metadata for d in context.documents)
        result = original(context)
        results.append(result)
        return result

    monkeypatch.setattr(module, name, track)
    report = assess_case(tmp_path, compliance)
    assert len(results) == 1
    assert report['status'] == results[0].readiness
    assert report['extracted_evidence']
    assert all(i['status'] == 'ACCEPTED' for i in report['intake_results'])
    assert json.loads(json.dumps(report, allow_nan=False)) == report
    verbose = format_assessment(report, True)
    for label in ('source document:', 'page:', 'confidence:', 'extraction method:', 'candidate values:'):
        assert label in verbose


def test_generic_schedules_money_dates_and_enums(tmp_path):
    write_case(tmp_path, 'mgt7')
    context = load_case(tmp_path, 'mgt7', 'mgt7')
    assert context.requested_form is AnnualReturnForm.MGT7
    assert context.evaluation_date == date(2026, 9, 5)
    assert isinstance(context.declared.members.rows[0], Member)
    amount = context.declared.classification.paid_up_capital.value
    assert isinstance(amount, Money) and isinstance(amount.amount, Decimal)


@pytest.mark.parametrize('compliance', ['aoc4', 'mgt7', 'adt1'])
def test_extraction_independent_of_expected_company(tmp_path, compliance):
    data = write_case(tmp_path, compliance)
    before = assess_case(tmp_path, compliance)
    if compliance == 'aoc4':
        data['context']['company']['company_name'] = 'Unrelated Declared Company'
    else:
        company = data['context']['declared']['company']
        company['name_at_fy_end' if compliance == 'mgt7' else 'name'] = 'Unrelated Declared Company'
    save(tmp_path, data)
    after = assess_case(tmp_path, compliance)
    assert before['extracted_evidence'] == after['extracted_evidence']
    assert before['extraction_conflicts'] == after['extraction_conflicts']
    assert 'Unrelated Declared Company' not in json.dumps(after['extracted_evidence'])
    # ADT-1 keeps ordinary checks gated without branch/case clearances.
    assert after['status'] != 'READY_FOR_FILING'


@pytest.mark.parametrize('compliance', ['aoc4', 'mgt7', 'adt1'])
def test_unmapped_pdf_discovery_uses_contents(tmp_path, compliance):
    data = write_case(tmp_path, compliance)
    data['documents'] = []
    save(tmp_path, data)
    for index, path in enumerate((tmp_path / 'documents').glob('*.pdf')):
        path.rename(path.with_name(f'arbitrary_{index}.PDF'))
    report = assess_case(tmp_path, compliance)
    assert report['extracted_evidence']
    assert all(i['status'] == 'ACCEPTED' for i in report['intake_results'])


@pytest.mark.parametrize('problem', ['missing', 'corrupt', 'scanned', 'unknown', 'wrong_type'])
@pytest.mark.parametrize('compliance', ['aoc4', 'mgt7', 'adt1'])
def test_problem_pdf_is_handled_by_real_intake(tmp_path, compliance, problem):
    data = write_case(tmp_path, compliance)
    path = tmp_path / data['documents'][0]['path']
    if problem == 'missing':
        path.unlink()
    elif problem == 'corrupt':
        path.write_bytes(b'%PDF-1.4\n corrupt')
    elif problem == 'scanned':
        writer = PdfWriter()
        writer.add_blank_page(300, 300)
        writer.write(path)
    elif problem == 'wrong_type':
        write_pdf(path, "Boards report\nBoard resolution\n" + 'Synthetic unrelated evidence. ' * 8)
    else:
        write_pdf(path, 'An unidentified synthetic document with no supported heading. ' * 5)
    report = assess_case(tmp_path, compliance)
    expected = {'missing': 'FILE_NOT_FOUND', 'corrupt': 'PDF_READ_ERROR',
                'scanned': 'OCR_REQUIRED', 'unknown': 'IDENTITY_REVIEW_REQUIRED',
                'wrong_type': 'DOCUMENT_TYPE_MISMATCH'}
    # MGT's classifier does not recognize a board resolution at all.
    status = 'IDENTITY_REVIEW_REQUIRED' if compliance == 'mgt7' and problem == 'wrong_type' else expected[problem]
    assert report['intake_results'][0]['status'] == status
    assert report['status'] != 'READY_FOR_FILING'


@pytest.mark.parametrize('mutation,match', [
    (lambda d: d['context'].update(typo=True), 'unknown'),
    (lambda d: d['context'].update(evidence={}), 'assessment-only'),
    (lambda d: d['context'].update(deadline={}), 'assessment-only'),
    (lambda d: d['context'].update(evaluation_date='2026-02-30'), 'ISO date'),
    (lambda d: d['context'].pop('evaluation_date'), 'evaluation_date'),
    (lambda d: d['context'].update(requested_form='WRONG'), 'expected one'),
    (lambda d: d['context']['declared']['members']['rows'][0].update(typo='x'), 'unknown'),
    (lambda d: d['context']['declared']['members'].update(declared_count=True), 'expected int'),
    (lambda d: d['documents'][0].update(path='../escape.pdf'), 'under documents'),
    (lambda d: d['documents'][0].update(document_type='MADE_UP'), 'Unknown document_type'),
    (lambda d: d['documents'].append(d['documents'][0].copy()), 'Duplicate document'),
    (lambda d: d['documents'][0].update(extracted_fields={}), 'entries accept only'),
])
def test_reject_malformed_or_unsafe_context(tmp_path, mutation, match):
    data = write_case(tmp_path, 'mgt7')
    mutation(data)
    save(tmp_path, data)
    with pytest.raises(CaseInputError, match=match):
        load_case(tmp_path, 'mgt7')


@pytest.mark.parametrize('raw', ['{broken', '{"context":{},"context":{}}', '{"context":NaN}', '[]'])
def test_bad_json_has_clean_cli_error(tmp_path, capsys, raw):
    (tmp_path / 'context.json').write_text(raw)
    assert main(['--compliance', 'mgt7', '--case', str(tmp_path)]) == 2
    error = capsys.readouterr().err
    assert 'Case error:' in error and 'Traceback' not in error


def test_missing_folders_context_and_form_conflicts(tmp_path):
    with pytest.raises(CaseInputError, match='Missing case folder'):
        load_case(tmp_path / 'absent', 'aoc4')
    with pytest.raises(CaseInputError, match='context.json'):
        load_case(tmp_path, 'aoc4')
    data = write_case(tmp_path, 'mgt7')
    with pytest.raises(CaseInputError, match='conflicts'):
        load_case(tmp_path, 'mgt7', 'mgt7a')
    (tmp_path / 'documents').rename(tmp_path / 'other')
    with pytest.raises(CaseInputError, match='Missing documents folder'):
        load_case(tmp_path, 'mgt7')
    with pytest.raises(CaseInputError, match='Unsupported compliance'):
        load_case(tmp_path, 'unsupported')


def test_aoc4_material_default_booleans_are_not_silent(tmp_path):
    data = write_case(tmp_path, 'aoc4')
    del data['context']['group_structure']['has_subsidiaries']
    save(tmp_path, data)
    with pytest.raises(CaseInputError, match='has_subsidiaries'):
        load_case(tmp_path, 'aoc4')


@pytest.mark.parametrize('block,field', [('company', 'company_type'), ('filing', 'statement_nature'),
                                        ('auditor', 'auditor_type')])
def test_aoc4_unknown_categorical_strings_rejected(tmp_path, block, field):
    data = write_case(tmp_path, 'aoc4')
    data['context'][block][field] = 'TYPO'
    save(tmp_path, data)
    with pytest.raises(CaseInputError, match=field):
        load_case(tmp_path, 'aoc4')


@pytest.mark.parametrize('compliance', ['aoc4', 'mgt7', 'adt1'])
def test_json_output_verbose_and_direct_script(tmp_path, compliance):
    write_case(tmp_path, compliance)
    output = tmp_path / 'result.json'
    run = subprocess.run([sys.executable, str(ROOT / 'scripts/run_case.py'), '--compliance', compliance,
                          '--case', str(tmp_path), '--verbose', '--json-output', str(output)],
                         cwd=tmp_path, capture_output=True, text=True, encoding='cp1252', check=True,
                         env={**os.environ, 'PYTHONIOENCODING': 'cp1252'})
    report = json.loads(output.read_text(encoding='utf-8'))
    assert report['status'] == assess_case(tmp_path, compliance)['status']
    assert report['status'] in run.stdout and 'source document:' in run.stdout
    assert 'pages' not in report['intake_results'][0]  # no full PDF text dump
    assert main(['--compliance', 'mgt7', '--case', str(tmp_path), '--json-output', str(tmp_path / 'context.json')]) == 2


def test_conflicting_adt_evidence_serializes_without_internal_objects(tmp_path):
    write_case(tmp_path, 'adt1')
    write_pdf(tmp_path / 'documents/AUDITOR_CONSENT.pdf',
              TEXTS['AUDITOR_CONSENT'] + 'Firm name: Different Synthetic Firm\n')
    report = assess_case(tmp_path, 'adt1')
    assert report['extraction_conflicts']
    assert 'competing' in report['extraction_conflicts'][0]
    assert 'unserialized_type' not in json.dumps(report['extraction_conflicts'])


def test_mgt_incomplete_schedules_are_one_rule_with_all_subjects(tmp_path):
    write_case(tmp_path, 'mgt7')
    path = tmp_path / 'documents/annual_return.pdf'
    write_pdf(path, 'Form MGT-7\nCIN: U62000MH2018PLC123456\n'
              'Company name: Synthetic Annual Return Example Limited\n'
              'Financial year: 2025-2026\nAGM date: 2026-08-31\n')
    report = assess_case(tmp_path, 'mgt7')
    reviews = [f for f in report['findings'] if f['rule_id'] == 'MGT7-STRUCT-EVIDENCE-001']
    assert len(reviews) == 1 and reviews[0]['status'] == 'REVIEW'
    assert {i['schedule'] for i in reviews[0]['evidence']['issues']} == {'members', 'directors_kmp', 'meetings'}
    assert report['mandatory_rules_complete']
    assert report['status'] == 'REVIEW_REQUIRED'


def test_mgt_conflicts_and_schedules_preserved_in_single_review(tmp_path):
    from domains.mca.compliance.mgt7.document_validators import validate_mgt_documents
    from domains.mca.compliance.mgt7.mandatory import evaluate_mgt_mandatory_completeness
    from domains.mca.workflows.mgt7_pipeline import run_mgt7_pipeline
    write_case(tmp_path, 'mgt7')
    context = load_case(tmp_path, 'mgt7')
    result = run_mgt7_pipeline(context)
    document = context.documents[0]
    document.metadata['extraction_conflicts'] = [{'field_name': 'cin'}]
    document.metadata['table_profiles']['members']['completeness'] = 'UNKNOWN'
    issues = validate_mgt_documents(context)
    evidence = next(f for f in issues if f.rule_id == 'MGT7-STRUCT-EVIDENCE-001')
    assert len(evidence.evidence['issues']) == 2
    # Genuine duplicate evaluations must still be detected, not broadly allowed.
    assert evaluate_mgt_mandatory_completeness(result.findings + result.findings[:1])[2]
