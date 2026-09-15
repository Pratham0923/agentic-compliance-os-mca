"""Resume source capture without overwriting interrupted-session artifacts."""
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1] / 'domains/mca/legal/agm/sources'
LOG = ROOT / 'recovery_log.json'
records = json.loads(LOG.read_text()) if LOG.exists() else []


def capture(name, url):
    path = ROOT / name
    record = {'file': name, 'url': url, 'retrieved_on': '2026-09-08'}
    try:
        if path.exists():
            data = path.read_bytes()
            record['status'] = 'REUSED'
        else:
            with urlopen(url, timeout=25) as response:
                data = response.read()
                record['resolved_url'] = response.url
            path.write_bytes(data)
            record['status'] = 'RETRIEVED'
        record.update(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))
        return data
    except Exception as exc:
        record.update(status='UNAVAILABLE', error=str(exc))
        return None
    finally:
        records.append(record)
        LOG.write_text(json.dumps(records, indent=2) + '\n', encoding='utf-8')
        print(name, record['status'], flush=True)


def item_files(item):
    uid = item['id']
    raw = capture(uid + '_bundles.json', 'https://indiacode.gov.in/server/api/core/items/' + uid + '/bundles')
    if not raw:
        return
    for bundle in json.loads(raw).get('_embedded', {}).get('bundles', []):
        if bundle['name'] != 'ORIGINAL':
            continue
        streams = capture(uid + '_streams.json', bundle['_links']['bitstreams']['href'])
        if streams:
            for stream in json.loads(streams).get('_embedded', {}).get('bitstreams', []):
                capture('official_' + uid + '_' + stream['id'] + '.pdf', stream['_links']['content']['href'])


if __name__ == '__main__':
    data = json.loads((ROOT / 'rules_search.json').read_text())
    items = [x['_embedded']['indexableObject'] for x in data['_embedded']['searchResult']['_embedded']['objects']]
    for item in items:
        if item['id'] in {'eae06276-307c-4212-935b-6f78f202ab12', 'ac7e76fe-28db-4979-80b8-27dc3c267e3c'}:
            item_files(item)
    raw = capture('exemptions_search.json', 'https://indiacode.gov.in/server/api/discover/search/objects?query=' + quote('Exemption Companies') + '&size=100')
    if raw:
        items = [x['_embedded']['indexableObject'] for x in json.loads(raw)['_embedded']['searchResult']['_embedded']['objects']]
        for item in items:
            if any(t in item['name'].lower() for t in ('private compan', 'government compan', 'section 8')):
                item_files(item)
    capture('ss2_2024_retry.pdf', 'https://www.icsi.edu/media/webmodules/SS-2_1_2024.pdf')
    capture('ss2_approval_publication.pdf', 'https://www.icsi.edu/media/webmodules/CSJ/April_24/ICSI_April_2024.pdf')
