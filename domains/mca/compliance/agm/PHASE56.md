# AGM Phase 5/6 interrupted-run recovery audit

Assessment date: 2026-09-09. Decision: **A. COMPLETE / FREEZE for the supported
deterministic ordinary private/public physical-AGM prototype**.

This audit inspected the interrupted working tree and ran verification afresh.
It does not infer completion from the previous session. Legal comparison uses
the retained Phase 1 verification and source manifest; no new current-law
clearance or source upgrade is asserted.

The freeze scope is one identified business item and one resolution, explicit
ordinary domestic unlisted company facts, labelled machine-readable PDF evidence,
and fingerprint-bound case legal reviews. It excludes full SS-2 assurance.
Unreviewed ordinary inputs return REVIEW_REQUIRED. READY_FOR_FILING is shared
readiness vocabulary; AGM metadata translates it to MEETING_COMPLIANT, with no
AGM form submission. This is the same bounded evidence-prototype maturity
criterion applied in ADT-1 PHASE56.md, not unrestricted compliance certification.

## Repository recovery and deliverables

Initial git status showed untracked AGM code, legal package, fixtures/tests,
source-authoring scripts and sample case. Tracked edits were runner integrations
and a case-runner test, plus pre-existing bytecode changes. git diff --stat showed
14 tracked files, 68 insertions and 15 deletions, including binary caches; it did
not include the untracked AGM implementation. Initial git diff --check passed
with Windows LF/CRLF warnings only. No implementation was restarted.

| Deliverable | Audit result |
|---|---|
| schema.py, applicability.py, deadlines.py | Present; typed inert inputs, explicit applicability and separate timing bounds |
| document_intake.py, evidence_extraction.py | Present; actual PDF intake, independent observations, confidence, candidate values and event provenance |
| assessment.py | Present; fresh assessment identity, evidence checks and case-review fingerprint |
| validators.py | Present; bounded checks and conservative unsupported-branch routing |
| document_validators.py, cross_validators.py | Present; conditional evidence roles, event/company binding and confidence-aware consistency |
| mandatory.py | Present; actual evaluation coverage, not an unconditional success flag |
| domains/mca/workflows/agm_pipeline.py | Present; dedicated orchestrator using core.readiness_engine |
| rule_inventory.json, sources.json, document_profiles.json | Present; inventory reporting defect corrected as described below |
| domains/mca/legal/agm/phase1_legal_verification.md and source_manifest.json | Present; retained source hashes and rejected-source handling pass tests |
| tests/agm_fixtures.py, agm_phase34_fixtures.py, agm_pipeline_fixtures.py | Present; typed fixtures and generated real PDFs |
| Six tests/test_agm_*.py files | Present; schema, registry, applicability/timing, extraction, pipeline and adversarial coverage |
| Demo and case runners | Present; AGM CLI choices, loader and JSON-safe report projection |
| domains/mca/sample_cases/agm_example | Present; deliberately incomplete input, no PDFs, conservatively REVIEW_REQUIRED |
| Phase 5/6 freeze report | Missing at recovery; supplied by this audit |
| README.md | Stale Phase 3/4 claims at recovery; corrected |

No required engineering file remains missing. Legal mechanics excluded below are
partial or review-gated by design, and are not counted as implemented law.

## Phase 5 validator verification

