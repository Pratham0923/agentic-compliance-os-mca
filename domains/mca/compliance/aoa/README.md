# AOA — Phase 5 + Phase 6 freeze

The AOA module validates the Phase 3/4 typed facts and independent evidence,
checks mandatory rule coverage, and returns shared filing-readiness outcomes. It
does not certify legal validity, perform MCA filing, authenticate signatures, or
guess unresolved legal mechanics.

## Validation

`validators.py` evaluates applicability, Schedule I table consistency, private
company restrictions, article structure, capital/share provisions, transfers,
meetings and voting, directors and Board proceedings, financial provisions,
entrenchment, alteration, conversion, OPC, Section 8 and form branches.

A deterministic contradiction or established statutory omission returns `FAIL`.
Unknown facts, incomplete evidence, conflicts and material legal gates return
`REVIEW`. An affirmatively inapplicable branch returns `NOT_APPLICABLE`.
Optional model headings are not treated as universally mandatory.

`cross_validators.py` compares identified, same-company, same-date MOA/AOA
snapshots. A fully comparable factual mismatch fails. A raw mismatch whose scope,
version, date, CIN or capital currency is unresolved goes to review. Objects,
powers and MOA conditions are never interpreted automatically.

`document_validators.py` checks supply, independently observed document identity,
page completeness and unresolved extracted-evidence conflicts. OCR gaps and
competing evidence go to review. A definite identity conflict or an explicitly
absent required AOA fails.

Alteration effectiveness, conversion procedures, entrenchment, OPC, Section 8,
current e-AOA portal mechanics, specialist provisions, execution authentication
and MOA legal interpretation remain explicit review branches.

## Mandatory completeness and readiness

`mandatory.py` derives expected evaluation slots from `rule_inventory.json`.
Every non-control rule must occur exactly once with a valid outcome. Missing,
duplicate, unexpected or invalid slots return `REVIEW` through the two COMPLETE
controls.

`domains.mca.workflows.aoa_pipeline.run_aoa_pipeline(case)` emits all 42 inventory findings
and uses the shared readiness engine:

- any error-level `FAIL` → `NOT_READY_FOR_FILING`
- otherwise any `REVIEW` → `REVIEW_REQUIRED`
- otherwise → `READY_FOR_FILING`

Result metadata preserves all 13 legal-review gate IDs and lists material review
rule IDs. Ordinary evidence-complete private and public AOAs can be ready; special
or unresolved branches cannot silently become ready.

## Inventory status

The inventory contains 42 rules: 26 `IMPLEMENTED`, 16 `REVIEW_GATED`, and zero
`NOT_IMPLEMENTED`. Review-gated means the trigger and routing are implemented,
but unresolved legal conclusions are deliberately routed to human review.

Phase 1 legal verification and retained sources remain unchanged. Phase 3/4
classification and extraction helpers remain available and are consumed without
mutating the case.
