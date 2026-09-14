"""Compatibility-sidecar integration for the deterministic compliance pipelines.

The sidecar deliberately does not replace a compliance extractor or validator.
It makes shared structured evidence available for migration/parity review while
legacy semantic ownership remains unchanged.
"""

from __future__ import annotations

from pathlib import Path

from document_ai.adapters import adapt_document


def _value(value):
    return getattr(value, "value", value)


def shared_extraction_summary(paths, *, document_ids=None):
    document_ids = document_ids or {}
    summary = []
    for path in paths:
        path = _value(path)
        if not path:
            continue
        try:
            adapter = adapt_document(path, document_ids.get(str(path)))
            result = adapter.extraction
            summary.append({
                "document_id": adapter.document_id,
                "file_name": result.metadata.file_name,
                "sha256": result.metadata.sha256,
                "page_count": result.page_count,
                "classification": getattr(result.classification, "predicted_type", "UNKNOWN"),
                "ocr_status": result.ocr_status.value,
                "field_count": len(result.generic_fields),
                "table_count": len(result.tables),
                "warnings": [warning.code for warning in result.warnings],
                "errors": [error.code for error in result.errors],
            })
        except (OSError, TypeError, ValueError) as exc:
            summary.append({
                "document_id": document_ids.get(str(path), Path(str(path)).name),
                "file_name": Path(str(path)).name,
                "classification": "UNKNOWN",
                "ocr_status": "FAILED",
                "field_count": 0,
                "table_count": 0,
                "warnings": [],
                "errors": [type(exc).__name__],
            })
    return summary


def attach_shared_extraction(result, paths, *, document_ids=None):
    result.metadata["shared_document_ai"] = shared_extraction_summary(
        paths, document_ids=document_ids
    )
    result.metadata["shared_document_ai_mode"] = "DUAL_PATH_ADAPTER"
    return result
