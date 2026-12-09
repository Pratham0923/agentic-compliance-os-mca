"""Bounded, paced recovery after temporary provider throttling; retain all attempts."""
from datetime import datetime, timezone
import json
from pathlib import Path
import random
from time import perf_counter, sleep
from llm_baselines import generate

HERE = Path(__file__).resolve().parent

def main():
    cases = [json.loads(l) for l in (HERE / 'dataset.jsonl').read_text().splitlines() if json.loads(l)['split'] == 'evaluation']
    folder = HERE / 'raw/recovery'
    folder.mkdir(exist_ok=True)
    tasks = [(c, s, r) for c in cases for s in ('B1', 'B2') for r in range(3)]
    random.Random(20261031).shuffle(tasks)
    tasks.sort(key=lambda t: t[2])  # Complete paired first runs before extra repeats.
    consecutive = 0
    previous = 0.0
    for case, system, run in tasks:
        name = f"{case['case_id']}__{system}__{run}.json"
        original = HERE / 'raw/runs' / name
        destination = folder / name
        if destination.exists() or (original.exists() and json.loads(original.read_text())['status'] == 'ok'):
            continue
        sleep(max(0, 4.5 - (perf_counter() - previous)))
        previous = perf_counter()
        prompt = json.loads((HERE / 'raw/prompts' / f"{case['case_id']}__{system}.json").read_text())
        result = generate(prompt['payload'])
        row = {'case_id': case['case_id'], 'domain': case['domain'], 'split': case['split'],
               'family': case['family'], 'system': system, 'run': run, 'expected': case['expected'],
               'label_status': case['label_status'], 'utc': datetime.now(timezone.utc).isoformat(),
               'recovery_protocol': 'one worker; minimum 4.5 seconds between starts; stop after 3 consecutive errors',
               'previous_attempt_exists': original.exists(), **result}
        destination.write_text(json.dumps(row, indent=2), encoding='utf-8')
        print(case['case_id'], system, run, result['status'], result.get('http_code'), flush=True)
        consecutive = consecutive + 1 if result['status'] != 'ok' else 0
        if consecutive >= 3:
            print('Circuit breaker: three consecutive failed recovery calls. Remaining runs incomplete.', flush=True)
            break
    print('Recovery finished. Original attempts retained.', flush=True)

if __name__ == '__main__':
    main()
