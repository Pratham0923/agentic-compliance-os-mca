# Shared Document AI

The shared extraction path is:

```text
ingestion
  -> native PDF parsing / selective OCR
  -> unified page and layout representation
  -> document classification
  -> generic candidate extraction
  -> normalization
  -> conservative entity resolution
  -> conflict reconciliation
  -> compliance adapter
  -> deterministic compliance validation
```

Document AI extracts evidence and preserves uncertainty. It does not decide
statutory applicability, legal interpretation, deadlines, or readiness. Those
decisions remain owned by the six compliance modules.

Phase D provides generic table models/extraction, raw-preserving normalization,
identifier/name entity matching, transparent confidence/reconciliation results,
a lightweight in-memory evidence graph, and document extraction-quality
metadata. Tables are heuristic and report `COMPLETE`, `PARTIAL`, or `UNKNOWN`;
missing rows are never treated as zero.

Phase E uses `document_ai.adapters` and the
`services.document_ai_integration` dual-path sidecar. Compliance pipelines keep
their existing semantic extractors and validators while receiving a structured
`shared_document_ai` summary for parity and migration review. This incremental
bridge avoids changing legal outcomes while the shared evidence path is
validated.

Phase D does not include production table reconciliation, entity graph storage,
or calibrated accuracy metrics. Phase F remains separate and covers benchmark
corpora, performance, caching, concurrency, security hardening, observability,
and deployment.
