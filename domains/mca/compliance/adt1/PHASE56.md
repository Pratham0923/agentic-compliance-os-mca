# ADT-1 Phase 5/6 legal consistency audit and prototype freeze

Assessment date: 2026-09-07. Audit basis is the retained Phase 1 package, not a
new claim of current legal verification. All 11 global gates remain
NEEDS_LEGAL_REVIEW. No source manifests, source PDFs or global gate states changed.

## Outcome and supported boundary

The deterministic prototype can be frozen for the reviewed ordinary members'
AGM appointment/reappointment path with one identified individual auditor or firm,
its named signing CA, and the prescribed GSR359E-2025 form. Readiness is limited
to the documented evidence prototype. External qualification, live MCA mechanics,
fees/relief, exceptional appointments, material rotation/committee questions,
joint-auditor layout assignment and special signatories remain outside ready scope.

There are 27 bounded implemented rules and 7 review-only legal rules. All 34 stable
IDs have executable Finding routing; review-only rules never claim to implement
uncleared legal mechanics. The seven are AUTH-002, AUTH-003, DOC-004, TEN-001,
ELIG-002, PREV-002 and PREV-003 (each prefixed ADT1-).

## Comparison against retained authority

Compared implementation with:

- `domains/mca/legal/adt1/phase1_legal_verification.md`, especially sections 2-6;
- `domains/mca/legal/adt1/source_manifest.json`, including source quality and all gates;
- `domains/mca/compliance/adt1/sources.json`, whose sources and gates remain identical to
  the manifest (covered by hash/source/gate registry regression tests).

LEGAL_MATCH means a match within the stated bounded behavior, not global legal
clearance. INTERNAL_POLICY_ONLY controls have no fabricated statutory authority.
LEGAL_AMBIGUITY means the relevant legal mechanic stays review-only. No unresolved
IMPLEMENTATION_TOO_STRICT, IMPLEMENTATION_TOO_LENIENT or OUTDATED_SOURCE finding
was identified within the frozen boundary. Inaccessible/rejected historical
artifacts and the non-operative Bill remain excluded from runtime authority.

| Classification | Rules |
|---|---:|
| LEGAL_MATCH | 21 |
| LEGAL_AMBIGUITY | 7 |
| INTERNAL_POLICY_ONLY | 6 |
| IMPLEMENTATION_TOO_STRICT | 0 |
| IMPLEMENTATION_TOO_LENIENT | 0 |
| OUTDATED_SOURCE | 0 |

## Per-rule audit

