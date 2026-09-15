"""Rebuild the curated Phase 1 manifest from retained official artifacts (offline)."""
import hashlib
import json
from pathlib import Path
from shutil import copyfile

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
LEGAL = ROOT / 'domains/mca/legal/agm'
FILES = LEGAL / 'sources'
TODAY = '2026-09-08'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def artifact(path):
    data = path.read_bytes()
    return dict(local_file='sources/' + path.name, sha256=hashlib.sha256(data).hexdigest(),
                bytes=len(data), pages=len(PdfReader(path).pages) if data.startswith(b'%PDF') else None)


def build():
    old = ROOT / 'domains/mca/legal/adt1/sources/companies_act_consolidated.pdf'
    target = FILES / old.name
    if not target.exists():
        copyfile(old, target)
    assert old.read_bytes() == target.read_bytes(), 'Do not overwrite a differing retained Act'
    original = read(FILES / 'retrieval_log.json')
    recovery = read(FILES / 'recovery_log.json')
    logs = original + recovery
    sources = []

    def add(sid, title, pattern, url, locators, propositions, publication=None,
            status='VERIFIED_WITH_LIMITS', notes='', effective=None, authority='MCA / Government of India / India Code'):
        paths = list(FILES.glob(pattern)) if pattern else []
        assert len(paths) <= 1, pattern
        path = paths[0] if paths else None
        entry = dict(source_id=sid, title=title, authority=authority, source_url=url,
                     publication_date=publication, notification_date=publication,
                     effective_from=effective, effective_to=None, retrieved_on=TODAY,
                     preserved_on=TODAY, status=status, locators=locators,
                     verified_propositions=propositions, supersession_amendment_notes=notes,
                     review_status='NEEDS_LEGAL_REVIEW',
                     date_notes='Null dates are unverified; never inferred from retrieval/index date.')
        entry.update(artifact(path) if path else dict(local_file=None, sha256=None, bytes=None, pages=None))
        entry['download_url'] = next((r['url'] for r in reversed(logs) if path and r.get('file') == path.name), None)
        sources.append(entry)
        return entry

    act = add('AGM-S01', 'Companies Act, 2013, retained consolidated India Code text', old.name,
              'https://www.indiacode.nic.in/bitstream/123456789/2114/5/A2013-18.pdf',
              {'s2(41)': [20], 's96-99': [71,72], 's101-116': list(range(72,79)),
               's118-122': [79,80,81], 's146': [104]},
              ['Ordinary AGM requirement, OPC exclusion, timing and venue',
               'Notice, quorum, representation, voting, resolution and minutes text',
               'Tribunal remedy and default consequences; financial year definition'],
              '2013-08-29', notes='Provision-specific commencement/amendments in PDF footnotes; no exhaustive 2026 consolidation claim.')
    act.update(retrieved_on='2026-09-05', copied_from='domains/mca/legal/adt1/sources/companies_act_consolidated.pdf',
               retrieval_status='REUSED_OFFICIAL_ARTIFACT')
    existing = [
        ('AGM-S02','3ebbd5cd','2014-06-23','GSR 415(E), management/administration amendment', [2], ['Historical Rule 20 amendment; not current consolidated Rule 20']),
        ('AGM-S03','dda087b0','2014-06-23','Index purports July amendment; attachment is GSR 415(E)', [], []),
        ('AGM-S04','a7b0de72','2016-09-23','GSR 908(E), management/administration amendment', [9,10], ['Rule 20(2) equity-listed/1000-member threshold and exceptions', 'Rule 25(1)(e) alternate storage wording omitted']),
        ('AGM-S05','6f2f139a','2018-06-13','GSR 560(E), management/administration second amendment', [3,4], ['Rule 18 historical EGM-place explanation omitted; not general virtual-AGM authority']),
        ('AGM-S06','e5ed6988','2015-09-24','GSR 737(E), management/administration second amendment', [], []),
        ('AGM-S07','fa72bcef','2022-04-06','GSR 279(E), member-record inspection amendment', [], []),
    ]
    search = read(FILES / 'rules_search.json')
    items = [x['_embedded']['indexableObject'] for x in search['_embedded']['searchResult']['_embedded']['objects']]
    for sid, prefix, day, title, pages, props in existing:
        item = next(x for x in items if x['id'].startswith(prefix))
        status = 'REJECTED_METADATA_CONTENT_MISMATCH' if sid == 'AGM-S03' else 'VERIFIED_WITH_LIMITS' if props else 'NOT_OPERATIVE_AGM_AUTHORITY'
        add(sid,title,'rule_'+prefix+'*.pdf','https://indiacode.gov.in/handle/'+item['handle'],
            {'pdf_pages':pages},props,day,status,
            'Retained interrupted-session bytes. Index label is not a verified title; see legal report.',
            effective='2018-06-14' if sid == 'AGM-S05' else day)
    specs = [
        ('AGM-S10','43bb0c63','GSR 464(E), private exemptions','2015-06-05',[3,4],['Item 7: ss101-107/109 subject to sections/articles']),
        ('AGM-S11','d43214e9','GSR 583(E), private exemption amendment','2017-06-13',[3,5],['Paragraph 7 adds s137/s92 filing-default eligibility condition']),
        ('AGM-S12','a4c42edb','GSR 463(E), government exemptions','2015-06-05',[5],['Item 5 modifies s96(2) alternate venue with CG approval']),
        ('AGM-S13','965bbc5f','GSR 466(E), Section 8 exemptions','2015-06-05',[3],['Items 4-6 modify s96(2), s101(1), s118; articles caveat']),
        ('AGM-S14','beb1a1d9','GSR 584(E), Section 8 exemption amendment','2017-06-13',[2,3],['Paragraph 4 adds s137/s92 filing-default eligibility condition']),
        ('AGM-S15','e7c97848','Government index attachment actually private GSR 583(E)','2017-06-13',[],[]),
        ('AGM-S16','0900c66e','IFSC index attachment actually Schedule VII GSR 130(E)','2014-02-27',[],[]),
        ('AGM-S17','561c9684','GSR 151(E), government exemption amendment','2020-03-02',[2,3],['Amends definition/name and related-party entries; not a general AGM exemption']),
    ]
    search = read(FILES / 'exemptions_search.json')
    items = [x['_embedded']['indexableObject'] for x in search['_embedded']['searchResult']['_embedded']['objects']]
    for sid,prefix,title,day,pages,props in specs:
        item = next(x for x in items if x['id'].startswith(prefix))
        add(sid,title,'official_'+prefix+'*.pdf','https://indiacode.gov.in/handle/'+item['handle'],
            {'pdf_pages':pages},props,day,
            'REJECTED_METADATA_CONTENT_MISMATCH' if sid in {'AGM-S15','AGM-S16'} else 'VERIFIED_WITH_LIMITS',
            'Text inspected; eligibility and amendment completeness remain gated.',
            effective=None)
    rule_props = {
        18: ['Electronic notice methods and retained sending/failure records'],
        19: ['Proxy limits and exception; Section 8 member proxy; prescribed MGT-11'],
        20: ['Equity-listed/1000-member branch and exceptions; remote/meeting voting and scrutiny'],
        21: ['Poll evidence, scrutiny, MGT-12/MGT-13 and report'],
        23: ['Special-notice member thresholds and distinct member/company notice windows'],
        25: ['Minutes entry/signature, permanent preservation and custody'],
    }
    for n, pageid in [(18,18034),(19,18035),(20,18036),(21,18037),(23,18039),(25,18041)]:
        add('AGM-R'+str(n),'Management and Administration Rule '+str(n)+' (ICSI official reproduction)',
            'rule_'+str(n)+'_icsi.html','https://e-book.icsi.edu/Actpagedisplay.aspx?PAGENAME='+str(pageid),
            {'rule':str(n),'locator':'Numbered subrules and amendment notes in retained HTML'},rule_props[n],
            notes='Institutional reproduction; base Gazette and complete subsequent amendment chain not retrieved. AGM-LR-08.',
            authority='ICSI official e-book reproducing MCA Rules')
    observation = {
        'observed_on': TODAY, 'capture_method':'Official-domain web search result observation; paraphrase, not full legal text',
        'observations':[
            {'url':'https://www.icsi.edu/media/webmodules/CSJ/April_24/ICSI_April_2024.pdf',
             'locator':'April 2024 publication, advertisement p148',
             'proposition':'ICSI announces CG-approved revised SS-1/SS-2 effective 1 April 2024.'},
            {'url':'https://www.icsi.edu/media/webmodules/Academics/Supplement_DPA_June2025_2017Syllabus.pdf',
             'locator':'Lesson 3, p15',
             'proposition':'ICSI supplement confirms approval under s118(10) and revised effective date.'}],
        'limits':'Full operative standard not captured; announcement cannot establish detailed requirements or subsequent currency.'}
    write(FILES / 'ss2_version_observation.json', observation)
    add('AGM-SS2-OBS','ICSI revised SS-2 approval/version announcement observation','ss2_version_observation.json',
        observation['observations'][0]['url'],{'publication_page':[148]},
        ['Published announcement: CG approval and 1 April 2024 revised effective date'],
        status='OFFICIAL_VERSION_OBSERVATION_ONLY',effective='2024-04-01',
        notes=observation['limits'],authority='ICSI')
    add('AGM-SS2','Revised SS-2 full operative text',None,
        'https://www.icsi.edu/media/webmodules/SS-2_1_2024.pdf',{},[],
        status='NEEDS_LEGAL_REVIEW',notes='404 on retry and alternate Final_SS-2 URLs; full text unavailable.',authority='ICSI')
    add('AGM-VC','Current VC/OAVM circular framework',None,
        next(r['url'] for r in original if r['name']=='vc_2025'),{},[],status='NEEDS_LEGAL_REVIEW',
        notes='403; full current circular chain not verified; no virtual/hybrid authority activated.')
    gate_titles = [
        'Special classes, deemed-public status and exemption conditions',
        'Current virtual/hybrid authority and mechanics',
        'Historical relief and order scope',
        'Adjournment, disputed and Tribunal meeting interpretation',
        'Special venue and unanimous advance consent',
        'SS-2 full text, version and class modifications',
        'Time computation, financial year and extension interactions',
        'Current Act/rules, voting/attendance and form completeness',
        'Private articles, filing defaults and exemption eligibility',
        'Subjective disclosure, voting entitlement and disputed authority',
    ]
    gates = [dict(gate_id=f'AGM-LR-{i:02}',title=title,status='NEEDS_LEGAL_REVIEW',
                  future_outcome_if_material='REVIEW') for i,title in enumerate(gate_titles,1)]
    used = {s['local_file'] for s in sources}
    supporting = []
    for path in sorted(FILES.iterdir()):
        if not path.is_file() or 'sources/'+path.name in used:
            continue
        entry = artifact(path)
        entry.update(status='REJECTED_APPLICATION_SHELL' if path.name in {'ss2_index.html','ss2_archive.html'}
                     else 'SUPPORTING_RETRIEVAL_ARTIFACT_ONLY',verified_propositions=[])
        entry['source_url'] = next((r['url'] for r in reversed(logs) if r.get('file')==path.name),None)
        entry['retrieved_on'] = TODAY
        supporting.append(entry)
    manifest = dict(purpose='Phase 1 evidence package; no executable legal decisions',assessment_date=TODAY,
                    phase1_package_status='COMPLETE_WITH_OPEN_LEGAL_GATES',legal_clearance='PARTIAL',
                    subsequent_amendment_search_exhaustive=False,sources=sources,supporting_artifacts=supporting,
                    access_failures=[r for r in logs if r['status']=='UNAVAILABLE'],legal_review_gates=gates,
                    unresolvable_index_entries=['eae06276-307c-4212-935b-6f78f202ab12','ac7e76fe-28db-4979-80b8-27dc3c267e3c'])
    write(LEGAL / 'source_manifest.json',manifest)
    return manifest


if __name__ == '__main__':
    build()
