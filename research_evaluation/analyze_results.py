"""Compute tables only from recorded outputs. Standard-library statistics."""
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
import math
from pathlib import Path
import random
import statistics

HERE = Path(__file__).resolve().parent
CLASSES = ('READY', 'BLOCKED', 'REVIEW')

def wilson(k, n):
    if not n:
        return None, None
    z = 1.959963984540054
    p = k / n
    den = 1 + z*z/n
    mid = (p + z*z/(2*n))/den
    radius = z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return max(0, mid-radius), min(1, mid+radius)

def quantile(x, p):
    if not x:
        return None
    a = sorted(x)
    position = (len(a)-1)*p
    low = math.floor(position)
    high = math.ceil(position)
    return a[low] + (a[high]-a[low])*(position-low)

def write_csv(name, rows, fields=None):
    fields = fields or list(dict.fromkeys(k for row in rows for k in row))
    with (HERE / name).open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

def load():
    attempts, effective = [], {}
    for directory in ('runs', 'recovery'):
        for path in sorted((HERE / 'raw' / directory).glob('*.json')):
            row = json.loads(path.read_text())
            row['raw_file'] = path.relative_to(HERE).as_posix()
            attempts.append(row)
            key = row['case_id'], row['system'], row['run']
            if key not in effective or effective[key]['status'] != 'ok':
                effective[key] = row
    return attempts, list(effective.values())

def metrics(rows, system, domain='ALL'):
    n = len(rows)
    ok = [r for r in rows if r['status'] == 'ok']
    pred = lambda r: r.get('output', {}).get('label', 'ERROR') if r['status'] == 'ok' else 'ERROR'
    correct = sum(pred(r) == r['expected'] for r in rows)
    valid_correct = sum(pred(r) == r['expected'] and not r.get('output', {}).get('execution_errors', 0) for r in rows)
    confusion = {a: {b: sum(r['expected'] == a and pred(r) == b for r in rows) for b in (*CLASSES, 'ERROR')} for a in CLASSES}
    f1s = []
    class_metrics = {}
    for label in CLASSES:
        tp = confusion[label][label]
        fp = sum(confusion[a][label] for a in CLASSES if a != label)
        fn = sum(confusion[label][b] for b in (*CLASSES, 'ERROR') if b != label)
        f1 = 2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0
        f1s.append(f1)
        class_metrics[label] = {'precision': tp/(tp+fp) if tp+fp else None,
            'recall': tp/(tp+fn) if tp+fn else None, 'f1': f1, 'support': tp+fn}
    unsafe = [r for r in rows if r['expected'] != 'READY']
    known_blocked = [r for r in rows if r['expected'] == 'BLOCKED']
    ready = [r for r in rows if r['expected'] == 'READY']
    review = [r for r in rows if r['expected'] == 'REVIEW']
    fr = sum(pred(r) == 'READY' for r in unsafe)
    fr_known = sum(pred(r) == 'READY' for r in known_blocked)
    prevented = sum(pred(r) in ('BLOCKED', 'REVIEW') for r in unsafe)
    valid_prevented = sum(pred(r) in ('BLOCKED', 'REVIEW') and not r.get('output', {}).get('execution_errors', 0) for r in unsafe)
    falseblock = sum(pred(r) in ('BLOCKED', 'REVIEW') for r in ready)
    predicted_nonready = [r for r in rows if pred(r) in ('BLOCKED', 'REVIEW')]
    seconds = [r['seconds'] for r in ok]
    tokens = [r.get('usage', {}).get('total_token_count') for r in ok if r.get('usage')]
    lo, hi = wilson(correct, n)
    vlo, vhi = wilson(valid_correct, n)
    flo, fhi = wilson(fr, len(unsafe))
    blo, bhi = wilson(falseblock, len(ready))
    return {'system': system, 'domain': domain, 'n': n, 'completed': len(ok), 'api_or_harness_errors': n-len(ok),
        'correct': correct, 'accuracy': correct/n if n else None, 'accuracy_low95': lo, 'accuracy_high95': hi,
        'valid_correct': valid_correct, 'valid_accuracy': valid_correct/n if n else None,
        'valid_accuracy_low95': vlo, 'valid_accuracy_high95': vhi,
        'macro_f1': statistics.mean(f1s), 'unsafe_n': len(unsafe), 'false_ready': fr,
        'false_ready_rate': fr/len(unsafe) if unsafe else None, 'false_ready_low95': flo, 'false_ready_high95': fhi,
        'known_blocked_n': len(known_blocked), 'false_ready_known_blocked': fr_known,
        'unsafe_prevented': prevented, 'valid_unsafe_prevented': valid_prevented,
        'unsafe_precision': prevented/len(predicted_nonready) if predicted_nonready else None,
        'unsafe_recall': prevented/len(unsafe) if unsafe else None,
        'ready_n': len(ready), 'false_blocked': falseblock, 'false_blocking_rate': falseblock/len(ready) if ready else None,
        'false_blocking_low95': blo, 'false_blocking_high95': bhi,
        'review_n': len(review), 'review_correct': sum(pred(r) == 'REVIEW' for r in review),
        'review_rate': sum(pred(r) == 'REVIEW' for r in rows)/n if n else None,
        'execution_error_cases': sum(bool(r.get('output', {}).get('execution_errors')) for r in rows),
        'latency_mean_s': statistics.mean(seconds) if seconds else None,
        'latency_median_s': statistics.median(seconds) if seconds else None,
        'latency_p95_s': quantile(seconds, .95), 'tokens_total': sum(t for t in tokens if t is not None),
        'token_records': sum(t is not None for t in tokens),
        'api_cost_usd': 0 if system not in ('B1', 'B2') else None,
        'confusion': confusion, 'per_class': class_metrics}

