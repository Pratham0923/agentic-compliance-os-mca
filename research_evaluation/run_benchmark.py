"""Reproducible pilot runner. Run local and live systems separately.

No labels enter LLM prompts. Persist each completed result before continuing.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import ExitStack
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import random
import sys
from time import perf_counter
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from baselines import b3, b4, plain, request_for, llm_input
from llm_baselines import generate, PROMPT

def read_cases(split):
    data = HERE / 'dataset.jsonl'
    freeze = json.loads((HERE / 'raw/dataset_freeze.json').read_text())
    assert sha256(data.read_bytes()).hexdigest() == freeze['sha256'], 'Frozen dataset has changed'
    return [c for c in map(json.loads, data.read_text().splitlines()) if c['split'] == split]

def findings(workflow):
    return [f for m in workflow.assessment.module_results if m.compliance_result for f in m.compliance_result.findings]

def local(case, baseline, run):
    request = request_for(case) if baseline != 'B3' else None
    started = perf_counter()
    try:
        if baseline == 'B3':
            result = b3(case)
        else:
            with ExitStack() as stack:
                if baseline == 'A_no_provenance_critic':
                    stack.enter_context(patch('agents.critic_agent._requires_provenance', return_value=False))
                elif baseline == 'A_no_temporal_ESIC':
                    from domains.esic.compliance.contribution.calculator import CURRENT_RULE_SET
                    stack.enter_context(patch('domains.esic.compliance.contribution.calculator.rule_set_for_month', return_value=CURRENT_RULE_SET))
                    stack.enter_context(patch('domains.esic.compliance.contribution.validators.rule_set_for_month', return_value=CURRENT_RULE_SET))
                elif baseline == 'A_no_cross_document_ESIC':
                    stack.enter_context(patch('domains.esic.workflows.contribution_pipeline.validate_cross_documents', return_value=[]))
                result, workflow = b4(request)
            if baseline == 'A_review_to_ready_policy':
                # Explicit downstream counterfactual, NOT a single-component causal ablation.
                result['label'] = 'READY' if result['label'] == 'REVIEW' else result['label']
            result['execution_errors'] = sum(m.execution_error is not None for m in workflow.assessment.module_results)
            result['findings_count'] = len(findings(workflow))
        seconds = perf_counter() - started
        return {'status': 'ok', 'output': plain(result), 'seconds': seconds, 'usage': {'prompt_token_count': 0, 'candidates_token_count': 0, 'total_token_count': 0}, 'api_cost_usd': 0, 'attempts': 1}
    except Exception as exc:
        return {'status': 'error', 'error_type': type(exc).__name__, 'error_message': str(exc), 'seconds': perf_counter() - started, 'attempts': 1}

def record(case, system, run, result):
    row = {'case_id': case['case_id'], 'domain': case['domain'], 'split': case['split'],
           'family': case['family'], 'system': system, 'run': run, 'expected': case['expected'],
           'label_status': case['label_status'], 'utc': datetime.now(timezone.utc).isoformat(), **result}
    (HERE / 'raw/runs').mkdir(exist_ok=True)
    destination = HERE / 'raw/runs' / f"{case['case_id']}__{system}__{run}.json"
    if destination.exists():
        raise RuntimeError('Refusing to overwrite recorded run ' + destination.name)
    destination.write_text(json.dumps(row, indent=2, default=str), encoding='utf-8')
    return row

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--systems', nargs='+', default=['B3', 'B4'])
    parser.add_argument('--split', choices=['development', 'evaluation'], default='evaluation')
    parser.add_argument('--repeats', type=int, default=3)
    parser.add_argument('--workers', type=int, default=2)
    parser.add_argument('--live', action='store_true', help='Allow paid remote Gemini calls for synthetic data only')
    args = parser.parse_args()
    cases = read_cases(args.split)
    live = any(s in ('B1', 'B2') for s in args.systems)
    if live and not args.live:
        raise SystemExit('B1/B2 require explicit --live')
    if args.repeats < 1:
        raise SystemExit('repeats must be positive')
    tasks = [(c, s, r) for c in cases for s in args.systems for r in range(args.repeats)
             if not (s in ('A_no_temporal_ESIC', 'A_no_cross_document_ESIC') and c['domain'] != 'ESIC')]
    random.Random(20261031).shuffle(tasks)
    tasks = [(c, s, r) for c, s, r in tasks if not (HERE / 'raw/runs' / f"{c['case_id']}__{s}__{r}.json").exists()]
    # Freeze prompts and prepare synthetic files before timed calls. B2 retrieval timing is retained separately.
    payloads = {}
    for c, s, r in tasks:
        if s in ('B1', 'B2') and (c['case_id'], s) not in payloads:
            started = perf_counter()
            payload = llm_input(c, rag=s == 'B2')
            preparation = perf_counter() - started
            payloads[c['case_id'], s] = (payload, preparation)
            (HERE / 'raw/prompts').mkdir(exist_ok=True)
            (HERE / 'raw/prompts' / f"{c['case_id']}__{s}.json").write_text(json.dumps({'system': PROMPT, 'payload': payload}, indent=2), encoding='utf-8')
    def execute(task):
        c, s, r = task
        if s in ('B1', 'B2'):
            payload, preparation = payloads[c['case_id'], s]
            result = generate(payload)
            result['preparation_seconds'] = preparation
            result['prompt_sha256'] = sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        else:
            result = local(c, s, r)
        return record(c, s, r, result)
    if live:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = [pool.submit(execute, task) for task in tasks]
            for i, future in enumerate(as_completed(futures), 1):
                row = future.result()
                print(f"{i}/{len(tasks)} {row['case_id']} {row['system']} {row['status']}", flush=True)
    else:
        # Monkeypatch ablations must never overlap in one process.
        for i, task in enumerate(tasks, 1):
            row = execute(task)
            if row['status'] != 'ok' or i % 20 == 0:
                print(f"{i}/{len(tasks)} {row['case_id']} {row['system']} {row['status']}", flush=True)
    print('Completed; raw results exist under research_evaluation/raw/runs.', flush=True)

if __name__ == '__main__':
    main()
