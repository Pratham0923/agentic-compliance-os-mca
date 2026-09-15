# AGM Phases 1-6

AGM has applicability/timing, independent PDF intake/extraction, validators,
cross-validation, mandatory evaluation completeness and a dedicated pipeline
using shared readiness. Demo and case-runner integration are implemented.
See [Phase 5/6 recovery audit and freeze report](PHASE56.md) for verified results,
the full rule audit and the supported ordinary physical-meeting boundary.

The [legal report](../../domains/mca/legal/agm/phase1_legal_verification.md) and
[manifest](../../domains/mca/legal/agm/source_manifest.json) distinguish usable official
text from rejected artifacts and failed retrievals. All ten legal-review gates
remain open. `sources.json` preserves those records without upgrading clearance.

## Phase 3 APIs

```python
from domains.mca.compliance.agm.applicability import assess_applicability
from domains.mca.compliance.agm.deadlines import (
    assess_deadlines, assess_day_time_place, assess_notice_timing,
)

applicability = assess_applicability(context)
timing = assess_deadlines(context)
```

These functions return new typed assessments and do not mutate context, issue
findings or populate extracted evidence. Assessments retain a deep copy of the
declarations, evaluation/regime dates, source IDs, reasons and review gate IDs.
An untouched AGMContext still has unimplemented/unresolved assessment slots.

Ordinary applicability requires explicit domestic non-OPC private/public facts,
excluded special/limited regimes, no claimed historical relief and physical mode.
Company type alone is insufficient. A consistent domestic OPC declaration gives
NOT_REQUIRED without manufacturing a meeting. Special, government, listed,
deemed-public, virtual/hybrid, historical and unknown branches remain unresolved.

Timing requires coherent typed FY dates, incorporation and first/subsequent facts.
First AGM uses nine calendar months from first FY end, requires an explicitly
not-applicable prior AGM, and cannot use ordinary Registrar extension. Subsequent
AGM stores six-month, fifteen-month and calendar-year bounds separately and takes
the earliest baseline bound. It does not prove the complete annual holding history.
Month arithmetic uses the corresponding day, clamped to month end; AGM-LR-07 is
retained rather than representing this arithmetic convention as legal clearance.

A granted extension requires declared Registrar authority, order reference, bound
evidence references, matching company/FY scope, duration of at most three months
and coherent dates. A nonoverlapping order can supply an extended baseline date.
Overlaps with gap/year constraints require review and leave the effective date
unresolved. Requests never establish grants. This is a deterministic check of
declared order facts, not independent authentication of the order or its scope.

Relative timing uses actual date for a held meeting, otherwise evaluation date;
scheduled dates are not substituted for actual dates. Late status never makes an
unheld ordinary meeting impossible or erases historical default when held later.
Missing/disputed chronology and adjournment completion remain reviewable.

BASELINE_CALCULATED is not legal PASS: review_required remains true, including
current-law, SS-2 and time-computation gates. There is no gate-clearance bypass API.
Later validators must reconcile independent evidence and material legal gates.

Day/time/place helpers compare declared Indian local start time with 09:00-18:00,
retain holiday assertions, locality text and unlisted consent facts. They neither
fetch holiday calendars nor verify venue/consent authority. Notice helpers retain
printed, dispatch, service and meeting dates, raw intervening calendar days and
95% headcount arithmetic. They never invent service dates or certify consent,
delivery allowances, private articles or SS-2 counting. These helpers return REVIEW.

## Phase 4 APIs

```python
from domains.mca.compliance.agm.document_intake import intake_document, IntakeStatus
from domains.mca.compliance.agm.evidence_extraction import extract_evidence, merge_evidence

intake = intake_document(path, document_id="notice-1")
if intake.status == IntakeStatus.ACCEPTED:
    evidence = extract_evidence(intake.pages, intake.document_id, event_id="agm-2026")
    merged = merge_evidence(evidence)
```

Intake uses AGM-specific headings and pypdf only. Supported roles are notice,
dispatch proof, shorter-notice consent, minutes, attendance register, proxy,
Board notice approval, extension order and voting/scrutinizer report, plus UNKNOWN.
It distinguishes missing path/file, wrong type, read errors, OCR need, mismatches
and unknown/ambiguous identity. ACCEPTED means supported identity, not verified
company/event binding or legally sufficient evidence. A blank page makes even a
partially textual PDF OCR_REQUIRED; extracted pages are retained for review.

Extraction accepts pages, document ID and an optional externally assigned event ID.
It cannot access declarations or expected values. Supported labelled layouts and
conservative explicit narrative patterns cover company/CIN, FY, meeting dates/time/
venue, notice/consent, agenda, attendance, governance, voting, minutes/adjournment
and extension facts. Unrecognised layouts and omitted facts remain absent; no OCR,
table reconstruction or semantic/legal interpretation is claimed.

Every observation retains document/event/page, raw text, confidence, extraction
method and candidate values. ISO/named-month dates are parsed; ambiguous numeric
dates retain the original text and possible dates with low confidence. Negative
assertions remain negative, and absence of a match is not a negative assertion.

Merging selects the strongest confidence per bound event/field. Equal-strength
ties retain the first selection with explicit conflict records. All observations
and candidate values survive, including weaker contradictions, with REVIEW
metadata. Distinct events do not merge. Unbound documents stay separate and
reviewable. Item/schedule text is not an entity-resolved roster; repeated item
observations can require later review rather than pretending they are one item.

## Inventory and verification

The inventory contains 41 rules across 17 groups: 31 bounded IMPLEMENTED rules
and 10 REVIEW_GATED rules. All have executable finding routing; routing alone
does not implement unresolved legal mechanics. No rule is NOT_IMPLEMENTED.
All ten global legal gates remain NEEDS_LEGAL_REVIEW. Actual case-bound review
records are required for READY; synthetic test reviews are not live clearance.

scripts/agm_build_registries.py reproduces these statuses offline. Schema fixtures
are unchanged; Phase 3/4 fixtures and tests add synthetic facts and actual generated
PDFs. Run `python -m pytest -q` for all regression tests.

The pipeline supports one identified business item and resolution in the reviewed
ordinary physical-AGM subset. Full SS-2 assurance, special company regimes, virtual
meetings and adjournment mechanics remain outside its ready scope. AGM readiness
describes meeting compliance within that boundary; it does not submit an AGM form.
