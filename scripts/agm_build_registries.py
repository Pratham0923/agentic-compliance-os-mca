"""Offline AGM registry authoring and Phase 6 consistency audit metadata."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / 'domains/mca/compliance/agm'

# These IDs implement baseline applicability/timing only. Their proposed Phase 5
# PASS/FAIL outcomes are still design intent, not executable validator findings.
IMPLEMENTED = {
    'AGM-APP-001': 'domains.mca.compliance.agm.applicability.assess_applicability',
    'AGM-APP-002': 'domains.mca.compliance.agm.applicability.assess_applicability',
    'AGM-TIME-001': 'domains.mca.compliance.agm.deadlines.assess_deadlines',
    'AGM-TIME-002': 'domains.mca.compliance.agm.deadlines.assess_deadlines',
    'AGM-GAP-001': 'domains.mca.compliance.agm.deadlines.assess_deadlines',
    'AGM-EXT-001': 'domains.mca.compliance.agm.deadlines.assess_deadlines',
    'AGM-EXT-002': 'domains.mca.compliance.agm.deadlines.assess_deadlines',
}


def write(name, value):
    (MODULE / name).write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')


def build():
    manifest = json.loads((ROOT / 'domains/mca/legal/agm/source_manifest.json').read_text(encoding='utf-8'))
    write('sources.json', dict(compliance='AGM', phase=2, legal_clearance='PARTIAL',
                              source_manifest='domains/mca/legal/agm/source_manifest.json',
                              sources=manifest['sources'],legal_review_gates=manifest['legal_review_gates']))
    # group, title, provenance, source ids, additional review gates, proposed pass, proposed fail
    specs = [
        ('APP','Establish ordinary AGM requirement','DIRECT_STATUTORY',['AGM-S01'],[1],
         'Established domestic non-OPC requirement and cleared regime','No legal FAIL solely for an excluded company; use NA or REVIEW'),
        ('APP','OPC exclusion and member-action separation','DIRECT_STATUTORY',['AGM-S01'],[1],
         'Established OPC exclusion recorded without inventing an AGM','Evidence establishes an erroneous asserted AGM requirement'),
        ('TIME','First AGM financial-year limit','DIRECT_STATUTORY',['AGM-S01'],[7],
         'Evidenced first AGM within applicable nine-month limit','Evidenced applicable first-AGM limit breached'),
        ('TIME','Subsequent AGM financial-year limit','DIRECT_STATUTORY',['AGM-S01'],[7],
         'Evidenced subsequent AGM meets applicable six-month or cleared order limit','Applicable evidenced deadline breached'),
        ('TIME','Annual holding obligation','DIRECT_STATUTORY',['AGM-S01'],[3,7],
         'Annual holding obligation satisfied with first-year treatment established','Established annual holding obligation breached'),
        ('GAP','Fifteen-month inter-AGM limit','DIRECT_STATUTORY',['AGM-S01'],[4,7],
         'Identified consecutive AGM dates meet applicable gap limit','Established consecutive gap breaches applicable limit'),
        ('EXT','Registrar grant and maximum extension','DIRECT_STATUTORY',['AGM-S01'],[7],
         'Evidenced non-first Registrar grant within three months and applicable scope','Purported ordinary extension exceeds statutory power or is contradicted by order'),
        ('EXT','First AGM exclusion from ordinary extension','DIRECT_STATUTORY',['AGM-S01'],[1,3],
         'No reliance on ordinary Registrar extension for first AGM','First AGM relies on ordinary s96 Registrar extension'),
        ('PLACE','Called during business hours','DIRECT_STATUTORY',['AGM-S01'],[1],
         'Established start/call time within 09:00-18:00 or cleared exemption','Established applicable start/call time outside permitted hours'),
        ('PLACE','National Holiday restriction','DIRECT_STATUTORY',['AGM-S01'],[1,3],
         'Date not a prohibited National Holiday under applicable authority','Established prohibited date without applicable exemption'),
        ('PLACE','Registered-office locality or authorised venue','DIRECT_STATUTORY',['AGM-S01','AGM-S12','AGM-S13'],[1,5],
         'Locality rule or evidenced applicable alternate-venue branch satisfied','Established venue outside applicable permission'),
        ('PLACE','Virtual and hybrid authority','NEEDS_LEGAL_REVIEW',[],[2],
         'Reserved for later source-backed implementation; no current PASS','No automatic FAIL based solely on virtual mode'),
        ('NOTICE','Notice period and contents','DIRECT_STATUTORY',['AGM-S01'],[7,9],
         'Applicable clear-day period and date/day/time/place/business established','Applicable evidenced notice requirement breached without valid alternative'),
        ('NOTICE','Recipient coverage and accidental omission','DIRECT_STATUTORY',['AGM-S01'],[9,10],
         'Entitled recipients covered or legally established s101(4) treatment','Established material notice breach outside s101(4); missing proof alone is REVIEW'),
        ('NOTICE','Electronic notice and sending records','DIRECT_RULE',['AGM-R18'],[],
         'Applicable electronic sending and record requirements evidenced','Evidenced applicable electronic notice requirement breached'),
        ('SHORT','Shorter AGM notice consent','DIRECT_STATUTORY',['AGM-S01'],[9,10],
         'At least 95 percent of entitled members consent with evidence under applicable regime','Established insufficient AGM member consent under applicable regime'),
        ('BUS','Ordinary versus special business','DIRECT_STATUTORY',['AGM-S01'],[9],
         'Items correctly classified against four ordinary categories','Evidenced special item incorrectly treated as ordinary'),
        ('BUS','Special-business explanatory statement','DIRECT_STATUTORY',['AGM-S01'],[9,10],
         'Required annexure and deterministic disclosure fields evidenced','Established required explanatory statement missing; subjective adequacy is REVIEW'),
        ('QUOR','Private quorum and articles','DIRECT_STATUTORY',['AGM-S01','AGM-S10','AGM-S11'],[9],
         'Personally present member facts satisfy applicable private/articles threshold','Established personal attendance below applicable private threshold'),
        ('QUOR','Public member-count thresholds','DIRECT_STATUTORY',['AGM-S01'],[1,10],
         'Meeting-date membership and attendance satisfy applicable 5/15/30 or larger articles threshold','Established attendance below applicable public/articles threshold'),
        ('ATT','Chairman appointment','DIRECT_STATUTORY',['AGM-S01'],[9,10],
         'Applicable articles/election and poll mechanics evidenced','Established breach of applicable chair selection requirement'),
        ('ATT','Auditor attendance or exemption','DIRECT_STATUTORY',['AGM-S01'],[1,10],
         'Auditor or qualified authorised representative present or company exemption evidenced','Established unexcused absence under applicable s146'),
        ('ATT','Governance attendance and SS-2','NEEDS_LEGAL_REVIEW',['AGM-S01'],[1,6],
         'Only after applicable statutory/SS-2 presence obligations are established','Only established breach of a verified applicable presence duty'),
        ('REP','Proxy authority and limits','DIRECT_STATUTORY',['AGM-S01'],[9,10],
         'Applicable written/signed proxy rights and deposit mechanics evidenced','Established applicable proxy requirement breached'),
        ('REP','Proxy rules and prescribed identity','DIRECT_RULE',['AGM-R19'],[1,10],
         'Applicable member/capital limits and prescribed proxy identity evidenced','Established applicable Rule 19 limit or authority breach'),
        ('REP','Corporate and government representatives','DIRECT_STATUTORY',['AGM-S01'],[10],
         'Represented members and governing authority established','Purported representation contradicted by established authority evidence'),
        ('VOTE','Show of hands and poll','DIRECT_STATUTORY',['AGM-S01'],[9,10],
         'Applicable mode, poll demand eligibility and timing evidenced','Established applicable poll or voting-mode breach'),
        ('VOTE','Electronic voting and poll scrutiny','DIRECT_RULE',['AGM-R20','AGM-R21','AGM-S04'],[1,10],
         'Applicable voting branch and independent scrutiny evidenced','Established applicable voting or scrutiny requirement breached'),
        ('VOTE','Ordinary and special majority','DIRECT_STATUTORY',['AGM-S01'],[10],
         'Established entitled votes and notice satisfy relevant s114 majority','Established applicable notice/majority condition fails'),
        ('VOTE','Special-notice matters','DIRECT_RULE',['AGM-S01','AGM-R23'],[9,10],
         'Applicable special-notice matter and required notices evidenced','Established special-notice trigger without required valid notice'),
        ('MIN','Minutes entry and record structure','DIRECT_STATUTORY',['AGM-S01'],[1,6,7],
         'Established entry within 30 days of conclusion and objective record requirements','Established applicable minutes entry/structure breach after obligation matures'),
        ('MIN','Minutes signature and preservation','DIRECT_RULE',['AGM-R25','AGM-S04'],[1,6,7],
         'Applicable dated signature, authority, custody and permanent preservation evidenced','Established applicable minutes signature or storage breach'),
        ('ADJ','Quorum-related adjournment','DIRECT_STATUTORY',['AGM-S01'],[4,9],
         'Established half-hour, adjournment and notice mechanics satisfied','Established applicable quorum-adjournment procedure breached'),
        ('ADJ','Actual resolution date at adjournment','DIRECT_STATUTORY',['AGM-S01'],[4],
         'Resolution date reflects actual passage at identified adjourned event','Established backdating of adjourned resolution'),
        ('ADJ','Holding deadline and adjourned completion','NEEDS_LEGAL_REVIEW',['AGM-S01'],[4,7],
         'Reserved pending source-backed interpretation','No inferred s96 completion FAIL from s116 alone'),
        ('STRUCT','Document identity and event binding','INTERNAL_CONTROL',[],[],
         'Required product evidence bound to correct company/event and identifiable role','Evidence established as corrupt or belonging to a different event'),
        ('STRUCT','Document fields and legibility','INTERNAL_CONTROL',[],[],
         'Required objective fields readable and attributable','Established product structure requirement violated; unreadability is REVIEW'),
        ('XDOC','Notice, attendance and minutes consistency','DERIVED_VALIDATION',['AGM-S01'],[10],
         'Independent documents agree on material event facts','Established material contradiction across independent documents'),
        ('XDOC','Declarations versus independent evidence','INTERNAL_CONTROL',[],[],
         'Material declarations supported by independently extracted evidence','Established material declaration/evidence contradiction'),
        ('COMP','Conditional evidence completeness','INTERNAL_CONTROL',[],[],
         'Every applicable evidence obligation has attributable complete coverage','No legal FAIL from an unknown or incomplete product schedule alone; REVIEW'),
        ('COMP','Legal-review coverage','INTERNAL_CONTROL',[],list(range(1,11)),
         'All material gates resolved through authorised source-backed review','No legal FAIL solely from an unresolved gate; REVIEW'),
    ]
    counters = {}
    rules = []
    for group,title,category,sids,gates,passed,failed in specs:
        counters[group] = counters.get(group,0)+1
        if category in {'DIRECT_STATUTORY','DIRECT_RULE','DERIVED_VALIDATION'}:
            gates = sorted(set(gates+[8]))
        rules.append(dict(rule_id=f'AGM-{group}-{counters[group]:03}',group=group,title=title,purpose=title,
                          provenance_category=category,source_ids=sids,
                          legal_review_required=bool(gates),legal_review_gate_ids=[f'AGM-LR-{g:02}' for g in gates],
                          legal_review_status='NEEDS_LEGAL_REVIEW' if gates else 'INTERNAL_POLICY_ONLY',
                          implementation_status='NOT_IMPLEMENTED',future_outcome_if_material_unresolved='REVIEW',
                          outcomes={'PASS':passed,'FAIL':failed,
                                    'REVIEW':'Missing, conflicting or insufficient material evidence; unresolved material legal gate. No automatic legal conclusion.',
                                    'NOT_APPLICABLE':'Established facts show this specific rule is outside the event/regime/stage; unknown is not NA.'}))
    for rule in rules:
        if rule['rule_id'] in IMPLEMENTED:
            rule.update(implementation_status='IMPLEMENTED', implemented_phase=3,
                        entry_point=IMPLEMENTED[rule['rule_id']],
                        implementation_scope='Ordinary retained-law baseline only; review gates remain open.',
                        validator_status='NOT_IMPLEMENTED')
    review_only = {'AGM-PLACE-004', 'AGM-ATT-003', 'AGM-REP-001', 'AGM-REP-002', 'AGM-REP-003',
                   'AGM-VOTE-002', 'AGM-VOTE-004', 'AGM-ADJ-001', 'AGM-ADJ-002', 'AGM-ADJ-003'}
    behavior = {
        'AGM-APP-001': 'Explicit ordinary domestic non-OPC scope plus case legal review; unresolved classes return REVIEW.',
        'AGM-APP-002': 'OPC baseline excludes AGM; conservative NO_AGM_ACTION with review, never inferred meeting validity.',
        'AGM-TIME-001': 'Nine-month first-FY limit and independently evidenced actual meeting date.',
        'AGM-TIME-002': 'Subsequent FY/gap controlling effective deadline; independently evidenced lateness can FAIL.',
        'AGM-TIME-003': 'Current annual holding year and explicit annual-history coverage; first-year branch excluded.',
        'AGM-GAP-001': 'Separate fifteen-month bound; unresolved adjournment and overlap do not get guessed conclusions.',
        'AGM-EXT-001': 'Role-bound grant, duration, original/extended dates, order/reference/authority reconciliation; ambiguous orders REVIEW.',
        'AGM-EXT-002': 'First-AGM ordinary extension reliance FAIL under case-cleared statute; no extension applied.',
        'AGM-PLACE-001': 'Independently observed local start time in 09:00-18:00; missing timezone or ambiguity REVIEW.',
        'AGM-PLACE-002': 'Explicit National Holiday fact under case-reviewed holiday/legal regime; no weekend ban inferred.',
        'AGM-PLACE-003': 'Independent locality or unanimous advance written/electronic India-venue consent; unclear authority REVIEW.',
        'AGM-PLACE-004': 'Physical branch NA; virtual/hybrid remains REVIEW regardless of supplied case review.',
        'AGM-NOTICE-001': 'Role-specific notice/dispatch/service/meeting dates, clear-day baseline or consent route; no invented service.',
        'AGM-NOTICE-002': 'Explicit complete coverage and deliberate omission evidence; missing narrative categories only REVIEW.',
        'AGM-NOTICE-003': 'Electronic-record completeness assertion for electronic mode; other known modes NA, unknown modes REVIEW.',
        'AGM-SHORT-001': '95 percent entitled-member headcount, written/electronic consent and date; inconsistent percentage/count REVIEW.',
        'AGM-BUS-001': 'One completely identified ordinary/special item; four statutory ordinary categories; multi-item schedules REVIEW.',
        'AGM-BUS-002': 'Explicit missing annexure for identified special item FAIL; ordinary item NA; subjective adequacy outside scope.',
        'AGM-QUOR-001': 'Complete personal attendance versus max(2, evidenced articles requirement), without adding proxies.',
        'AGM-QUOR-002': 'Meeting-date membership yields 5/15/30 thresholds, raised by articles; incomplete coverage REVIEW.',
        'AGM-ATT-001': 'Recorded chair and show-of-hands selection under reviewed articles; other procedures REVIEW.',
        'AGM-ATT-002': 'Auditor present, company exemption or qualified representative; explicit unexcused absence FAIL.',
        'AGM-ATT-003': 'Explicit non-applicable statutory committee duty NA in scoped prototype; applicable/unknown duties REVIEW; no SS-2 failure invented.',
        'AGM-REP-001': 'Explicit zero proxies NA; positive branch signature check and procedural REVIEW.',
        'AGM-REP-002': 'Explicit zero proxies NA; bounded count check with capital/exception mechanics REVIEW.',
        'AGM-REP-003': 'Zero representatives NA; recorded authority and distinct-member assertions checked, broader validity remains gated.',
        'AGM-VOTE-001': 'Show-of-hands/no-poll consistency; poll and other procedural modes REVIEW.',
        'AGM-VOTE-002': 'Unlisted sub-1000-member no-poll show-of-hands branch NA; electronic/poll scrutiny REVIEW.',
        'AGM-VOTE-003': 'One identified resolution: recorded result reconciled with for/against arithmetic and special intention; proper rejection is not meeting failure.',
        'AGM-VOTE-004': 'Explicit absence of special-notice trigger NA; triggered or unknown special notice REVIEW.',
        'AGM-MIN-001': 'Independent conclusion-to-entry 30-day window, book and numbering; no premature failure or future completion.',
        'AGM-MIN-002': 'Signature window, chair identity, page signatures and storage/preservation evidence; exceptional signers REVIEW.',
        'AGM-ADJ-001': 'Explicit non-adjournment NA; adjourned proceedings REVIEW without inferred reduced quorum.',
        'AGM-ADJ-002': 'Explicit non-adjournment NA; disputed actual resolution date at adjournment REVIEW.',
        'AGM-ADJ-003': 'Adjournment completion/deadline meaning remains REVIEW; never infer it from section 116.',
        'AGM-STRUCT-001': 'Conditional product role slots; missing or unusable evidence REVIEW, no universal statutory upload claim.',
        'AGM-STRUCT-002': 'Per-document intake usability and single-event binding; malformed/OCR/unknown/mismatched identities REVIEW.',
        'AGM-XDOC-001': 'Role-aware candidate consistency: equal/weak conflicts REVIEW; unequal high-confidence deterministic contradictions FAIL.',
        'AGM-XDOC-002': 'Independent identity/FY/event/notice/attendance versus declarations; absent or unbound evidence REVIEW.',
        'AGM-COMP-001': 'Actual expected-slot coverage, missing/duplicate/stale/invalid findings, duplicate evidence and gate review checks.',
        'AGM-COMP-002': 'Case-scoped, fingerprint-bound review records; global NEEDS_LEGAL_REVIEW status preserved.',
    }
    for rule in rules:
        rid = rule['rule_id']
        module = ('mandatory' if rid == 'AGM-COMP-001' else 'document_validators' if rule['group'] == 'STRUCT'
                  else 'cross_validators' if rule['group'] == 'XDOC' else 'validators')
        rule.update(implementation_status='REVIEW_GATED' if rid in review_only else 'IMPLEMENTED', validator_status='IMPLEMENTED', implemented_phase=6,
                    entry_point='domains.mca.compliance.agm.' + module,
                    implementation_scope='Case-reviewed ordinary statutory subset; unresolved branches return REVIEW.',
                    implemented_behavior=behavior[rid],
                    review_gated_behavior=rid in review_only,
                    consistency_status=('INTERNAL_POLICY_ONLY' if rule['provenance_category'] == 'INTERNAL_CONTROL'
                                        else 'LEGAL_AMBIGUITY' if rid in review_only else 'LEGAL_MATCH'))
    write('rule_inventory.json',dict(compliance='AGM',phase=6,implementation_status='IMPLEMENTED_WITH_REVIEW_GATES',
                                     outcome_aliases={'NA':'NOT_APPLICABLE'},rule_count=len(rules),rules=rules))
    profile_specs = [
        ('AGM_NOTICE','s101 notice required for applicable meeting',['AGM-S01'],[6,8,9],
         'CONDITIONAL_STATUTORY','Subject to full SS-2 verification','Core notice content for applicable event'),
        ('NOTICE_DISPATCH_PROOF','Electronic sending records under Rule 18; other mode evidence differs',['AGM-R18'],[6,7,8],
         'CONDITIONAL_ELECTRONIC_RECORDS','Subject to full SS-2 verification','Sending/service evidence; no universally prescribed separate PDF'),
        ('SHORTER_NOTICE_CONSENT','Applicable AGM uses shorter notice',['AGM-S01'],[8,9,10],
         'CONDITIONAL_STATUTORY','Subject to full SS-2 verification','Consent headcount, denominator, date and resolution scope'),
        ('AGM_MINUTES','Post-meeting minutes duty; class and stage matter',['AGM-S01','AGM-R25'],[1,6,8],
         'CONDITIONAL_STATUTORY','Subject to full SS-2 verification','Meeting record, entry/signature dates and book reference'),
        ('ATTENDANCE_REGISTER','Quorum/attendance evidence; Rule 21 poll branch names register',['AGM-S01','AGM-R21'],[6,8,10],
         'CONDITIONAL_POLL_RECORD','Subject to full SS-2 verification','Personal attendance, proxies and representatives kept distinct'),
        ('PROXY_EVIDENCE','Proxy appointed and permitted under applicable regime',['AGM-S01','AGM-R19'],[1,8,9,10],
         'CONDITIONAL_STATUTORY','Subject to full SS-2 verification','Signed authority, deposit time, represented members and MGT-11 identity'),
        ('BOARD_NOTICE_APPROVAL','Evidence of authority to convene/approve notice where relevant',[],[1,6],
         'NOT_ASSERTED_AS_UNIVERSAL','NEEDS_LEGAL_REVIEW','Product evidence of Board authority; not a universal statutory upload'),
        ('EXTENSION_ORDER','Registrar extension relied upon',['AGM-S01'],[7,8],
         'CONDITIONAL_ORDER_AUTHORITY','NOT_ASSERTED','Actual grant and scope required to support reliance; application is insufficient'),
        ('VOTING_SCRUTINIZER_REPORT','Applicable poll/electronic voting branch',['AGM-S01','AGM-R20','AGM-R21'],[1,8,10],
         'CONDITIONAL_RULE_REQUIREMENT','Subject to full SS-2 verification','Mode-specific results and scrutiny; not required for every show of hands'),
        ('UNKNOWN','Document not yet identified',[],[],
         'NOT_ASSERTED','NOT_ASSERTED','Retain identity uncertainty; cannot establish coverage'),
    ]
    profiles = []
    for pid,condition,sids,gates,stat,ss,product in profile_specs:
        profiles.append(dict(profile_id=pid,condition=condition,source_ids=sids,
                             statutory_evidence_requirement=stat,ss2_requirement=ss,
                             product_evidence_requirement=product,unconditionally_mandatory=False,
                             form_attachment_requirement='NOT_ASSERTED',
                             legal_review_gate_ids=[f'AGM-LR-{g:02}' for g in gates],
                             implementation_status='IMPLEMENTED',
                             intake_implementation_status='IMPLEMENTED',
                             extraction_implementation_status='IMPLEMENTED',
                             extraction_scope='Supported labelled text and conservative explicit narrative patterns; unknown layouts remain reviewable.'))
    write('document_profiles.json',dict(compliance='AGM',phase=6,implementation_status='IMPLEMENTED',
                                       profiles=profiles,notes='Conditional product evidence role validation; no universal statutory upload requirement. All material source gates remain open globally.'))


if __name__ == '__main__':
    build()
