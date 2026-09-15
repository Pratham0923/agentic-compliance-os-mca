"""Small, reproducible evaluation harness for non-confidential fixtures."""
from __future__ import annotations

from dataclasses import dataclass, asdict
from time import perf_counter
from typing import Any

from .pipeline import extract_document


@dataclass(frozen=True)
class BenchmarkCase:
    name: str
    path: str
    expected_type: str
    expected_fields: dict[str, Any]


def evaluate_cases(cases: list[BenchmarkCase]) -> dict[str, Any]:
    rows = []
    for case in cases:
        started = perf_counter()
        result = extract_document(case.path)
        elapsed = perf_counter() - started
        predicted = getattr(result.classification, "predicted_type", "UNKNOWN") if result.classification else "UNKNOWN"
        actual = {o.field_name: o.value for o in result.generic_fields}
        expected = case.expected_fields
        matched = sum(1 for key, value in expected.items() if actual.get(key) == value)
        rows.append({"name": case.name, "classification_match": predicted == case.expected_type,
                     "expected_type": case.expected_type, "predicted_type": predicted,
                     "field_exact": matched, "field_expected": len(expected),
                     "provenance_complete": sum(1 for o in result.generic_fields if o.provenance and o.provenance.page_number is not None),
                     "field_count": len(result.generic_fields), "page_count": result.page_count,
                     "seconds": round(elapsed, 6), "warnings": len(result.warnings), "errors": len(result.errors)})
    total = len(rows)
    return {"cases": rows, "documents": total,
            "classification_accuracy": sum(r["classification_match"] for r in rows) / total if total else 0.0,
            "field_exact_match": sum(r["field_exact"] for r in rows) / sum(r["field_expected"] for r in rows) if sum(r["field_expected"] for r in rows) else 0.0,
            "provenance_completeness": sum(r["provenance_complete"] for r in rows) / sum(r["field_count"] for r in rows) if sum(r["field_count"] for r in rows) else 1.0,
            "mean_seconds": sum(r["seconds"] for r in rows) / total if total else 0.0}
