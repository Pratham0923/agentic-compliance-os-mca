# MOA Phase 5 + Phase 6 completion

Phase 5/6 are implemented as a bounded structural/document-readiness prototype.
The pipeline does not certify incorporation, portal acceptance, DSC validity or
substantive object legality.

## Implemented

- `domains/mca/compliance/moa/validators.py` checks verified Schedule model, clause presence,
  name consistency, State, objects, liability, capital arithmetic and subscriber
  minima. Clear contradictions are FAIL; unknown facts are REVIEW.
- `document_validators.py` checks identity/usability while keeping statutory,
  form and product evidence distinct.
- `cross_validators.py` preserves high-confidence contradictions as FAIL and
  weaker/equal-confidence conflicts as REVIEW.
- `mandatory.py` derives finding slots, detects missing/duplicate/invalid
  evaluations and unresolved legal gates.
- `services/moa_pipeline.py` executes context → applicability → intake →
  extraction → structure/alteration → validators → cross-validation → mandatory
  completeness → shared readiness engine.
- `services/case_input.py`, `services/case_assessment.py` and `scripts/run_case.py`
  support `--compliance moa`. The demo has an opt-in `--moa` scenario; `--all`
  retains its existing AOC-4/MGT-7/ADT-1/AGM contract.

The rule inventory has 49 entries: 18 IMPLEMENTED, 31 REVIEW_GATED and 0
NOT_IMPLEMENTED. The mandatory evaluation rule is implemented by
`domains.mca.compliance.moa.mandatory.evaluate_mandatory_completeness`; it derives actual
pipeline slots and detects missing, duplicate, invalid and unresolved evaluations.
Review-gated entries retain `NEEDS_LEGAL_REVIEW`, their source
IDs and intended REVIEW outcome. Mandatory completeness and readiness are
implemented only in the MOA pipeline; legal gates prevent unqualified readiness.

## Legal boundary

All 13 Phase 1 gates remain represented. Section 8 INC-13 wording/statute
conflicts, current e-MOA/portal rules, historical regimes, complex capital,
interstate process, name authority, foreign authentication and alteration
effectiveness remain REVIEW-capable. No Phase 1 source was weakened or amended
to make tests green. No return to Phase 1 was required.

## Verification

`python -B -m pytest -q` passes **658 tests**. `python scripts/run_compliance_demo.py
--all` passes with all older module outputs unchanged; `--moa` returns the
conservative review result for the schema-only fixture. Repository JSON and MOA
JSON validation, MOA syntax/import checks and `git diff --check` pass. The AGM
case-runner smoke remains unchanged and returns its expected REVIEW_REQUIRED
result. Existing tracked compliance source files were not modified except the
case boundary’s explicit MOA dispatch/serialization support.

MOA can be treated as COMPLETE/FREEZE only for the bounded supported structural
scope with case-specific legal gates resolved or explicitly irrelevant. It is
not a complete current-law alteration or e-MOA portal validator. AOA remains
unstarted.
