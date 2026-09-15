# Real MCA document evaluation

Run the evaluator against a local, non-committed dataset:

```text
python scripts/evaluate_real_documents.py C:\path\to\mca-dataset --json result.json
```

The evaluator reports document classification, extracted key fields and exact
provenance, warnings/errors, deterministic case outcomes when sufficient case
context exists, and comparisons only where ground truth is supplied. It never
constructs legal facts from a PDF. A PDF without a complete declared case is
therefore marked `NOT_EVALUATED` at the compliance-pipeline layer.

The simplest dataset layout uses one folder per module:

```text
mca-dataset/
  AOC4/*.pdf
  MGT7/*.pdf
  MGT7A/*.pdf
  ADT1/*.pdf
  AGM/*.pdf
  MOA/*.pdf
  AOA/*.pdf
```

For ground truth and pipeline assessment, add `manifest.json`:

```json
{
  "schema_version": 1,
  "documents": [
    {
      "id": "aoc4-form",
      "path": "AOC4/form.pdf",
      "module": "AOC4",
      "expected_classification": "AOC4",
      "expected_fields": {"cin": "U12345DL2020PTC123456"},
      "case_id": "aoc4-case"
    }
  ],
  "cases": [
    {
      "id": "aoc4-case",
      "path": "cases/aoc4-case",
      "module": "AOC4",
      "expected_status": "READY_FOR_FILING"
    }
  ]
}
```

Each case folder follows the existing MCA case-input contract: a strict
`context.json` plus PDFs below `documents/`. MGT-7A cases may specify
`"form": "mgt7a"`. Metrics remain `null` and benchmark status is
`PENDING_GROUND_TRUTH` when annotations are absent; no benchmark score is
inferred or fabricated. Real company documents and evaluator output should
remain outside version control unless appropriately anonymized and approved.