| Requested capability | Verified behavior and boundary |
|---|---|
| Applicability findings | Ordinary explicit private/public branch; unknown/special classes REVIEW; OPC no fabricated AGM |
| First AGM timing | Nine calendar months from coherent first FY; independent actual date; late FAIL |
| Subsequent AGM timing | Six-month FY, fifteen-month gap and annual-year limits retained separately |
| Registrar extension | Granted order authority, reference, dates, duration and company/FY scope; application alone is insufficient; gap/year overlap REVIEW |
| First AGM extension | Ordinary extension reliance FAIL under case-reviewed baseline |
| Day/time/place | Start-time bounds and explicit holiday evidence; locality/advance-consent route; case legal gates retained |
| Notice period and shorter notice | Service/dispatch/meeting dates, intervening days; 95% eligible member headcount and consent chronology |
| Notice recipients | Complete coverage assertion and recipient categories; deliberate omission can FAIL; absent/incomplete proof REVIEW |
| Ordinary/special business | One complete identified item; four ordinary categories; multiple-item schedules REVIEW |
| Section 102 | Identified special item without explanatory-statement assertion FAIL; existence check only, not a substantive material-facts/interests/inspection disclosure audit |
| Private/public quorum | Personally present members, meeting-date population and higher articles requirement; public 5/15/30 boundaries tested; proxies not added |
| Chairman | Recorded chairman and show-of-hands selection; other procedures REVIEW |
| Proxy/representative | Zero branches excluded; positive proxies REVIEW; representative authority/distinct-member assertions are bounded checks requiring legal review |
| Auditor/director/KMP | Auditor presence/exemption/qualified representative checked; committee and broader director/KMP/SS-2 attendance remain REVIEW when material |
| Voting/resolution | Show-of-hands mode and one ordinary/special resolution's result versus vote arithmetic; properly rejected resolution is not an invalid meeting; poll/e-voting/special-notice procedures REVIEW |
| Minutes | Conclusion-based entry/signing windows, numbering, book, chair signature, page signatures, custody/storage/preservation assertions; future completion and alternative signatory REVIEW |
| Adjournment | Explicit ordinary non-adjournment exclusion; adjourned/disputed proceedings REVIEW; no invented reduced quorum or completion date |
| Documents and cross-validation | Actual intake/role/event/company checks; strong declaration mismatch FAIL; equal-strength or weak conflicts REVIEW; unequal strong contradictions may FAIL; candidates retained |

These are bounded evidence validations. Document assertions are not authenticity
verification, a member entitlement audit, or a substantive legal opinion. Full
SS-2, disclosure adequacy, multi-item meetings and exceptional mechanics need a
separate expansion; they are not represented as completed by this freeze.

## Phase 6 and mandatory completeness

The effective order, verified against calls rather than metadata alone, is:

context copy/fingerprint -> applicability -> PDF intake -> independent extraction
-> deadline/timing -> event/document validators -> cross-validation -> mandatory
completeness -> shared readiness.

Expected slots comprise event rules, both cross-document rules, legal-review
coverage, each conditional evidence role, and every supplied document. Findings
are checked for missing, duplicate, unexpected and invalid/stale identities,
compliance/rule identity, supported status/severity, duplicate evidence and input
mutation. Unknown conditional roles are REVIEW, not NOT_APPLICABLE. Any REVIEW
evaluation or unaccepted gate prevents completeness. An established FAIL retains
NOT_READY_FOR_FILING precedence even when reviews coexist. No generic pipeline
refactor or shared readiness engine change was introduced.

## End-to-end outcome matrix

READY and NOT_READY below abbreviate the shared *_FOR_FILING statuses. READY
examples use explicit synthetic case reviews and do not clear real cases.

| Scenario | Actual tested outcome |
|---|---|
| Ordinary private / ordinary public / first AGM | READY for each |
| Late first / late subsequent / fifteen-month breach | NOT_READY for each |
| Valid extension, including meeting after statutory deadline | READY |
| Ordinary first-AGM extension reliance | NOT_READY |
| Private / public quorum failure | NOT_READY for each |
| Public population boundaries 1000/1001/5000/5001 | Correct threshold PASS/FAIL findings; larger voting branches remain REVIEW |
| Valid shorter notice / insufficient consent | READY / NOT_READY |
| Invalid venue / evidenced prohibited start time or holiday | NOT_READY |
| Virtual / hybrid | REVIEW_REQUIRED for each |
| Special business missing explanatory statement | NOT_READY |
| Incomplete attendance / unresolved adjournment / OCR-required PDF | REVIEW_REQUIRED for each |
| AGM date conflicts | Equal or weak conflict REVIEW_REQUIRED; unequal high-confidence contradiction NOT_READY |
| Missing / duplicate mandatory evaluation | REVIEW_REQUIRED at full pipeline level for each |
| Multiple failures | Deterministic NOT_READY precedence |
| OPC | NO_AGM_ACTION metadata plus conservative REVIEW_REQUIRED; no invented AGM or readiness clearance |

