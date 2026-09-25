# Agentic Compliance OS — Test Evidence Pack

## Test strategy

This pack records repository inspection plus targeted executions. It does not change implementation or create test fixtures. The grouped module commands below partition the current 868-test suite exactly; the supplied full-regression result is retained separately as the overall baseline.

Evidence is intentionally conservative: a capability is marked covered only where an existing test exercises it. Missing sample cases, empty shared-test placeholders, and inventory-schema gaps are reported rather than filled in.

## Test inventory

The repository contains **42 test files** and the following groups.

| Group | Test files | Collected/executed tests | What the group verifies |
|---|---|---:|---|
| Shared/core | `test_applicability.py`, `test_compliance_engine.py`, `test_deadline_calculation.py`, `test_document_intake.py`, `test_evidence_extraction.py`, `test_report_generation.py`, `test_rule_loader.py` | 0 | These seven files are currently zero-byte placeholders; no tests are collected from them. Shared behavior is exercised by module and integration suites instead. |
| AOC-4 | `test_aoc4_basic.py`, `test_aoc4_document_evidence.py`, `test_aoc4_full_real_pdf.py`, `test_aoc4_independent_extraction.py`, `test_aoc4_legal_alignment.py`, `test_aoc4_provenance.py`, `test_aoc4_real_pdf.py`, `test_aoc4_regression_hardening.py`, `test_aoc4_semantic_cross_validation.py` | 104 | AOC-4 schema/filing checks, independent extraction, provenance, legal alignment, structural and semantic cross-validation, real/synthetic PDFs, and hardening. |
| MGT-7/MGT-7A | `test_mgt7_applicability_deadlines.py`, `test_mgt7_extraction.py`, `test_mgt7_pipeline.py`, `test_mgt7_schema.py`, `test_mgt7_validators.py` | 61 | Form selection, deadlines, page-aware extraction, evidence conflicts, schema states, validators, completeness and pipeline readiness. |
| ADT-1 | `test_adt1_phase34.py`, `test_adt1_pipeline.py`, `test_adt1_registries.py`, `test_adt1_schema.py` | 214 | Applicability/authority branches, deadlines, intake and extraction, conflicts, OCR-required handling, legal gates, registries, pipeline precedence and mutation safety. |
| AGM | `test_agm_applicability_deadlines.py`, `test_agm_extraction.py`, `test_agm_hardening.py`, `test_agm_pipeline.py`, `test_agm_registries.py`, `test_agm_schema.py` | 157 | AGM applicability/timing, notices, venue/quorum/minutes, extraction provenance, conflicts, hardening, registries and readiness. |
| MOA | `test_moa_phase34.py`, `test_moa_registries.py`, `test_moa_schema.py` | 69 | Structure/model selection, intake identities, evidence provenance/conflicts, conservative branches, source/gate/rule registries and inert typed models. |
| AOA | `test_aoa_phase3.py`, `test_aoa_phase4.py`, `test_aoa_phase56.py`, `test_aoa_registries.py`, `test_aoa_schema.py` | 200 | Applicability facts, article extraction/provenance, model/structure validation, legal gates, mandatory completeness, pipeline stability and case-runner smoke behavior. |
| Document AI Phase A | `test_document_ai_phase_a.py` | 9 | Native PDF ingestion, validation, hashing, page classification, layout blocks, provenance, limits, encrypted/corrupt handling and determinism. |
| Case-runner/integration | `test_case_runner.py`, `test_compliance_demo.py` | 54 | Typed JSON case loading, safe paths, independent extraction, JSON projection, CLI behavior, demo scenario execution and serialization safety. |

The executed group totals are: 104 + 61 + 214 + 157 + 69 + 200 + 9 + 54 = **868**.

## Coverage matrix

`✅` means an existing test directly exercises the area. `PARTIAL` means only indirect/limited coverage exists. `—` means not applicable or no current test evidence.

| Module | Applicability | Deadline | Intake | Extraction | Validators | Cross-doc | Mandatory | Pipeline | Adversarial |
|---|---|---|---|---|---|---|---|---|---|
| AOC-4 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| MGT-7/MGT-7A | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| ADT-1 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| AGM | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| MOA | ✅ | — | PARTIAL | PARTIAL | PARTIAL | PARTIAL | ✅ | PARTIAL | ✅ |
| AOA | ✅ | — | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Document AI Phase A | — | — | ✅ | ✅ | — | — | — | ✅ | ✅ |

