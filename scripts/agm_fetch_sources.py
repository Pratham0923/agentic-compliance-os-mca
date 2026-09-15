"""One-off official-source capture; no compliance runtime behavior."""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import urllib.request
import urllib.error
import sys

ROOT = Path(__file__).resolve().parents[1] / 'domains/mca/legal/agm/sources'
URLS = {
    'ss2_2024': 'https://www.icsi.edu/media/webmodules/Final_SS-2.pdf',
    'ss2_index': 'https://www.icsi.edu/secretarial_standars/',
    'ss2_archive': 'https://www.icsi.edu/ssb/archive_ss/',
    'act': 'https://www.indiacode.nic.in/bitstream/123456789/2114/5/A2013-18.pdf',
    'rules_2014': 'https://www.mca.gov.in/Ministry/pdf/NCARules_Chapter7.pdf',
    'private_2015': 'https://www.mca.gov.in/Ministry/pdf/Exemptions_to_private_companies_05062015.pdf',
    'private_2017': 'https://www.mca.gov.in/Ministry/pdf/ExemptionPrivateCompanies.pdf',
    'section8_2015': 'https://www.mca.gov.in/Ministry/pdf/Exemptions_to_Section8_companies_05062015.pdf',
    'government_2015': 'https://www.mca.gov.in/Ministry/pdf/Exemptions_to_govt_companies_05062015.pdf',
    'vc_2025': 'https://www.mca.gov.in/bin/dms/getdocument?mds=NAGH59Yzumd2Z51xEw5kyg%253D%253D&type=open',
    'vc_2025_icsi_index': 'https://www.icsi.edu/media/webmodules/infocapsule/Info_Capsule_23092025.pdf',
    'vc_2020': 'https://www.mca.gov.in/Ministry/pdf/Circular20_05052020.pdf',
    'rules_search': 'https://indiacode.gov.in/server/api/discover/search/objects?query=Companies%20Management%20Administration&size=100',
}

def fetch(item):
    name, url = item
    record = {'name': name, 'url': url, 'retrieved_on': '2026-09-08'}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=40) as response:
            data = response.read()
            record['resolved_url'] = response.url
        suffix = '.pdf' if data.startswith(b'%PDF') else '.json' if data.startswith(b'{') else '.html'
        path = ROOT / (name + suffix)
        path.write_bytes(data)
        record.update(file=path.name, sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), status='RETRIEVED')
    except (urllib.error.URLError, TimeoutError) as exc:
        record.update(status='UNAVAILABLE', error=str(exc))
    return record

if __name__ == '__main__':
    ROOT.mkdir(parents=True, exist_ok=True)
    if '--api' in sys.argv:
        def get(url):
            return json.load(urllib.request.urlopen(url, timeout=40))
        data = json.loads((ROOT / 'rules_search.json').read_text(encoding='utf-8'))
        items = [r['_embedded']['indexableObject'] for r in data['_embedded']['searchResult']['_embedded']['objects']]
        records = []
        for item in items:
            if 'Companies (Management and Administration)' not in item['name']:
                continue
            bundles = get('https://indiacode.gov.in/server/api/core/items/' + item['id'] + '/bundles')
            for bundle in bundles.get('_embedded', {}).get('bundles', []):
                if bundle['name'] != 'ORIGINAL':
                    continue
                streams = get(bundle['_links']['bitstreams']['href'])
                for stream in streams.get('_embedded', {}).get('bitstreams', []):
                    record = fetch(('rule_' + item['id'], stream['_links']['content']['href']))
                    record['title'] = item['name']
                    records.append(record)
                    print(record['title'], record['status'], flush=True)
        (ROOT / 'api_retrieval_log.json').write_text(json.dumps(records, indent=2) + '\n', encoding='utf-8')
        sys.exit()
    if '--discovery' in sys.argv:
        URLS = {
            'icsi_js': 'https://www.icsi.edu/assets/index-Cqjp4w5l.js',
            'exempt_search': 'https://indiacode.gov.in/server/api/discover/search/objects?query=exemptions&size=100',
            'act_search': 'https://indiacode.gov.in/server/api/discover/search/objects?query=title%3A%22Companies%20Act%2C%202013%22&size=20',
        }
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        records = list(pool.map(fetch, URLS.items()))
    log = 'discovery_log.json' if '--discovery' in sys.argv else 'retrieval_log.json'
    (ROOT / log).write_text(json.dumps(records, indent=2) + '\n', encoding='utf-8')
    for record in records:
        print(record['name'], record['status'], record.get('bytes', record.get('error')))