Coverage is in test_agm_pipeline.py and test_agm_hardening.py; earlier phase tests
also exercise schema, extraction and timing branches. This audit added the hybrid
pipeline case and two full-pipeline interruption/duplication cases, beyond existing
direct mandatory evaluator tests.

## Legal maturity and gates

AGM has every architectural layer used by AOC-4, MGT-7/MGT-7A and ADT-1: source
package, typed schema, applicability, timing, intake, independent extraction,
provenance/conflicts, validators, cross-validation, mandatory coverage, final
pipeline, shared readiness, end-to-end and adversarial tests, rule-level legal
consistency classification, older-module regression checks and runner integration.
The ADT-1 freeze explicitly distinguishes executable routing from seven
review-only rules and requires actual case reviews; AGM now makes the equivalent
distinction for ten review-gated rules. Equality of prototype maturity does not
mean equality of supported legal scope.

All ten global gates remain NEEDS_LEGAL_REVIEW, unchanged in the source package:

| Gate | Unresolved legal boundary |
|---|---|
| AGM-LR-01 | Special company classes, deemed-public/listed overlays and exemptions |
| AGM-LR-02 | VC/OAVM/hybrid authority and operative circular chain |
| AGM-LR-03 | Historical relief/orders and preserved breach |
| AGM-LR-04 | Adjournment, disputed/Tribunal events and completion consequences |
| AGM-LR-05 | Special venue authority and advance-consent scope |
| AGM-LR-06 | Full operative SS-2 text/version/approval and class treatment |
| AGM-LR-07 | Time computation, delivery allowances, nonstandard FY and extension interactions |
| AGM-LR-08 | Current Act/rules/amendment completeness, voting/attendance/form versions |
| AGM-LR-09 | Private articles, exemption eligibility and filing-default history |
| AGM-LR-10 | Subjective disclosures, disputed authority/entitlements and resolution validity |

Case records never change these global statuses. Full SS-2 and virtual authority
cannot be manufactured by a CASE_CLEARED flag. Material or unknown unsupported
regimes remain REVIEW. No legal interpretation was guessed during recovery.

## Verification and recovery changes

- Initial full suite: 587 passed. After inventory correction and additional
  coverage: **590 passed**, including **157 AGM tests** and 433 other tests.
- `python scripts/run_compliance_demo.py --all`: exit 0, all 11 scenarios;
  AGM READY / NOT_READY / REVIEW results as expected.
- `python scripts/run_case.py --compliance agm --case domains/mca/sample_cases/agm_example`:
  exit 0, REVIEW_REQUIRED; 0 PASS, 0 FAIL, 46 REVIEW, 2 NOT_APPLICABLE, incomplete
  mandatory coverage. The populated-PDF loader/report path also passes its test.
- All eight older demo summaries were compared directly against execution of
  HEAD's runner source: identical applicability, dates, actions, counts and
  finding messages. All three older sample case reports were compared against
  HEAD's loader/assessment source: identical. Their compliance source and shared
  readiness source are unchanged.
- AGM JSON validation: 38 valid files including sample context. Repository JSON:
  60 valid files and nine pre-existing empty invalid placeholders, listed below.
- Repository Python syntax: all 127 source files parse. AGM module/pipeline
  imports succeed. Retained source hashes and registry references pass tests.
- `git diff --check`: passes; LF/CRLF conversion warnings are not whitespace
  errors. Pre-existing bytecode changes were left intact.