MOA has no dedicated deadline test file or final-pipeline test file; its current tests are phase, schema, registry, intake, and evidence-focused. The AOA/MOA phase tests deliberately keep legal evaluation separate from typed declarations.

## Targeted execution evidence

Each command was run once for the corresponding group.

| Group | Exact command | Result | Runtime |
|---|---|---:|---:|
| AOC-4 | `python -m pytest tests/test_aoc4_basic.py tests/test_aoc4_document_evidence.py tests/test_aoc4_full_real_pdf.py tests/test_aoc4_independent_extraction.py tests/test_aoc4_legal_alignment.py tests/test_aoc4_provenance.py tests/test_aoc4_real_pdf.py tests/test_aoc4_regression_hardening.py tests/test_aoc4_semantic_cross_validation.py -q` | 104 passed, 0 failed | 1.45s |
| MGT-7/MGT-7A | `python -m pytest tests/test_mgt7_applicability_deadlines.py tests/test_mgt7_extraction.py tests/test_mgt7_pipeline.py tests/test_mgt7_schema.py tests/test_mgt7_validators.py -q` | 61 passed, 0 failed | 0.31s |
| ADT-1 | `python -m pytest tests/test_adt1_phase34.py tests/test_adt1_pipeline.py tests/test_adt1_registries.py tests/test_adt1_schema.py -q` | 214 passed, 0 failed | 2.26s |
| AGM | `python -m pytest tests/test_agm_applicability_deadlines.py tests/test_agm_extraction.py tests/test_agm_hardening.py tests/test_agm_pipeline.py tests/test_agm_registries.py tests/test_agm_schema.py -q` | 157 passed, 0 failed | 2.04s |
| MOA | `python -m pytest tests/test_moa_phase34.py tests/test_moa_registries.py tests/test_moa_schema.py -q` | 69 passed, 0 failed | 0.23s |
| AOA | `python -m pytest tests/test_aoa_phase3.py tests/test_aoa_phase4.py tests/test_aoa_phase56.py tests/test_aoa_registries.py tests/test_aoa_schema.py -q` | 200 passed, 0 failed | 0.90s |
| Document AI | `python -m pytest tests/test_document_ai_phase_a.py -q` | 9 passed, 0 failed | 0.18s |
| Case/integration | `python -m pytest tests/test_case_runner.py tests/test_compliance_demo.py -q` | 54 passed, 0 failed | 2.29s |

The shared/core command was inspected but not counted as a successful test run because its seven files are empty and pytest reported `no tests ran`.

## Module-wise representative test evidence

### AOC-4

- `test_all_valid_filing_is_ready_and_pipeline_is_ordered` → complete valid evidence reaches READY and pipeline phases execute in order.
- `test_missing_core_document_is_not_ready` → a missing required document cannot be READY.
- `test_wrong_document_type_is_not_ready` → a mismatched document identity blocks filing.
- `test_ocr_required_results_in_review` → insufficient native text routes to REVIEW rather than a silent pass.
- `test_ambiguous_aoc1_relationship_requires_review` → ambiguous relationship evidence remains reviewable.
- `test_aoc1_entity_mismatch_is_not_ready` → cross-document entity mismatch produces NOT_READY.

### MGT-7/MGT-7A

- `test_valid_ordinary_pipeline_is_ready` → ordinary MGT-7 evidence reaches READY.
- `test_valid_small_company_mgt7a_pipeline_is_ready` → the small-company path reaches READY with MGT-7A.
- `test_wrong_form_and_missing_draft_are_not_ready` → wrong form or absent draft blocks readiness.
- `test_opc_unresolved_deadline_is_review_required` → unresolved OPC timing remains REVIEW.
- `test_identity_conflict_or_low_confidence_is_review` → identity uncertainty is not accepted as fact.
- `test_extraction_does_not_use_declared_context_values` → extraction is independent of declared values.

### ADT-1

