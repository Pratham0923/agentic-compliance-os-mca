# Document AI Phase F — Production Readiness

## Position

The subsystem is a **production-oriented prototype**, not yet production-ready. Phases A–E provide a stable, compliance-neutral evidence pipeline and dual-path adapters. Phase F adds reproducible evaluation, bounded caching, resource limits, diagnostics, and security-oriented tests without changing deterministic legal rules.

## Architecture and support

`ingestion → native PyMuPDF parsing → selective OCR provider → unified layout → classification → generic candidates → tables → normalization → entity resolution → reconciliation → evidence graph → compliance adapter → deterministic validators`.

Supported classes include AOC4, MGT7/MGT7A, ADT1, AGM notice/minutes, MOA/AOA, auditor reports/consent, financial statements, resolutions, and UNKNOWN. Native extraction, OCR seams, page/block/line/token geometry, provenance, candidate fields, heuristic tables, conflict states, and quality indicators are implemented. OCR engines remain injectable; no external OCR binary is bundled.

## Evaluation methodology and measured result

`python scripts/evaluate_document_ai.py` generates eight synthetic, non-confidential PDFs (AOC4, MGT7, MGT7A, ADT1 ambiguity, AGM notice, MOA, AOA, blank/unknown), extracts them, and compares predicted classes and annotated fields. It also checks cache determinism.

Measured run:

- Documents: 8
- Classification accuracy: 0.875 (7/8; the ADT1/consent fixture is intentionally returned UNKNOWN because signals are ambiguous)
- Field exact-match: 0.60 (3/5 annotated fields)
- Provenance completeness: 1.00 for emitted fields
- Mean processing time: 0.002465 seconds/document on the development machine
- Cache determinism: PASS; cache entries: 1
- Table/OCR/conflict cases: covered by targeted unit tests; not represented by a large real-world corpus

These are small synthetic measurements, not accuracy claims for production traffic.

## Hardening controls

Implemented/tested controls include safe PDF paths and MIME/signature validation, file-size/page-count limits, encrypted/corrupt-PDF handling, bounded OCR pages, rendered-pixel limits, selective OCR, structured page-level failures, no fabricated text, and process-local bounded caching. Cache keys include file hash, engine version, and configuration; legal decisions are never cached. The pipeline does not execute embedded PDF content.

Diagnostics expose hashes/document IDs, page counts, OCR status/provider, classes, field/table counts, conflicts, quality, warnings/errors, and timing-oriented metadata without logging document text by default.

## Resource and deployment considerations

`ExtractionConfig` controls file size, page count, OCR DPI, OCR page count, rendered pixels, timeout budget, and engine version. The current cache is in-memory and process-local. Deployments should add an approved OCR provider, externalized metrics, encrypted storage controls, worker isolation, and operational timeouts before handling sensitive production documents.

## Known limitations

- Synthetic benchmark corpus is small; no representative confidential/legal corpus or calibrated confidence study exists.
- Tables are heuristic and do not yet robustly handle complex merged cells, scans, or financial semantics.
- OCR provider abstraction is implemented, but no production OCR engine is shipped.
- Timeout is a configured budget contract; provider-level cancellation/isolation remains deployment work.
- Compliance adapters currently run dual-path sidecars; legacy semantic extraction remains authoritative.
- Persistent evidence graph, concurrency benchmarking, decompression-bomb fuzzing, and full privacy review remain incomplete.

## Status labels

| Area | Status |
|---|---|
| Native PDF parsing/layout | IMPLEMENTED / TESTED |
| OCR abstraction/selective fallback | IMPLEMENTED / PARTIALLY SUPPORTED |
| Classification/field candidates | IMPLEMENTED / TESTED on synthetic fixtures |
| Tables/normalization/conflicts/entities | IMPLEMENTED / PARTIALLY SUPPORTED |
| Evaluation harness | IMPLEMENTED / TESTED |
| Cache/resource limits | IMPLEMENTED / TESTED |
| Production OCR, large corpus, calibrated metrics | NOT YET SUPPORTED |
| Agentic orchestration | NOT STARTED |

Phase F is complete for this prototype milestone. The next milestone is the Agentic Orchestration Layer; it is intentionally not started here.
