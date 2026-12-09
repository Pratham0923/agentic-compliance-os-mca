"""Controlled tool surface over existing deterministic Phase G/H services."""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields, is_dataclass, replace
from enum import Enum
from typing import Any, Callable, Mapping

from core.compliance_domains import ComplianceDomain, IMPLEMENTED_DOMAINS
from core.conversation_models import ConversationSession
from core.decision_support_models import AgenticWorkflow
from core.orchestration_models import OrchestrationRequest
from llm.models import ToolDefinition
from services.agentic_workflow_service import AgenticWorkflowService
from services.compliance_registry import ComplianceRegistry, UnknownComplianceError
from services.platform_registry import DEFAULT_REGISTRY


class ToolValidationError(ValueError):
    pass


class ToolExecutionError(RuntimeError):
    pass


class OutdatedAssessmentError(ToolExecutionError):
    pass


@dataclass(frozen=True)
class AssessComplianceInput:
    domain: str = "MCA"
    requested_compliances: tuple[str, ...] | list[str] | None = None

    def __post_init__(self):
        if not isinstance(self.domain, str):
            raise ToolValidationError("domain must be a string")
        if self.requested_compliances is not None:
            if not isinstance(self.requested_compliances, (list, tuple)):
                raise ToolValidationError("requested_compliances must be an array")
            if not all(isinstance(item, str) and item.strip() for item in self.requested_compliances):
                raise ToolValidationError("requested_compliances must contain non-empty strings")


@dataclass(frozen=True)
class AssessmentQueryInput:
    assessment_id: str | None = None
    module: str | None = None

    def __post_init__(self):
        for name, value in (("assessment_id", self.assessment_id), ("module", self.module)):
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ToolValidationError(f"{name} must be a non-empty string when provided")


@dataclass(frozen=True)
class DomainInput:
    domain: str = "MCA"

    def __post_init__(self):
        if not isinstance(self.domain, str) or not self.domain.strip():
            raise ToolValidationError("domain must be a non-empty string")


@dataclass(frozen=True)
class ESICContributionInput:
    employer_id: str | None = None
    contribution_period: str | None = None

    def __post_init__(self):
        if self.employer_id is not None and (
                not isinstance(self.employer_id, str) or not self.employer_id.strip()):
            raise ToolValidationError("employer_id must be a non-empty string")
        if self.contribution_period is not None:
            if (not isinstance(self.contribution_period, str)
                    or not self.contribution_period.strip()):
                raise ToolValidationError("contribution_period must be a non-empty string")
            import re
            if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", self.contribution_period):
                raise ToolValidationError("contribution_period must use YYYY-MM format")


@dataclass(frozen=True)
class EmptyInput:
    pass


@dataclass(frozen=True)
class LegalToolInput:
    question: str | None = None
    assessment_id: str | None = None
    module: str | None = None
    finding_id: str | None = None
    rule_id: str | None = None
    source_id: str | None = None
    top_k: int = 3

    def __post_init__(self):
        for name in ("question", "assessment_id", "module", "finding_id", "rule_id", "source_id"):
            value = getattr(self, name)
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ToolValidationError(f"{name} must be a non-empty string when provided")
        if not isinstance(self.top_k, int) or not 1 <= self.top_k <= 10:
            raise ToolValidationError("top_k must be an integer between 1 and 10")


@dataclass(frozen=True)
class ToolExecutionResult:
    ok: bool
    data: Mapping[str, Any]
    error: str | None = None


@dataclass(frozen=True)
class AssessmentOutput:
    assessment_id: str
    domain: str
    overall_readiness: str
    critic_verdict: str
    workflow_status: str
    modules: tuple[Mapping[str, Any], ...]
    blocking_findings: tuple[Mapping[str, Any], ...]
    missing_input: tuple[str, ...]


@dataclass(frozen=True)
class AssessmentSummaryOutput:
    assessment_id: str
    overall_readiness: str
    critic_verdict: str
    workflow_status: str
    modules: tuple[Mapping[str, Any], ...]


@dataclass(frozen=True)
class ModuleResultOutput:
    assessment_id: str
    canonical_id: str
    readiness: str
    applicability: str
    findings: tuple[Mapping[str, Any], ...]
    execution_error: Any = None


