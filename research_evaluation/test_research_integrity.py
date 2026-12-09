"""Small checks for integrity-critical calculation and leakage invariants."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import re
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from analyze_results import exact_mcnemar, wilson, metrics

def test_frozen_dataset_and_disjoint_splits():
    freeze = json.loads((HERE / 'raw/dataset_freeze.json').read_text())
    assert sha256((HERE / 'dataset.jsonl').read_bytes()).hexdigest() == freeze['sha256']
    cases = list(map(json.loads, (HERE / 'dataset.jsonl').read_text().splitlines()))
    assert len(cases) == len({c['case_id'] for c in cases}) == 48
    assert sum(c['split'] == 'evaluation' for c in cases) == 40
    assert all(c['label_status'] == 'PROVISIONAL_INVESTIGATOR_AUTHORED' for c in cases)

def test_no_gold_fields_in_frozen_prompts():
    prompts = list((HERE / 'raw/prompts').glob('*.json'))
    assert len(prompts) == 80
    forbidden = {'expected', 'label_status', 'variant', 'reason', 'case_id'}
    def check(obj):
        if isinstance(obj, dict):
            assert not forbidden.intersection(obj)
            for value in obj.values():
                check(value)
        elif isinstance(obj, list):
            for value in obj:
                check(value)
    for path in prompts:
        check(json.loads(path.read_text())['payload'])

def test_statistics_reference_values():
    lo, hi = wilson(0, 33)
    assert lo == pytest.approx(0, abs=1e-15)
    assert hi == pytest.approx(.104269997542452, abs=1e-12)
    assert exact_mcnemar(0, 5) == .0625
    assert exact_mcnemar(0, 0) == 1

def test_internal_error_is_not_valid_reasoning_credit():
    rows = [{'status': 'ok', 'expected': 'BLOCKED', 'seconds': 1,
             'output': {'label': 'BLOCKED', 'execution_errors': 1}}]
    result = metrics(rows, 'B4')
    assert result['correct'] == 1
    assert result['valid_correct'] == 0
    assert result['unsafe_prevented'] == 1
    assert result['valid_unsafe_prevented'] == 0

def test_final_output_accounting_and_first_run_coverage():
    from analyze_results import load
    attempts, effective = load()
    evaluation = [r for r in effective if r['split'] == 'evaluation']
    assert len(evaluation) == 780
    assert len(attempts) == 928
    for system in ('B1', 'B2', 'B3', 'B4'):
        primary = [r for r in evaluation if r['system'] == system and r['run'] == 0]
        assert len(primary) == 40
        assert all(r['status'] == 'ok' for r in primary)
    failed = [r for r in evaluation if r['status'] != 'ok']
    assert len(failed) == 1
    assert failed[0]['error_type'] == 'JSONDecodeError'
    assert failed[0]['raw_file'].startswith('raw/recovery/')

def test_generated_latex_structure_and_citation_keys():
    tex = (HERE / 'ieee_experimental_results.tex').read_text()
    assert len(re.findall(r'\\subsection\{', tex)) == 9
    bib = (HERE / 'references.bib').read_text()
    available = set(re.findall(r'@\w+\{([^,]+),', bib))
    cited = {key for group in re.findall(r'\\cite\{([^}]+)\}', tex) for key in group.split(',')}
    assert cited <= available
    for line in tex.splitlines():
        if re.match(r'^B[1-4] &', line):
            assert line.endswith(chr(92)*2)