- `test_valid_ordinary_pdf_pipeline_ready` → complete ordinary appointment evidence reaches READY.
- `test_missing_required_evidence_fails` → missing mandatory evidence creates failure.
- `test_equal_confidence_document_conflicts_review` → equal-strength conflicting evidence is preserved and reviewed.
- `test_low_confidence_contradiction_not_hard_mismatch` → weak contradiction does not become an unjustified FAIL.
- `test_ocr_required_evidence_review` → OCR-required evidence routes to REVIEW.
- `test_open_material_or_unreviewed_legal_gate_blocks_ready` → an open legal gate prevents READY.

### AGM

- `test_supported_synthetic_reviewed_scenarios_ready` → supported reviewed ordinary scenario reaches READY.
- `test_late_meetings_fail_without_impossibility` → lateness can FAIL while legal impossibility is not inferred.
- `test_review_scenarios` → unresolved AGM branches produce REVIEW_REQUIRED.
- `test_wrong_unknown_and_ambiguous_pdf` → wrong, unknown, and ambiguous identities are rejected/reviewed.
- `test_equal_confidence_conflicts_preserve_all_candidates` → conflicts retain both candidates.
- `test_unknown_or_unreviewed_legal_gate_cannot_be_forged_ready` → uncleared gates cannot be bypassed.

### MOA

- `test_schedule_and_clause_matrix_by_company_type` → company-type structure requirements are exercised.
- `test_unknown_type_and_section8_are_conservative` → unknown and Section 8 branches remain conservative.
- `test_intake_statuses_and_supported_identities` → intake status and identity classification are tested.
- `test_extraction_provenance_and_conflicts_are_independent` → observations retain provenance and conflicts without overwriting declarations.
- `test_low_confidence_numeric_date_preserves_candidates` → uncertain dates retain candidates.
- `test_legal_gates_cover_schema_and_never_claim_executable_routing` → legal gates are present but not falsely cleared/executed.

### AOA

- `test_valid_ordinary_private_and_public_are_ready` → valid ordinary structures reach READY.
- `test_wrong_model_and_missing_private_restriction_are_not_ready` → model/restriction failures block readiness.
- `test_entrenchment_opc_section8_and_alteration_are_review_gated` → special legal branches route to REVIEW.
- `test_ocr_or_conflicting_evidence_requires_review` → OCR/conflicting evidence cannot silently pass.
- `test_wrong_document_identity_is_not_ready` → wrong identity is not accepted.
- `test_repeated_pipeline_execution_is_fresh_and_stable` → repeated runs remain deterministic and isolated.

### Document AI Phase A

- `test_clean_native_pdf_preserves_layout_and_font_metadata` → native text, dimensions, block geometry, and font size are retained.
- `test_blank_image_only_and_mixed_page_classification` → BLANK, IMAGE_ONLY, and MIXED classifications plus OCR-required behavior are exercised.
- `test_corrupt_pdf_is_reported_without_raising` → malformed PDFs return structured errors.
- `test_password_protected_pdf_is_detected` → encrypted PDFs return `PASSWORD_PROTECTED_PDF`.
- `test_missing_and_outside_allowed_root_paths_are_rejected` → missing and unsafe paths are rejected.
- `test_extension_and_pdf_signature_are_both_validated` → extension and PDF signature are both checked.
- `test_file_and_page_limits_are_configurable` → size and page limits are enforced.
- `test_file_hash_and_bbox_provenance_are_stable` → SHA-256, bounding boxes, document hash, and page number are stable.
- `test_repeated_extraction_is_deterministic` → repeated extraction returns equal results.

Phase A capability evidence was obtained with `python -m pytest tests/test_document_ai_phase_a.py -q` (**9 passed, 0 failed, 0.18s**):

