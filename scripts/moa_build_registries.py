"""Rebuild reviewed MOA Phase 1/2 metadata from retained captures, without network.

Authoring data, not an applicability engine. Legal propositions are manually
reviewed below; downloading a source never promotes it to verified law.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEGAL = ROOT / 'domains/mca/legal/moa'
CAPTURES = LEGAL / 'sources'
MODULE = ROOT / 'domains/mca/compliance/moa'


def write(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


# Dates are notification/commencement dates read in the retained instruments,
# never catalog indexing dates. PDF pages below are one-based physical pages.
SOURCE_SPECS = [
    ('MOA-S01', 'act.pdf', 'Companies Act, 2013: retained India Code consolidated text',
     '2013-08-29', None, {'sections 3-4': [27, 28, 29], 'sections 7-8': [30, 31, 32], 'sections 10,12-16': [33, 34, 35, 36], 'sections 61,64-65': [53, 55]},
     ['Formation subscriber minima and legal structures; OPC nominee statutory basis.',
      'Section 4 clause content and applicable Schedule I models; section 8 exception and restrictions.',
      'Registered memorandum binds company and members; registered-office address obligations are distinct from the State clause.',
      'Separate section 13 alteration branches, section 15 copies and section 16 directed rectification.',
      'Section 61 capital exception to section 13(1), articles authority and section 64 notice.'],
     'Provision-specific commencement and amended text appear in footnotes. Relevant original provisions commenced 2014-04-01; no single commencement date for this consolidated artifact. Exhaustive currentness through 2026-09-09 is NOT certified.'),
    ('MOA-S02', 'act.pdf', 'Schedule I, memorandum Tables A-E, within retained Companies Act',
     '2013-08-29', '2014-04-01', {'Table A': [253, 254], 'Table B': [254, 255], 'Table C': [255, 256], 'Table D': [256, 257], 'Table E': [257, 258]},
     ['A: limited by shares; B: guarantee without share capital; C: guarantee with share capital; D: unlimited without share capital; E: unlimited with share capital.',
      'Capital and share commitments are conditional on share capital; guarantee undertaking belongs to B/C; unlimited liability to D/E.',
      'Models contain conditional OPC subscriber/nominee language; OPC does not universally select Table A.'],
     'Same retained artifact as MOA-S01. Tables F-J are outside this module. Historical forms and special regimes require review.'),
    ('MOA-S03', 'rule_329d3510-d2d9-47a2-99c7-ec5e8d1eba61.pdf', 'Companies (Incorporation) Rules, 2014, G.S.R. 250(E)',
     '2014-03-31', '2014-04-01', {'commencement and original rule 3': [107], 'rule 13': [112, 113], 'rule 19(2)': [114], 'original rules 29-32': [118, 119]},
     ['Rule 13 subscriber particulars, signatures/thumb impressions, witness attestation, authorised entity representatives and foreign execution branches.',
      'Rule 19(2) prescribes INC-13 for section 8 memorandum.',
      'Rule 31 order registration and rule 32 public-prospectus unutilised-money object-alteration disclosures/publication.'],
     'Historical principal instrument, NOT a current consolidated rulebook. Rule 3 amended in 2021, rule 13 in 2016, rule 19/forms in 2019/2023, rule 30 replaced in 2017 and amended subsequently. Old INC-3/14/15 mechanics must not be reused.'),
    ('MOA-S04', 'rule_1a03d507-e120-4912-879d-da686f17906f.pdf', 'Incorporation Third Amendment Rules, 2016, G.S.R. 743(E)',
     '2016-07-27', '2016-07-27', {'rule 13 and rule 16': [10], 'rule 29 and rule 37': [11]},
     ['Subscriber/witness particulars may be typed or printed; subscription still requires signature/thumb impression.',
      'Rule 29 addresses overdue filings/deposit or debenture repayment defaults and their cure for name changes.',
      'Rule 37 creates an unlimited-to-limited conversion procedure, outside ordinary structural scope.'],
     'Read with later rules/forms. No complete current conversion or name-approval procedure is claimed.'),
    ('MOA-S05', 'rule_a399b306-6a07-4d50-b548-7413142ae7c4.pdf', 'Incorporation Fifth Amendment Rules, 2016, G.S.R. 1184(E)',
     '2016-12-29', '2017-01-01', {'rule 38': [15, 16]},
     ['Rule 38 SPICe/e-MOA INC-33 legal origin and subscriber/witness digital-signature mechanism.'],
     'Historical SPICe baseline. Later SPICe+ amendments and 2023 substituted forms govern their respective periods; not proof of the current portal route.'),
    ('MOA-S06', 'rule_8ea867d2-a3d4-444d-b125-773a93f3e53e.pdf', 'Incorporation Second Amendment Rules, 2017, G.S.R. 955(E)',
     '2017-07-27', '2017-07-27', {'replacement rules 28 and 30': [9, 10, 11]},
     ['Different-Registrar same-State and interstate procedures are distinct.',
      'Rule 30 interstate application includes proposed memorandum, resolution/minutes, authority and creditor/notice evidence.'],
     'Replaces principal rule 30; read with MOA-S16, MOA-S10 and MOA-S12, not the 2014 text alone. Delegations and case-specific process remain gated.'),
    ('MOA-S07', 'rule_9e67af68-8c2c-4dbc-adba-547f814d6fd2.pdf', 'Incorporation Sixth Amendment Rules, 2019, G.S.R. 411(E)',
     '2019-06-07', '2019-08-15', {'section 8 incorporation licensing route': [6, 7]},
     ['Rule 19 new section 8 incorporation licence application moves to INC-32 rather than old INC-12.'],
     'Not the unrelated G.S.R. 411(E) of 2024. Read with 2023 INC-13 and declarations; historical route alone is insufficient.'),
    ('MOA-S08', 'rule_e0f63456-3998-40df-b122-2dfd6ac38793.pdf', 'Incorporation Second Amendment Rules, 2021, G.S.R. 91(E)',
     '2021-02-01', '2021-04-01', {'OPC rule 3 and conversion': [9, 10]},
     ['Indian citizen OPC eligibility is no longer resident-only; residence definition uses 120 days.',
      'Earlier two-year OPC conversion restriction is removed.'],
     'Read with 2023 nominee consent changes; remaining eligibility, foreign execution and portal details require case review.'),
    ('MOA-S09', 'rule_da8949c7-b88f-41c3-87a0-51505c50e172.pdf', 'Incorporation Fifth Amendment Rules, 2021, G.S.R. 503(E)',
     '2021-07-22', '2021-09-01', {'rule 33A': [3, 4]},
     ['Rule 33A implements new-name allotment on section 16 default and a fresh INC-11C certificate.'],
     'Directed rectification is distinct from voluntary name alteration; do not require a special resolution universally.'),
    ('MOA-S10', 'rule_eb33c4ec-0eaf-493d-9a7d-f3a13e17397c.pdf', 'Incorporation Amendment Rules, 2023, G.S.R. 42(E)',
     '2023-01-19', '2023-01-23', {'amendment provisions': [162, 163, 164], 'INC-13': [194, 195, 196], 'INC-33': [266, 267]},
     ['OPC nominee consent declaration is linked to INC-32 SPICe+; INC-3, INC-14 and INC-15 are omitted.',
      'Prescribed INC-33 e-MOA offers Tables A-E, clause alternatives, subscriber/witness authentication and amendment declaration.',
      'Substituted INC-13 is an electronic section 8 memorandum with Tables A/B/C selection and special wording.',
      'INC-13 contains Registrar-approval and section 269 fund wording that requires reconciliation with sections 8(4) and 8(9); no legal clearance inferred from form existence.'],
     'Catalog title incorrectly says 2013; retained Gazette heading and commencement establish 2023. Latest obtained prescribed MOA forms, not a certification that no later form exists. See MOA-LR-03 and MOA-LR-08.'),
    ('MOA-S11', 'amendment_2023_584.pdf', 'Incorporation Second Amendment Rules, 2023, G.S.R. 584(E)',
     '2023-08-02', None, {'RD-1 substitution': [5, 6, 7, 8]},
     ['RD-1 application form was substituted; this is procedural support, not a replacement MOA model.'],
     'Commencement on publication: Gazette issue date August 2 and electronic identifier August 4 differ; exact boundary requires review. RD-1 subsequently substituted by MOA-S14 from 2025-09-15.'),
    ('MOA-S12', 'amendment_2023_790.pdf', 'Incorporation Third Amendment Rules, 2023, G.S.R. 790(E)',
     '2023-10-20', None, {'rule 30(9)': [2]},
     ['Rule 30(9) cost wording omitted and conditional CIRP/new-management exception added.'],
     'Commencement on the day following publication; issue date October 20 differs from electronic identifier October 23, so exact boundary remains unverified. Does not remove general interstate approval or clear insolvency cases.'),
    ('MOA-S13', 'amendment_2025_426.pdf', 'Incorporation Amendment Rules, 2025, G.S.R. 426(E)',
     '2025-06-27', '2025-07-14', {'commencement and INC-22A': [8], 'amendment-chain footnote': [12]},
     ['This amendment substitutes INC-22A (ACTIVE), not INC-33.',
      'Footnote identifies an intervening G.S.R. 411(E), 2024-07-16, whose full text is not retained.'],
     'Scope observation only; no current-law clearance from a latest unrelated form amendment.'),
    ('MOA-S14', 'amendment_2025_579.pdf', 'Incorporation Second Amendment Rules, 2025, G.S.R. 579(E)',
     '2025-08-26', '2025-09-15', {'commencement and RD-1': [6, 7, 8, 9, 10, 11]},
     ['Substitutes RD-1, the Regional Director application form.'],
     'Notification/Gazette issue dated August 26; electronic Gazette identifier dated August 29. Does not by itself amend statutory MOA clause content.'),
    ('MOA-S15', 'rule_1c59c012-f775-4083-9859-b23458cbe1a9.pdf', 'Incorporation Second Amendment Rules, 2022, G.S.R. 363(E)',
     '2022-05-20', '2022-06-01', {'INC-9 foreign investment declaration': [6, 7, 8], 'INC-32 director security clearance declaration': [9]},
     ['Foreign investment approval and land-border national director clearance declarations appear in incorporation forms.'],
     'These form declarations are not universal MOA clauses. Forms later substituted in 2023; full foreign investment/security law remains outside verified scope.'),
    ('MOA-S16', 'rule_fe1e12bc-4208-446e-9eca-9b896a4db3bc.pdf', 'Incorporation Second Amendment Rules, 2019, G.S.R. 180(E)',
     '2019-03-06', None, {'rule 30 and rule 38': [3]},
     ['Rule 30 newspaper circulation terminology amended; rule 38 fee provision separately amended.'],
     'Rule 30 amendment takes effect on publication; specified rule 38 fee change takes effect 2019-03-18. No single effective date applies to all propositions.'),
    ('MOA-S17', 'rule_23e039e8-c69d-4c50-ad55-295216e1d70c.pdf', 'Incorporation Third Amendment Rules, 2018, G.S.R. 708(E)',
     '2018-07-27', '2018-07-27', {'rule 15': [2]},
     ['Subscriber/first-director affidavit language in rule 15 changes to declaration.'],
     'Do not impose a separate historical affidavit universally; current declarations/forms must be read with 2023 changes.'),
    ('MOA-S18', 'rule_76985c80-40c6-4c4c-917a-6ed975d9d782.pdf', 'Incorporation Third Amendment Rules, 2020, G.S.R. 795(E)',
     '2020-12-24', '2021-01-26', {'rule 9A': [3]},
     ['Introduces extensions of name reservation in specified circumstances.'],
     'Do not infer validity solely from original reservation date. No live name availability or complete current name-approval logic in Phase 2.'),
    ('MOA-S19', 'rule_559f3601-2391-4f16-8499-a059b9087e26.pdf', 'Incorporation Fifth Amendment Rules, 2019, G.S.R. 357(E)',
     '2019-05-10', '2019-05-11', {'rules 8,8A,8B': [7, 8, 9, 10, 11]},
     ['Rule 8 name resemblance comparison, rule 8A undesirable names and rule 8B prior Central Government approval words.',
      'Rule 8A(1)(u) section 8 names include Foundation, Forum, Association and similar descriptors.'],
     'Not a current consolidated name-rule clearance: later 2019 trademark amendment and missing full 2024 amendment must be reconciled before name validation.'),
]

GATE_SPECS = [
    ('01', 'Current-law and effective-date coverage', ['MOA-S01', 'MOA-S13', 'MOA-S14'],
     'No exhaustive 2026 consolidation; missing full 2020 SPICe+ and 2024 amendment texts, and later enactment status after the 2026 draft must be checked for the case date.'),
    ('02', 'Historical memorandum regime', ['MOA-S01', 'MOA-S02'],
     '1956/earlier memoranda, transitional object structures and special enactments are not assessed against 2013 models automatically.'),
    ('03', 'Section 8 special memorandum and approvals', ['MOA-S01', 'MOA-S03', 'MOA-S07', 'MOA-S10'],
     'INC-13 approval authority and dissolution-fund text differ from the Act; verify delegations, licence conditions, approved wording and applicable form before conclusions.'),
    ('04', 'OPC eligibility and nominee mechanics', ['MOA-S01', 'MOA-S02', 'MOA-S08', 'MOA-S10'],
     'Resolve eligibility, model, nominee consent and current electronic route; do not reuse obsolete resident-only or INC-3 assumptions.'),
    ('05', 'Multiple classes and complex capital', ['MOA-S01', 'MOA-S02', 'MOA-S10'],
     'Class rights, preference structures, conversions, denominational changes and special capital law are not cleared by arithmetic alone.'),
    ('06', 'Alteration effectiveness and registration', ['MOA-S01', 'MOA-S10'],
     'Branch-specific approval, registration and fresh-certificate evidence are required; filing acknowledgement or director declaration alone is insufficient. Section 61 exception must be preserved.'),
    ('07', 'Interstate and Registrar jurisdiction changes', ['MOA-S01', 'MOA-S06', 'MOA-S12', 'MOA-S16'],
     'Verify current delegation, creditor process, orders, both Registrar records and any insolvency exception; distinguish same-State jurisdiction transfer.'),
    ('08', 'Current e-MOA/physical route and portal version', ['MOA-S05', 'MOA-S10'],
     'Latest retained prescribed forms are from 2023. Current complete MCA kits/FAQ PDFs were unavailable; attachment exceptions and live portal validation are not certified.'),
    ('09', 'Special classes, exemptions and nonordinary incorporation', ['MOA-S01', 'MOA-S03', 'MOA-S15'],
     'Special Acts, exemptions, Nidhi, producer, Part I registration, foreign investment/security restrictions and conversions need additional official authority.'),
    ('10', 'Name authority, approval and rectification', ['MOA-S01', 'MOA-S04', 'MOA-S09', 'MOA-S18', 'MOA-S19'],
     'No MCA live availability/trademark matching; current restricted-name rules, approval validity, defaults/cure, rectification orders and delegation require evidence and current-law review.'),
    ('11', 'Public prospectus proceeds and object alteration', ['MOA-S01', 'MOA-S03'],
     'Resolve prospectus/unutilised-money facts, rule 32 process and current SEBI exit requirements. Unknown proceeds facts are not an exemption.'),
    ('12', 'Subscriber authentication and foreign execution', ['MOA-S03', 'MOA-S04', 'MOA-S10', 'MOA-S15', 'MOA-S17'],
     'Witness/subscriber identity, entity authority, foreign notarisation/apostille/consular route and digital authentication require verified evidence; no cryptographic execution/verification here.'),
    ('13', 'Liability change or conversion', ['MOA-S01', 'MOA-S04'],
     'Section 18/65 and conversion rules require a distinct legal package; a changed liability clause is not sufficient proof of valid conversion.'),
]


def gates():
    return [dict(gate_id='MOA-LR-' + n, title=title, source_ids=ids, unresolved_issue=issue,
                 status='NEEDS_LEGAL_REVIEW', future_outcome_if_material_unresolved='REVIEW',
                 relevance_default='UNKNOWN', routing_implementation_status='NOT_IMPLEMENTED')
            for n, title, ids, issue in GATE_SPECS]


def sources():
    records = []
    for path in sorted(CAPTURES.glob('*.json')):
        data = json.loads(path.read_text(encoding='utf-8'))
        if isinstance(data, list):
            records.extend(r for r in data if isinstance(r, dict) and 'retrieved_at' in r)
    result = []
    for sid, filename, title, notified, effective, locators, propositions, notes in SOURCE_SPECS:
        digest = hashlib.sha256((CAPTURES / filename).read_bytes()).hexdigest()
        matches = [r for r in records if r.get('local_file') == filename and r.get('sha256') == digest]
        capture = sorted(matches, key=lambda r: r['retrieved_at'])[-1]
        result.append(dict(source_id=sid, title=title, authority='Government of India / MCA; Gazette or India Code official host',
                           source_url=capture['url'], resolved_url=capture.get('resolved_url', capture['url']),
                           notification_date=notified,
                           publication_date={'MOA-S03': '2014-04-01', 'MOA-S10': '2023-01-21', 'MOA-S19': '2019-05-11'}.get(sid, notified),
                           publication_date_basis='Gazette issue date; Act date is assent/publication of original enactment, not this consolidation.',
                           electronic_gazette_identifier_date={'MOA-S08': '2021-02-02', 'MOA-S09': '2021-07-22', 'MOA-S10': '2023-01-25', 'MOA-S11': '2023-08-04', 'MOA-S12': '2023-10-23', 'MOA-S13': '2025-07-01', 'MOA-S14': '2025-08-29', 'MOA-S15': '2022-05-20', 'MOA-S18': '2020-12-24'}.get(sid),
                           effective_from=effective, effective_to=None, retrieved_at=capture['retrieved_at'],
                           retrieved_on=capture['retrieved_at'][:10], local_file='sources/' + filename,
                           sha256=digest, bytes=(CAPTURES / filename).stat().st_size, locators=locators,
                           locator_convention='One-based physical PDF pages', verified_propositions=propositions,
                           supersession_amendment_notes=notes, status='VERIFIED_WITH_LIMITS',
                           review_status='NEEDS_LEGAL_REVIEW',
                           date_notes='Null means not fully verified or provision-dependent; retrieval date is not publication/effectiveness.'))
    captured = []
    curated = {r['local_file'].removeprefix('sources/') for r in result}
    for path in sorted(CAPTURES.iterdir()):
        if not path.is_file():
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        match = [r for r in records if r.get('local_file') == path.name and r.get('sha256') == digest]
        capture = sorted(match, key=lambda r: r['retrieved_at'])[-1] if match else {}
        captured.append(dict(local_file='sources/' + path.name, sha256=digest, bytes=path.stat().st_size,
                             source_url=capture.get('url'), retrieved_at=capture.get('retrieved_at'),
                             review_status='SEE_CURATED_SOURCE' if path.name in curated else 'NOT_USED_AS_OPERATIVE_LEGAL_AUTHORITY',
                             role='RETAINED_OFFICIAL_INSTRUMENT' if path.name in curated else 'SUPPORTING_CAPTURE_OR_RETRIEVAL_AUDIT'))
    unavailable = [r for r in records if r.get('retrieval_status') == 'UNAVAILABLE']
    return result, captured, unavailable


MODEL_MAPPINGS = [
    dict(legal_structure=structure, schedule_model=table, capital_clause=capital, liability=liability,
         subscription_share_commitment=capital, source_ids=['MOA-S01', 'MOA-S02'])
    for structure, table, capital, liability in [
        ('LIMITED_BY_SHARES', 'TABLE_A', True, 'LIMITED_BY_SHARES'),
        ('GUARANTEE_WITHOUT_SHARE_CAPITAL', 'TABLE_B', False, 'LIMITED_BY_GUARANTEE'),
        ('GUARANTEE_WITH_SHARE_CAPITAL', 'TABLE_C', True, 'LIMITED_BY_GUARANTEE'),
        ('UNLIMITED_WITHOUT_SHARE_CAPITAL', 'TABLE_D', False, 'UNLIMITED'),
        ('UNLIMITED_WITH_SHARE_CAPITAL', 'TABLE_E', True, 'UNLIMITED'),
    ]
]


# Each tuple is a preliminary requirement, never an executable evaluator.
# FAIL descriptions apply only when law, applicability and reliable evidence
# have been established. Gates take unresolved branches to future REVIEW.
RULE_SPECS = [
    ('APP', '001', 'Establish company structure and memorandum purpose', 'DERIVED_VALIDATION', ['01', '02'], ['01', '02', '09'], 'Company structure, stage and incorporation/alteration purpose are established.', 'Established contradictory structural declarations.'),
    ('APP', '002', 'Establish applicable legal regime and date', 'NEEDS_LEGAL_REVIEW', ['01', '03'], ['01', '02', '09'], 'Only after applicable law and date are independently cleared.', 'No legal FAIL solely for an unsupported regime; REVIEW.'),
    ('MOD', '001', 'Use the applicable Schedule I Table A-E', 'DIRECT_STATUTORY', ['01', '02'], ['01', '02', '03', '04'], 'Declared model matches established legal structure.', 'Reliable document uses an incompatible model under cleared law.'),
    ('MOD', '002', 'Preserve conditional model portions', 'DERIVED_VALIDATION', ['01', '02'], ['01', '03', '04'], 'Capital, guarantee and OPC portions are selected for established facts.', 'An applicable mandatory model portion is demonstrably absent or contradictory.'),
    ('NAM', '001', 'Record the company name in the memorandum', 'DIRECT_STATUTORY', ['01', '02'], ['01'], 'Name clause states the company name.', 'Complete reliable memorandum lacks the required name.'),
    ('NAM', '002', 'Apply limited-company suffix and section 8 exception', 'DIRECT_STATUTORY', ['01', '02'], ['01', '03', '04'], 'Suffix is appropriate to limited public/private status or verified section 8 exception.', 'Established limited-company status has an incompatible suffix without an applicable exception.'),
    ('NAM', '003', 'Separate approval/name availability from name text', 'NEEDS_LEGAL_REVIEW', ['01', '04', '09', '18'], ['01', '10'], 'Only after authority, exact approved name and applicable approval validity are verified.', 'Verified approval expressly contradicts the asserted approved name; no live availability inference.'),
    ('STA', '001', 'State the registered-office State', 'DIRECT_STATUTORY', ['01', '02'], ['01'], 'Memorandum states the State; full street address is a separate matter.', 'Complete reliable memorandum omits its required State clause.'),
    ('STA', '002', 'Distinguish State alteration from address/jurisdiction change', 'DERIVED_VALIDATION', ['01', '06'], ['01', '06', '07'], 'Current/proposed State and nature of change are established.', 'Reliable original/amended State facts deterministically contradict the asserted change.'),
    ('OBJ', '001', 'Record objects and matters necessary in furtherance', 'DIRECT_STATUTORY', ['01', '02'], ['01', '02', '03'], 'Current-law object structure is present with applicable furtherance content.', 'Complete reliable document lacks required object structure; no subjective business-feasibility test.'),
    ('OBJ', '002', 'Separate object alteration and public-proceeds conditions', 'DIRECT_STATUTORY', ['01', '03'], ['01', '06', '11'], 'Applicable section 13 object-alteration evidence is verified.', 'Verified applicable mandatory condition is not met; unknown public-money facts remain REVIEW.'),
    ('LIA', '001', 'State limited or unlimited liability', 'DIRECT_STATUTORY', ['01', '02'], ['01', '13'], 'Liability clause matches the established legal structure.', 'Reliable clause omits or contradicts the required liability type.'),
    ('LIA', '002', 'Shares liability is limited to unpaid share amounts', 'DIRECT_STATUTORY', ['01', '02'], ['01'], 'Applicable limited-by-shares liability structure is recorded.', 'Reliable applicable clause contradicts the unpaid-share liability limitation.'),
    ('LIA', '003', 'Record guarantee amount and member undertaking', 'DIRECT_STATUTORY', ['01', '02'], ['01', '03'], 'Guarantee amount and applicable winding-up/member undertaking components are present.', 'Required guarantee amount or undertaking is demonstrably missing or inconsistent.'),
    ('LIA', '004', 'Preserve unlimited liability in Tables D/E', 'DIRECT_STATUTORY', ['01', '02'], ['01', '13'], 'Unlimited-company clause states unlimited liability.', 'Cleared unlimited-company clause falsely limits member liability.'),
    ('CAP', '001', 'Record capital and fixed-denomination share division where applicable', 'DIRECT_STATUTORY', ['01', '02'], ['01', '05'], 'Required capital amount and share division are stated for a company with share capital.', 'Required capital/share division is demonstrably missing.'),
    ('CAP', '002', 'Represent capital arithmetic consistently', 'DERIVED_VALIDATION', ['01', '02'], ['01', '05'], 'Reliable same-currency amounts equal the sum of applicable share-count times face-value amounts.', 'Reliable complete same-unit simple capital schedule has a deterministic arithmetic mismatch.'),
    ('CAP', '003', 'Review multi-class rights and complex capital', 'NEEDS_LEGAL_REVIEW', ['01', '10'], ['01', '05'], 'Only after applicable capital/class rights law is cleared.', 'No FAIL merely because multiple classes exist; unresolved complexity is REVIEW.'),
    ('SUB', '001', 'Record subscription/association intention', 'DIRECT_STATUTORY', ['01', '02'], ['01', '03'], 'Applicable association/subscription clause and named subscribers are present.', 'Complete reliable memorandum lacks required subscription structure.'),
    ('SUB', '002', 'Record each share subscriber commitment', 'DIRECT_STATUTORY', ['01', '02'], ['01', '05'], 'Each applicable subscriber commits at least one share with count indicated.', 'Reliable complete share subscription contains a subscriber below the statutory minimum or lacking required count.'),
    ('SUB', '003', 'Guarantee without capital has no nonmember divisible-profit right', 'DIRECT_STATUTORY', ['01'], ['01', '03'], 'Cleared guarantee/no-capital document does not confer a prohibited nonmember divisible-profit right.', 'Reliable express clause confers the right prohibited by sections 4(7)/13(11).'),
    ('AUT', '001', 'Record subscriber minima by private/public/OPC class', 'DIRECT_STATUTORY', ['01'], ['01', '04', '09'], 'Established formation class has at least 2 private, 7 public, or 1 OPC subscriber as applicable.', 'Reliable complete formation subscriber structure falls below the applicable minimum.'),
    ('AUT', '002', 'Record subscriber particulars and signature or thumb impression', 'DIRECT_RULE', ['03', '04'], ['01', '08', '12'], 'Applicable particulars and authentication evidence are complete; typed particulars are allowed.', 'Reliable complete evidence establishes omission of an applicable mandatory particular or signature.'),
    ('AUT', '003', 'Record witness attestation and identification', 'DIRECT_RULE', ['03', '04', '05', '10'], ['01', '08', '12'], 'Applicable witness identity, attestation and authentication are evidenced.', 'Verified applicable authentication route lacks required witness structure.'),
    ('AUT', '004', 'Review entity representatives and foreign execution', 'NEEDS_LEGAL_REVIEW', ['03', '04', '15'], ['01', '09', '12'], 'Only after authority and applicable foreign/representative execution route are verified.', 'Verified route has an established required authority/authentication defect.'),
    ('ALT', '001', 'Separate section 13 special resolution from exceptions', 'DIRECT_STATUTORY', ['01'], ['01', '04', '06', '13'], 'Applicable section 13 resolution requirement or verified section 61/16 exception is evidenced.', 'Verified applicable branch lacks its required resolution; no blanket special-resolution rule.'),
    ('ALT', '002', 'Voluntary name change approval and fresh certificate', 'DIRECT_STATUTORY', ['01', '04'], ['01', '06', '10'], 'Applicable resolution, approval or conversion exception and fresh certificate are verified.', 'Reliable evidence establishes a claimed effective name change without its applicable statutory prerequisite.'),
    ('ALT', '003', 'Directed name rectification has its own resolution/order route', 'DIRECT_STATUTORY', ['01', '09'], ['01', '06', '10'], 'Section 16 direction and applicable ordinary-resolution/default-allotment route are verified.', 'Verified direction and required action are demonstrably inconsistent.'),
    ('ALT', '004', 'Interstate alteration approval and registration', 'DIRECT_STATUTORY', ['01', '06', '12', '16'], ['01', '06', '07'], 'Applicable order, creditor process and both Registrar records are verified.', 'Reliable complete evidence establishes an unmet cleared statutory prerequisite.'),
    ('ALT', '005', 'Objects alteration resolution and registration', 'DIRECT_STATUTORY', ['01', '03'], ['01', '06', '11'], 'Applicable object alteration is resolved and registered with additional public-money conditions addressed.', 'Reliable evidence establishes a claimed effective object alteration with an unmet applicable requirement.'),
    ('ALT', '006', 'Capital alteration section 61/64 branch', 'DIRECT_STATUTORY', ['01'], ['01', '05', '06'], 'Applicable articles authority, general-meeting action and section 64 notice evidence are established.', 'Reliable evidence establishes failure of a cleared capital-alteration requirement; no blanket section 13 registration dependency.'),
    ('ALT', '007', 'Other alterations and conversion require separate legal basis', 'NEEDS_LEGAL_REVIEW', ['01', '04'], ['01', '06', '09', '13'], 'Only after the specific alteration/conversion branch is legally cleared.', 'No generic FAIL for an unsupported alteration; REVIEW.'),
    ('ALT', '008', 'Separate filing, registration and legal effective date', 'DIRECT_STATUTORY', ['01', '10'], ['01', '06'], 'Branch-specific effectiveness is supported by registration/certificate evidence.', 'Reliable complete evidence contradicts an asserted effective date under a cleared branch.'),
    ('ALT', '009', 'Note alterations in every memorandum copy', 'DIRECT_STATUTORY', ['01'], ['01', '06'], 'Applicable issued copies reflect verified alterations.', 'Reliable identified post-alteration copy omits an established effective alteration.'),
    ('S08', '001', 'Section 8 memorandum form and licence conditions', 'NEEDS_LEGAL_REVIEW', ['01', '03', '07', '10'], ['01', '03', '08'], 'Only after INC-13 wording, licence and model overlay are reconciled with the Act.', 'No FAIL merely for section 8 status or absence of a limited-company suffix.'),
    ('S08', '002', 'Section 8 objects, income and alteration approval restrictions', 'DIRECT_STATUTORY', ['01', '10'], ['01', '03', '06'], 'Verified licence objects/income/nondividend restrictions and prior alteration approval are evidenced.', 'Reliable cleared facts establish a violation of an applicable section 8 requirement.'),
    ('OPC', '001', 'Record OPC nominee and prior written consent', 'DIRECT_STATUTORY', ['01', '02'], ['01', '04', '08'], 'Established OPC memorandum names nominee and applicable consent evidence is present.', 'Reliable complete OPC record lacks a required nominee or consent.'),
    ('OPC', '002', 'Preserve current nominee mechanics and non-alteration exception', 'NEEDS_LEGAL_REVIEW', ['01', '08', '10'], ['01', '04', '08'], 'Only after current eligibility/consent route is verified; nominee change is not treated as MOA alteration.', 'No FAIL based on obsolete INC-3 or resident-only assumptions.'),
    ('OPC', '003', 'Distinguish OPC display requirement from approved name text', 'DIRECT_STATUTORY', ['01'], ['01', '04', '10'], 'Applicable section 12 display and approved name evidence are established.', 'Only a verified applicable display/name requirement is breached; no invented universal inline suffix.'),
    ('FRM', '001', 'Identify INC-33 and declared Schedule model/version', 'FORM_REQUIREMENT', ['05', '10'], ['01', '08'], 'Document identity/version and model selection are independently evidenced.', 'Reliable document expressly misidentifies a cleared required form; unreadable identity is REVIEW.'),
    ('FRM', '002', 'Review physical attachment and electronic incorporation route', 'NEEDS_LEGAL_REVIEW', ['03', '05', '10'], ['01', '03', '04', '08', '12'], 'Only after current applicable portal/attachment route is verified.', 'No FAIL solely for a physical document without establishing its applicable route.'),
    ('FRM', '003', 'Form amendment declaration is not statutory registration', 'FORM_REQUIREMENT', ['01', '10'], ['01', '06', '08'], 'Applicable form declaration and separately required legal effectiveness evidence are distinguished.', 'A cleared required declaration is demonstrably missing; do not infer statutory registration from signature.'),
    ('DOC', '001', 'Establish document identity and complete clause/subscriber pages', 'INTERNAL_CONTROL', [], ['08', '12'], 'Product evidence is complete and independently identified.', 'No statutory FAIL solely for a missing product upload; use REVIEW absent proven legal omission.'),
    ('DOC', '002', 'Preserve OCR, extraction confidence and unknown structure', 'INTERNAL_CONTROL', [], [], 'Evidence is readable with adequate provenance for later checks.', 'No legal FAIL solely for OCR needs or parser failure; REVIEW.'),
    ('XDC', '001', 'Compare name, State, structure and capital across evidence', 'DERIVED_VALIDATION', ['01', '02'], ['01', '06'], 'Independent reliable contemporaneous evidence is consistent.', 'Only deterministic contradiction with cleared authoritative evidence; unresolved source conflicts are REVIEW.'),
    ('XDC', '002', 'Link original/amended memorandum to resolutions and orders', 'DERIVED_VALIDATION', ['01'], ['01', '06', '07', '10', '11'], 'Evidence links identify the same company, alteration and memorandum version.', 'Reliable complete evidence establishes an incompatible alteration/document linkage.'),
    ('XDC', '003', 'Preserve declarations and independent observations separately', 'INTERNAL_CONTROL', [], [], 'Independent observations, provenance and confidence are preserved without overwriting declarations.', 'No legal FAIL from an internal evidence-handling defect alone; REVIEW.'),
    ('MAN', '001', 'Require actual mandatory evaluations, including conditional slots', 'INTERNAL_CONTROL', [], [], 'Every applicable future mandatory slot has exactly one actual evaluation.', 'Missing/duplicate/unknown applicability is REVIEW rather than invented legal FAIL.'),
    ('MAN', '002', 'Material unresolved legal gates must block unqualified readiness', 'INTERNAL_CONTROL', [], [f'{i:02}' for i in range(1, 14)], 'Only when every material legal gate is resolved or established irrelevant.', 'No legal FAIL merely from unresolved law; future REVIEW_REQUIRED.'),
]


def inventory():
    implemented = {
        'MOA-APP-001', 'MOA-MOD-001', 'MOA-MOD-002', 'MOA-CAP-001', 'MOA-CAP-002',
        'MOA-AUT-001', 'MOA-ALT-007', 'MOA-FRM-001', 'MOA-DOC-001',
        'MOA-DOC-002', 'MOA-XDC-001', 'MOA-XDC-003', 'MOA-NAM-001',
        'MOA-STA-001', 'MOA-OBJ-001', 'MOA-LIA-001', 'MOA-SUB-001', 'MOA-MAN-001',
    }
    rules = []
    for group, number, purpose, category, source_numbers, gate_numbers, passed, failed in RULE_SPECS:
        rid = f'MOA-{group}-{number}'
        is_implemented = rid in implemented
        rules.append(dict(rule_id=rid, group=group, title=purpose, purpose=purpose,
                          provenance_category=category, source_ids=['MOA-S' + n for n in source_numbers],
                          legal_review_required=bool(gate_numbers), legal_review_gate_ids=['MOA-LR-' + n for n in gate_numbers],
                          legal_review_status='NEEDS_LEGAL_REVIEW' if gate_numbers else 'INTERNAL_POLICY_ONLY',
                          implementation_status='IMPLEMENTED' if is_implemented else 'REVIEW_GATED' if gate_numbers else 'NOT_IMPLEMENTED',
                          entry_point={'MOA-APP-001': 'domains.mca.compliance.moa.applicability.assess_applicability',
                                       'MOA-MOD-001': 'domains.mca.compliance.moa.applicability.assess_applicability',
                                       'MOA-MOD-002': 'domains.mca.compliance.moa.applicability.assess_applicability',
                                       'MOA-CAP-002': 'domains.mca.compliance.moa.structure.capital_arithmetic',
                                       'MOA-CAP-001': 'domains.mca.compliance.moa.validators.validate_structure',
                                       'MOA-AUT-001': 'domains.mca.compliance.moa.structure.assess_structure',
                                       'MOA-ALT-007': 'domains.mca.compliance.moa.alterations.classify_alteration',
                                       'MOA-FRM-001': 'domains.mca.compliance.moa.document_intake.identify_document',
                                       'MOA-NAM-001': 'domains.mca.compliance.moa.validators.validate_clauses',
                                       'MOA-STA-001': 'domains.mca.compliance.moa.validators.validate_clauses',
                                       'MOA-OBJ-001': 'domains.mca.compliance.moa.validators.validate_clauses',
                                       'MOA-LIA-001': 'domains.mca.compliance.moa.validators.validate_clauses',
                                       'MOA-SUB-001': 'domains.mca.compliance.moa.validators.validate_clauses',
                                       'MOA-XDC-001': 'domains.mca.compliance.moa.cross_validators.validate_cross_documents',
                                       'MOA-MAN-001': 'domains.mca.compliance.moa.mandatory.evaluate_mandatory_completeness',
                                       'MOA-DOC-001': 'domains.mca.compliance.moa.document_intake.intake_document',
                                       'MOA-DOC-002': 'domains.mca.compliance.moa.document_intake.intake_document',
                                       'MOA-XDC-003': 'domains.mca.compliance.moa.evidence_extraction.merge_evidence'}.get(rid),
                          future_outcome_if_material_unresolved='REVIEW',
                          consistency_status='INTERNAL_POLICY_ONLY' if category == 'INTERNAL_CONTROL' else 'LEGAL_AMBIGUITY' if category == 'NEEDS_LEGAL_REVIEW' else 'LEGAL_MATCH',
                          consistency_scope='Requirement design only; no implemented legal evaluator has been audited.',
                          outcomes={'PASS': passed, 'FAIL': failed,
                                    'REVIEW': 'Material missing/unknown/conflicting facts, insufficient independent evidence, unsupported legal branch or unresolved material gate. No assumption of compliance.',
                                    'NOT_APPLICABLE': 'Established facts show this particular rule does not apply; unknown facts are never an exemption.'}))
    return dict(compliance='MOA', phase=6, implementation_status='PARTIAL_PHASE5_6', rule_count=len(rules),
                outcome_aliases={'NA': 'NOT_APPLICABLE'}, rules=rules)


PROFILE_SPECS = [
    ('MOA', 'Original incorporation or existing memorandum evidence', ['01', '02', '03'], ['01', '02', '08', '12'], 'Memorandum is required for incorporation; an existing copy evidences the company constitution.', 'Use applicable Schedule model and verified execution route.', 'Complete legible clauses and subscriber pages with document identity.'),
    ('AMENDED_MOA', 'An alteration or consolidated amended copy is asserted', ['01'], ['01', '06'], 'Section 15 alterations in copies; branch-specific altered-MOA filing evidence.', 'Current applicable alteration route must be verified.', 'Versioned original/amended texts and alteration linkage; a separate original upload is a product comparison need.'),
    ('EMOA_INC33', 'Applicable e-MOA route is established', ['05', '10'], ['01', '08', '12'], 'Underlying memorandum content derives from the Act and Schedule.', 'Retained 2023 INC-33; portal/version and attachment exceptions remain gated.', 'Form identity, selected table, clause pages and subscriber/witness authentication fields.'),
    ('SECTION8_INC13', 'Section 8 company or claimed section 8 memorandum', ['01', '03', '07', '10'], ['01', '03', '08'], 'Section 8 conditions and prior approval restrictions apply subject to verified licence.', 'Rule 19(2) and 2023 INC-13; table A/B/C overlay and wording conflicts require review.', 'Licence, complete special clauses, selected underlying model and authentication evidence.'),
    ('SPECIAL_RESOLUTION', 'Specific alteration branch requires a special resolution', ['01'], ['01', '04', '06', '11'], 'Section 13 subject to section 61 exception; section 16 uses a different route.', 'Relevant filing format/version is outside Phase 2.', 'Resolution text, date, company, clause scope and evidence reference; not universally mandatory for every alteration.'),
    ('GOVERNMENT_ORDER', 'Approval/order is required by the identified alteration branch', ['01', '06', '12', '14'], ['01', '03', '06', '07', '10'], 'Conditional name, State or section 8 approval; verify authority/delegation.', 'Applicable RD-1/INC-23/order route is distinct from memorandum form.', 'Issued order and conditions; an application reference alone is not approval.'),
    ('NAME_APPROVAL', 'Reserved, approved or changed name is relied upon', ['01', '04', '18'], ['01', '06', '10'], 'Conditional statutory approval/reservation relationship.', 'Current approval route and validity require verification; no live MCA query.', 'Exact name, authority, scope, dates and relevant certificate.'),
    ('SUBSCRIBER_EVIDENCE', 'Subscriber particulars, commitment or execution requires supporting evidence', ['01', '02', '03', '04', '10'], ['01', '04', '08', '12'], 'Required subscription and authentication may be within the memorandum itself.', 'Applicable electronic witness/subscriber fields or physical execution route.', 'Complete subscriber page and linked identity/authority/witness evidence; no universal separate PDF requirement.'),
    ('CAPITAL_ALTERATION_SUPPORT', 'A capital alteration is asserted', ['01'], ['01', '05', '06'], 'Applicable sections 61/64 authority, action and notice; not a complete SH-7/PAS audit.', 'Filing form/version and special capital branches require separate verification.', 'Previous/proposed capital, articles authority, resolution and notice/registration evidence as applicable.'),
    ('REGISTRATION_CERTIFICATE', 'Registration or fresh certificate is material to claimed effectiveness', ['01', '09'], ['01', '06', '07', '10'], 'Conditional statutory registration/certificate depending on alteration branch.', 'Applicable certificate identity must be verified.', 'Issued certificate/Registrar entry tied to the correct company and alteration; distinguish acknowledgement.'),
    ('UNKNOWN', 'Document type cannot yet be independently established', [], [], 'No statutory requirement inferred from an unclassified upload.', 'No form identity inferred.', 'Preserve original file and route unresolved identity to future REVIEW.'),
]


def profiles():
    return dict(compliance='MOA', phase=2, implementation_status='NOT_IMPLEMENTED', profiles=[
        dict(profile_id=kind, condition=condition, source_ids=['MOA-S' + n for n in ids],
             legal_review_gate_ids=['MOA-LR-' + n for n in gs], statutory_document_requirement=statute,
             form_requirement=form, product_evidence_requirement=product, unconditionally_mandatory=False,
             intake_implementation_status='NOT_IMPLEMENTED', extraction_implementation_status='NOT_IMPLEMENTED')
        for kind, condition, ids, gs, statute, form, product in PROFILE_SPECS])


def main():
    reviewed, captures, failures = sources()
    registry = dict(compliance='MOA', phase=2, legal_clearance='PARTIAL',
                    source_manifest='domains/mca/legal/moa/source_manifest.json', sources=reviewed,
                    legal_review_gates=gates(), model_mappings=MODEL_MAPPINGS,
                    model_overlays={'OPC': 'Underlying legal structure selects table; OPC nominee/subscriber provisions and eligibility remain gated.',
                                    'SECTION8': 'INC-13 is a document form, not Table F: retained form selects Table A/B/C; legal/form wording remains gated.'})
    write(MODULE / 'sources.json', registry)
    manifest = dict(registry, phase=1, verification_date='2026-09-09',
                    scope='Official-source baseline and explicit legal gaps; not exhaustive current-law certification.',
                    captured_artifacts=captures, unavailable_retrievals=failures,
                    nonoperative_observations=[
                        {'title': '2026 draft Incorporation Rules consultation', 'source_url': 'https://www.pib.gov.in/PressReleasePage.aspx?PRID=2252805&lang=1&reg=1',
                         'local_file': 'sources/draft_2026_observation.html', 'publication_date': '2026-04-17',
                         'status': 'DRAFT_OBSERVATION_NOT_ENACTED_AUTHORITY',
                         'note': 'Draft consultation does not prove enactment or absence of subsequent final rules.'},
                        {'title': 'Official MCA e-MOA kit and V3 FAQ indexed observations',
                         'source_urls': ['https://www.mca.gov.in/Ministry/pdf/SPICe%2B_MoA_help.pdf',
                                         'https://www.mca.gov.in/Ministry/pdf/SPICe%2Band_linked_filings_FAQs_V3_13%20Jan_2022_updated.pdf'],
                         'status': 'FULL_ARTIFACT_UNAVAILABLE_NOT_OPERATIVE_AUTHORITY',
                         'note': 'Search-index snippets mention more-than-seven/foreign-subscriber physical attachment exceptions. Do not implement these from snippets or infer publication date from filename.'}])
    write(LEGAL / 'source_manifest.json', manifest)
    write(MODULE / 'document_profiles.json', profiles())
    write(MODULE / 'rule_inventory.json', inventory())
    print(f'{len(reviewed)} source entries; {len(captures)} captures; {len(RULE_SPECS)} unimplemented rules; {len(PROFILE_SPECS)} profiles; {len(GATE_SPECS)} legal gates')


if __name__ == '__main__':
    main()
