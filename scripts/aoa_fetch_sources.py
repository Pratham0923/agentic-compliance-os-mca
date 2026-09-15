"""Authoring-only official source capture; never imported by the AOA module."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import sys
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1] / 'domains/mca/legal/aoa/sources'
URLS = {
    'act_current': 'https://www.indiacode.nic.in/bitstream/123456789/2114/5/A2013-18.pdf',
    'rules_2018_catalog': 'https://indiacode.gov.in/server/api/discover/search/objects?query=Companies%20Incorporation%202018&size=100',
    'rules_2026_catalog': 'https://indiacode.gov.in/server/api/discover/search/objects?query=Companies%20Incorporation%202026&size=100',
    'inc34_kit': 'https://www.mca.gov.in/Ministry/pdf/SPICe%2B_AoA_help.pdf',
    'v3_faq': 'https://www.mca.gov.in/Ministry/pdf/SPICe%2Band_linked_filings_FAQs_V3_13%20Jan_2022_updated.pdf',
}


def fetch(item):
    name, url = item
    record = {'artifact_id': name, 'source_url': url,
              'retrieved_at': datetime.now(timezone.utc).isoformat()}
    try:
        with urlopen(Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=25) as response:
            host = urlparse(response.url).hostname or ''
            if not any(host == d or host.endswith('.' + d)
                       for d in ('indiacode.nic.in', 'indiacode.gov.in', 'mca.gov.in')):
                raise ValueError('Nonofficial redirect')
            data = response.read()
            record['resolved_url'] = response.url
        suffix = '.pdf' if data.startswith(b'%PDF') else '.json' if data.lstrip().startswith(b'{') else '.html'
        path = ROOT / (name + suffix)
        path.write_bytes(data)
        record.update(local_file='sources/' + path.name, sha256=hashlib.sha256(data).hexdigest(),
                      bytes=len(data), retrieval_status='RETRIEVED_NOT_LEGALLY_VERIFIED')
    except Exception as exc:
        record.update(retrieval_status='UNAVAILABLE', error=str(exc))
    return record


if __name__ == '__main__':
    ROOT.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) > 1 and sys.argv[1] == '--2018-entrenchment':
        records = []
        rec = fetch(('2018_bundles', 'https://indiacode.gov.in/server/api/core/items/d60a535e-7fb4-4e0c-b09b-4b4af4e16846/bundles'))
        records.append(rec)
        if 'local_file' in rec:
            data = json.loads((ROOT.parent / rec['local_file']).read_text(encoding='utf-8'))
            for bundle in data.get('_embedded', {}).get('bundles', []):
                if bundle['name'] != 'ORIGINAL':
                    continue
                rec = fetch(('2018_streams', bundle['_links']['bitstreams']['href']))
                records.append(rec)
                if 'local_file' not in rec:
                    continue
                streams = json.loads((ROOT.parent / rec['local_file']).read_text(encoding='utf-8'))
                for stream in streams.get('_embedded', {}).get('bitstreams', []):
                    records.append(fetch(('incorporation_2018_49', stream['_links']['content']['href'])))
    else:
        with ThreadPoolExecutor(max_workers=5) as pool:
            records = list(pool.map(fetch, URLS.items()))
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')
    (ROOT / ('retrieval_' + stamp + '.json')).write_text(json.dumps(records, indent=2) + '\n', encoding='utf-8')
    for record in records:
        print(record['artifact_id'], record['retrieval_status'], record.get('error', record.get('bytes')))