| Capability | Test | Result |
|---|---|---|
| Valid PDF ingestion and native text | `test_clean_native_pdf_preserves_layout_and_font_metadata` | PASS |
| Missing/unsafe path handling | `test_missing_and_outside_allowed_root_paths_are_rejected` | PASS |
| Invalid extension/signature | `test_extension_and_pdf_signature_are_both_validated` | PASS |
| Corrupt PDF handling | `test_corrupt_pdf_is_reported_without_raising` | PASS |
| Password-protected PDF handling | `test_password_protected_pdf_is_detected` | PASS |
| Native-text detection | `test_clean_native_pdf_preserves_layout_and_font_metadata` | PASS |
| Image-only detection | `test_blank_image_only_and_mixed_page_classification` | PASS |
| Blank-page detection | `test_blank_image_only_and_mixed_page_classification` | PASS |
| Mixed-page detection | `test_blank_image_only_and_mixed_page_classification` | PASS |
| Page text and dimensions | `test_clean_native_pdf_preserves_layout_and_font_metadata` | PASS |
| Bounding-box and page-number provenance | `test_file_hash_and_bbox_provenance_are_stable` | PASS |
| Stable file hashing | `test_file_hash_and_bbox_provenance_are_stable` | PASS |
| Deterministic repeated extraction | `test_repeated_extraction_is_deterministic` | PASS |
| OCR-required flag | `test_blank_image_only_and_mixed_page_classification` | PASS |
| OCR text extraction | — | NOT YET IMPLEMENTED — planned for Phase B |
| Advanced layout/table extraction | — | NOT YET IMPLEMENTED — planned for Phase B |

## Readiness and rule outcomes

Existing tests cover all four rule outcomes and all three final readiness outcomes.

| Outcome | Existing evidence |
|---|---|
| PASS | `test_valid_ordinary_pipeline_is_ready`, `test_valid_ordinary_private_and_public_are_ready` |
| FAIL | `test_missing_core_document_is_not_ready`, `test_late_meetings_fail_without_impossibility` |
| REVIEW | `test_open_material_or_unreviewed_legal_gate_blocks_ready`, `test_review_scenarios` |
| NOT_APPLICABLE | `test_unmodified_opinion_makes_board_response_not_applicable` |
| READY_FOR_FILING | `test_all_valid_filing_is_ready_and_pipeline_is_ordered` |
| NOT_READY_FOR_FILING | `test_wrong_form_and_missing_draft_are_not_ready` |
| REVIEW_REQUIRED | `test_opc_unresolved_deadline_is_review_required` |

Important precedence and safety assertions include:

1. `test_multiple_failures_precede_reviews` → FAIL findings take precedence over REVIEW for readiness.
2. `test_equal_confidence_document_conflicts_review` → conflicting values remain available for review.
3. `test_low_confidence_contradiction_not_hard_mismatch` → uncertainty is not promoted to a hard failure.
4. `test_extraction_does_not_use_declared_context_values` → declared expectations do not fabricate extracted evidence.
5. `test_missing_required_evidence_fails` → mandatory evidence absence cannot produce READY.
6. `test_open_material_or_unreviewed_legal_gate_blocks_ready` → unresolved law remains blocking REVIEW.
7. `test_wrong_unknown_vague_or_unsupported_documents` → unsupported identity is handled conservatively.
8. `test_ocr_required_evidence_review` → scan-like evidence is not silently accepted.
9. `test_mandatory_coverage_detects_invalid_evaluations` → missing/invalid mandatory evaluations prevent readiness.
10. `test_cached_ready_placeholders_and_fields_are_ignored` → stale cached values cannot force READY.
11. `test_repeated_pipeline_execution_is_fresh_and_stable` → repeated AOA execution is isolated and deterministic.
12. `test_changed_file_invalidates_case_review` → changed source files invalidate retained case review.
13. `test_wrong_document_identity_is_not_ready` → declared role cannot override observed identity.
14. `test_ambiguous_date_is_low_confidence_with_candidates` and `test_conflicting_anchor_cannot_produce_verified_lateness` → uncertain/conflicting dates remain reviewable and cannot manufacture a verified lateness conclusion.

The safety value is direct: missing, contradictory, uncertain, or legally unresolved inputs become FAIL/REVIEW rather than being interpreted as compliance.

## Demo results

Command executed: `python scripts/run_compliance_demo.py --all`.

