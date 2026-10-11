"""Deterministic coordination of independent compliance pipelines."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, fields, is_dataclass
from datetime import date, datetime
from enum import Enum
from hashlib import sha256
import json
from pathlib import Path
from typing import Any, Mapping

from core.compliance_domains import ComplianceDomain
from core.models import DocumentRecord
from core.orchestration_models import (
    ApplicabilityResult, ApplicabilityStatus, AuditEvent, ConsolidatedAssessment, EvidenceReference,
    ModuleExecutionError, ModuleExecutionPlan, ModuleExecutionResult,
    OrchestrationContext, OrchestrationRequest, OrchestrationWarning, PlanAction,
)
from domains.gst.orchestration import GST_DOCUMENT_TYPE_ALIASES
from domains.mca.orchestration import CONTEXT_FACTS, DOCUMENT_TYPE_ALIASES
from services.compliance_registry import ComplianceModule, ComplianceRegistry
from services.consolidated_assessment import consolidate
from services.platform_registry import DEFAULT_REGISTRY


PLATFORM_DOCUMENT_TYPE_ALIASES = {
    **DOCUMENT_TYPE_ALIASES,
    **{key.upper(): value for key, value in GST_DOCUMENT_TYPE_ALIASES.items()},
}


def _value(value):
    return getattr(value, "value", value)


def _stable(value):
    """JSON-safe input representation; runtime/private assessment state is excluded."""
    if is_dataclass(value):
        return {f.name: _stable(getattr(value, f.name)) for f in fields(value)
                if not f.name.startswith("_")}
    if isinstance(value, Mapping):
        return {str(k): _stable(v) for k, v in sorted(value.items(), key=lambda item: str(item[0]))}
    if isinstance(value, (list, tuple)):
        return [_stable(v) for v in value]
    if isinstance(value, (set, frozenset)):
        return sorted((_stable(v) for v in value), key=repr)
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (date, datetime, Path)):
        return str(value)
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return repr(value)


def _fingerprint(request: OrchestrationRequest) -> str:
    payload = {
        "company_context": _stable(request.company_context),
        "module_contexts": _stable(request.module_contexts),
        "documents": _stable(request.documents),
        "requested_compliances": _stable(request.requested_compliances),
        "module_options": _stable(request.module_options),
        "configuration": _stable(request.configuration),
        "domain": ComplianceDomain.parse(request.domain).value,
    }
    return sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


def _document_rows(context) -> list[Any]:
    documents = getattr(context, "documents", None)
    if isinstance(documents, (list, tuple)):
        return list(documents)
    rows = getattr(documents, "rows", None)
    return list(rows) if isinstance(rows, (list, tuple)) else []


def _doc_id(document, fallback: int) -> str:
    return str(getattr(document, "document_id", None) or f"document-{fallback:04d}")


def _doc_type(document) -> str:
    classification = getattr(document, "classification", None)
    predicted = getattr(classification, "predicted_type", None)
    declared = getattr(document, "document_type", None) or getattr(document, "declared_type", None)
    metadata = getattr(document, "metadata", {}) or {}
    metadata_type = metadata.get("classification") or metadata.get("detected_document_type")
    candidate = predicted or metadata_type or _value(declared) or "UNKNOWN"
    candidate = str(candidate).upper().replace("-", "_").replace(" ", "_")
    return PLATFORM_DOCUMENT_TYPE_ALIASES.get(candidate, candidate)


def _doc_path(document):
    path = getattr(document, "file_path", None)
    return _value(path)


def _reference(document, fallback: int, source: str) -> EvidenceReference:
    metadata = getattr(document, "metadata", {}) or {}
    extraction_metadata = getattr(document, "metadata", None)
    sha = metadata.get("sha256") if isinstance(metadata, Mapping) else None
    if extraction_metadata is not None and not isinstance(extraction_metadata, Mapping):
        sha = getattr(extraction_metadata, "sha256", sha)
    path = _doc_path(document)
    file_name = getattr(document, "file_name", None) or getattr(extraction_metadata, "file_name", None)
    if not file_name and path:
        file_name = Path(str(path)).name
    provenance = {}
    if isinstance(metadata, Mapping):
        for key in ("source", "source_system", "classification_confidence"):
            if key in metadata:
                provenance[key] = metadata[key]
    return EvidenceReference(_doc_id(document, fallback), _doc_type(document), source,
                             file_name, sha, provenance)


def _context_for(module_id: str, contexts: Mapping[str, Any], registry: ComplianceRegistry):
    normalized = {}
    for key, value in contexts.items():
        try:
            normalized[registry.get(key).compliance_id] = value
        except Exception:
            continue
    return normalized.get(module_id)


def _route(module: ComplianceModule, pool: list[tuple[Any, EvidenceReference]]):
    accepted = set(module.accepted_evidence_types)
    return [(document, reference) for document, reference in pool
            if reference.document_type in accepted]


def _platform_applicability(result) -> tuple[ApplicabilityStatus, str]:
    """Normalize domain-native applicability contracts for shared planning."""
    if isinstance(result, ApplicabilityResult):
        status = {
            ApplicabilityStatus.APPLICABLE: ApplicabilityStatus.REQUIRED,
            ApplicabilityStatus.NOT_APPLICABLE: ApplicabilityStatus.NOT_REQUIRED,
            ApplicabilityStatus.REVIEW_REQUIRED: ApplicabilityStatus.UNRESOLVED,
        }.get(result.status, result.status)
        return status, result.reason
    return result


def _attach_core_documents(context, routed):
    """Attach shared records only where the native pipeline already uses that contract."""
    rows = getattr(context, "documents", None)
    if not isinstance(rows, list):
        return context
    existing = {getattr(item, "document_id", None) for item in rows}
    for document, reference in routed:
        if reference.document_id in existing:
            continue
        if isinstance(document, DocumentRecord):
            rows.append(deepcopy(document))
            existing.add(reference.document_id)
    return context


def _scrub_ids(value, replacement):
    if isinstance(value, dict):
        return {key: (replacement if key == "evaluation_id" else _scrub_ids(item, replacement))
                for key, item in value.items()}
    if isinstance(value, list):
        return [_scrub_ids(item, replacement) for item in value]
    if isinstance(value, tuple):
        return tuple(_scrub_ids(item, replacement) for item in value)
    return value


def _make_result_deterministic(result, fingerprint, module_id):
    result = deepcopy(result)
    stable_id = sha256(f"{fingerprint}:{module_id}".encode()).hexdigest()
    result.metadata = _scrub_ids(result.metadata, stable_id)
    for finding in result.findings:
        finding.evidence = _scrub_ids(finding.evidence, stable_id)
    return result


def _fact(value):
    state = getattr(getattr(value, "state", None), "value", getattr(value, "state", None))
    if state is not None and state != "PROVIDED":
        return None
    return _value(value)


def _path(obj, dotted):
    for part in dotted.split("."):
        if obj is None or not hasattr(obj, part):
            return None
        obj = getattr(obj, part)
    return _fact(obj)


def _normal(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return " ".join(str(value).upper().split())


def detect_cross_module_inconsistencies(contexts: Mapping[str, Any]) -> tuple[OrchestrationWarning, ...]:
    dimensions: dict[str, dict[str, set[str]]] = {}
    for module_id in sorted(contexts):
        context = contexts[module_id]
        for dimension, paths in CONTEXT_FACTS.get(module_id, {}).items():
            values = tuple(_normal(value) for value in (_path(context, path) for path in paths) if value not in (None, ""))
            if values:
                dimensions.setdefault(dimension, {}).setdefault("|".join(values), set()).add(module_id)
    warnings = []
    for dimension in sorted(dimensions):
        values = dimensions[dimension]
        if len(values) > 1 and len({m for modules in values.values() for m in modules}) > 1:
            modules = tuple(sorted({m for group in values.values() for m in group}))
            warnings.append(OrchestrationWarning(
                code=f"CROSS_MODULE_{dimension}_MISMATCH",
                message=f"{dimension.replace('_', ' ').title()} differs across module contexts; human review is required.",
                severity="REVIEW", module_ids=modules,
            ))
    return tuple(warnings)


class OrchestrationService:
    def __init__(self, registry: ComplianceRegistry | None = None):
        self.registry = registry or DEFAULT_REGISTRY

    def validate_request(self, request: OrchestrationRequest) -> OrchestrationContext:
        if not isinstance(request, OrchestrationRequest):
            raise TypeError("request must be an OrchestrationRequest")
        if not isinstance(request.module_contexts, Mapping):
            raise TypeError("module_contexts must be a mapping")
        if not isinstance(request.documents, (list, tuple)):
            raise TypeError("documents must be a list or tuple")
        if request.requested_compliances is not None and not isinstance(request.requested_compliances, (list, tuple)):
            raise TypeError("requested_compliances must be a list, tuple, or None")
        if not isinstance(request.module_options, Mapping) or not isinstance(request.configuration, Mapping):
            raise TypeError("module_options and configuration must be mappings")
        domain = ComplianceDomain.parse(request.domain)
        implemented = self.registry.for_domain(domain)
        if not implemented:
            raise ValueError(f"Compliance domain {domain.value} is known but not yet implemented")
        automatic = request.requested_compliances is None
        requested = tuple(item.compliance_id for item in implemented) if automatic else tuple(request.requested_compliances)
        if domain is ComplianceDomain.EPFO and not requested:
            raise ValueError("Select at least one EPFO module")
        if domain is ComplianceDomain.EPFO and request.module_options:
            raise ValueError("EPFO does not support pipeline override options")
        canonical, aliases = [], {}
        for item in requested:
            try:
                entry = self.registry.get(item)
            except ValueError:
                if domain is ComplianceDomain.EPFO:
                    raise ValueError("Unsupported EPFO compliance selection") from None
                raise
            entry_domain = ComplianceDomain.parse(entry.domain)
            if entry_domain is not domain:
                raise ValueError(
                    f"Compliance {item} belongs to {entry_domain.value}, not requested domain {domain.value}")
            module_id = entry.compliance_id
            if module_id in canonical:
                raise ValueError(f"Duplicate compliance in requested scope: {item}")
            canonical.append(module_id)
            aliases[module_id] = item
        options = {}
        for key, value in request.module_options.items():
            options[self.registry.get(key).compliance_id] = dict(value)
        return OrchestrationContext(
            request.company_context, dict(request.module_contexts),
            () if domain is ComplianceDomain.EPFO else tuple(request.documents),
            tuple(canonical), aliases, automatic, options, dict(request.configuration),
            _fingerprint(request), domain,
        )

    def _pool(self, context: OrchestrationContext):
        pool, seen = [], set()
        for index, document in enumerate(context.documents, 1):
            reference = _reference(document, index, "REQUEST")
            key = (reference.document_id, reference.document_type, _doc_path(document))
            if key not in seen:
                seen.add(key); pool.append((document, reference))
        for module_id in context.requested_compliances:
            native = _context_for(module_id, context.module_contexts, self.registry)
            for document in _document_rows(native):
                reference = _reference(document, len(pool) + 1, f"MODULE_CONTEXT:{module_id}")
                key = (reference.document_id, reference.document_type, _doc_path(document))
                if key not in seen:
                    seen.add(key); pool.append((document, reference))
        return pool

    def build_execution_plan(self, context: OrchestrationContext):
        pool = self._pool(context)
        plans = []
        for module_id in context.requested_compliances:
            module = self.registry.get(module_id)
            native_context = _context_for(module_id, context.module_contexts, self.registry)
            try:
                applicability, reason = _platform_applicability(module.applicability(
                    native_context, **context.module_options.get(module_id, {})))
            except Exception as exc:
                applicability = ApplicabilityStatus.UNRESOLVED
                reason = f"Applicability execution failed safely: {type(exc).__name__}: {exc}"
            routed = _route(module, pool)
            missing = (f"module_contexts.{module_id}",) if native_context is None else ()
            action = (PlanAction.SKIP if applicability is ApplicabilityStatus.NOT_REQUIRED else
                      PlanAction.REVIEW if applicability is ApplicabilityStatus.UNRESOLVED else PlanAction.EXECUTE)
            plans.append(ModuleExecutionPlan(
                module_id, str(context.requested_aliases[module_id]), applicability, reason,
                tuple(reference for _, reference in routed), missing, action,
            ))
        return tuple(plans)

    def orchestrate(self, request: OrchestrationRequest) -> ConsolidatedAssessment:
        context = self.validate_request(request)
        events = []
        def event(kind, module_id=None, **details):
            events.append(AuditEvent(len(events) + 1, kind, module_id, details))
        event("REQUEST_RECEIVED", requested_scope=context.requested_compliances,
              automatic_scope=context.automatic_scope, input_fingerprint=context.input_fingerprint,
              domain=context.domain.value)
        pool = self._pool(context)
        plans = self.build_execution_plan(context)
        event("MODULES_CONSIDERED", modules=tuple(plan.module_id for plan in plans))
        executions = []
        for plan in plans:
            event("APPLICABILITY_RESULT", plan.module_id, status=plan.applicability_status.value,
                  reason=plan.reason)
            event("DOCUMENTS_ROUTED", plan.module_id,
                  document_ids=tuple(ref.document_id for ref in plan.evidence_routed),
                  document_types=tuple(ref.document_type for ref in plan.evidence_routed))
            if plan.action is not PlanAction.EXECUTE:
                readiness = "NOT_REQUIRED" if plan.action is PlanAction.SKIP else "REVIEW_REQUIRED"
                executions.append(ModuleExecutionResult(plan.module_id, plan, readiness))
                continue
            module = self.registry.get(plan.module_id)
            native_context = deepcopy(_context_for(plan.module_id, context.module_contexts, self.registry))
            routed = _route(module, pool)
            native_context = _attach_core_documents(native_context, routed)
            kwargs = dict(context.module_options.get(plan.module_id, {}))
            event("MODULE_EXECUTION_STARTED", plan.module_id)
            try:
                result = module.pipeline(native_context, **kwargs)
                result = _make_result_deterministic(result, context.input_fingerprint, plan.module_id)
                executions.append(ModuleExecutionResult(plan.module_id, plan, result.readiness, result))
                event("MODULE_EXECUTION_COMPLETED", plan.module_id, readiness=result.readiness)
            except Exception as exc:  # module isolation boundary
                error = ModuleExecutionError(type(exc).__name__,
                    "EPFO execution requires review" if context.domain is ComplianceDomain.EPFO else str(exc))
                warning = OrchestrationWarning("MODULE_EXECUTION_ERROR",
                    f"{plan.module_id} execution failed and requires review.", "REVIEW", (plan.module_id,))
                executions.append(ModuleExecutionResult(plan.module_id, plan, "REVIEW_REQUIRED",
                                                         execution_error=error, warnings=(warning,)))
                event("MODULE_EXECUTION_ERROR", plan.module_id, error_type=error.error_type,
                      message=error.message)
        active_contexts = {module_id: _context_for(module_id, context.module_contexts, self.registry)
                           for module_id in context.requested_compliances}
        cross = detect_cross_module_inconsistencies(active_contexts)
        if context.domain is ComplianceDomain.EPFO:
            from domains.epfo.orchestration import detect_context_conflicts
            cross = detect_context_conflicts(active_contexts)
        overall, blocking, review = consolidate(tuple(executions), cross_module_findings=cross)
        warnings = tuple(w for result in executions for w in result.warnings) + cross
        all_refs = tuple(reference for _, reference in pool)
        event("CONSOLIDATED_RESULT_GENERATED", overall_readiness=overall,
              blocking_findings=len(blocking), review_findings=len(review),
              cross_module_findings=len(cross))
        return ConsolidatedAssessment(overall, plans, tuple(executions), blocking, review,
                                      cross, warnings, all_refs, tuple(events), context.input_fingerprint)


def orchestrate(request: OrchestrationRequest, registry: ComplianceRegistry | None = None):
    return OrchestrationService(registry).orchestrate(request)
