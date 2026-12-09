"""Auditable supplementary summaries; never rewrite inputs or raw executions."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import statistics
from analyze_results import HERE, load, metrics, write_csv, quantile, wilson

PRICE_URL = 'https://ai.google.dev/gemini-api/docs/pricing'

def estimated_cost(r):
    if r['system'] not in ('B1', 'B2'):
        return 0.0
    usage = r.get('usage') or {}
    if r.get('model_version') != 'gemini-3.5-flash-lite' or not usage:
        return None
    return ((usage.get('prompt_token_count') or 0)*.30 +
            ((usage.get('candidates_token_count') or 0)+(usage.get('thoughts_token_count') or 0))*2.50)/1e6

def main():
    attempts, effective = load()
    rows = [r for r in effective if r['split'] == 'evaluation']
    costs, performance, repeated, errors, provenance = [], [], [], [], []
    systems = sorted({r['system'] for r in rows})
    for system in systems:
        group = [r for r in rows if r['system'] == system]
        calls = [r for r in attempts if r['split'] == 'evaluation' and r['system'] == system]
        ok = [r for r in group if r['status'] == 'ok']
        slots = defaultdict(list)
        for r in calls:
            slots[r['case_id'], r['run']].append(r)
        performance.append({'system': system, 'scheduled_slots': 30 if system in ('A_no_temporal_ESIC', 'A_no_cross_document_ESIC') else 120,
            'recorded_slots': len(group), 'successful_slots': len(ok), 'recorded_attempts': len(calls),
            'failed_attempts': sum(r['status'] != 'ok' for r in calls),
            'http_429': sum(r.get('http_code') == 429 for r in calls), 'http_503': sum(r.get('http_code') == 503 for r in calls),
            'slots_with_retry': sum(len(rs) > 1 for rs in slots.values()),
            'call_median_seconds': statistics.median(r['seconds'] for r in ok) if ok else None,
            'call_p95_seconds': quantile([r['seconds'] for r in ok], .95),
            'sum_measured_attempt_seconds': sum(r['seconds'] for r in calls),
            'slot_total_call_median_seconds': statistics.median(sum(r['seconds'] for r in rs) for rs in slots.values()),
            'tokens_recorded': sum((r.get('usage') or {}).get('total_token_count') or 0 for r in calls),
            'estimated_standard_paid_usd': sum(estimated_cost(r) or 0 for r in calls),
            'actual_bill_usd': None if system in ('B1', 'B2') else 0,
            'notes': 'Call time excludes pacing, input preparation and human work. Failed-call token usage unavailable. Paid-price estimate, not account billing.'})
        for run in range(3):
            m = metrics([r for r in group if r['run'] == run], system)
            repeated.append({k: v for k, v in dict(run=run, **m).items() if k not in ('confusion', 'per_class')})
    for r in rows:
        costs.append({'case_id': r['case_id'], 'system': r['system'], 'run': r['run'],
            'estimated_standard_paid_usd': estimated_cost(r), 'actual_bill_usd': r.get('api_cost_usd'),
            'price_verified_date': '2026-10-31', 'price_source': PRICE_URL,
            'price_per_million_input_usd': .30 if r['system'] in ('B1', 'B2') else None,
            'price_per_million_output_including_thinking_usd': 2.50 if r['system'] in ('B1', 'B2') else None})
        if r['run'] != 0:
            continue
        out = r.get('output', {})
        if out.get('label') != r['expected'] or out.get('execution_errors') or r['status'] != 'ok':
            workflow = out.get('workflow', {})
            modules = workflow.get('assessment', {}).get('module_results', [])
            findings = [f for m in modules for f in (m.get('compliance_result') or {}).get('findings', [])]
            errors.append({'case_id': r['case_id'], 'system': r['system'], 'expected': r['expected'],
                'predicted': out.get('label'), 'status': r['status'], 'internal_errors': out.get('execution_errors', 0),
                'reasons': json.dumps(out.get('reasons', [])),
                'module_errors': json.dumps([m.get('execution_error') for m in modules if m.get('execution_error')]),
                'nonpass_findings': json.dumps([{'rule': f['rule_id'], 'status': f['status'], 'message': f['message']} for f in findings if f['status'] != 'PASS']),
                'raw_file': r['raw_file']})
        if r['system'] == 'B4':
            modules = out.get('workflow', {}).get('assessment', {}).get('module_results', [])
            findings = [f for m in modules for f in (m.get('compliance_result') or {}).get('findings', [])]
            provenance.append({'case_id': r['case_id'], 'domain': r['domain'], 'findings': len(findings),
                'findings_with_nonempty_source_field': sum(bool(f.get('source')) for f in findings),
                'findings_with_nonempty_evidence_field': sum(bool(f.get('evidence')) for f in findings),
                'internal_errors': out.get('execution_errors', 0),
                'scope': 'Field-presence audit only. Evidence values and module traces are not independently verified finding-level citations.'})
    write_csv('operational_performance.csv', performance)
    write_csv('cost_estimates.csv', costs)
    write_csv('repeat_metrics.csv', repeated)
    write_csv('error_analysis.csv', errors)
    write_csv('finding_provenance.csv', provenance)
    retrieval = []
    for path in sorted((HERE / 'raw/prompts').glob('*__B2.json')):
        payload = json.loads(path.read_text())['payload']
        result = payload['legal_retrieval']
        retrieval.append({'case_id': path.stem.removesuffix('__B2'), 'domain': payload['domain'],
            'status': result['status'], 'chunk_count': len(result['chunks']),
            'source_ids': json.dumps([c['chunk']['source_id'] for c in result['chunks']])})
    write_csv('retrieval_coverage.csv', retrieval)
    sensitivity = []
    for system in systems:
        group = [r for r in rows if r['system'] == system and r['run'] == 0 and r['case_id'] != 'GST-unknown_applicability']
        m = metrics(group, system)
        sensitivity.append({k: v for k, v in m.items() if k not in ('confusion', 'per_class')})
    write_csv('sensitivity_excluding_disputed_case.csv', sensitivity)
    cases = list(map(json.loads, (HERE / 'dataset.jsonl').read_text().splitlines()))
    register = []
    for c in cases:
        domain = c['domain']
        register.append({'case_id': c['case_id'], 'split': c['split'], 'expected': c['expected'], 'reason': c['reason'],
            'reporting_period': c['rule_version'], 'statutory_or_task_basis': {
                'MCA': 'Companies Act 2013 section 137 ordinary adopted statements: 30 days from AGM; evidence/identity gates are study policy.',
                'GST': 'Synthetic 18 percent tax/reconciliation contract; not a verified statutory GST applicability or filing rule.',
                'EPFO': 'ECR/challan/payment consistency and unresolved legal scope; statutory eligibility/rates not adjudicated.',
                'ESIC': 'ESIC annual-report rate regime effective 2019-07: employee .75 percent, employer 3.25 percent; average-daily-wage exemption threshold176; historical cases unresolved.'}[domain],
            'verified_version_identifier': 'ESIC-CONTRIBUTION-2019-07' if domain == 'ESIC' and c['facts']['period'] >= '2019-07' else 'UNVERIFIED_OR_TASK_POLICY',
            'evidence_requirements': json.dumps(c['evidence_requirements']), 'source': c['source'],
            'independent_qualified_review': False, 'label_status': c['label_status'],
            'dispute': 'Frozen scope assumes applicability but taxpayer UNKNOWN prompts REVIEW; blind adjudication required.' if c['case_id'] == 'GST-unknown_applicability' else ''})
    write_csv('label_register.csv', register)
    write_csv('ablation_status.csv', [
        {'requested': 'Without provenance validation', 'executed': 'A_no_provenance_critic', 'scope': 'Partial: critic predicate only; domain evidence gates remain.'},
        {'requested': 'Without temporal selection', 'executed': 'A_no_temporal_ESIC', 'scope': 'ESIC10 cases only: force current rate regime.'},
        {'requested': 'Without conflict handling', 'executed': 'A_no_cross_document_ESIC', 'scope': 'ESIC10 only: bundled cross-document validators, including identity/period/payment checks.'},
        {'requested': 'Without conservative gating', 'executed': 'A_review_to_ready_policy', 'scope': 'Posthoc REVIEW-to-READY counterfactual; not an isolated component removal.'},
        {'requested': 'Without legal RAG', 'executed': 'NOT_APPLICABLE', 'scope': 'Selected normal B4 decision paths do not call RAG; B1/B2 retrieval comparison is separate.'},
        {'requested': 'Without LLM extraction', 'executed': 'NOT_APPLICABLE', 'scope': 'No LLM extraction component on selected B4 paths.'}])
    inventory = json.loads((HERE / 'raw/source_inventory.json').read_text())
    mismatches, checked = [], 0
    for f in inventory:
        if f['path'].startswith('research_evaluation/'):
            continue
        path = HERE.parent / f['path']
        checked += 1
        if not path.exists() or sha256(path.read_bytes()).hexdigest() != f['sha256']:
            mismatches.append(f['path'])
    (HERE / 'raw/source_integrity_check.json').write_text(json.dumps({'files_checked': checked,
        'changed_or_missing_since_initial_audit': mismatches,
        'scope': 'Initial inventoried files only; existing dirty edits are baseline, not reverted.'}, indent=2))
    env = json.loads((HERE / 'raw/environment.json').read_text())
    (HERE / 'requirements_snapshot.txt').write_text('\n'.join(f'{k}=={v}' for k,v in env['packages'].items())+'\n')
    print('Supplementary outputs written; source mismatches:', mismatches)

if __name__ == '__main__':
    main()
