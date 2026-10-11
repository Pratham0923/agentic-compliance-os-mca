"""
EPFO domain orchestration.

This module coordinates the individual EPFO compliance assessors.

Important:
- Rules remain deterministic.
- Missing/ambiguous evidence is not guessed.
- Individual modules can be assessed independently.
"""

from typing import Any, Dict, Iterable, Optional

from .registry import (
    EPFO_COMPLIANCE_REGISTRY,
    get_assessor,
)


def assess_epfo(
    context: Optional[Dict[str, Any]] = None,
    evidence: Optional[Dict[str, Any]] = None,
    compliance_ids: Optional[Iterable[str]] = None,
) -> Dict[str, Any]:
    """
    Run one or more EPFO compliance assessments.

    Args:
        context:
            Establishment/employer context.

        evidence:
            Evidence extracted from documents or structured records.

        compliance_ids:
            Specific EPFO modules to execute.
            If omitted, all registered EPFO modules are executed.

    Returns:
        Consolidated EPFO assessment result.
    """

    context = {} if context is None else context
    evidence = {} if evidence is None else evidence

    if compliance_ids is None:
        selected_ids = list(EPFO_COMPLIANCE_REGISTRY.keys())
    else:
        if isinstance(compliance_ids, (str, bytes)):
            raise ValueError("EPFO compliance IDs must be a collection")
        selected_ids = list(compliance_ids)
    if any(not isinstance(identifier, str) for identifier in selected_ids):
        raise ValueError("EPFO compliance IDs must be strings")
    if len(set(selected_ids)) != len(selected_ids):
        raise ValueError("Duplicate EPFO compliance selection")

    unknown_ids = [
        compliance_id
        for compliance_id in selected_ids
        if compliance_id not in EPFO_COMPLIANCE_REGISTRY
    ]

    if unknown_ids:
        raise ValueError(
            "Unsupported EPFO compliance selection"
        )

    results = []

    for compliance_id in selected_ids:
        assessor = get_assessor(compliance_id)

        result = assessor(
            context=context,
            evidence=evidence,
        )

        results.append(result)

    readiness_values = [
        result.get("readiness")
        for result in results
        if result.get("readiness")
    ]

    overall_readiness = _calculate_overall_readiness(
        readiness_values
    )

    return {
        "domain": "EPFO",
        "domain_name": "Employees' Provident Fund Organisation",
        "modules_assessed": selected_ids,
        "module_count": len(results),
        "overall_readiness": overall_readiness,
        "results": results,
        "summary": _build_summary(results),
    }


def _calculate_overall_readiness(
    readiness_values: list[str],
) -> str:
    """
    Calculate domain-level readiness.

    Priority:
        NOT_READY_FOR_FILING
        REVIEW_REQUIRED
        READY_FOR_FILING
    """

    if not readiness_values:
        return "REVIEW_REQUIRED"

    if "NOT_READY_FOR_FILING" in readiness_values:
        return "NOT_READY_FOR_FILING"

    if "REVIEW_REQUIRED" in readiness_values:
        return "REVIEW_REQUIRED"

    if all(
        readiness == "READY_FOR_FILING"
        for readiness in readiness_values
    ):
        return "READY_FOR_FILING"

    return "REVIEW_REQUIRED"


def _build_summary(results: list[Dict[str, Any]]) -> Dict[str, int]:
    """
    Build a compact summary of findings across modules.
    """

    summary = {
        "modules": len(results),
        "ready_modules": 0,
        "review_modules": 0,
        "failed_modules": 0,
        "total_findings": 0,
        "pass_findings": 0,
        "review_findings": 0,
        "fail_findings": 0,
    }

    for result in results:

        readiness = result.get("readiness")

        if readiness == "READY_FOR_FILING":
            summary["ready_modules"] += 1

        elif readiness == "REVIEW_REQUIRED":
            summary["review_modules"] += 1

        elif readiness == "NOT_READY_FOR_FILING":
            summary["failed_modules"] += 1

        findings = result.get("findings", [])

        summary["total_findings"] += len(findings)

        for item in findings:
            outcome = item.get("outcome")

            if outcome == "PASS":
                summary["pass_findings"] += 1

            elif outcome == "REVIEW":
                summary["review_findings"] += 1

            elif outcome == "FAIL":
                summary["fail_findings"] += 1

    return summary


def detect_context_conflicts(contexts):
    """Detect independently supplied module envelopes that disagree, without exposing values."""
    from core.orchestration_models import OrchestrationWarning
    from .evidence.normalizer import normalize_evidence
    from .rules.common import normalize_identifier
    from .context import EPFOAssessmentContext
    dimensions = {}
    for module, native in contexts.items():
        if not isinstance(native, EPFOAssessmentContext):
            continue
        context = normalize_evidence(native.context)
        evidence = normalize_evidence(native.evidence)
        if not isinstance(context, dict) or not isinstance(evidence, dict):
            continue
        rows = [context] + [evidence.get(k, {}) for k in ("registration", "form5a", "ecr", "contribution")]
        for row in rows:
            if not isinstance(row, dict):
                continue
            for key in ("establishment_code", "pan", "period", "assessment_period", "trrn"):
                value = row.get(key)
                if isinstance(value, str) and value.strip():
                    dimension = "period" if key == "assessment_period" else key
                    dimensions.setdefault(dimension, {}).setdefault(normalize_identifier(value), set()).add(module)
        # Compare complete shared evidence sections as well as header facts.
        import json
        from hashlib import sha256
        for section in ("ecr", "uan_records", "contribution", "challan", "payment"):
            if section in evidence:
                try:
                    serialized = json.dumps(evidence[section], sort_keys=True, default=str)
                except (TypeError, ValueError):
                    continue  # The module's validation findings retain the invalid input.
                digest = sha256(serialized.encode()).hexdigest()
                dimensions.setdefault(section, {}).setdefault(digest, set()).add(module)
    warnings = []
    for dimension, values in sorted(dimensions.items()):
        modules = tuple(sorted({m for group in values.values() for m in group}))
        if len(values) > 1 and len(modules) > 1:
            warnings.append(OrchestrationWarning("EPFO_CROSS_CONTEXT_" + dimension.upper(),
                "EPFO module inputs disagree; reconcile the supplied records.", "REVIEW", modules))
    return tuple(warnings)
