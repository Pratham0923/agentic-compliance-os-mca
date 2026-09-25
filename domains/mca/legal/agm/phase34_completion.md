# AGM Phase 3 + Phase 4 completion

Completed 8 September 2026. Phase 1 authority and all ten NEEDS_LEGAL_REVIEW gates
were inspected before editing and preserved. Phase 5/6 were not started.

## Files

Created:

- `domains/mca/compliance/agm/applicability.py`
- `domains/mca/compliance/agm/deadlines.py`
- `domains/mca/compliance/agm/document_intake.py`
- `domains/mca/compliance/agm/evidence_extraction.py`
- `tests/agm_phase34_fixtures.py`
- `tests/test_agm_applicability_deadlines.py`
- `tests/test_agm_extraction.py`
- `domains/mca/legal/agm/phase34_completion.md`

Updated the AGM schema, package description, README, rule inventory, document
profiles, offline registry builder and registry contract tests. Source records
were reproduced unchanged by the builder; no new legal authority or gate
clearance was asserted. Existing Phase 2 fixtures/tests remain in use.

## Phase 3

Applicability explicitly returns REQUIRED, NOT_REQUIRED or UNRESOLVED, retaining
declaration snapshots, reason, event/evaluation/regime dates, sources and gates.
Ordinary domestic private/public physical branches require explicit non-OPC,
class and special-regime facts. An established domestic OPC is excluded without
inventing an AGM. Type alone does not decide applicability.

First AGM uses the verified first-FY anchor plus nine calendar months. Subsequent
AGM independently calculates six-month FY and fifteen-month prior-AGM bounds,
retains an annual-year bound, and selects the earliest controlling date. Prior
history, FY classification and chronology must be coherent. Complete historical
annual-obligation validation is still unimplemented.

Ordinary Registrar extension is unavailable for first AGM. Subsequent extension
can change the baseline effective date only with coherent declared order,
company/FY/event evidence references, authority, duration and date facts. Duration
must be positive and at most three months. An application never establishes a
grant. Gap/year overlap and uncertain order interpretation remain REVIEW, with
the statutory baseline preserved and effective extension unresolved.

Timing retains statutory/effective/actual dates, days remaining/late, gap and
extension statuses. A late unheld ordinary meeting remains possible; later holding
does not erase default. Adjournment, historical relief, special/virtual branches,
nonstandard FY and contradictory/missing facts remain reviewable.

BASELINE_CALCULATED is a mathematical baseline, not current-law clearance or
legal PASS. Review remains required for material gates, including current law,
SS-2 and time computation. No API resolves those gates. Typed day/time/place and
notice helpers expose comparisons/raw counts and retained facts with REVIEW;
they do not determine readiness or validate notice/consent/venue legality.

## Phase 4

AGM-specific headings identify notice, dispatch proof, shorter-notice consent,
minutes, attendance register, proxy evidence, Board notice approval, extension
order and voting/scrutinizer report. UNKNOWN and ambiguous evidence stay
reviewable. All eight requested intake statuses are implemented, including a
separate missing-path status and OCR_REQUIRED for partially blank PDFs.

Independent extraction covers company/CIN, FY, meeting date/time/venue, notice and
consent, business/explanatory statements, attendance/quorum, governance presence,
voting/resolution text/results, minutes/signing/adjournment and extension facts in
supported labelled and conservative narrative layouts. It has no declaration or
expected-value argument. No OCR, universal layout coverage or semantic legal
interpretation is claimed.

Each observation retains document, event binding, page, raw text, confidence,
method and candidates. Merging preserves every observation/candidate, selects
stronger confidence, records equal-confidence conflicts and retains weaker
contradictions for REVIEW. Distinct events and unbound documents are not silently
conflated. No conflict produces a hard failure or final legal conclusion.

## Rule inventory

41 rules remain across 17 groups. These seven are IMPLEMENTED for Phase 3 baseline
computation only, with validator_status still NOT_IMPLEMENTED:

- AGM-APP-001
- AGM-APP-002
- AGM-TIME-001
- AGM-TIME-002
- AGM-GAP-001
- AGM-EXT-001
- AGM-EXT-002

The other 34 rules remain NOT_IMPLEMENTED. Phase 4 intake/extraction component
statuses are recorded separately in document profiles. Structure, completeness
and consistency rules are not promoted merely because extraction now exists.

## Verification

- `python -m pytest -q`: **531 passed**, including **81 new Phase 3/4 cases** and
  the 17 existing AGM contract cases. Bytecode writing was disabled during the run.
- All **37 AGM JSON files** parsed; source hashes/sizes and registry references
  passed the contract tests; all ten source gates remain unchanged.
- All **16 AGM Python files** passed AST syntax checks, and all AGM module imports
  succeeded. No SyntaxWarning remains.
- `git diff --check` and explicit whitespace checks for untracked AGM files passed.
- `python -B scripts/run_compliance_demo.py --all`: all eight existing scenarios
  completed with their expected ready/not-ready/review behavior.
- Existing case-runner CLI ran successfully for all three supplied sample folders.
  Those folders omit their referenced PDFs, so this exercises missing-file paths.
  Additional temporary cases created with the existing PDF regression fixtures
  exercised the CLI with real selectable-text PDFs for AOC-4, MGT-7 and ADT-1;
  all returned exit 0 without FILE_NOT_FOUND. Their observed outcomes were,
  respectively, NOT_READY_FOR_FILING, READY_FOR_FILING and REVIEW_REQUIRED.
  These are fixture results, not assertions about real company compliance.
- Existing case-runner integration tests passed in the full suite. No AOC-4,
  MGT-7/MGT-7A, ADT-1, shared service, demo or case-runner implementation changed.

## Next-phase boundary

Phase 5 + 6 can be combined for a separately authorised bounded implementation
that establishes independent company/event evidence binding, material gate review
precedence, validator coverage, stage-specific mandatory evidence and pipeline
regressions together. Unrestricted AGM readiness is not cleared. Special regimes,
virtual authority, full SS-2, current-law completeness, order interactions and
subjective/disputed matters must continue to prevent unsupported legal PASS.
No AGM validator, readiness assessment or pipeline was implemented here.
