# Mentor Progress Report

## Executive summary

The repository currently contains six compliance prototypes: AOC-4, MGT-7/MGT-7A, ADT-1, AGM, MOA, and AOA. Each has typed domain models, deterministic applicability/validation pipelines to the extent applicable, document evidence handling, provenance/conflict controls, rule/source inventories, and automated tests.

The verification baseline is green: **868 tests passed, 0 failures, 0 errors, and no pytest warnings in 10.30 seconds**. The demo runner produces the expected READY, NOT_READY, and REVIEW outcomes. Existing sample case folders are intentionally document-incomplete; their non-READY outcomes are expected and were not altered.

Phase A of the shared document-extraction foundation is also present. It provides safe native PDF ingestion with PyMuPDF, hashing, configurable limits, page classification, text blocks, geometry, font metadata, provenance, and structured diagnostics. OCR, advanced layout intelligence, table extraction, vision, and compliance migration have not started.

## Completed modules

| Module | Current implementation scope |
|---|---|
| AOC-4 | Group-reporting applicability, deadlines, shared document intake, deterministic evidence extraction, document/structure/group/cross validators, mandatory rule coverage, final pipeline, legal source registry and rule inventory. Standalone-form applicability is explicitly not exposed. |
| MGT-7 / MGT-7A | Typed annual-return schema, applicability/form selection, deadlines, document intake and extraction, validators, cross-document checks, mandatory completeness, signing checks, final pipelines, source registry and rule inventory. |
| ADT-1 | Typed schema, applicability/authority branches, deadline logic, document intake/extraction, validators, cross-document checks, mandatory completeness, assessment/final pipeline, source registry and rule inventory. |
| AGM | Typed meeting schema, applicability, timing/deadline logic, intake/extraction, validators, cross-document checks, mandatory completeness, assessment/final pipeline, source registry and rule inventory. |
| MOA | Typed memorandum schema, applicability/structure/alteration logic, intake/extraction, validators, cross-document checks, mandatory completeness and final pipeline, source registry and rule inventory. No standalone deadline module is present. |
| AOA | Typed articles schema, applicability/structure/alteration logic, intake/extraction, validators, cross-document checks, mandatory completeness and final pipeline, source registry and rule inventory. No standalone deadline module is present. |

All six are integrated with the shared compliance engine/reporting layer and synthetic demo runner. The case-runner sample directory currently contains AOC-4, MGT-7, ADT-1, and AGM templates; no MOA or AOA sample case folder is currently present.

## Architecture summary

The current path is:

`case JSON/Python fixture → typed context → applicability → fresh document intake → independent evidence extraction → conflict/cross-document validation → mandatory completeness → readiness result → CLI/JSON report`

Shared infrastructure includes:

- `core.models` common `ExtractedField`, document, finding, and compliance-result contracts.
- Readiness aggregation and rule loading services.
- `services.pdf_reader` and shared document intake utilities.
- Compliance-specific independent observations, candidate values, confidence, page references, and conflict retention.
- `scripts/run_case.py` for JSON-safe case output and `scripts/run_compliance_demo.py --all` for fixed synthetic scenarios.
- JSON result projection with intake, evidence, conflicts, applicability, deadlines, counts, and findings.
- Phase A `document_ai/`: safe path/signature validation, SHA-256 hashing, file/page limits, corrupt/password-protected PDF diagnostics, native PyMuPDF page parsing, `NATIVE_TEXT`/`IMAGE_ONLY`/`MIXED`/`BLANK` classification, bounding boxes, font metadata, and stable provenance models with `ExtractedField` adapters.

## Test results

Command executed:

```text
python -m pytest -q
868 passed in 10.30s
```

Failures: 0. Errors: 0. Pytest warnings: 0. A separate repository inspection encountered a permission warning for `.tmp/pytest-of-prath`; it did not occur as a pytest failure and did not affect the passing suite.

## Rule inventory summary

Counts below come from the current `domains/mca/compliance/*/rule_inventory.json` files. AOC-4 has 32 rules but does not encode per-rule `implementation_status`; its status columns are therefore intentionally reported as not declared rather than inferred.

| Module | Total rules | IMPLEMENTED | REVIEW_GATED | NOT_IMPLEMENTED |
|---|---:|---:|---:|---:|
| AOC-4 | 32 | Not declared | Not declared | Not declared |
| MGT-7/MGT-7A | 36 | 24 | 0 | 12 |
| ADT-1 | 34 | 27 | 7 | 0 |
| AGM | 41 | 31 | 10 | 0 |
| MOA | 49 | 18 | 31 | 0 |
| AOA | 42 | 26 | 16 | 0 |

The AOC-4 inventory does explicitly mark 3 rules as requiring legal review and 29 as not requiring legal review, but those flags are not the same as an implementation-status field.

## Demo results

`python scripts/run_compliance_demo.py --all` completed successfully.

