"""Typed, compliance-neutral contracts for deterministic orchestration."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Mapping

from core.compliance_domains import ComplianceDomain
from core.models import ComplianceResult, Finding


class ApplicabilityStatus(str, Enum):
    REQUIRED = "REQUIRED"
    NOT_REQUIRED = "NOT_REQUIRED"
    UNRESOLVED = "UNRESOLVED"
    APPLICABLE = "APPLICABLE"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"


class ComplianceStatus(str, Enum):
    COMPLIANT = "COMPLIANT"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    NON_COMPLIANT = "NON_COMPLIANT"


@dataclass(frozen=True)
class ApplicabilityResult:
    status: ApplicabilityStatus
    reason: str
    applicable_branches: tuple[str, ...] | list[str] = ()


class PlanAction(str, Enum):
    EXECUTE = "EXECUTE"
    SKIP = "SKIP"
    REVIEW = "REVIEW"


class ConsolidatedReadiness(str, Enum):
    READY_FOR_FILING = "READY_FOR_FILING"
    NOT_READY_FOR_FILING = "NOT_READY_FOR_FILING"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"


@dataclass(frozen=True)
class EvidenceReference:
    document_id: str
    document_type: str
    source: str = "REQUEST"
    file_name: str | None = None
    sha256: str | None = None
    provenance: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class OrchestrationWarning:
    code: str
    message: str
    severity: str = "WARNING"
    module_ids: tuple[str, ...] = ()
    evidence_references: tuple[str, ...] = ()


@dataclass(frozen=True)
class AuditEvent:
    sequence: int
    event_type: str
    module_id: str | None = None
    details: Mapping[str, Any] = field(default_factory=dict)


@dataclass
class OrchestrationRequest:
    """One organization-level request.

    ``requested_compliances=None`` means automatic supported-scope mode. Native
    module contexts are deliberately retained rather than flattened into a
    lossy generic legal model.
    """

    company_context: Any = None
    module_contexts: Mapping[str, Any] = field(default_factory=dict)
    documents: tuple[Any, ...] | list[Any] = ()
    requested_compliances: tuple[str, ...] | list[str] | None = None
    module_options: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    configuration: Mapping[str, Any] = field(default_factory=dict)
    domain: ComplianceDomain | str = ComplianceDomain.MCA


@dataclass(frozen=True)
class OrchestrationContext:
    company_context: Any
    module_contexts: Mapping[str, Any]
    documents: tuple[Any, ...]
    requested_compliances: tuple[str, ...]
    requested_aliases: Mapping[str, str]
    automatic_scope: bool
    module_options: Mapping[str, Mapping[str, Any]]
    configuration: Mapping[str, Any]
    input_fingerprint: str
    domain: ComplianceDomain = ComplianceDomain.MCA


@dataclass(frozen=True)
class ModuleExecutionPlan:
    module_id: str
    requested_as: str
    applicability_status: ApplicabilityStatus
    reason: str
    evidence_routed: tuple[EvidenceReference, ...] = ()
    missing_required_context: tuple[str, ...] = ()
    action: PlanAction = PlanAction.REVIEW


@dataclass(frozen=True)
class ModuleExecutionError:
    error_type: str
    message: str


@dataclass
class ModuleExecutionResult:
    module_id: str
    plan: ModuleExecutionPlan
    readiness: str
    compliance_result: ComplianceResult | None = None
    execution_error: ModuleExecutionError | None = None
    warnings: tuple[OrchestrationWarning, ...] = ()


@dataclass
class ConsolidatedAssessment:
    overall_readiness: str
    execution_plan: tuple[ModuleExecutionPlan, ...]
    module_results: tuple[ModuleExecutionResult, ...]
    blocking_findings: tuple[Finding, ...] = ()
    review_findings: tuple[Finding, ...] = ()
    cross_module_findings: tuple[OrchestrationWarning, ...] = ()
    warnings: tuple[OrchestrationWarning, ...] = ()
    evidence_references: tuple[EvidenceReference, ...] = ()
    audit_trail: tuple[AuditEvent, ...] = ()
    input_fingerprint: str = ""
