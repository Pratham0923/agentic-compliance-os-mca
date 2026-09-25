# ADT-1 deterministic prototype

Phases 1-6 are implemented for the bounded ordinary appointment/reappointment
prototype. The legal package remains partially cleared: all eleven global gates
remain `NEEDS_LEGAL_REVIEW`. Exceptional events are routed to review.

Entry points:

- Storage: `from domains.mca.compliance.adt1 import ADT1Context`
- Pipeline: `from domains.mca.workflows.adt1_pipeline import run_adt1_pipeline`
- Case review contracts: `domains.mca.compliance.adt1.assessment.CaseReview`, `GateReview`,
  and `fingerprint(context)`
- Ordinary/time review contracts: `OrdinaryBranchClearance` and
  `TimeComputationClearance` in `applicability.py` and `deadlines.py`

```python
result = run_adt1_pipeline(
    context,
    branch_clearance=ordinary_case_review,
    time_clearance=meeting_time_review,
    case_review=case_gate_review,
)
```

The caller provides a typed context and actual PDF paths in `context.documents`.
Use evidence roles from `document_intake.DocumentType`. The pipeline reads files
fresh, extracts independently, and returns a `ComplianceResult` using the shared
readiness engine. It never mutates declarations, source documents, cached context
assessments or independent input observations. `DocumentRecord.extracted_fields`
and intake-status metadata cannot bypass fresh intake.

`READY_FOR_FILING` means complete supported **ordinary prescribed-form evidence
prototype** scope. It does not assert live portal readiness, external professional
eligibility, or resolution of global legal questions. Missing case review is
`REVIEW_REQUIRED`. Actual legal reviews are caller-supplied records, not generated
or authenticated by the pipeline. Synthetic reviews in tests are not legal advice.

A case review must match `fingerprint(context)`, carry a reason/reference for each
of the eleven gate IDs, and distinguish `CASE_CLEARED` from `NOT_MATERIAL`.
Current ordinary rules/law and time computation need source-backed case clearance.
Material unresolved gates block readiness. Static retained forms cannot clear live
MCA kit or external qualification assurance; those must be outside the prototype
scope, and remain review-blocking if material. Exceptional branches cannot be
activated by case-review flags. Changing declared inputs, dates or file contents
invalidates the review fingerprint.

The supported ready path is one identified individual auditor or firm with its
named signing CA, ordinary members' appointment/reappointment at an established
AGM, consistent independent evidence, complete schedules and explicit exclusions
of material rotation/committee/transition questions. Tenure can resolve to the
sixth AGM relative endpoint without guessing its future calendar date. Joint
auditor layout assignment, other tenure wordings, special signatories and material
exceptional mechanics remain review-only.

Required evidence is classified separately:

| Evidence | Requirement in this prototype |
|---|---|
| Company intimation, written auditor consent | Ordinary statutory evidence and verified 2025 form attachments |
| Member resolution/minutes | Product evidence; not claimed as mandatory MCA upload |
| Eligibility certificate | Ordinary statutory appointment evidence; not claimed as separate mandatory MCA upload |
| ADT-1 draft, Board signing authorisation evidence | Product/form-field checks; Board signing authorisation is not appointing authority |

Independent extraction supports explicit labelled text and heading indicators;
it is not an arbitrary-layout parser. Firm/person names, FRN/membership and
firm/person PAN stay separate. Combined-role documents retain identity candidates
and require review. Certificate assertions are checked for evidence completeness,
not independent truth of all eligibility conditions.

Readiness precedence is unchanged: `FAIL` with `ERROR` wins, then `REVIEW` or
incomplete mandatory coverage, then complete supported scope. Verified lateness
blocks under internal policy while retaining section 403 filing possibility;
fees, extensions and portal availability are not calculated. Timeliness uses the
explicit evaluation date; planned filing dates do not replace it.

For established continuation without a new appointment, metadata says
`filing_action="NONE"`; the existing vocabulary conservatively returns
`REVIEW_REQUIRED` rather than a misleading ready-to-file result. Independent
appointment evidence contradicting continuation instead returns `REVIEW_EVENT`.

See [Phase 5/6 audit](PHASE56.md), [rule inventory](rule_inventory.json),
[Phase 1 legal verification](../../domains/mca/legal/adt1/phase1_legal_verification.md),
and [source manifest](../../domains/mca/legal/adt1/source_manifest.json).
The Phase 2 schema remains storage-only; its initial placeholders intentionally
remain unevaluated. [Phase 3/4 notes](PHASE34.md) record the earlier implementation
boundary and are superseded by this README for current pipeline status.

Tests: `python -m pytest -q`. Pipeline PDF fixtures are synthetic independent
inputs in `tests/adt1_pipeline_fixtures.py`; they contain no real MCA information.
No frontend, API, database, OCR, external verification or other compliance changes
are part of this prototype.