The nine existing invalid JSON placeholders are contracts/applicability_contract.json,
contracts/company_profile_contract.json, contracts/compliance_result_contract.json,
contracts/evidence_contract.json, contracts/final_report_contract.json,
domains/mca/rules/evidence_requirements.json, domains/mca/rules/form_requirements.json,
domains/mca/rules/mca_rules.json and domains/mca/compliance/aoc4/rules.json. They are zero-byte
files already documented by the ADT-1 freeze; repository-wide JSON validation
is therefore not a clean pass, although AGM validation is. They were not changed.

The engineering/reporting defect was the inventory's blanket IMPLEMENTED label
for ten review-gated rules. Corrected the inventory and its offline generator;
registry regression checks now require the 31/10 distinction. Executable routing
remains implemented for all 41 IDs. No AGM runtime validator or pipeline code
needed rewriting, no test was loosened, and no older compliance source changed.
The stale README was corrected and this previously missing report was added.

## Full rule inventory audit

Total: **41**; IMPLEMENTED: **31**; NOT_IMPLEMENTED: **0**; REVIEW_GATED: **10**.
These are disjoint implementation-status counts. Separately, 37 rules have
legal_review_required=true, and all ten global gates are unresolved. Every rule
has a unique stable ID, implementation status, provenance, source list, legal
review flag and an allowed consistency classification. All nonempty source
references resolve to retained VERIFIED_WITH_LIMITS sources; empty lists belong
to internal controls. There are 26 LEGAL_MATCH, 10 LEGAL_AMBIGUITY and 5
INTERNAL_POLICY_ONLY classifications. LEGAL_MATCH refers to the stated bounded
implemented behavior, not every possible branch suggested by a rule title or
the original proposed outcome descriptions. Review-only legal mechanics are
not counted as implemented merely because code routes them to REVIEW.

The following table records every row with its actual implemented boundary.


