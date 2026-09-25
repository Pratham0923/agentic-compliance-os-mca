"""Reproduce reviewed Phase 1/2 registries; authoring tool, not runtime logic.

Requires retained MOA official captures and aoa_fetch_sources.py captures.
Copies source bytes without changing completed modules or their manifests.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from domains.mca.compliance.aoa import schema as s

LEGAL = ROOT / 'domains/mca/legal/aoa'
MODULE = ROOT / 'domains/mca/compliance/aoa'
OLD = ROOT / 'domains/mca/legal/moa'
DATE = '2026-09-10'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def digest(path):
    data = path.read_bytes()
    return {'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)}


def main():
    active = MODULE / 'rule_inventory.json'
    if active.exists() and read(active).get('phase', 2) > 2:
        raise SystemExit('Phase 2 generator is frozen: refusing to overwrite later AOA implementation metadata. Use aoa_update_phase34_registry.py for Phase 3/4.')
    old = read(OLD / 'source_manifest.json')
    old_sources = {v['source_id']: v for v in old['sources']}
    captures = [r for f in sorted((LEGAL / 'sources').glob('retrieval_*.json')) for r in read(f)]
    fresh = {r['artifact_id']: r for r in captures if r['retrieval_status'].startswith('RETRIEVED')}
    sources = []

    def retained(number, old_id, title, locators, propositions, notes):
        rec = dict(old_sources[old_id])
        origin = OLD / rec['local_file']
        assert digest(origin)['sha256'] == rec['sha256']
        target = LEGAL / rec['local_file']
        target.write_bytes(origin.read_bytes())
        rec.update(source_id=f'AOA-S{number:02}', title=title, locators=locators,
                   verified_propositions=propositions, supersession_amendment_notes=notes,
                   verification_date=DATE, capture_origin='REUSED_OFFICIAL_BYTES',
                   copied_from=str(origin.relative_to(ROOT)).replace('\\', '/'),
                   copied_at=datetime.now(timezone.utc).isoformat())
        sources.append(rec)
        return rec

    rec = retained(1, 'MOA-S01', 'Companies Act, 2013: India Code consolidated text',
        {'sections 2(62),2(68),2(71)': [23, 24], 'sections 3-8': [27, 28, 29, 30, 31, 32],
         'section 10': [33], 'sections 14-15': [35, 36], 'section 18': [37],
         'sections 43-48': [46, 47, 48], 'section 58': [52], 'section 61': [53],
         'sections 114,117,122': [78, 79, 81], 'section 123': [81, 82],
         'section 128': [85, 86], 'section 152': [109, 110], 'section 173': [117, 118]},
        ['Sections 5(1)-(2) management regulations and prescribed matters, with additional matters permitted.',
         'Section 5(3)-(5) optional entrenchment, approval mechanics and Registrar notice.',
         'Sections 5(6)-(9): applicable F-J forms, whole/partial adoption, statutory default incorporation and historical exception.',
         'Section 2(68): restrictions must be by articles; 200-member limit except OPC, joint holders and employee exclusions; public invitation prohibition concerns securities.',
         'Sections 6 and 10: overriding Act and registered constitutional binding effect.',
         'Section 14: Act and MOA conditions, special resolution, asymmetric conversion effects, CG order for public-to-private, filing and registration; section 15 every copy.',
         'Section 8 charitable restrictions and previous CG approval for MOA/AOA alteration; section 18 conversion registration.',
         'Supporting statutory provisions identify conditional capital, rights, meetings, directors and accounts boundaries, not universally required headings.'],
        'Consolidated artifact has provision-specific commencement; core sections 5-10,14-15 from 2014-04-01. Section 14 CG substitution effective 2018-11-02 per footnote. Current-law completeness through verification date is not certified. Sections 43/47 and meeting provisions need applicable exemption review.')
    assert digest(LEGAL / fresh['act_current']['local_file'])['sha256'] == rec['sha256']
    rec.update(local_file=fresh['act_current']['local_file'], retrieved_at=fresh['act_current']['retrieved_at'],
               retrieved_on=fresh['act_current']['retrieved_at'][:10], capture_origin='FRESH_OFFICIAL_DOWNLOAD',
               fresh_matches_archived_sha256=True)
    # The copied act.pdf is unnecessary: the fresh identical capture is the authority.
    (LEGAL / 'sources/act.pdf').unlink()
    model_source = dict(rec)
    model_source.update(source_id='AOA-S02', title='Schedule I, Articles Tables F-J, in the retained Act',
        effective_from='2014-04-01', locators={'Table F': list(range(258, 272)), 'Table G': [271],
        'Table H': list(range(271, 276)), 'Table I': [275], 'Table J': [275]},
        verified_propositions=['F: shares; G: guarantee with capital; H: guarantee without capital; I: unlimited with capital; J: unlimited without capital.',
            'G and I incorporate Table F; J incorporates Table H. Model member figure of hundred is not a universal statutory limit.',
            'Table F groups and H membership governance differ. Models allow statutory/application qualifications.',
            'G.S.R. 362(E), 2018-04-10 is incorporated in footnotes; seal provisions must not be treated as universally mandatory.'],
        supersession_amendment_notes='Same consolidated PDF as AOA-S01. 2018 Schedule amendment reflected in F/H footnotes; no claim of exhaustive subsequent-amendment clearance. Forms are separate instruments.')
    sources.append(model_source)
    retained(3, 'MOA-S03', 'Incorporation Rules 2014, G.S.R. 250(E), principal instrument',
        {'rules 10-13': [112, 113], 'rule 33': [119, 120]},
        ['Rule 10 original entrenchment notice: incorporation forms; existing company MGT-14 within 30 days.',
         'Rule 11 permits adoption of applicable Tables F-J wholly or otherwise.',
         'Rule 13 signing, subscriber/witness particulars, representative and foreign execution branches.'],
        'Historical principal rules only. INC-2/INC-7 in original rule 10 superseded through 2016/2018; rule 13 amended 2016; rule 33(2) replaced 2023. Do not reuse old forms.')
    retained(4, 'MOA-S04', 'Incorporation Third Amendment Rules 2016, G.S.R. 743(E)',
        {'rule 13 electronic particulars': [10]},
        ['Rule 13 explanation permits typewritten or printed subscriber particulars; electronic signature particulars need not be handwritten.'],
        'Read with principal rule 13 and subsequent electronic forms. Does not establish DSC authenticity or complete foreign-execution readiness.')
    retained(5, 'MOA-S05', 'Incorporation Fifth Amendment Rules 2016, G.S.R. 1184(E)',
        {'rule 10 and replaced rule 38': [15, 16, 17]},
        ['Adds INC-32 to rule 10; rule 38 specifies INC-32, INC-33 and INC-34 and electronic subscriber/witness signatures.',
         'Historical section 8 attachment route refers to INC-13/INC-31.'],
        'Effective 2017-01-01. Rule 10 further amended 2018; later SPICe+ mechanics and 2023 replaced forms supersede old operational detail. Historical seven-subscriber route is not current exception clearance.')
    cap = fresh['incorporation_2018_49']
    sources.append({'source_id': 'AOA-S06', 'title': 'Incorporation Amendment Rules 2018, G.S.R. 49(E)',
        'authority': 'Ministry of Corporate Affairs / Gazette, retained by India Code',
        'source_url': cap['source_url'], 'resolved_url': cap['resolved_url'], 'local_file': cap['local_file'],
        'sha256': cap['sha256'], 'bytes': cap['bytes'], 'retrieved_at': cap['retrieved_at'],
        'retrieved_on': cap['retrieved_at'][:10], 'notification_date': '2018-01-20',
        'publication_date': '2018-01-22', 'publication_date_basis': 'Gazette issue January 22; notification January 20; rule 1 specifies January 26 commencement.',
        'effective_from': '2018-01-26', 'effective_to': None,
        'locators': {'rule 1 and rules 10,12,38 amendments': [45]},
        'locator_convention': 'One-based physical PDF pages',
        'verified_propositions': ['Rule 10 omits INC-7; rule 12 substitutes INC-32 incorporation route. Existing-company MGT-14 text is not replaced by this amendment.',
            'Rule 38(1) proviso: more than seven subscribers or any MOA/AOA subscriber signing outside India uses Schedule I formats attached to INC-32 without INC-33/INC-34.'],
        'supersession_amendment_notes': 'Read with 2016 amendment and later SPICe+ forms. The rule 10 omission does not expressly remove original INC-2 wording: do not silently repair the textual chain. Physical-exception proposition verified for this instrument, current portal interpretation and later amendments remain gated.',
        'status': 'VERIFIED_WITH_LIMITS', 'review_status': 'NEEDS_LEGAL_REVIEW', 'verification_date': DATE,
        'capture_origin': 'FRESH_OFFICIAL_DOWNLOAD'})
    artifact = next(a for a in old['captured_artifacts'] if a['local_file'].endswith('rule_025f0a8c-2cfb-40e3-9e62-cb5a0bd59520.pdf'))
    path = OLD / artifact['local_file']
    assert digest(path)['sha256'] == artifact['sha256']
    (LEGAL / artifact['local_file']).write_bytes(path.read_bytes())
    sources.append({'source_id': 'AOA-S07', 'title': 'Incorporation Fourth Amendment Rules 2018, G.S.R. 1219(E)',
        'authority': 'Ministry of Corporate Affairs / Gazette, retained by India Code',
        **{k: artifact[k] for k in ('source_url', 'local_file', 'sha256', 'bytes', 'retrieved_at')},
        'resolved_url': artifact['source_url'], 'retrieved_on': artifact['retrieved_at'][:10],
        'notification_date': '2018-12-18', 'publication_date': '2018-12-19',
        'publication_date_basis': 'Gazette issue dated December 19; notification dated December 18.',
        'effective_from': '2018-12-19', 'effective_to': None,
        'locators': {'notification and commencement': [12], 'rule 41': [13, 14, 15]},
        'locator_convention': 'One-based physical PDF pages',
        'verified_propositions': ['Rule 41 introduces RD-1 public-to-private application within 60 days of special resolution, constitutional documents and supporting declarations.',
            'Rule 41(11) specifies INC-28 order filing within 15 days of receipt of approval.'],
        'supersession_amendment_notes': 'Rule 41 amended 2023; RD-1 replaced 2023 and 2025. Current conversion process, delegation and interaction with rule 33 require review. Catalog duplicate 2e6a6a78 actually contains another instrument and is not used.',
        'status': 'VERIFIED_WITH_LIMITS', 'review_status': 'NEEDS_LEGAL_REVIEW', 'verification_date': DATE,
        'capture_origin': 'REUSED_OFFICIAL_BYTES', 'copied_from': str(path.relative_to(ROOT)).replace('\\', '/')})
    retained(8, 'MOA-S08', 'Incorporation Second Amendment Rules 2021, G.S.R. 91(E)',
        {'OPC rules 3 and 6': [9, 10]},
        ['OPC eligibility and conversion rules amended effective 2021-04-01; rule 6 requires alteration of memorandum/articles and prescribed conversion evidence.'],
        'Do not reuse old residence/turnover conversion thresholds. 2023 alters e-document/form mechanics. OPC-specific constitution remains gated.')
    retained(9, 'MOA-S10', 'Incorporation Amendment Rules 2023, G.S.R. 42(E)',
        {'commencement and amendments': [162, 163, 164], 'INC-31 identity': [225],
         'INC-34 identity and article fields': [268, 269, 270, 280, 281]},
        ['Effective 2023-01-23; substitutes INC-31 and INC-34 as e-AOA forms with table, company name and altered/not-applicable article fields.',
         'INC-31 identifies F/G/H; INC-34 identifies F/G/H/I/J. Form identity is distinct from lawful adoption.',
         'Rule 33(2) public-to-private evidence: RD-1 SRN in INC-27 with altered e-MOA/e-AOA within 15 days of receipt of RD order.',
         'Rule 41(1)(a) switches to e-MOA/e-AOA; other related conversion rules amended.'],
        'Latest retained prescribed INC-34 version, not certified latest as of 2026-09-10. INC-34 seal wording differs from amended Schedule F; Act/Schedule prevail and portal ambiguity is gated. RD-1 later replaced in 2025.')
    retained(10, 'MOA-S13', 'Incorporation Amendment Rules 2025, G.S.R. 426(E)',
        {'commencement and form substitution': [8, 9, 10, 11, 12]},
        ['Replaces INC-22A effective 2025-07-14; inspected amendment does not substitute INC-34.'],
        'Narrow supersession check only; unrelated office-form changes do not clear AOA currentness.')
    retained(11, 'MOA-S14', 'Incorporation Second Amendment Rules 2025, G.S.R. 579(E)',
        {'commencement and RD-1': [6, 7, 8, 9, 10, 11]},
        ['Substitutes RD-1 effective 2025-09-15; latest retained RD-1 includes conversion application context.'],
        'Supersedes earlier RD-1 form including 2023 substitution. Does not itself verify complete section 14 procedure or absence of 2026 changes.')

    mappings = [{'legal_structure': structure, 'schedule_model': table, 'incorporates_model': inherited,
                 'source_ids': ['AOA-S01', 'AOA-S02', 'AOA-S03'],
                 'status': 'VERIFIED_WITH_LIMITS', 'selection_implementation_status': 'NOT_IMPLEMENTED'}
                for structure, table, inherited in [
                    ('LIMITED_BY_SHARES', 'TABLE_F', None),
                    ('GUARANTEE_WITH_SHARE_CAPITAL', 'TABLE_G', 'TABLE_F'),
                    ('GUARANTEE_WITHOUT_SHARE_CAPITAL', 'TABLE_H', None),
                    ('UNLIMITED_WITH_SHARE_CAPITAL', 'TABLE_I', 'TABLE_F'),
                    ('UNLIMITED_WITHOUT_SHARE_CAPITAL', 'TABLE_J', 'TABLE_H')]]
    gate_specs = [
        ('CURRENT_LAW', 'Incomplete amendment/commencement coverage at relevant legal date.', ['AOA-S01','AOA-S06','AOA-S09','AOA-S10','AOA-S11']),
        ('SECTION8', 'Licence conditions, special articles, exemptions, dividend and alteration approvals.', ['AOA-S01','AOA-S09']),
        ('OPC', 'OPC membership, meeting/Board records, conversion and special provisions.', ['AOA-S01','AOA-S02','AOA-S08','AOA-S09']),
        ('ENTRENCHMENT', 'Meaning and satisfaction of restrictive conditions, approval and current notice evidence.', ['AOA-S01','AOA-S03','AOA-S05','AOA-S06']),
        ('CONVERSION', 'Private/public or liability conversion; current delegation, transitional Tribunal cases, orders and registrations.', ['AOA-S01','AOA-S07','AOA-S09','AOA-S11']),
        ('HISTORICAL', 'Previous-law articles and section 5(9); amendment history or operative version unresolved.', ['AOA-S01','AOA-S02']),
        ('EAOA_PORTAL', 'Current INC-34/INC-31 version, physical exceptions, portal behavior and form/Schedule discrepancy.', ['AOA-S05','AOA-S09']),
        ('SPECIAL_CLASSES', 'Special share rights, specialised company, winding-up or indemnity interpretation beyond deterministic comparison.', ['AOA-S01','AOA-S02']),
        ('ALTERATION_EFFECTIVENESS', 'Resolution, order, filing, registration and legal effectiveness cannot be conflated.', ['AOA-S01','AOA-S07','AOA-S09']),
        ('MODEL_AMBIGUITY', 'Whole/partial/default adoption, exclusions, modifications or indirect incorporation ambiguous.', ['AOA-S01','AOA-S02','AOA-S03']),
        ('MOA_INTERPRETATION', 'Object/power or constitutional conflict requires legal interpretation or noncomparable versions.', ['AOA-S01']),
        ('AUTHENTICATION', 'Foreign/entity execution, signatures, attestation or stamping requirements unresolved; no DSC verification.', ['AOA-S01','AOA-S03','AOA-S04','AOA-S05']),
        ('COMPANY_CLASS_EXEMPTIONS', 'Deemed-public subsidiary or private/Section 8/special-class exemption applicability unverified.', ['AOA-S01']),
    ]
    gates = [{'gate_id': s.LegalGateID[name].value, 'name': name, 'trigger': trigger,
              'source_ids': ids, 'status': 'NEEDS_LEGAL_REVIEW', 'future_outcome_if_material': 'REVIEW',
              'implementation_status': 'NOT_IMPLEMENTED',
              'clearance_required': 'Verify current primary instruments and case-specific evidence; record reviewer decision before enabling dependent legal checks.'}
             for name, trigger, ids in gate_specs]
    manifest = {'compliance': 'AOA', 'phase': 1, 'verification_date': DATE, 'legal_clearance': 'PARTIAL',
        'current_law_certified': False, 'source_manifest': 'domains/mca/legal/aoa/source_manifest.json',
        'sources': sources, 'model_mappings': mappings, 'legal_review_gates': gates,
        'unavailable_retrievals': [r for r in captures if r['retrieval_status'] == 'UNAVAILABLE'],
        'coverage_limit': 'Search and catalogs are discovery aids, not proof of absence of later amendments. 2026 currentness and current portal exceptions remain NEEDS_LEGAL_REVIEW.',
        'captured_artifacts': []}
    for path in sorted((LEGAL / 'sources').iterdir()):
        if not path.is_file():
            continue
        relative = 'sources/' + path.name
        authorities = [v for v in sources if v['local_file'] == relative]
        capture = next((r for r in reversed(captures) if r.get('local_file') == relative), {})
        manifest['captured_artifacts'].append({'local_file': relative, **digest(path),
            'source_ids': [v['source_id'] for v in authorities],
            'source_url': authorities[0]['source_url'] if authorities else capture.get('source_url'),
            'retrieved_at': authorities[0]['retrieved_at'] if authorities else capture.get('retrieved_at'),
            'role': 'RETAINED_OFFICIAL_INSTRUMENT' if authorities else 'DISCOVERY_OR_RETRIEVAL_AUDIT_NOT_OPERATIVE_AUTHORITY'})
    write(LEGAL / 'source_manifest.json', manifest)
    write(MODULE / 'sources.json', {k: manifest[k] for k in ('compliance','verification_date','legal_clearance',
        'current_law_certified','source_manifest','sources','model_mappings','legal_review_gates','coverage_limit')})

    profile_purposes = {
        'AOA': 'Identify complete original/current articles and execution/adoption context.',
        'AMENDED_AOA': 'Identify altered version and link affected articles to the earlier version.',
        'EAOA_INC34': 'Identify INC-34 e-AOA and stated table/version without certifying portal validity.',
        'SECTION8_EAOA_INC31': 'Identify distinct Section 8 e-AOA; special articles remain review-gated.',
        'SPECIAL_RESOLUTION': 'Identify proposed alteration, resolution kind, date and company.',
        'GOVERNMENT_ORDER': 'Capture authority, order scope, conditions, issue and receipt dates.',
        'CONVERSION_EVIDENCE': 'Link class change, approval and registration evidence.',
        'ENTRENCHMENT_EVIDENCE': 'Link restrictive articles, member approval and Registrar notice.',
        'MOA': 'Reference comparable company, capital and constitutional conditions only.',
        'UNKNOWN': 'Preserve unclassified documents without guessing identity.'}
    profiles = []
    for typ in s.DocumentType:
        profiles.append({'profile_id': 'AOA-DOC-' + typ.value, 'document_type': typ.value,
            'purpose': profile_purposes[typ.value], 'implementation_status': 'NOT_IMPLEMENTED',
            'source_ids': ['AOA-S01','AOA-S09'] if 'EAOA' in typ.value else ['AOA-S01','AOA-S03'],
            'identity_fields': ['document_id','company_name','cin_if_available','document_date','version','articles_id'],
            'evidence_fields': ['page_number','locator','raw_text','sha256','completeness'],
            'classification_policy': 'Declared type is separate from independently identified type; title/filename alone is insufficient.',
            'required_when': 'UNRESOLVED: determined only by a later verified applicability contract.',
            'missing_policy': 'Unknown applicability or incomplete evidence must not imply NA or a legal defect.',
            'legal_review_required': typ in {s.DocumentType.SECTION8_EAOA_INC31, s.DocumentType.GOVERNMENT_ORDER,
                s.DocumentType.CONVERSION_EVIDENCE,s.DocumentType.ENTRENCHMENT_EVIDENCE,s.DocumentType.EAOA_INC34}})
    write(MODULE / 'document_profiles.json', {'compliance': 'AOA', 'phase': 2, 'profiles': profiles})

    # Rule rows are a reviewable design inventory, not predicates or outcomes.
    rows = []
    def rule(group, purpose, provenance, ids, gates=(), fail=None, na=None):
        number = 1 + sum(r['group'] == group for r in rows)
        rows.append({'rule_id': f'AOA-{group}-{number:03}', 'group': group, 'purpose': purpose,
            'provenance_category': provenance, 'source_ids': ids,
            'intended_outcomes': {
                'PASS': 'Applicable, legally cleared criterion supported by complete independent evidence; limited to this criterion.',
                'FAIL': fail or 'Only a definite breach of the cleared applicable criterion with complete evidence; never infer from an absent model heading.',
                'REVIEW': 'Unknown, unresolved, conflicting or incomplete material facts; ambiguous legal interpretation; any relevant NEEDS_LEGAL_REVIEW gate.',
                'NA': na or 'Only when non-applicability is affirmatively established; UNKNOWN is not NA.'},
            'legal_review_required': bool(gates), 'legal_gate_ids': [s.LegalGateID[g].value for g in gates],
            'implementation_status': 'NOT_IMPLEMENTED'})
    act, model = ['AOA-S01'], ['AOA-S01','AOA-S02','AOA-S03']
    for purpose in ['Capture company class, OPC/Section 8 and legal structure independently.',
                    'Confirm share-capital status and legal date without inferring from filename or company label.',
                    'Review deemed-public subsidiaries, exemptions and historical articles.']:
        rule('APP', purpose, 'STATUTORY', act, ('CURRENT_LAW','COMPANY_CLASS_EXEMPTIONS','HISTORICAL'))
    rule('MODEL', 'Compare declared F-J table to established legal structure.', 'STATUTORY', model,
         fail='Definite mismatch between identified table and independently established structure, with comparable legal regime.')
    rule('MODEL', 'Record whole/partial adoption and explicit exclusions/modifications.', 'ADOPTED_MODEL', model, ('MODEL_AMBIGUITY',))
    rule('MODEL', 'Account for section 5(8) default adoption and G/I-to-F or J-to-H references.', 'ADOPTED_MODEL', model, ('MODEL_AMBIGUITY','HISTORICAL'))
    rule('PRIVATE', 'Identify article restricting right to transfer shares for applicable private company.', 'STATUTORY', act,
         ('COMPANY_CLASS_EXEMPTIONS',), fail='Verified applicable share-transfer restriction absent or explicitly negated in a complete operative AOA.')
    rule('PRIVATE', 'Identify article limiting membership under section 2(68)(ii), except OPC.', 'STATUTORY', act,
         ('OPC',), fail='Complete operative AOA demonstrably omits or contradicts applicable membership limitation.')
    rule('PRIVATE', 'Identify prohibition on public invitation to subscribe for securities, not shares alone.', 'STATUTORY', act,
         fail='Complete operative AOA demonstrably lacks or contradicts the applicable securities invitation prohibition.')
    rule('PRIVATE', 'Keep actual member count and joint/employee exclusions separate from clause presence.', 'STATUTORY', act,
         ('COMPANY_CLASS_EXEMPTIONS',), fail='Definite fact/clause inconsistency after validated counting basis; not a heading-presence inference.')
    rule('CAPITAL', 'Represent capital and share-class articles only where applicable.', 'ADOPTED_MODEL', model, ('SPECIAL_CLASSES',))
    rule('CAPITAL', 'Record calls, lien and forfeiture as adopted or custom provisions.', 'ADOPTED_MODEL', model, ('MODEL_AMBIGUITY',))
    rule('CAPITAL', 'Identify articles authority for proposed section 61 capital action.', 'STATUTORY', act, ('SPECIAL_CLASSES',))
    rule('CAPITAL', 'Review class rights and specialist capital provisions without importing universal model terms.', 'COMPANY_SPECIFIC', act, ('SPECIAL_CLASSES',))
    rule('TRANSFER', 'Identify transfer and transmission groups with adopted-model provenance.', 'ADOPTED_MODEL', model, ('MODEL_AMBIGUITY',))
    rule('TRANSFER', 'Review transfer limitations against applicable statutory/class regime.', 'STATUTORY', act, ('SPECIAL_CLASSES','COMPANY_CLASS_EXEMPTIONS'))
    rule('MEETING', 'Represent general meeting, notice, quorum, adjournment and proxy provisions.', 'ADOPTED_MODEL', model, ('MODEL_AMBIGUITY','COMPANY_CLASS_EXEMPTIONS'))
    rule('MEETING', 'Represent voting rights and special member/class qualifications.', 'ADOPTED_MODEL', model, ('SPECIAL_CLASSES','OPC','COMPANY_CLASS_EXEMPTIONS'))
    rule('BOARD', 'Identify directors and Board article group without requiring named first directors universally.', 'ADOPTED_MODEL', model, ('MODEL_AMBIGUITY',))
    rule('BOARD', 'Represent Board proceedings and OPC-specific records separately.', 'ADOPTED_MODEL', model, ('OPC','COMPANY_CLASS_EXEMPTIONS'))
    rule('FINANCIAL', 'Identify adopted dividends/reserves provisions subject to statutory restrictions.', 'ADOPTED_MODEL', model, ('SECTION8','SPECIAL_CLASSES'))
    rule('FINANCIAL', 'Identify accounts provisions without requiring statutory accounts law to be reproduced.', 'ADOPTED_MODEL', model, ('MODEL_AMBIGUITY',))
    rule('FINANCIAL', 'Review winding-up, distribution and indemnity custom provisions.', 'COMPANY_SPECIFIC', model, ('SECTION8','SPECIAL_CLASSES'))
    rule('ENTRENCH', 'Identify optional entrenchment and incorporation versus later insertion.', 'OPTIONAL', act, ('ENTRENCHMENT',))
    rule('ENTRENCH', 'Capture all-member private consent or public special resolution for later insertion.', 'STATUTORY', act, ('ENTRENCHMENT','OPC'))
    rule('ENTRENCH', 'Capture Registrar notice and incorporation/MGT-14 evidence without validating filing.', 'PRESCRIBED_RULE', ['AOA-S01','AOA-S03','AOA-S05','AOA-S06'], ('ENTRENCHMENT','EAOA_PORTAL'))
    rule('ALTER', 'Link altered articles and special resolution to an identified prior version.', 'STATUTORY', act, ('ALTERATION_EFFECTIVENESS',))
    rule('ALTER', 'Keep order, receipt, filing, registration and effective dates distinct.', 'STATUTORY', ['AOA-S01','AOA-S09'], ('ALTERATION_EFFECTIVENESS',))
    rule('ALTER', 'Capture section 15 alteration notation in copies.', 'STATUTORY', act, ('ALTERATION_EFFECTIVENESS',))
    rule('CONVERT', 'Capture private-to-public removal of restrictions and statutory status-change context.', 'STATUTORY', act, ('CONVERSION',))
    rule('CONVERT', 'Capture public-to-private CG/RD approval and transitional Tribunal evidence.', 'STATUTORY', ['AOA-S01','AOA-S07'], ('CONVERSION',))
    rule('CONVERT', 'Identify altered e-MOA/e-AOA, RD-1 SRN, INC-27 and registration evidence boundaries.', 'PRESCRIBED_RULE', ['AOA-S07','AOA-S09','AOA-S11'], ('CONVERSION','EAOA_PORTAL','ALTERATION_EFFECTIVENESS'))
    rule('OPC', 'Preserve OPC-specific governance and conversion facts for legal review.', 'STATUTORY', ['AOA-S01','AOA-S08','AOA-S09'], ('OPC',))
    rule('SEC8', 'Review section 8 licence, special articles, income/dividend restrictions and prior approval.', 'STATUTORY', ['AOA-S01','AOA-S09'], ('SECTION8',))
    rule('FORM', 'Identify INC-34 versus Section 8 INC-31 and the retained prescribed version.', 'PRESCRIBED_FORM', ['AOA-S05','AOA-S09'], ('EAOA_PORTAL','SECTION8'))
    rule('FORM', 'Review physical-attachment exceptions, portal behavior and form/Schedule discrepancies.', 'PRESCRIBED_FORM', ['AOA-S05','AOA-S09'], ('EAOA_PORTAL',), fail='No substantive legal FAIL based solely on unsupported portal/version assumptions.')
    rule('MOA', 'Compare same-company, same-version company type and capital where directly comparable.', 'CROSS_DOCUMENT', act,
         ('MOA_INTERPRETATION',), fail='Definite contradictory comparable identity/type/capital facts supported by both documents.')
    rule('MOA', 'Refer object/power and MOA-condition conflicts requiring interpretation to review.', 'STATUTORY', act, ('MOA_INTERPRETATION',))
    rule('STRUCT', 'Capture article locators, text, version, page coverage and cross-references.', 'DOCUMENT_READINESS', model,
         fail='Confirmed document defect such as a broken explicit reference in a complete supplied version; not an inferred legal invalidity.')
    rule('STRUCT', 'Capture subscriber and witness execution evidence without authenticating DSC or certifying legality.', 'PRESCRIBED_RULE', ['AOA-S01','AOA-S02','AOA-S03','AOA-S04','AOA-S05'], ('AUTHENTICATION',))
    rule('COMPLETE', 'Require evidence only for established applicable statutory document requirements.', 'DOCUMENT_READINESS', act,
         ('CURRENT_LAW',), fail='Confirmed omission in an established complete required document; incomplete extraction is REVIEW.')
    rule('COMPLETE', 'Distinguish absent optional/model headings from statutory omissions and unknown coverage.', 'DOCUMENT_READINESS', model,
         ('MODEL_AMBIGUITY',), fail='Never fail solely because an optional or unverified model group is absent.')
    write(MODULE / 'rule_inventory.json', {'compliance': 'AOA', 'phase': 2, 'rule_count': len(rows),
        'implementation_status': 'NOT_IMPLEMENTED', 'rules': rows,
        'global_semantics': 'Declarative intended semantics only. Material unresolved law always NEEDS_LEGAL_REVIEW -> future REVIEW. No executable rule exists.'})
    print(f'{len(sources)} sources, {len(gates)} gates, {len(profiles)} profiles, {len(rows)} rules')


if __name__ == '__main__':
    main()
