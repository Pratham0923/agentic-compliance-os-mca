# Mentor Demo Commands

`python -m pytest -q`

Demonstrates complete regression health. Expected: `868 passed`, `0 failures`, `0 errors`.

`python -m pytest tests/test_aoc4_basic.py tests/test_aoc4_document_evidence.py tests/test_aoc4_full_real_pdf.py tests/test_aoc4_independent_extraction.py tests/test_aoc4_legal_alignment.py tests/test_aoc4_provenance.py tests/test_aoc4_real_pdf.py tests/test_aoc4_regression_hardening.py tests/test_aoc4_semantic_cross_validation.py -q`

Demonstrates AOC-4 evidence extraction, provenance, cross-validation, legal alignment, and hardening. Expected: `104 passed`.

`python -m pytest tests/test_aoa_phase3.py tests/test_aoa_phase4.py tests/test_aoa_phase56.py tests/test_aoa_registries.py tests/test_aoa_schema.py -q`

Demonstrates AOA structural validation, legal gates, extraction, readiness, registries, and deterministic reruns. Expected: `200 passed`.

`python -m pytest tests/test_document_ai_phase_a.py -q`

Demonstrates Phase A native PDF ingestion, page classification, limits, hashing, bounding boxes, provenance, encrypted/corrupt handling, and determinism. Expected: `9 passed`. OCR is Phase B and is not demonstrated.

`python scripts/run_compliance_demo.py --all`

Demonstrates all six module demo families and all three final outcomes: READY_FOR_FILING, NOT_READY_FOR_FILING, and REVIEW_REQUIRED. Expected: every listed scenario matches its encoded expected behavior.

`python scripts/run_case.py --compliance aoc4 --case domains/mca/sample_cases/aoc4_example`

Demonstrates a real case-folder assessment with missing template PDFs. Expected: `NOT_READY_FOR_FILING`; no documents are modified or supplied.

`python scripts/run_case.py --compliance mgt7 --form mgt7 --case domains/mca/sample_cases/mgt7_example`

Demonstrates MGT-7 case loading and missing-draft handling. Expected: `NOT_READY_FOR_FILING`.

`python scripts/run_case.py --compliance adt1 --case domains/mca/sample_cases/adt1_example`

Demonstrates conservative ADT-1 handling when all template evidence is absent. Expected: `REVIEW_REQUIRED`.

`python scripts/run_case.py --compliance agm --case domains/mca/sample_cases/agm_example`

Demonstrates incomplete AGM case handling with no supplied PDFs. Expected: `REVIEW_REQUIRED`.
