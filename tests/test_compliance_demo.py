"""Harness checks only; substantive rules remain covered by module suites."""
import subprocess
import sys

from scripts import run_compliance_demo as demo


def test_scenarios_use_real_pipelines_and_report_their_results(tmp_path, monkeypatch):
    calls = []

    def track(original):
        def wrapped(*args, **kwargs):
            result = original(*args, **kwargs)
            calls.append(result)
            return result
        return wrapped

    for module, name in ((demo.aoc4_pipeline, 'run_aoc4_pipeline'),
                         (demo.mgt7_pipeline, 'run_mgt7_pipeline'),
                         (demo.adt1_pipeline, 'run_adt1_pipeline')):
        monkeypatch.setattr(module, name, track(getattr(module, name)))
    outputs = demo.run_scenarios(tmp_path)
    assert len(calls) == len(outputs) == 8
    assert [o.result.readiness for o in outputs] == [
        'READY_FOR_FILING', 'NOT_READY_FOR_FILING',
        'READY_FOR_FILING', 'READY_FOR_FILING', 'NOT_READY_FOR_FILING',
        'READY_FOR_FILING', 'NOT_READY_FOR_FILING', 'REVIEW_REQUIRED',
    ]
    for output, actual in zip(outputs, calls):
        assert output.result is actual
        summary = demo.format_summary(output)
        assert f'Final readiness: {actual.readiness}' in summary
        assert f'PASS: {actual.rules_passed} | FAIL: {actual.rules_failed} | REVIEW: {actual.rules_review}' in summary
        for finding in actual.findings:
            if finding.status in {'FAIL', 'REVIEW'}:
                assert f'{finding.rule_id}: {finding.message}' in summary
        if actual.readiness == 'READY_FOR_FILING':
            assert actual.metadata['mandatory_rules_complete']


def test_direct_cli_outside_repository_and_without_pytest_imports(tmp_path):
    completed = subprocess.run(
        [sys.executable, str(demo.ROOT / 'scripts/run_compliance_demo.py'), '--mgt7'],
        cwd=tmp_path, capture_output=True, text=True, check=True,
    )
    assert completed.stdout.count('Final readiness:') == 3
    assert completed.stdout.count('Final readiness: READY_FOR_FILING') == 2
    assert 'AOC-4 |' not in completed.stdout
    assert 'ADT-1 |' not in completed.stdout