| ID | Status | Provenance | Sources | Legal review required | Consistency | Bounded behavior |
|---|---|---|---|---|---|---|
| AGM-APP-001 | IMPLEMENTED | DIRECT_STATUTORY | AGM-S01 | True | LEGAL_MATCH | Explicit ordinary domestic non-OPC scope plus case legal review; unresolved classes return REVIEW. |
| AGM-APP-002 | IMPLEMENTED | DIRECT_STATUTORY | AGM-S01 | True | LEGAL_MATCH | OPC baseline excludes AGM; conservative NO_AGM_ACTION with review, never inferred meeting validity. |
| AGM-TIME-001 | IMPLEMENTED | DIRECT_STATUTORY | AGM-S01 | True | LEGAL_MATCH | Nine-month first-FY limit and independently evidenced actual meeting date. |
| AGM-TIME-002 | IMPLEMENTED | DIRECT_STATUTORY | AGM-S01 | True | LEGAL_MATCH | Subsequent FY/gap controlling effective deadline; independently evidenced lateness can FAIL. |
| AGM-TIME-003 | IMPLEMENTED | DIRECT_STATUTORY | AGM-S01 | True | LEGAL_MATCH | Current annual holding year and explicit annual-history coverage; first-year branch excluded. |
| AGM-GAP-001 | IMPLEMENTED | DIRECT_STATUTORY | AGM-S01 | True | LEGAL_MATCH | Separate fifteen-month bound; unresolved adjournment and overlap do not get guessed conclusions. |
| AGM-EXT-001 | IMPLEMENTED | DIRECT_STATUTORY | AGM-S01 | True | LEGAL_MATCH | Role-bound grant, duration, original/extended dates, order/reference/authority reconciliation; ambiguous orders REVIEW. |
| AGM-EXT-002 | IMPLEMENTED | DIRECT_STATUTORY | AGM-S01 | True | LEGAL_MATCH | First-AGM ordinary extension reliance FAIL under case-cleared statute; no extension applied. |
| AGM-PLACE-001 | IMPLEMENTED | DIRECT_STATUTORY | AGM-S01 | True | LEGAL_MATCH | Independently observed local start time in 09:00-18:00; missing timezone or ambiguity REVIEW. |
| AGM-PLACE-002 | IMPLEMENTED | DIRECT_STATUTORY | AGM-S01 | True | LEGAL_MATCH | Explicit National Holiday fact under case-reviewed holiday/legal regime; no weekend ban inferred. |
| AGM-PLACE-003 | IMPLEMENTED | DIRECT_STATUTORY | AGM-S01, AGM-S12, AGM-S13 | True | LEGAL_MATCH | Independent locality or unanimous advance written/electronic India-venue consent; unclear authority REVIEW. |
| AGM-PLACE-004 | REVIEW_GATED | NEEDS_LEGAL_REVIEW | Internal control | True | LEGAL_AMBIGUITY | Physical branch NA; virtual/hybrid remains REVIEW regardless of supplied case review. |
| AGM-NOTICE-001 | IMPLEMENTED | DIRECT_STATUTORY | AGM-S01 | True | LEGAL_MATCH | Role-specific notice/dispatch/service/meeting dates, clear-day baseline or consent route; no invented service. |
| AGM-NOTICE-002 | IMPLEMENTED | DIRECT_STATUTORY | AGM-S01 | True | LEGAL_MATCH | Explicit complete coverage and deliberate omission evidence; missing narrative categories only REVIEW. |
| AGM-NOTICE-003 | IMPLEMENTED | DIRECT_RULE | AGM-R18 | True | LEGAL_MATCH | Electronic-record completeness assertion for electronic mode; other known modes NA, unknown modes REVIEW. |
| AGM-SHORT-001 | IMPLEMENTED | DIRECT_STATUTORY | AGM-S01 | True | LEGAL_MATCH | 95 percent entitled-member headcount, written/electronic consent and date; inconsistent percentage/count REVIEW. |
| AGM-BUS-001 | IMPLEMENTED | DIRECT_STATUTORY | AGM-S01 | True | LEGAL_MATCH | One completely identified ordinary/special item; four statutory ordinary categories; multi-item schedules REVIEW. |
| AGM-BUS-002 | IMPLEMENTED | DIRECT_STATUTORY | AGM-S01 | True | LEGAL_MATCH | Explicit missing annexure for identified special item FAIL; ordinary item NA; subjective adequacy outside scope. |
| AGM-QUOR-001 | IMPLEMENTED | DIRECT_STATUTORY | AGM-S01, AGM-S10, AGM-S11 | True | LEGAL_MATCH | Complete personal attendance versus max(2, evidenced articles requirement), without adding proxies. |
| AGM-QUOR-002 | IMPLEMENTED | DIRECT_STATUTORY | AGM-S01 | True | LEGAL_MATCH | Meeting-date membership yields 5/15/30 thresholds, raised by articles; incomplete coverage REVIEW. |
| AGM-ATT-001 | IMPLEMENTED | DIRECT_STATUTORY | AGM-S01 | True | LEGAL_MATCH | Recorded chair and show-of-hands selection under reviewed articles; other procedures REVIEW. |
| AGM-ATT-002 | IMPLEMENTED | DIRECT_STATUTORY | AGM-S01 | True | LEGAL_MATCH | Auditor present, company exemption or qualified representative; explicit unexcused absence FAIL. |
| AGM-ATT-003 | REVIEW_GATED | NEEDS_LEGAL_REVIEW | AGM-S01 | True | LEGAL_AMBIGUITY | Explicit non-applicable statutory committee duty NA in scoped prototype; applicable/unknown duties REVIEW; no SS-2 failure invented. |
| AGM-REP-001 | REVIEW_GATED | DIRECT_STATUTORY | AGM-S01 | True | LEGAL_AMBIGUITY | Explicit zero proxies NA; positive branch signature check and procedural REVIEW. |
| AGM-REP-002 | REVIEW_GATED | DIRECT_RULE | AGM-R19 | True | LEGAL_AMBIGUITY | Explicit zero proxies NA; bounded count check with capital/exception mechanics REVIEW. |
| AGM-REP-003 | REVIEW_GATED | DIRECT_STATUTORY | AGM-S01 | True | LEGAL_AMBIGUITY | Zero representatives NA; recorded authority and distinct-member assertions checked, broader validity remains gated. |
| AGM-VOTE-001 | IMPLEMENTED | DIRECT_STATUTORY | AGM-S01 | True | LEGAL_MATCH | Show-of-hands/no-poll consistency; poll and other procedural modes REVIEW. |
| AGM-VOTE-002 | REVIEW_GATED | DIRECT_RULE | AGM-R20, AGM-R21, AGM-S04 | True | LEGAL_AMBIGUITY | Unlisted sub-1000-member no-poll show-of-hands branch NA; electronic/poll scrutiny REVIEW. |
| AGM-VOTE-003 | IMPLEMENTED | DIRECT_STATUTORY | AGM-S01 | True | LEGAL_MATCH | One identified resolution: recorded result reconciled with for/against arithmetic and special intention; proper rejection is not meeting failure. |
| AGM-VOTE-004 | REVIEW_GATED | DIRECT_RULE | AGM-S01, AGM-R23 | True | LEGAL_AMBIGUITY | Explicit absence of special-notice trigger NA; triggered or unknown special notice REVIEW. |
| AGM-MIN-001 | IMPLEMENTED | DIRECT_STATUTORY | AGM-S01 | True | LEGAL_MATCH | Independent conclusion-to-entry 30-day window, book and numbering; no premature failure or future completion. |
| AGM-MIN-002 | IMPLEMENTED | DIRECT_RULE | AGM-R25, AGM-S04 | True | LEGAL_MATCH | Signature window, chair identity, page signatures and storage/preservation evidence; exceptional signers REVIEW. |
| AGM-ADJ-001 | REVIEW_GATED | DIRECT_STATUTORY | AGM-S01 | True | LEGAL_AMBIGUITY | Explicit non-adjournment NA; adjourned proceedings REVIEW without inferred reduced quorum. |
| AGM-ADJ-002 | REVIEW_GATED | DIRECT_STATUTORY | AGM-S01 | True | LEGAL_AMBIGUITY | Explicit non-adjournment NA; disputed actual resolution date at adjournment REVIEW. |
| AGM-ADJ-003 | REVIEW_GATED | NEEDS_LEGAL_REVIEW | AGM-S01 | True | LEGAL_AMBIGUITY | Adjournment completion/deadline meaning remains REVIEW; never infer it from section 116. |
| AGM-STRUCT-001 | IMPLEMENTED | INTERNAL_CONTROL | Internal control | False | INTERNAL_POLICY_ONLY | Conditional product role slots; missing or unusable evidence REVIEW, no universal statutory upload claim. |
| AGM-STRUCT-002 | IMPLEMENTED | INTERNAL_CONTROL | Internal control | False | INTERNAL_POLICY_ONLY | Per-document intake usability and single-event binding; malformed/OCR/unknown/mismatched identities REVIEW. |
| AGM-XDOC-001 | IMPLEMENTED | DERIVED_VALIDATION | AGM-S01 | True | LEGAL_MATCH | Role-aware candidate consistency: equal/weak conflicts REVIEW; unequal high-confidence deterministic contradictions FAIL. |
| AGM-XDOC-002 | IMPLEMENTED | INTERNAL_CONTROL | Internal control | False | INTERNAL_POLICY_ONLY | Independent identity/FY/event/notice/attendance versus declarations; absent or unbound evidence REVIEW. |
| AGM-COMP-001 | IMPLEMENTED | INTERNAL_CONTROL | Internal control | False | INTERNAL_POLICY_ONLY | Actual expected-slot coverage, missing/duplicate/stale/invalid findings, duplicate evidence and gate review checks. |
| AGM-COMP-002 | IMPLEMENTED | INTERNAL_CONTROL | Internal control | True | INTERNAL_POLICY_ONLY | Case-scoped, fingerprint-bound review records; global NEEDS_LEGAL_REVIEW status preserved. |
