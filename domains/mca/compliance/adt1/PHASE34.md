# ADT-1 Phases 3 and 4 implementation

Scope: ADT-1 only. Phase 5 validation/readiness and Phase 6 integration are not
started. Schema construction remains inert; assessments return separate objects
and do not mutate Phase 2 declarations or placeholders.

## Applicability and deadline usage

`assess_applicability(context, OrdinaryBranchClearance(...))` supports ordinary
member AGM appointment, explicit reappointment and explicitly established
continuation without a new appointment. Clearance must carry a review reference,
source IDs and the matching legal regime date. Synthetic fixture declarations
alone are not a case-specific legal clearance. Unknown government/control,
classification, exemption or disputed-event facts remain unresolved. Authority
uses explicit operative records, never dates or Board recommendations.

`assess_deadline(context, branch_clearance, TimeComputationClearance(...))`
requires a consistent AGM resolution/meeting date and meeting ID. The time review
must explicitly establish exclusion of the anchor day, calendar-day counting,
and resolution of holiday/relief questions for that meeting. Without it the due
date is null: Phase 1 did not globally clear ADT-LR-07. The ordinary statutory
period is 15 days; verified lateness leaves filing possibility POSSIBLE under
the retained section 403 proposition. No fee, relief, extension or portal
availability calculation is supplied. Readiness policy remains NOT_EVALUATED.

All eleven Phase 1 legal gates remain NEEDS_LEGAL_REVIEW in the unchanged source
registers. A case-specific review is not a global gate closure. First auditor,
casual vacancy, CAG/government, OPC, removal, order appointments, disputed
continuation and unsupported branches remain UNRESOLVED. Appointment validity is
not evaluated; invalid/uncertain authority never becomes NOT_REQUIRED.

## Intake and extraction

`intake_document` reads PDFs with pypdf directly because the shared PDF utility
suppresses individual page errors. `identify_document` supports ADT-1 draft,
auditor consent, company intimation/appointment letter, eligibility certificate,
member/AGM resolution or minutes, Board resolution, resignation/vacancy evidence,
and government/CAG/Tribunal orders. Unknown or competing headings require review;
foreign forms produce mismatch, and any textless page requires OCR review.
No OCR is performed. Combined evidence documents retain competing type candidates.

`extract_evidence` accepts only independent page text and optional subject IDs.
It extracts explicit labelled company, form, auditor, appointment, consent,
eligibility and previous-auditor fields plus document-heading indicators. Every
observation retains document, page, matched text, confidence, method and candidate
values. Dates with ISO or named months parse to dates; numeric date ambiguity is
retained at low confidence. Other category values remain source wording for
future interpretation. Certificate/consent headings are presence indicators,
not proof of affirmative consent or legal eligibility. Unlabelled narratives,
complex tables, handwriting and layout-specific joint-auditor assignment remain
limitations. Callers must not treat absent extraction as a negative declaration.

`merge_evidence` groups by event/auditor/field, selects strongest confidence,
retains all observations and records every contradictory value. Equal confidence
retains the first candidate and records a conflict; no conflict emits a hard
mismatch. Unassigned subjects remain unassigned and need later review. Confidence
is a deterministic extraction heuristic, not a calibrated probability.

## Inventory and next phase

Only ADT1-APP-001, ADT1-AUTH-001, ADT1-DEAD-001 and ADT1-DEAD-002 are marked
IMPLEMENTED, explicitly scoped to bounded assessment capabilities. Their future
four-way validator contracts are not executed. All attachment, form-version,
consistency, confidence-validation, sequence, eligibility and readiness rules
remain NOT_IMPLEMENTED. Phase 4 capabilities are recorded separately because
extraction/intake alone do not implement those validators.

Phase 5 and Phase 6 may be combined next as an explicitly authorized bounded
implementation, provided unresolved legal branches, extraction conflicts and
missing clearance produce REVIEW, coverage is verified, and integration does
not imply legal clearance or an unqualified ready-to-file result. Neither phase
has started here; the exact Phase 6 scope must be confirmed from its task brief.