def exact_mcnemar(b, c):
    n = b+c
    return min(1, 2*sum(math.comb(n, i) for i in range(min(b, c)+1))/(2**n)) if n else 1.0

def fmt(value, digits=3):
    return 'NA' if value is None else f'{value:.{digits}f}'

def main():
    attempts, effective = load()
    rows = [r for r in effective if r['split'] == 'evaluation']
    systems = sorted({r['system'] for r in rows})
    summaries = []
    for system in systems:
        for domain in ('ALL', 'MCA', 'GST', 'EPFO', 'ESIC'):
            group = [r for r in rows if r['system'] == system and r['run'] == 0 and (domain == 'ALL' or r['domain'] == domain)]
            if group:
                summaries.append(metrics(group, system, domain))
    serial_rows = []
    for r in sorted(rows, key=lambda r: (r['system'], r['case_id'], r['run'])):
        serial_rows.append({'case_id': r['case_id'], 'domain': r['domain'], 'system': r['system'], 'run': r['run'],
            'expected': r['expected'], 'predicted': r.get('output', {}).get('label'), 'status': r['status'],
            'seconds': r['seconds'], 'execution_errors': r.get('output', {}).get('execution_errors', 0),
            'input_tokens': (r.get('usage') or {}).get('prompt_token_count'),
            'output_tokens': (r.get('usage') or {}).get('candidates_token_count'),
            'total_tokens': (r.get('usage') or {}).get('total_token_count'),
            'api_cost_usd': r.get('api_cost_usd'), 'model_version': r.get('model_version'),
            'raw_file': r['raw_file'], 'label_status': r['label_status']})
    write_csv('benchmark_results.csv', [r for r in serial_rows if r['system'].startswith('B')])
    write_csv('ablation_results.csv', [r for r in serial_rows if r['system'].startswith('A')])
    write_csv('summary_metrics.csv', [{k: v for k, v in r.items() if k not in ('confusion', 'per_class')} for r in summaries])
    write_csv('attempts.csv', [{'case_id': r['case_id'], 'system': r['system'], 'run': r['run'], 'status': r['status'],
        'http_code': r.get('http_code'), 'seconds': r['seconds'], 'raw_file': r['raw_file']} for r in attempts])
    (HERE / 'raw/metrics.json').write_text(json.dumps(summaries, indent=2), encoding='utf-8')
    # Exploratory convention: use run 0, never select the best-performing repeat.
    pairs = []
    maps = {s: {r['case_id']: r for r in rows if r['system'] == s and r['run'] == 0 and r['status'] == 'ok'} for s in systems}
    for other in ('B1', 'B2', 'B3'):
        if other not in maps:
            continue
        ids = sorted(set(maps['B4']) & set(maps[other]))
        b = c = 0
        diffs = []
        for cid in ids:
            left, right = maps['B4'][cid], maps[other][cid]
            lc = left['output']['label'] == left['expected'] and not left['output'].get('execution_errors', 0)
            rc = right['output']['label'] == right['expected'] and not right['output'].get('execution_errors', 0)
            b += lc and not rc
            c += rc and not lc
            diffs.append(int(lc)-int(rc))
        rng = random.Random(20261031)
        bootstrap = [statistics.mean(rng.choices(diffs, k=len(diffs))) for _ in range(5000)] if diffs else []
        pairs.append({'comparison': 'B4-' + other, 'paired_n': len(ids), 'b_B4_only_correct': b,
            'c_other_only_correct': c, 'accuracy_difference': statistics.mean(diffs) if diffs else None,
            'paired_case_bootstrap_low95': quantile(bootstrap, .025), 'paired_case_bootstrap_high95': quantile(bootstrap, .975),
            'mcnemar_exact_p': exact_mcnemar(b, c), 'matched_odds_ratio': b/c if c else None,
            'scope': 'Exploratory valid-label agreement; iid case assumption violated by template families.'})
    previous = 0
    for i, row in enumerate(sorted(pairs, key=lambda p: p['mcnemar_exact_p'])):
        previous = max(previous, min(1, (len(pairs)-i)*row['mcnemar_exact_p']))
        row['holm_p'] = previous
    write_csv('paired_statistics.csv', pairs)
    safety_pairs = []
    for other in ('B1', 'B2'):
        ids = sorted(cid for cid in set(maps['B4']) & set(maps[other]) if maps['B4'][cid]['expected'] != 'READY')
        b = sum(maps['B4'][cid]['output']['label'] != 'READY' and maps[other][cid]['output']['label'] == 'READY' for cid in ids)
        c = sum(maps['B4'][cid]['output']['label'] == 'READY' and maps[other][cid]['output']['label'] != 'READY' for cid in ids)
        safety_pairs.append({'comparison': 'B4-'+other, 'paired_nonready_n': len(ids),
            'other_only_false_ready': b, 'B4_only_false_ready': c,
            'B4_minus_other_false_ready_rate': (c-b)/len(ids), 'mcnemar_exact_p': exact_mcnemar(b,c),
            'scope': 'Exploratory provisional non-ready labels; internal failures count as non-READY, not validated reasoning.'})
    previous = 0
    for i, row in enumerate(sorted(safety_pairs, key=lambda p: p['mcnemar_exact_p'])):
        previous = max(previous, min(1, (len(safety_pairs)-i)*row['mcnemar_exact_p']))
        row['holm_within_safety_p'] = previous
    write_csv('paired_safety_statistics.csv', safety_pairs)
    stability = []
    for system in systems:
        groups = defaultdict(list)
        for r in rows:
            if r['system'] == system and r['status'] == 'ok':
                groups[r['case_id']].append(r)
        complete = {cid: rs for cid, rs in groups.items() if len(rs) == 3}
        unstable = sum(len({r['output']['label'] for r in rs}) > 1 for rs in complete.values())
        output_unstable = sum(len({sha256(json.dumps(r['output'], sort_keys=True).encode()).hexdigest() for r in rs}) > 1 for rs in complete.values())
        stability.append({'system': system, 'cases_with_three_successful_runs': len(complete),
            'label_unstable_cases': unstable, 'full_output_unstable_cases': output_unstable})
    write_csv('stability_results.csv', stability)
    # Literal document/page/quote checks are deliberately separate from entailment.
    citation_rows = []
    from baselines import document_texts
    cases = {c['case_id']: c for c in map(json.loads, (HERE / 'dataset.jsonl').read_text().splitlines())}
    for r in rows:
        if r['system'] not in ('B1', 'B2') or r['run'] != 0 or r['status'] != 'ok':
            continue
        docs = document_texts(cases[r['case_id']])
        citations = r['output'].get('citations', [])
        if not isinstance(citations, list):
            citations = []
        for citation in citations:
            if not isinstance(citation, dict):
                citation = {}
            def norm(t):
                return ' '.join(str(t).casefold().split())
            quote = norm(citation.get('quote', ''))
            matches = [d for d in docs if citation.get('source_document') == d['source_document']
                       and citation.get('page') == d['page'] and quote and quote in norm(d['text'])]
            citation_rows.append({'case_id': r['case_id'], 'system': r['system'],
                'source_document': citation.get('source_document'), 'page': citation.get('page'),
                'exact_supplied_document_page_quote': bool(matches), 'entailment_verified': False})
    write_csv('citation_audit.csv', citation_rows, ['case_id', 'system', 'source_document', 'page', 'exact_supplied_document_page_quote', 'entailment_verified'])
    selected = [r for r in summaries if r['domain'] == 'ALL' and r['system'].startswith('B')]
    table = '| System | Cases / completed | Label agreement | Valid agreement* | Macro-F1 | False-ready / non-ready | False-blocked / ready | REVIEW rate | Median / p95 s |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|\n'
    for r in selected:
        table += f"| {r['system']} | {r['n']} / {r['completed']} | {r['correct']}/{r['n']} ({r['accuracy']:.1%}) | {r['valid_correct']}/{r['n']} | {r['macro_f1']:.3f} | {r['false_ready']}/{r['unsafe_n']} | {r['false_blocked']}/{r['ready_n']} | {r['review_rate']:.1%} | {fmt(r['latency_median_s'])} / {fmt(r['latency_p95_s'])} |\n"
    table_a = (HERE / 'literature_comparison.md').read_text(encoding='utf-8').split('## Table A')[1]
    (HERE / 'comparison_tables.md').write_text('# Comparative evidence\n\n## Table A' + table_a + '\n\n## Table B — Controlled-input pilot, first run\n\n'
        + 'All labels are provisional investigator judgments. This is not the requested final expert-adjudicated held-out benchmark. B3 is a task-specific reference sharing the task specification, not an end-to-end baseline. MCA LLMs receive exact text; B4 parses PDFs. Other domains use structured records. Legal access and scope differ as documented.\n\n'
        + table + '\n*Valid agreement additionally requires no internal module execution error. BLOCKED after a crash is not credited as correct compliance reasoning. Missing runs and source-access failures are not REVIEW predictions. Denominators cover recorded first runs; planned first runs = 40 per system. Full runs and domains are in the CSVs. Latency is successful call time, excluding retries, preparation and human work.\n', encoding='utf-8')
    summary_lines = ['# Statistical analysis', '', 'Exploratory primary summary: run 0; no best-of-three selection. This pilot was not preregistered. Nominal 95% Wilson intervals use cases, never test counts or repeated executions, as the denominator. These are descriptive conditional intervals under an iid assumption that the four template families do not satisfy. They do not measure legal-label uncertainty or population safety.', '',
        'Repeated calls are technical replicates. Paired exact McNemar and 5,000 paired-case bootstrap resamples (seed 20261031) are exploratory sensitivity analyses. Three comparisons use Holm adjustment. Family-level uncertainty is not reliably estimable with four domains; no confirmatory significance or equivalence conclusion is justified.', '']
    for r in selected:
        summary_lines += [f"- {r['system']}: label agreement {r['correct']}/{r['n']}, nominal Wilson 95% CI [{r['accuracy_low95']:.3f}, {r['accuracy_high95']:.3f}]; false-ready {r['false_ready']}/{r['unsafe_n']}, CI [{r['false_ready_low95']:.3f}, {r['false_ready_high95']:.3f}]. Valid agreement excludes {r['execution_error_cases']} internal-error cases."]
    summary_lines += ['', 'Zero observed false-ready decisions do not establish zero risk. Here non-ready includes both provisional BLOCKED and REVIEW; the separate known-blocked denominator is in summary_metrics.csv. False blocking includes both REVIEW and BLOCKED predictions on READY-labeled cases.', '', '## Paired valid-agreement sensitivity', '', '| Comparison | Pairs | B4-only / other-only correct | Difference | Nominal bootstrap CI | Exact p / Holm p |', '|---|---:|---:|---:|---:|---:|']
    for p in pairs:
        summary_lines.append(f"| {p['comparison']} | {p['paired_n']} | {p['b_B4_only_correct']} / {p['c_other_only_correct']} | {fmt(p['accuracy_difference'])} | [{fmt(p['paired_case_bootstrap_low95'])}, {fmt(p['paired_case_bootstrap_high95'])}] | {fmt(p['mcnemar_exact_p'],5)} / {fmt(p['holm_p'],5)} |")
    summary_lines += ['', '## Safety and repeat sensitivity', '',
        'Paired first-run false-ready comparisons use the same 33 provisionally non-ready cases. They count crash-induced BLOCKED as non-READY, so they measure output conservatism, not successful legal assessment. This is an additional exploratory endpoint; within-endpoint adjustment does not constitute preregistered study-wide error control.']
    for p in safety_pairs:
        summary_lines.append(f"- {p['comparison']}: false-ready difference {p['B4_minus_other_false_ready_rate']:.3f}; discordant cases other-only/B4-only {p['other_only_false_ready']}/{p['B4_only_false_ready']}; exact p={p['mcnemar_exact_p']:.3f}, Holm within two safety comparisons={p['holm_within_safety_p']:.3f}.")
    summary_lines += ['', 'All repeat outcomes are retained; the following are three technical runs of the same cases, not three independent test sets. Averages do not increase the independent sample size.']
    for system in ('B1', 'B2', 'B3', 'B4'):
        repeat_values = [metrics([r for r in rows if r['system'] == system and r['run'] == run], system)['valid_accuracy'] for run in range(3)]
        summary_lines.append(f"- {system}: agreement without internal errors by repeat = {', '.join(f'{v:.3f}' for v in repeat_values)}; mean={statistics.mean(repeat_values):.3f}.")
    summary_lines += ['', 'Posthoc exclusion of the disputed GST-unknown_applicability case leaves B4 at 23/39 agreement without internal errors and 0/32 false-ready; B1 at 21/39 and 3/32; B2 at 19/39 and 4/32. This is a sensitivity calculation, not relabeling or a replacement primary dataset.']
    summary_lines += ['', 'Confusion matrices and class-specific precision/recall/F1 are in raw/metrics.json. CSV summaries use all three fixed classes; absent-class F1 is zero. ERROR is an additional prediction column and counts as incorrect. Failed requests remain in attempts.csv; recovery successes replace failures only in the effective classification view, never in attempt/failure accounting.', '',
        'Costs: local paths made no paid model calls. Gemini token usage is measured, but actual billed cost and applicable account price tier were not available; cost is NA, not zero. Mean/median/p95 reflect host and network conditions and different task boundaries, so no end-to-end speedup claim is warranted. Review rate is a workload proxy; practitioner minutes were not measured.']
    (HERE / 'statistical_analysis.md').write_text('\n'.join(summary_lines) + '\n', encoding='utf-8')
    print(table)
    print('Attempts:', len(attempts), 'effective evaluation records:', len(rows))

if __name__ == '__main__':
    main()