| Module | Scenario | Final readiness |
|---|---|---|
| AOC-4 | valid AOC-4 | READY_FOR_FILING |
| AOC-4 | missing financial statements | NOT_READY_FOR_FILING |
| MGT-7/MGT-7A | valid MGT-7 | READY_FOR_FILING |
| MGT-7/MGT-7A | valid MGT-7A | READY_FOR_FILING |
| MGT-7/MGT-7A | missing draft | NOT_READY_FOR_FILING |
| ADT-1 | valid ordinary appointment | READY_FOR_FILING |
| ADT-1 | written consent denied | NOT_READY_FOR_FILING |
| ADT-1 | case legal review absent | REVIEW_REQUIRED |
| AGM | valid synthetic statutory subset | READY_FOR_FILING |
| AGM | invalid synthetic statutory subset | NOT_READY_FOR_FILING |
| AGM | review scenario | REVIEW_REQUIRED |
| MOA | valid private structural fixture | REVIEW_REQUIRED |
| AOA | valid ordinary private | READY_FOR_FILING |
| AOA | invalid Schedule I table | NOT_READY_FOR_FILING |
| AOA | entrenchment review | REVIEW_REQUIRED |

The demo output also reports mandatory-completeness status and PASS/FAIL/REVIEW counts for each scenario. ADT-1 READY scenarios use synthetic case-scoped reviews, not live legal clearance.

## Case-runner smoke results

Only existing sample cases were run. The repository documents that these are synthetic templates without PDFs.

| Compliance | Sample case | Document intake | Extraction | Final readiness | Notable result |
|---|---|---|---|---|---|
| AOC-4 | `domains/mca/sample_cases/aoc4_example` | 3 × FILE_NOT_FOUND | No evidence extracted | NOT_READY_FOR_FILING | Three required document failures; related cross-checks remain REVIEW. |
| MGT-7 | `domains/mca/sample_cases/mgt7_example` | 1 × FILE_NOT_FOUND | No evidence extracted | NOT_READY_FOR_FILING | Missing draft is FAIL; incomplete schedules and applicability remain REVIEW. |
| ADT-1 | `domains/mca/sample_cases/adt1_example` | 6 × FILE_NOT_FOUND | No evidence extracted | REVIEW_REQUIRED | Applicability/legal gates unresolved; mandatory completeness is false. |
| AGM | `domains/mca/sample_cases/agm_example` | No PDFs supplied | No evidence extracted | REVIEW_REQUIRED | Intentionally incomplete case; 46 REVIEW findings and unresolved applicability. |
| MOA | No existing sample case | Not run | Not run | Not available | No MOA folder exists under `domains/mca/sample_cases/`. |
| AOA | No existing sample case | Not run | Not run | Not available | No AOA folder exists under `domains/mca/sample_cases/`. |

These results are evidence of runner behavior against the supplied templates, not claims that the templates are filing-ready.

## Legal/review-gate summary

Inventory-defined unique legal-gate IDs are: ADT-1 11, AGM 10, MOA 13, and AOA 13. MGT-7 has no gate IDs in its current inventory, although the sample case exposes unresolved `LR-02`; AOC-4 has no gate-ID list, while 3 rules are marked `legal_review_required`.

Observed unresolved gates are scenario-dependent: the ADT-1 sample exposes 6 gate IDs, the AGM sample exposes 3, and the MGT-7 sample exposes `LR-02`. MOA and AOA review outcomes do not expose a single numeric unresolved-gate count in the current CLI projection; their inventories preserve 13 gate IDs each.

Unresolved branches intentionally route to `REVIEW_REQUIRED`. They are not silently treated as compliant. This conservative routing is a safety feature of the prototype and prevents unknown law, facts, evidence, or applicability from becoming a false PASS.

## Test-category summary

- Schema and registry: `test_*_schema.py`, `test_*_registries.py`, `test_rule_loader.py`.
- Applicability and timing: `test_applicability.py`, `test_deadline_calculation.py`, `test_mgt7_applicability_deadlines.py`, `test_agm_applicability_deadlines.py`.
- Intake and extraction: `test_document_intake.py`, `test_evidence_extraction.py`, module extraction tests, AOC-4 provenance/document-evidence tests, and `test_document_ai_phase_a.py`.
- Validators and cross-document consistency: MGT-7 validator tests, AOC-4 semantic cross-validation, and module cross-validator coverage.
- Mandatory completeness and pipelines: `test_*_pipeline.py`, `test_compliance_engine.py`, and module phase tests.
- Adversarial/hardening: `test_agm_hardening.py`, `test_aoc4_regression_hardening.py`, conflict/provenance tests, malformed/missing-document cases.
- End-to-end and regression: `test_case_runner.py`, `test_compliance_demo.py`, report-generation tests, plus the complete 868-test run.

## Current limitations

- OCR/scanned-document support is not production-grade; Phase A only detects image-only/mixed pages and reports when OCR is required.
- Difficult tables, complex reading order, forms, handwriting, and layout-heavy PDFs need later layout intelligence.
- Legal-review-gated, unsupported, disputed, or incomplete branches remain REVIEW by design.
- There is no live MCA portal submission, portal verification, or DSC execution.
- A final orchestrator/agentic workflow and tool-calling layer are not yet implemented.
- The frontend is an integration/prototype surface, not a final product workflow.
- MOA/AOA currently lack sample case folders for CLI smoke verification.

## Next steps

1. Production-grade document extraction: OCR abstraction, scan handling, selective OCR, and layout intelligence.
2. Agentic workflow/orchestrator for controlled intake, review gates, and tool execution.
3. LLM chatbot and tool-calling layer with explicit evidence and approval boundaries.
4. Frontend/integrated product workflow hardening.
5. Expansion to additional MCA forms after the shared foundations are production-ready.

No Phase B implementation was started as part of this verification.
