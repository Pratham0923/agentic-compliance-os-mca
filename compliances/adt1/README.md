# ADT-1 foundation (Phase 2 only)

This package represents an auditor appointment event for pre-filing readiness.
It does not determine applicability, compute deadlines, extract documents,
validate compliance, or produce readiness. Phase 3 requires separate approval.

Public entry point: `from compliances.adt1 import ADT1Context`.
The only Python implementation is typed storage in `schema.py`; no pipeline,
applicability, deadline, validator or extraction modules exist yet.

Legal basis: [Phase 1 verification](../../docs/legal/adt1/phase1_legal_verification.md)
and [manifest](../../docs/legal/adt1/source_manifest.json). Clearance is PARTIAL;
all eleven approved gates remain NEEDS_LEGAL_REVIEW. Material unresolved issues
must later produce REVIEW, never a guessed PASS, FAIL or NOT_APPLICABLE.

## Contract boundaries

- `declared` holds user-supplied facts. `evidence.observations` holds independent
  document observations linked by document, event and auditor IDs. Extraction
  must not overwrite declarations. Core `DocumentRecord` / `ExtractedField`
  types are reused without modification.
- `declared.event` is the appointment, not an annual-return record. Joint auditors
  each have an identity, office tenure, account periods, consent, certificate,
  intimation and prior history. A firm and its signing partner are distinct.
- `Truth.UNKNOWN` is not NO. `Fact` distinguishes missing, unknown, provided and
  not applicable. Empty schedules do not establish nil unless explicitly provided
  and complete. `None` dates/identifiers indicate absence; no constructor coerces
  values, fills dates, calculates tenure, or validates input.
- Use `datetime.date` and string identifiers (CIN, FRN, membership, PAN, postal
  code, SRN, DIN). Numeric classification amounts use `Decimal` annotations.
  These are typed dataclasses, not a runtime input-validation layer.
- Resolution roles are separate: Board recommendation, Board appointment,
  member/AGM/OPC resolution, transition approval and signing authorisation.
- Office tenure supports AGM end conditions with no invented calendar end date.
  Account periods and office dates may differ. Joint auditors may differ in tenure.
- Form version and legal regime date are explicit. No current date, form version,
  due date or legal conclusion is selected automatically. Legal assessment date
  records this package's research date, not a guarantee of freshness.
- Applicability and deadline placeholders always start NOT_IMPLEMENTED, with
  UNRESOLVED applicability, unknown late/filing-possibility states and null dates
  and counters. No legal results are derived at construction/import.

## Field requirements for a later complete assessment

These are design requirements, not enforced schema validators. Required means
necessary for the relevant assessment, not universally mandatory MCA upload.

| Fields | Classification | Authority / scope |
|---|---|---|
| Company CIN/name/registered office/email | Mandatory for form assessment | ADT-S04 starred fields |
| Company class; government ownership/control/CAG facts; regime screening | Mandatory routing facts | Unknown accepted but cannot justify legal conclusions |
| Incorporation date, CAG/Board failure dates | Conditional | First-auditor/fallback branches, still review-gated |
| Listing/rotation class, capital/borrowings, classification date | Conditional | Rotation assessment; no thresholds implemented |
| Financial year and auditor account periods/year count | Mandatory for relevant form fields | Separate from office tenure |
| AGM status/appointment-at-AGM flag; meeting date | Mandatory status, conditional dates | OPC separately represented |
| OPC member communication/minutes/signature dates | Conditional | ADT-LR-04; no deemed date calculation |
| Auditor category; named auditor name/membership/PAN/contact | Mandatory for prescribed-form assessment | ADT-S04 4(g), 4(h); live visibility gate retained |
| Firm name/FRN/kind/contact; firm PAN | Conditional | Firm role; exact live conditional requirements unresolved |
| Joint flag/count and auditor schedule | Mandatory representation | Multiple rows retained without automatic support decision |
| Appointment type/authority/decision date | Mandatory | Does not itself establish filing obligation |
| Office start/end condition/AGM reference | Mandatory for tenure assessment | Future date may be unknown; do not add five years |
| Board/member/AGM resolution records | Conditional | Evidence role follows event |
| Consent and eligibility certificate | Core ordinary appointment evidence | 139(1), Rule 4(1); certificate is not universally separate attachment |
| Company intimation | Core form evidence | Starred attachment in ADT-S04 |
| Previous auditor, resignation/vacancy/removal, notices/approvals | Conditional | Distinct 139/140 transition branches |
| Audit Committee applicability/recommendation | Conditional | Current class/exemption rules gated |
| Orders and relevant SRNs | Conditional | SRN does not prove acceptance or valid appointment |
| Evaluation date, form version, legal regime date | Mandatory for future assessment | No implicit today/default form |
| Planned filing date; historical filing evidence | Supporting | Never replace statutory anchor |
| Signatory/Board authorisation fields | Mandatory for form assessment | Separate from appointment authority |
| Applicability/deadline outputs | Derived placeholders only | No implementation in this phase |
| MCA credentials, OTP, payment, DSC private material | Unnecessary for MVP | Not represented |

## Registries and evidence

`sources.json` mirrors the Phase 1 source records and gates; the Phase 1 manifest
owns artifact hashes. Rejected/mismatched and non-operative sources are retained
for transparency but must not support rule decisions. In particular, ADT-S10 is
not the ratification amendment despite its catalog date.

`rule_inventory.json` preserves all 34 approved IDs, provenance category, source
references, proposed four-way outcomes and NOT_IMPLEMENTED status. A source-backed
rule still carries legal-review gates where its current/conditional operation is
uncertain. Internal controls are labelled separately from legal requirements.

`document_profiles.json` separates statutory evidence, form attachments and product
requirements. Only intimation and written consent are declared mandatory attachments
in the verified 2025 form. No separate mandatory resolution/eligibility upload is
invented. One document may fulfil several roles with separate traceable observations.

Future comparisons must check confidence before reporting mismatches, retain
conflicting candidates, and compare the correct identity/date roles. Future coverage
must distinguish a rule ID from its document/auditor-specific evaluation key.

## Tests

`tests/adt1_fixtures.py` contains synthetic declarations only. Their scenarios do
not claim actual eligibility, legal clearance, filing deadlines or readiness.
`tests/test_adt1_schema.py` checks storage boundaries, unknown facts, joint/firm
identities, date independence and unevaluated state.
`tests/test_adt1_registries.py` checks source integrity, gate coverage and the
approved rule inventory, including rejection of the mismatched 2018 attachment.

Run `python -m pytest -q`. No existing AOC-4/MGT-7 code is changed by this foundation.

## Verification recorded 2026-09-07

`python -B -m pytest -q`: **195 passed** (30 ADT-1 contract/registry checks
and 165 existing tests, including all collected AOC-4 and MGT-7 tests).
The three legacy AOC-4 `run_test()` demonstration scripts also completed without
exceptions; they are not assertion tests and are not included in the 195 count.
Their sample contexts reported NOT_READY_FOR_FILING; no legal readiness was inferred
from successful script execution. Existing compliance/core/service files were unchanged.

Phase 3 has not started. It requires separate approval and must preserve review
gates; this foundation does not clear exceptional branches or unqualified readiness.