@dataclass(frozen=True)
class CollectionOutput:
    assessment_id: str
    items: tuple[Mapping[str, Any], ...]
    kind: str
    module: str | None = None
    authoritative: bool = True


@dataclass(frozen=True)
class ObjectOutput:
    assessment_id: str
    kind: str
    value: Mapping[str, Any]


@dataclass(frozen=True)
class CatalogOutput:
    kind: str
    entries: tuple[Mapping[str, Any], ...]
    domain: str | None = None
    implementation_status: str | None = None


@dataclass(frozen=True)
class LegalToolOutput:
    status: str
    explanation: str
    citations: tuple[Mapping[str, Any], ...]
    chunks: tuple[Mapping[str, Any], ...] = ()
    deterministic_result_unchanged: bool = True


@dataclass
class AssessmentStore:
    workflows: dict[str, AgenticWorkflow]

    def __init__(self):
        self.workflows = {}

    def put(self, workflow: AgenticWorkflow) -> str:
        base = workflow.assessment.input_fingerprint[:24]
        assessment_id = base
        suffix = 1
        while assessment_id in self.workflows and self.workflows[assessment_id] != workflow:
            suffix += 1
            assessment_id = f"{base}-{suffix}"
        self.workflows[assessment_id] = workflow
        return assessment_id

    def get(self, assessment_id: str) -> AgenticWorkflow:
        try:
            workflow = self.workflows[assessment_id]
        except KeyError:
            raise ToolExecutionError(f"Assessment not found: {assessment_id}") from None
        if getattr(workflow, "outdated_document_ids", ()):
            raise OutdatedAssessmentError(
                "Assessment is outdated because a document was removed. Run a new assessment.")
        return workflow


@dataclass
class ToolContext:
    session: ConversationSession
    assessments: AssessmentStore
    workflow_service: AgenticWorkflowService
    compliance_registry: ComplianceRegistry = DEFAULT_REGISTRY
    legal_service: Any = None


@dataclass(frozen=True)
class ToolSpec:
    definition: ToolDefinition
    input_model: type
    output_model: type
    handler: Callable[[Any, ToolContext], Any]


