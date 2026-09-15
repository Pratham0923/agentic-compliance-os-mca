"""Evaluation harness for user-supplied MCA PDF datasets.

This module measures extraction and, when a complete case declaration is
provided, invokes the existing deterministic MCA case-assessment boundary. It
does not infer legal facts from document text.
"""
from __future__ import annotations

from dataclasses import asdict, is_dataclass
from enum import Enum
import json
from pathlib import Path
from typing import Any

from document_ai.pipeline import extract_document
from domains.mca.workflows.case_assessment import assess_case


SUPPORTED_MODULES = ("AOC4", "MGT7", "MGT7A", "ADT1", "AGM", "MOA", "AOA")
_ASSESSMENT_MODULES = {"AOC4": "aoc4", "MGT7": "mgt7", "MGT7A": "mgt7",
                       "ADT1": "adt1", "AGM": "agm", "MOA": "moa", "AOA": "aoa"}


class RealDatasetError(ValueError):
    """Raised for an unsafe or malformed evaluation manifest."""


def _json_value(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if value is None or type(value) in (str, bool, int, float):
        return value
    if isinstance(value, (tuple, list)):
        return [_json_value(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    if is_dataclass(value):
        return _json_value(asdict(value))
    return str(value)


def _safe_path(root: Path, relative: str, *, suffix: str | None = None) -> Path:
    if not isinstance(relative, str) or not relative.strip():
        raise RealDatasetError("Dataset paths must be non-empty strings")
    candidate = (root / relative).resolve()
    if Path(relative).is_absolute() or not candidate.is_relative_to(root):
        raise RealDatasetError(f"Dataset path escapes its root: {relative}")
    if suffix and candidate.suffix.lower() != suffix:
        raise RealDatasetError(f"Expected a {suffix} file: {relative}")
    return candidate


def _load_manifest(root: Path) -> dict[str, Any] | None:
    path = root / "manifest.json"
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise RealDatasetError(f"Cannot read manifest.json: {exc}") from None
    if not isinstance(data, dict) or data.keys() - {"schema_version", "documents", "cases"}:
        raise RealDatasetError("manifest.json accepts schema_version, documents, and cases")
    if data.get("schema_version", 1) != 1:
        raise RealDatasetError("Unsupported real-document manifest schema_version")
    for name in ("documents", "cases"):
        if name in data and not isinstance(data[name], list):
            raise RealDatasetError(f"manifest.{name} must be an array")
    return data


def _module(value: Any, *, allow_unknown: bool = False) -> str:
    module = str(value or "UNKNOWN").upper().replace("-", "")
    if allow_unknown and module == "UNKNOWN":
        return module
    if module not in SUPPORTED_MODULES:
        raise RealDatasetError(f"Unsupported MCA module label: {value!r}")
    return module


def _auto_documents(root: Path) -> list[dict[str, Any]]:
    rows = []
    for path in sorted(root.rglob("*.pdf")):
        relative = path.relative_to(root)
        if "cases" in {part.lower() for part in relative.parts[:-1]}:
            continue
        label = relative.parts[0] if len(relative.parts) > 1 else "UNKNOWN"
        normalized = label.upper().replace("-", "")
        rows.append({"id": relative.as_posix(), "path": relative.as_posix(),
                     "module": normalized if normalized in SUPPORTED_MODULES else "UNKNOWN"})
    return rows


def _provenance(observation: Any) -> dict[str, Any] | None:
    source = observation.provenance
    if source is None:
        return None
    return {
        "document_sha256": source.document_sha256,
        "page_number": source.page_number,
        "bounding_box": _json_value(source.bounding_box),
        "block_index": source.block_index,
        "extraction_method": source.extraction_method,
    }


def _document_row(root: Path, item: dict[str, Any]) -> dict[str, Any]:
    allowed = {"id", "path", "module", "case_id", "expected_classification", "expected_fields"}
    if not isinstance(item, dict) or item.keys() - allowed or "path" not in item:
        raise RealDatasetError(f"Invalid document entry; accepted fields are {sorted(allowed)}")
    path = _safe_path(root, item["path"], suffix=".pdf")
    module = _module(item.get("module"), allow_unknown=True)
    result = extract_document(path)
    classification = result.classification
    predicted = getattr(classification, "predicted_type", "UNKNOWN") if classification else "UNKNOWN"
    fields = {field.field_name: _json_value(field.value) for field in result.generic_fields}
    expected_type = item.get("expected_classification")
    expected_fields = item.get("expected_fields")
    if expected_fields is not None and not isinstance(expected_fields, dict):
        raise RealDatasetError("expected_fields must be an object")
    comparison = None
    if expected_type is not None or expected_fields is not None:
        expected_fields = expected_fields or {}
        comparison = {
            "classification_match": predicted == expected_type if expected_type is not None else None,
            "field_matches": {key: fields.get(key) == value for key, value in expected_fields.items()},
        }
    return {
        "id": str(item.get("id") or item["path"]),
        "module": module,
        "path": path.relative_to(root).as_posix(),
        "classification": {
            "predicted_type": predicted,
            "confidence": getattr(classification, "confidence", None),
            "candidates": [_json_value(candidate) for candidate in
                           getattr(classification, "candidate_types", ())],
        },
        "extracted_key_fields": [
            {"field": field.field_name, "value": _json_value(field.value),
             "confidence": field.confidence, "provenance": _provenance(field)}
            for field in result.generic_fields
        ],
        "review": [_json_value(warning) for warning in result.warnings],
        "errors": [_json_value(error) for error in result.errors],
        "pipeline_outcome": "NOT_EVALUATED",
        "pipeline_reason": "A complete declared case context is required for deterministic assessment",
        "case_id": item.get("case_id"),
        "ground_truth_comparison": comparison,
    }


def _case_row(root: Path, item: dict[str, Any]) -> dict[str, Any]:
    allowed = {"id", "path", "module", "expected_status", "form"}
    if not isinstance(item, dict) or item.keys() - allowed or not {"path", "module"} <= item.keys():
        raise RealDatasetError(f"Invalid case entry; accepted fields are {sorted(allowed)}")
    module = _module(item["module"])
    case_path = _safe_path(root, item["path"])
    case_id = str(item.get("id") or item["path"])
    try:
        assessment = assess_case(case_path, _ASSESSMENT_MODULES[module], item.get("form"))
    except Exception as exc:  # evaluation must retain per-case errors and continue
        return {"id": case_id, "module": module, "path": item["path"],
                "pipeline_outcome": "ERROR", "review_findings": [],
                "errors": [f"{type(exc).__name__}: {exc}"], "ground_truth_comparison": None}
    expected = item.get("expected_status")
    return {
        "id": case_id, "module": module, "path": item["path"],
        "pipeline_outcome": assessment["status"],
        "review_findings": [finding for finding in assessment["findings"]
                            if finding["status"] == "REVIEW"],
        "errors": [],
        "ground_truth_comparison": ({"status_match": assessment["status"] == expected}
                                    if expected is not None else None),
    }


def evaluate_real_dataset(dataset: str | Path) -> dict[str, Any]:
    """Evaluate a local dataset without inventing ground truth or legal context."""
    root = Path(dataset).resolve()
    if not root.is_dir():
        raise RealDatasetError(f"Dataset folder does not exist: {root}")
    manifest = _load_manifest(root)
    documents = (manifest or {}).get("documents") or _auto_documents(root)
    cases = (manifest or {}).get("cases") or []
    document_rows = [_document_row(root, item) for item in documents]
    case_rows = [_case_row(root, item) for item in cases]
    outcomes = {row["id"]: row for row in case_rows}
    for row in document_rows:
        if row["case_id"] in outcomes:
            case = outcomes[row["case_id"]]
            row["pipeline_outcome"] = case["pipeline_outcome"]
            row["pipeline_reason"] = "Linked deterministic case assessment"

    annotated_classification = [row for row in document_rows
                                if row["ground_truth_comparison"] is not None and
                                row["ground_truth_comparison"]["classification_match"] is not None]
    annotated_fields = [match for row in document_rows
                        if row["ground_truth_comparison"] is not None
                        for match in row["ground_truth_comparison"]["field_matches"].values()]
    annotated_status = [row for row in case_rows if row["ground_truth_comparison"] is not None]
    present = sorted({row["module"] for row in document_rows + case_rows})
    required = set(SUPPORTED_MODULES)
    return {
        "schema_version": 1,
        "dataset_root": str(root),
        "documents": document_rows,
        "assessments": case_rows,
        "module_coverage": present,
        "missing_modules": sorted(required - set(present)),
        "metrics": {
            "classification_accuracy": (
                sum(row["ground_truth_comparison"]["classification_match"]
                    for row in annotated_classification) / len(annotated_classification)
                if annotated_classification else None),
            "field_exact_match": sum(annotated_fields) / len(annotated_fields) if annotated_fields else None,
            "pipeline_status_accuracy": (
                sum(row["ground_truth_comparison"]["status_match"] for row in annotated_status) /
                len(annotated_status) if annotated_status else None),
            "annotated_documents": len(annotated_classification),
            "annotated_fields": len(annotated_fields),
            "annotated_cases": len(annotated_status),
        },
        "benchmark_status": ("MEASURED" if annotated_classification or annotated_fields or annotated_status
                             else "PENDING_GROUND_TRUTH"),
    }