| Scenario | Module | Expected | Actual | Result |
|---|---|---|---|---|
| valid ordinary private | AOA | READY_FOR_FILING | READY_FOR_FILING | PASS |
| invalid Schedule I table | AOA | NOT_READY_FOR_FILING | NOT_READY_FOR_FILING | PASS |
| entrenchment review | AOA | REVIEW_REQUIRED | REVIEW_REQUIRED | PASS |
| valid private structural fixture | MOA | REVIEW_REQUIRED | REVIEW_REQUIRED | PASS |
| valid AOC-4 | AOC-4 | READY_FOR_FILING | READY_FOR_FILING | PASS |
| missing financial statements | AOC-4 | NOT_READY_FOR_FILING | NOT_READY_FOR_FILING | PASS |
| valid MGT-7 | MGT-7 | READY_FOR_FILING | READY_FOR_FILING | PASS |
| valid MGT-7A | MGT-7A | READY_FOR_FILING | READY_FOR_FILING | PASS |
| missing annual-return draft | MGT-7 | NOT_READY_FOR_FILING | NOT_READY_FOR_FILING | PASS |
| valid ordinary appointment | ADT-1 | READY_FOR_FILING | READY_FOR_FILING | PASS |
| written consent denied | ADT-1 | NOT_READY_FOR_FILING | NOT_READY_FOR_FILING | PASS |
| case legal review absent | ADT-1 | REVIEW_REQUIRED | REVIEW_REQUIRED | PASS |
| valid AGM | AGM | READY_FOR_FILING | READY_FOR_FILING | PASS |
| invalid AGM | AGM | NOT_READY_FOR_FILING | NOT_READY_FOR_FILING | PASS |
| AGM review | AGM | REVIEW_REQUIRED | REVIEW_REQUIRED | PASS |

The expected values are the scenario intent encoded by the existing demo fixtures; every observed actual result matched.

## Case-runner results

Existing usable sample cases were run without modification:

| Case | Input documents | Accepted | Rejected/missing | Extracted evidence | Final readiness | Key reason |
|---|---:|---:|---:|---:|---|---|
| `domains/mca/sample_cases/aoc4_example` | 3 declared PDFs | 0 | 3 FILE_NOT_FOUND | 0 | NOT_READY_FOR_FILING | Required financial statements, board report, and auditor report PDFs are template placeholders only. |
| `domains/mca/sample_cases/mgt7_example` | 1 declared PDF | 0 | 1 FILE_NOT_FOUND | 0 | NOT_READY_FOR_FILING | Annual-return draft is absent; dependent evidence remains unavailable/reviewed. |
| `domains/mca/sample_cases/adt1_example` | 6 declared PDFs | 0 | 6 FILE_NOT_FOUND | 0 | REVIEW_REQUIRED | Template intentionally lacks evidence and has unresolved legal/applicability gates. |
| `domains/mca/sample_cases/agm_example` | 0 PDFs | 0 | 0 supplied | 0 | REVIEW_REQUIRED | Incomplete AGM case intentionally has unresolved applicability and no evidence. |

No MOA or AOA sample case folder exists, so no case-runner input was fabricated. MOA/AOA are covered by their tests and demo scenarios.

## Rule inventory evidence

Counts below are read from the current `domains/mca/compliance/*/rule_inventory.json` files. No status counts are inferred.

| Module | Total | Implemented | Review-gated | Not implemented |
|---|---:|---:|---:|---:|
| AOC-4 | 32 | Not declared | Not declared | Not declared |
| MGT-7/MGT-7A | 36 | 24 | 0 | 12 |
| ADT-1 | 34 | 27 | 7 | 0 |
| AGM | 41 | 31 | 10 | 0 |
| MOA | 49 | 18 | 31 | 0 |
| AOA | 42 | 26 | 16 | 0 |

AOC-4 uses a different inventory schema: rules contain `implemented_behavior`, `legal_review_required`, and `consistency_status`, but no per-rule `implementation_status`. Its inventory does explicitly flag 3 rules as requiring legal review; that is not substituted into the requested status columns.

## Full regression result

The current project baseline is:

```text
868 passed
0 failures
0 errors
```

The earlier full run completed in 10.30 seconds with 0 pytest warnings. A separate repository inspection saw a `.tmp/pytest-of-prath` permission warning; it was an environment warning, not a test failure.

## Current testing limitations

- Seven shared/core test filenames are empty and collect zero tests; shared behavior is currently proven indirectly by module/integration suites.
- MOA has no dedicated deadline or final-pipeline test file.
- No MOA/AOA sample case folders exist for CLI case-runner demonstrations.
- Document AI Phase A does not test OCR output, table extraction, complex layout recovery, or scanned-document text extraction.
- OCR abstraction, scan handling, advanced layout intelligence, LLM vision, live MCA submission, DSC execution, and final agentic orchestration are not implemented/tested.