| Rule | Status | Consistency | Source IDs | Implemented behavior |
|---|---|---|---|---|
| ADT1-APP-001 | IMPLEMENTED | LEGAL_MATCH | ADT-S01, ADT-S02, ADT-S04 | Converts bounded applicability decisions to findings; continuation has explicit no-filing-action routing; exceptional events REVIEW. |
| ADT1-APP-002 | IMPLEMENTED | INTERNAL_POLICY_ONLY | Internal control | Requires complete case-bound gate review records; all eleven global gates stay open; live/external assurance cannot be cleared by static form sources. |
| ADT1-AUTH-001 | IMPLEMENTED | LEGAL_MATCH | ADT-S01 | Checks independent operative members authority in ordinary regime; reliable Board authority FAIL; absent/conflicting/exceptional authority REVIEW. |
| ADT1-AUTH-002 | REVIEW_GATED | LEGAL_AMBIGUITY | ADT-S01 | Ordinary branch NOT_APPLICABLE; first/vacancy sequence remains REVIEW without calculating special deadlines. |
| ADT1-AUTH-003 | REVIEW_GATED | LEGAL_AMBIGUITY | ADT-S01, ADT-S02, ADT-S04 | Explicitly excluded committee requirement NOT_APPLICABLE; material/unknown committee selection remains REVIEW. |
| ADT1-DEAD-001 | IMPLEMENTED | LEGAL_MATCH | ADT-S01, ADT-S02 | Converts meeting-anchored assessment; requires strong independent resolution date and explicit case time clearance; otherwise null dates and REVIEW. |
| ADT1-DEAD-002 | IMPLEMENTED | LEGAL_MATCH | ADT-S01 | Timely/due-today PASS; verified late FAIL; unknown chronology REVIEW; separate filing possibility retained. |
| ADT1-DEAD-003 | IMPLEMENTED | INTERNAL_POLICY_ONLY | ADT-S01 | Internal readiness policy blocks verified lateness; section 403 legal possibility is retained independently. |
| ADT1-DOC-001 | IMPLEMENTED | LEGAL_MATCH | ADT-S04 | Requires identified company intimation attachment and affirmative sent/event content; missing/wrong/corrupt FAIL; ambiguous REVIEW. |
| ADT1-DOC-002 | IMPLEMENTED | LEGAL_MATCH | ADT-S04 | Requires identified written-consent attachment for ordinary path; missing/wrong/corrupt FAIL; ambiguous REVIEW. |
| ADT1-DOC-003 | IMPLEMENTED | INTERNAL_POLICY_ONLY | ADT-S01 | Requires operative member resolution/minutes as product evidence, expressly not a universal MCA attachment. |
| ADT1-DOC-004 | REVIEW_GATED | LEGAL_AMBIGUITY | ADT-S04 | No exceptional attachment mechanics inferred; ordinary exclusions NOT_APPLICABLE, material transition/order uploads REVIEW. |
| ADT1-AUD-001 | IMPLEMENTED | LEGAL_MATCH | ADT-S04 | Independent auditor category and appointed-name consistency, including identity binding in each core evidence document. |
| ADT1-AUD-002 | IMPLEMENTED | LEGAL_MATCH | ADT-S04 | Firm name/FRN compared separately from named person and membership; individual firm requirement excluded. |
| ADT1-AUD-003 | IMPLEMENTED | LEGAL_MATCH | ADT-S01, ADT-S04 | Named CA/signing person and membership checked separately from appointed firm and FRN. |
| ADT1-AUD-004 | IMPLEMENTED | LEGAL_MATCH | ADT-S04 | Compares explicitly scoped person/firm PAN in prescribed 2025 form; ambiguous unscoped PAN REVIEW; no live conditional requirements asserted. |
| ADT1-DATE-001 | IMPLEMENTED | LEGAL_MATCH | ADT-S01, ADT-S04 | Checks decision/operative resolution dates against independent evidence; unresolved chronology REVIEW. |
| ADT1-DATE-002 | IMPLEMENTED | LEGAL_MATCH | ADT-S01, ADT-S02 | Checks office start and explicit sixth-AGM relative endpoint; no five-calendar-year conversion; unresolved future calendar endpoint REVIEW. |
| ADT1-DATE-003 | IMPLEMENTED | LEGAL_MATCH | ADT-S04 | Checks complete account-period schedule against independent draft; complete April-March year counts checked; other spans/layouts REVIEW. |
| ADT1-TEN-001 | REVIEW_GATED | LEGAL_AMBIGUITY | ADT-S01, ADT-S02, ADT-S07 | Reviewed explicit rotation exclusion NOT_APPLICABLE; material/unknown class/history and listed contradictions REVIEW; no rotation threshold engine. |
| ADT1-CONS-001 | IMPLEMENTED | LEGAL_MATCH | ADT-S01 | Affirmative written consent plus issue/receipt before appointment; clear denial/late chronology FAIL; missing/ambiguous/same-day timing REVIEW. |
| ADT1-ELIG-001 | IMPLEMENTED | LEGAL_MATCH | ADT-S01, ADT-S02 | Requires certificate and explicit Rule 4(1)/section 141-related assertions plus pre-appointment issue/receipt; missing FAIL; vague/incomplete REVIEW; no external eligibility claim. |
| ADT1-ELIG-002 | REVIEW_GATED | LEGAL_AMBIGUITY | ADT-S01, ADT-S02, ADT-S04 | Known issues, incomplete disqualification/proceedings schedules or uncertain limits REVIEW; explicit nil schedules permit excluding external-assurance work in bounded scope. |
| ADT1-PREV-001 | IMPLEMENTED | LEGAL_MATCH | ADT-S01, ADT-S04 | Previous identity/date consistency and bounded impossible chronology/successor references; no transition event fabricated from resignation alone. |
| ADT1-PREV-002 | REVIEW_GATED | LEGAL_AMBIGUITY | ADT-S01 | Positively absent transition NOT_APPLICABLE; resignation replacement approvals remain REVIEW. |
| ADT1-PREV-003 | REVIEW_GATED | LEGAL_AMBIGUITY | ADT-S01, ADT-S02 | Positively absent transition NOT_APPLICABLE; removal/non-reappointment/order mechanics remain REVIEW. |
| ADT1-FORM-001 | IMPLEMENTED | LEGAL_MATCH | ADT-S04 | Identifies ADT-1 and retained GSR359E-2025 version/date range; wrong form FAIL; unsupported version/live material mechanics REVIEW. |
| ADT1-FORM-002 | IMPLEMENTED | LEGAL_MATCH | ADT-S01, ADT-S04 | Independent draft appointment category compared with operative declaration; high-confidence mismatch FAIL; conflicts REVIEW. |
| ADT1-FORM-003 | IMPLEMENTED | LEGAL_MATCH | ADT-S04 | Checks printed director signatory/authorisation fields and separate Board authorisation evidence; unsupported signatories REVIEW; no signature execution. |
| ADT1-XDOC-001 | IMPLEMENTED | LEGAL_MATCH | ADT-S04 | Each accepted document company CIN/name compared independently; conflicting/weak evidence REVIEW. |
| ADT1-XDOC-002 | IMPLEMENTED | LEGAL_MATCH | ADT-S01, ADT-S02, ADT-S04 | Role-aware event category/authority/date/start/tenure consistency; Board authorisation dates never become appointment dates. |
| ADT1-STRUCT-001 | IMPLEMENTED | INTERNAL_POLICY_ONLY | Internal control | Fresh PDF usability/type/identity; unknown/OCR REVIEW; corrupt/wrong required evidence FAIL; duplicate identities/paths/text REVIEW. |
| ADT1-STRUCT-002 | IMPLEMENTED | INTERNAL_POLICY_ONLY | Internal control | Checks page/raw-text/method/candidates/confidence/subject provenance; retains conflicts and duplicate observations; joint layout assignment REVIEW. |
| ADT1-STRUCT-003 | IMPLEMENTED | INTERNAL_POLICY_ONLY | Internal control | Derives actual conditional evaluation slots; missing/duplicate/stale/invalid keys and incomplete subject schedules REVIEW; material unresolved gates block READY. |