def _plain(value):
    if is_dataclass(value):
        return {key: _plain(item) for key, item in asdict(value).items()}
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_plain(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _schema(properties=None, required=()):
    return {"type": "object", "properties": properties or {},
            "required": list(required), "additionalProperties": False}


def _construct(model, arguments: Mapping[str, Any]):
    if not isinstance(arguments, Mapping):
        raise ToolValidationError("Tool arguments must be an object")
    allowed = {item.name for item in fields(model)}
    unknown = set(arguments) - allowed
    if unknown:
        raise ToolValidationError(f"Unknown tool arguments: {', '.join(sorted(unknown))}")
    try:
        return model(**dict(arguments))
    except TypeError as exc:
        raise ToolValidationError(str(exc)) from None


def _workflow(query: AssessmentQueryInput, context: ToolContext):
    assessment_id = query.assessment_id or context.session.current_assessment_id
    if not assessment_id:
        raise ToolExecutionError(
            "No assessment exists in this session; provide context/documents and run assess_compliance first")
    return assessment_id, context.assessments.get(assessment_id)


def _canonical(module_id: str, registry: ComplianceRegistry):
    # Historical EPFO assessments remain readable after disabling new assessments.
    if module_id.startswith("EPFO_"):
        return "EPFO." + module_id[5:]
    return registry.get(module_id).canonical_id


def _assess(value: AssessComplianceInput, context: ToolContext):
    domain = ComplianceDomain.parse(value.domain)
    requested = value.requested_compliances
    if requested is not None and not isinstance(requested, (list, tuple)):
        raise ToolValidationError("requested_compliances must be an array or null")
    request = OrchestrationRequest(
        company_context=context.session.company_context,
        module_contexts=context.session.module_contexts,
        documents=context.session.documents,
        requested_compliances=tuple(requested) if requested is not None else None,
        module_options=context.session.module_options,
        configuration=context.session.configuration,
        domain=domain,
    )
    workflow = context.workflow_service.assess(request)
    assessment_id = context.assessments.put(workflow)
    context.session.selected_domain = domain
    context.session.current_assessment_id = assessment_id
    context.session.requested_modules = tuple(
        _canonical(item.module_id, context.compliance_registry)
        for item in workflow.assessment.module_results)
    context.session.missing_input = tuple(
        missing for plan in workflow.assessment.execution_plan for missing in plan.missing_required_context)
    return AssessmentOutput(
        assessment_id, domain.value, workflow.assessment.overall_readiness,
        workflow.critic_result.verdict.value, workflow.approval_state.workflow_status.value,
        tuple({"canonical_id": _canonical(item.module_id, context.compliance_registry),
               "readiness": item.readiness} for item in workflow.assessment.module_results),
        tuple(
            {"canonical_id": _canonical(item.compliance, context.compliance_registry),
             "rule_id": item.rule_id, "message": item.message}
            for item in workflow.assessment.blocking_findings),
        context.session.missing_input)


def _check_esic_contribution(value: ESICContributionInput, context: ToolContext):
    """Build candidate ESIC context, then invoke only the deterministic workflow."""

    from copy import deepcopy
    from domains.esic.compliance.contribution.schema import ContributionContext

    module = context.compliance_registry.get("ESIC.CONTRIBUTION")
    existing = context.session.module_contexts.get(module.canonical_id)
    if existing is None:
        existing = context.session.module_contexts.get(module.compliance_id)
    documents = tuple(
        document for document in context.session.documents
        if getattr(document, "document_type", None) in module.accepted_evidence_types
    )
    if isinstance(existing, ContributionContext):
        esic_context = deepcopy(existing)
        esic_context.documents = list(documents)
    elif isinstance(existing, Mapping):
        esic_context = ContributionContext.from_mapping(existing, documents=documents)
    else:
        esic_context = ContributionContext.from_mapping({}, documents=documents)

    for field_name, supplied, rule_id in (
        ("employer_code", value.employer_id, "ESIC-CONT-XDOC-005"),
        ("contribution_month", value.contribution_period, "ESIC-CONT-XDOC-006"),
    ):
        if supplied is None:
            continue
        current = getattr(esic_context, field_name)
        if current and current != supplied:
            esic_context.validation_issues.append({
                "rule_id": rule_id,
                "status": "FAIL",
                "message": (
                    "Tool input conflicts with the supplied "
                    f"{field_name.replace('_', ' ')}."
                ),
            })
        else:
            setattr(esic_context, field_name, supplied)

    contexts = dict(context.session.module_contexts)
    contexts[module.canonical_id] = esic_context
    context.session.module_contexts = contexts
    return _assess(
        AssessComplianceInput(
            domain="ESIC", requested_compliances=(module.canonical_id,)),
        context,
    )


def _summary(value: AssessmentQueryInput, context: ToolContext):
    assessment_id, workflow = _workflow(value, context)
    return AssessmentSummaryOutput(
        assessment_id, workflow.assessment.overall_readiness,
        workflow.critic_result.verdict.value, workflow.approval_state.workflow_status.value,
        tuple({"canonical_id": _canonical(item.module_id, context.compliance_registry),
               "readiness": item.readiness} for item in workflow.assessment.module_results))


def _module_result(value: AssessmentQueryInput, context: ToolContext):
    if not value.module:
        raise ToolValidationError("module is required")
    assessment_id, workflow = _workflow(value, context)
    entry = context.compliance_registry.get(value.module)
    result = next((item for item in workflow.assessment.module_results
                   if item.module_id == entry.compliance_id), None)
    if result is None:
        raise ToolExecutionError(f"Compliance {entry.canonical_id} was not assessed")
    findings = result.compliance_result.findings if result.compliance_result else ()
    return ModuleResultOutput(
        assessment_id, entry.canonical_id, result.readiness,
        result.plan.applicability_status.value, tuple(_plain(item) for item in findings),
        _plain(result.execution_error))


def _findings(value: AssessmentQueryInput, context: ToolContext):
    assessment_id, workflow = _workflow(value, context)
    module_id = context.compliance_registry.get(value.module).compliance_id if value.module else None
    rows = []
    for result in workflow.assessment.module_results:
        if module_id and result.module_id != module_id:
            continue
        for finding in result.compliance_result.findings if result.compliance_result else ():
            rows.append({**_plain(finding), "canonical_id": _canonical(result.module_id, context.compliance_registry)})
    return CollectionOutput(assessment_id, tuple(rows), "findings", value.module)


def _missing(value: AssessmentQueryInput, context: ToolContext):
    assessment_id, workflow = _workflow(value, context)
    module_id = context.compliance_registry.get(value.module).compliance_id if value.module else None
    missing = []
    for plan in workflow.assessment.execution_plan:
        if not module_id or plan.module_id == module_id:
            missing.extend(plan.missing_required_context)
    for action in workflow.remediation_plan.actions:
        if not module_id or action.module == module_id:
            missing.extend(action.evidence_needed)
    return CollectionOutput(assessment_id, tuple({"requirement": item} for item in sorted(set(missing))),
                            "missing_evidence", value.module)


def _remediation(value: AssessmentQueryInput, context: ToolContext):
    assessment_id, workflow = _workflow(value, context)
    module_id = context.compliance_registry.get(value.module).compliance_id if value.module else None
    actions = [_plain(action) for action in workflow.remediation_plan.actions
               if not module_id or action.module == module_id]
    return CollectionOutput(assessment_id, tuple(actions), "remediation", value.module)


def _critic(value: AssessmentQueryInput, context: ToolContext):
    assessment_id, workflow = _workflow(value, context)
    return ObjectOutput(assessment_id, "critic_result", _plain(workflow.critic_result))


def _status(value: AssessmentQueryInput, context: ToolContext):
    assessment_id, workflow = _workflow(value, context)
    return ObjectOutput(assessment_id, "workflow_status", {
        "workflow_status": workflow.approval_state.workflow_status.value,
        "machine_readiness": workflow.assessment.overall_readiness,
        "human_decisions": [_plain(item) for item in workflow.approval_state.decisions]})


def _report(value: AssessmentQueryInput, context: ToolContext):
    assessment_id, workflow = _workflow(value, context)
    if workflow.report is None:
        workflow = context.workflow_service.generate_report(
            workflow, {"context_reference": "conversation-session"})
        context.assessments.workflows[assessment_id] = workflow
    return ObjectOutput(assessment_id, "report", _plain(workflow.report))


def _domains(value: EmptyInput, context: ToolContext):
    implemented = {domain.value for domain in ComplianceDomain if context.compliance_registry.for_domain(domain)}
    return CatalogOutput("domains", tuple(
        {"domain": item.value, "status": "IMPLEMENTED" if item.value in implemented else "FUTURE"}
        for item in ComplianceDomain))


def _compliances(value: DomainInput, context: ToolContext):
    domain = ComplianceDomain.parse(value.domain)
    entries = context.compliance_registry.for_domain(domain)
    return CatalogOutput("compliances", tuple(
        {"compliance_id": item.compliance_id, "canonical_id": item.canonical_id,
         "display_name": item.display_name, "aliases": list(item.aliases),
         "version": item.version, "supported_evidence_roles": list(item.supported_evidence_roles)}
        for item in entries), domain.value,
        "IMPLEMENTED" if entries else "NOT_YET_IMPLEMENTED")


def _legal(context: ToolContext):
    if context.legal_service is None:
        from legal_rag.service import get_default_legal_rag_service
        context.legal_service = get_default_legal_rag_service()
    return context.legal_service


def _selected_finding(value: LegalToolInput, context: ToolContext):
    query = AssessmentQueryInput(value.assessment_id, value.module)
    _, workflow = _workflow(query, context)
    module_id = context.compliance_registry.get(value.module).compliance_id if value.module else None
    candidates = []
    for result in workflow.assessment.module_results:
        if module_id and result.module_id != module_id:
            continue
        candidates.extend(result.compliance_result.findings if result.compliance_result else ())
    if value.finding_id:
        candidates = [item for item in candidates if item.finding_id == value.finding_id]
    if value.rule_id:
        candidates = [item for item in candidates if item.rule_id == value.rule_id]
    if not candidates:
        raise ToolExecutionError("No matching deterministic finding exists in the assessment")
    candidates.sort(key=lambda item: ({"FAIL": 0, "REVIEW": 1}.get(item.status, 2), item.finding_id))
    return candidates[0]


def _legal_output(explanation):
    retrieval = explanation.retrieval
    chunks = tuple({"chunk_id": item.chunk.chunk_id, "source_id": item.chunk.source_id,
                    "score": item.score, "signals": item.signals}
                   for item in (retrieval.chunks if retrieval else ()))
    return LegalToolOutput(explanation.status.value, explanation.explanation,
                           tuple(_plain(item) for item in explanation.citations), chunks,
                           explanation.deterministic_result_unchanged)


def _get_legal_basis(value: LegalToolInput, context: ToolContext):
    from legal_rag.models import RetrievalQuery
    service = _legal(context)
    if value.assessment_id or context.session.current_assessment_id:
        finding = _selected_finding(value, context)
        return _legal_output(service.explain_finding(
            finding, compliance_id=value.module or finding.compliance, top_k=value.top_k))
    if not value.question:
        raise ToolValidationError("question is required when no assessment exists")
    return _legal_output(service.explain(RetrievalQuery(
        value.question, compliance_id=value.module, rule_id=value.rule_id,
        source_ids=(value.source_id,) if value.source_id else (), top_k=value.top_k)))


def _search_legal(value: LegalToolInput, context: ToolContext):
    from legal_rag.models import RetrievalQuery
    if not value.question:
        raise ToolValidationError("question is required")
    result = _legal(context).search(RetrievalQuery(
        value.question, compliance_id=value.module, rule_id=value.rule_id,
        source_ids=(value.source_id,) if value.source_id else (), top_k=value.top_k))
    return LegalToolOutput(result.status.value, result.message,
                           tuple(_plain(item) for item in result.citations),
                           tuple({"chunk_id": item.chunk.chunk_id, "source_id": item.chunk.source_id,
                                  "score": item.score, "signals": item.signals}
                                 for item in result.chunks))


def _explain_finding(value: LegalToolInput, context: ToolContext):
    finding = _selected_finding(value, context)
    return _legal_output(_legal(context).explain_finding(
        finding, compliance_id=value.module or finding.compliance, top_k=value.top_k))


def _rule_source(value: LegalToolInput, context: ToolContext):
    if not value.rule_id:
        raise ToolValidationError("rule_id is required")
    result = _legal(context).get_rule_source(value.rule_id, compliance_id=value.module,
                                             top_k=value.top_k)
    explanation = _legal(context).explain(result.query)
    return _legal_output(explanation)


QUERY_PROPERTIES = {
    "assessment_id": {"type": "string", "description": "Optional assessment reference; defaults to session current."},
    "module": {"type": "string", "description": "Optional local or canonical compliance ID."},
}


def build_tool_registry() -> "ToolRegistry":
    query = _schema(QUERY_PROPERTIES)
    legal = _schema({
        "question": {"type": "string", "description": "General legal question."},
        "assessment_id": {"type": "string", "description": "Optional current assessment reference."},
        "module": {"type": "string", "description": "Local or canonical compliance ID."},
        "finding_id": {"type": "string", "description": "Exact deterministic finding ID."},
        "rule_id": {"type": "string", "description": "Exact deterministic rule ID."},
        "source_id": {"type": "string", "description": "Exact repository source ID."},
        "top_k": {"type": "integer", "minimum": 1, "maximum": 10},
    })
    specs = (
        ToolSpec(ToolDefinition("assess_compliance",
            "Run the deterministic orchestrator and Phase H workflow. This is the only tool that creates compliance state.",
            _schema({"domain": {"type": "string", "enum": [item.value for item in ComplianceDomain]},
                     "requested_compliances": {"type": "array", "items": {"type": "string"}}})),
                 AssessComplianceInput, AssessmentOutput, _assess),
        ToolSpec(
            ToolDefinition(
                "check_esic_contribution",
                "Assess ESIC monthly contribution evidence using the deterministic ESIC pipeline; never make an independent legal decision.",
                _schema({
                    "employer_id": {
                        "type": "string",
                        "description": "Optional employer code from evidence or session context.",
                    },
                    "contribution_period": {
                        "type": "string",
                        "pattern": r"^\d{4}-(0[1-9]|1[0-2])$",
                        "description": "Optional contribution month in YYYY-MM format.",
                    },
                }),
            ),
            ESICContributionInput,
            AssessmentOutput,
            _check_esic_contribution,
        ),
        ToolSpec(ToolDefinition("get_assessment_summary", "Get authoritative readiness and module summaries.", query), AssessmentQueryInput, AssessmentSummaryOutput, _summary),
        ToolSpec(ToolDefinition("get_module_result", "Get one assessed module's deterministic result and findings.", query), AssessmentQueryInput, ModuleResultOutput, _module_result),
        ToolSpec(ToolDefinition("get_findings", "Get preserved deterministic findings; optionally filter by module.", query), AssessmentQueryInput, CollectionOutput, _findings),
        ToolSpec(ToolDefinition("get_missing_evidence", "Get missing context/evidence derived from execution plans and remediation.", query), AssessmentQueryInput, CollectionOutput, _missing),
        ToolSpec(ToolDefinition("get_remediation", "Get authoritative Phase H remediation actions; optionally filter by module.", query), AssessmentQueryInput, CollectionOutput, _remediation),
        ToolSpec(ToolDefinition("get_critic_result", "Get the deterministic critic verdict and issues without changing them.", query), AssessmentQueryInput, ObjectOutput, _critic),
        ToolSpec(ToolDefinition("get_workflow_status", "Get machine readiness and human-review workflow state.", query), AssessmentQueryInput, ObjectOutput, _status),
        ToolSpec(ToolDefinition("get_report", "Generate or retrieve the structured Phase H report.", query), AssessmentQueryInput, ObjectOutput, _report),
        ToolSpec(ToolDefinition("list_supported_domains", "List known domains and whether they are implemented.", _schema()), EmptyInput, CatalogOutput, _domains),
        ToolSpec(ToolDefinition("list_supported_compliances", "List registered pipelines for a domain; future domains return none.",
                                _schema({"domain": {"type": "string", "enum": [item.value for item in ComplianceDomain]}})),
                 DomainInput, CatalogOutput, _compliances),
        ToolSpec(ToolDefinition("get_legal_basis", "Retrieve official repository passages supporting a current deterministic finding or a legal question.", legal),
                 LegalToolInput, LegalToolOutput, _get_legal_basis),
        ToolSpec(ToolDefinition("search_legal_sources", "Search the authoritative legal corpus without making a compliance decision.", legal),
                 LegalToolInput, LegalToolOutput, _search_legal),
        ToolSpec(ToolDefinition("explain_finding_with_sources", "Ground one existing deterministic finding in retrieved official passages.", legal),
                 LegalToolInput, LegalToolOutput, _explain_finding),
        ToolSpec(ToolDefinition("get_rule_source", "Resolve a deterministic rule ID to its registered official source passages.", legal),
                 LegalToolInput, LegalToolOutput, _rule_source),
    )
    return ToolRegistry(specs)


class ToolRegistry:
    def __init__(self, specs):
        specs = tuple(specs)
        self._specs = {item.definition.name: item for item in specs}
        if len(self._specs) != len(specs):
            raise ValueError("Duplicate tool name")

    @property
    def definitions(self):
        return tuple(item.definition for item in self._specs.values())

    def execute(self, name: str, arguments: Mapping[str, Any], context: ToolContext) -> ToolExecutionResult:
        spec = self._specs.get(name)
        if spec is None:
            return ToolExecutionResult(False, {}, f"Invalid tool call: {name}")
        try:
            value = _construct(spec.input_model, arguments)
            output = spec.handler(value, context)
            if not isinstance(output, spec.output_model):
                raise ToolExecutionError("Tool handler returned an invalid output model")
            data = _plain(output)
            if not isinstance(data, Mapping):
                raise ToolExecutionError("Tool handler returned an invalid output")
            return ToolExecutionResult(True, data)
        except (ToolValidationError, ToolExecutionError, UnknownComplianceError, ValueError, TypeError) as exc:
            return ToolExecutionResult(False, {}, f"{type(exc).__name__}: {exc}")
        except Exception as exc:
            return ToolExecutionResult(False, {}, f"ToolExecutionError: {type(exc).__name__}: {exc}")
