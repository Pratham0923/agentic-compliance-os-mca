"""Authoring-time capture from official hosts only; not compliance runtime code."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from urllib.parse import urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1] / 'domains/mca/legal/moa/sources'
URLS = {
    'act': 'https://www.indiacode.nic.in/bitstream/123456789/2114/5/A2013-18.pdf',
    'schedule_i': 'https://upload.indiacode.nic.in/schedulefile?aid=AC_CEN_22_29_00008_201318_1517807327856&rid=8',
    'incorporation_2014': 'https://www.mca.gov.in/Ministry/pdf/NCARules_Chapter2.pdf',
    'incorporation_search': 'https://indiacode.gov.in/server/api/discover/search/objects?query=Companies%20Incorporation&size=100',
    'amendment_2025_426': 'https://egazette.gov.in/WriteReadData/2025/264245.pdf',
    'amendment_2025_579': 'https://egazette.gov.in/WriteReadData/2025/265788.pdf',
    'draft_2026_observation': 'https://www.pib.gov.in/PressReleasePage.aspx?PRID=2252805&lang=1&reg=1',
    'inc33_kit': 'https://www.mca.gov.in/Ministry/pdf/INC_33.pdf',
}


def official(url):
    host = urlparse(url).hostname or ''
    return any(host == domain or host.endswith('.' + domain)
               for domain in ('indiacode.nic.in', 'indiacode.gov.in', 'mca.gov.in', 'egazette.gov.in', 'pib.gov.in'))


def fetch(item):
    name, url = item
    if not official(url) or Path(name).name != name:
        raise ValueError('Official host and simple artifact name required')
    record = {'artifact_id': name, 'url': url, 'retrieved_at': datetime.now(timezone.utc).isoformat()}
    try:
        with urlopen(Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=35) as response:
            if not official(response.url):
                raise ValueError('Non-official redirect rejected')
            data = response.read()
            record['resolved_url'] = response.url
            record['content_type'] = response.headers.get('Content-Type')
        suffix = '.pdf' if data.startswith(b'%PDF') else '.json' if data.lstrip().startswith(b'{') else '.html'
        path = ROOT / (name + suffix)
        path.write_bytes(data)
        record.update(local_file=path.name, sha256=hashlib.sha256(data).hexdigest(),
                      bytes=len(data), retrieval_status='RETRIEVED_NOT_LEGALLY_VERIFIED')
    except Exception as exc:
        record.update(retrieval_status='UNAVAILABLE', error=str(exc))
    return record


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) > 1 and sys.argv[1] == '--catalog':
        catalog_file = sys.argv[2] if len(sys.argv) > 2 else 'incorporation_search.json'
        data = json.loads((ROOT / catalog_file).read_text(encoding='utf-8'))
        objects = data['_embedded']['searchResult']['_embedded']['objects']
        records = []
        for result in objects:
            item = result['_embedded']['indexableObject']
            if len(sys.argv) > 3 and item['id'] != sys.argv[3]:
                continue
            if not item['name'].lower().startswith(('companies (incorporation)', 'companies incorporation', 'chapter ii', 'g.s.r.', 'g.s.r ')):
                continue
            if 'incorporation' not in item['name'].lower():
                continue
            item_id = item['id']
            bundle = fetch((item_id + '_bundles', 'https://indiacode.gov.in/server/api/core/items/' + item_id + '/bundles'))
            records.append(bundle)
            if 'local_file' not in bundle:
                continue
            bundles = json.loads((ROOT / bundle['local_file']).read_text(encoding='utf-8'))
            for b in bundles.get('_embedded', {}).get('bundles', []):
                if b['name'] != 'ORIGINAL':
                    continue
                streams = fetch((item_id + '_streams', b['_links']['bitstreams']['href']))
                records.append(streams)
                if 'local_file' not in streams:
                    continue
                stream_data = json.loads((ROOT / streams['local_file']).read_text(encoding='utf-8'))
                for stream in stream_data.get('_embedded', {}).get('bitstreams', []):
                    record = fetch(('rule_' + item_id, stream['_links']['content']['href']))
                    record['catalog_title'] = item['name']
                    records.append(record)
                    print(item['name'], record['retrieval_status'], flush=True)
        output_name = ('catalog_item_' + sys.argv[3] + '.json') if len(sys.argv) > 3 else ('catalog_' + catalog_file)
        (ROOT / output_name).write_text(json.dumps(records, indent=2) + '\n', encoding='utf-8')
        return
    urls = URLS if len(sys.argv) == 1 else json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    with ThreadPoolExecutor(max_workers=6) as pool:
        records = list(pool.map(fetch, urls.items()))
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')
    (ROOT / ('retrieval_' + stamp + '.json')).write_text(json.dumps(records, indent=2) + '\n', encoding='utf-8')
    for record in records:
        print(record['artifact_id'], record['retrieval_status'], record.get('bytes', record.get('error')))


if __name__ == '__main__':
    main()