## Hardening and legal-boundary corrections

- Resolution-date labels no longer masquerade as document headings. Unknown or
  combined identities retain candidates and route to REVIEW, including a combined
  consent/certificate whose separate role has not been established.
- Blank labels never capture the next line (in particular FRN cannot absorb a membership field).
- Person and firm PAN observations are separate. Membership never populates FRN;
  signing-person identity never replaces appointed-firm identity. Each core
  document must independently identify its relevant auditor and company.
- Document headings alone do not establish written consent or complete Rule 4(1)
  assertions. Consent/certificate issue and receipt dates must predate appointment;
  same-day sequence needs review. Assertions do not prove external qualification.
- Competing evidence, candidate ambiguity, bad confidence and untraceable pages
  cannot become hard identity mismatches. Strongest observations and all weaker
  conflicts remain visible. Duplicate PDFs/observations do not increase confidence.
- Lateness is calculated only after independent appointing-meeting evidence agrees.
  Conflicted anchors retain null deadlines. Internal late-readiness policy remains
  separate from section 403 filing possibility.
- AGM-relative tenure counts the appointing AGM first. The resolved relative
  endpoint does not imply a known future calendar date; unsupported wording/dates
  require review. Financial-year spans never become office tenure.
- Continuation with independent appointment evidence becomes unresolved; resignation
  alone never fabricates a replacement appointment. Exceptional branches cannot be
  activated by ordinary case-review flags.
- Coverage derives expected event, auditor and document keys independently of the
  observed findings. Missing, duplicate, stale, invalid or unjustified exclusion
  slots and incomplete subject schedules block READY. Same rule IDs are allowed
  for different expected subjects, while duplicate evaluation identities are not.
- Review records bind a fingerprint of declarations, dates and actual PDF bytes.
  Repeated runs are deterministic and do not mutate context. Cached intake or
  extracted-field metadata never bypasses fresh intake. Global gate flags cannot
  be silently converted to cleared; live/external material gates remain REVIEW.

## Verification

`python -m pytest -q`: **379 passed** (282 pre-existing plus 97 Phase 5/6
end-to-end/adversarial cases). Existing AOC-4 and MGT-7/MGT-7A suites pass unchanged.
All three legacy AOC-4 smoke scripts completed without exceptions; their synthetic
sample contexts reported NOT_READY_FOR_FILING. They are demonstrations, not extra
assertion tests. All 9 MGT pipeline smoke/regression scenarios passed.

ADT JSON validation: all 12 files pass. Repository JSON: 19 valid files and these
9 pre-existing unrelated empty placeholders, left unchanged:

- `contracts/applicability_contract.json`
- `contracts/company_profile_contract.json`
- `contracts/compliance_result_contract.json`
- `contracts/evidence_contract.json`
- `contracts/final_report_contract.json`
- `domains/mca/rules/evidence_requirements.json`
- `domains/mca/rules/form_requirements.json`
- `domains/mca/rules/mca_rules.json`
- `domains/mca/compliance/aoc4/rules.json`

Syntax/import checks pass for all 12 ADT modules including the pipeline.
`git diff --check` passes. No shared readiness code or other compliance source was
changed. Phase 2 schema construction remains inert.

## Remaining work and Phase 1 re-entry

Freeze is appropriate for this bounded prototype. Expansion to first auditor,
vacancy/resignation replacement, CAG/government, OPC, removal or orders requires
return to the relevant Phase 1 gate. So do material current-rule/exemption,
rotation/committee, time-computation, fee/relief, live-kit or external-assurance
questions that cannot be excluded or supported by a case-specific review.
No additional Phase 1 research is needed merely to freeze the tested narrow scope;
no case may be called ready without its required actual review records.

Engineering limitations: typed Python input only, deterministic labelled-text
extraction, no arbitrary tables/narrative/handwriting, no automatic joint-subject
assignment, combined documents require identity review, director signing path
only, no authenticity verification or authentication of supplied legal reviews,
no signatures, submission, OCR, external services, or persistence. Returned Finding
evidence contains Python dataclasses/dates; API/JSON response serialization is
outside this task. Do not infer runtime portal acceptance from prototype readiness.

No AGM, MOA, AOA or other compliance implementation was started.
