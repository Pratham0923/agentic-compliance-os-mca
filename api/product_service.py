"""In-memory Phase K application service composed from Phases G--J."""

from __future__ import annotations

from dataclasses import asdict, is_dataclass, replace
from copy import copy, deepcopy
from functools import wraps
from threading import RLock
from datetime import datetime, timezone
from enum import Enum
import os
from pathlib import Path
from typing import Any, Mapping
from uuid import uuid4

from agents.conversational_agent import ConversationalAgent
from core.compliance_domains import ComplianceDomain
from core.conversation_models import ConversationSession
from core.models import DocumentRecord
from core.decision_support_models import WorkflowAuditEvent
from core.orchestration_models import OrchestrationRequest
from legal_rag.models import RetrievalQuery
from legal_rag.service import get_default_legal_rag_service
from llm.gemini_provider import GeminiProvider
from llm.mock_provider import DeterministicDemoProvider
from llm.ollama_provider import OllamaProvider
from services.agentic_workflow_service import AgenticWorkflowService
from domains.mca.registry import DEFAULT_REGISTRY as MCA_DEFAULT_REGISTRY
from domains.esic.compliance.contribution.schema import ContributionContext
from services.conversation_tools import AssessmentStore
from services.local_persistence import LocalPersistence
from services.platform_registry import DEFAULT_REGISTRY as PLATFORM_DEFAULT_REGISTRY, build_platform_registry
from services.orchestration_service import OrchestrationService
from services.report_export_service import export_report_docx, export_report_pdf


def plain(value: Any) -> Any:
    if is_dataclass(value):
        return {key: plain(item) for key, item in asdict(value).items()}
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, Mapping):
        return {str(key): plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [plain(item) for item in value]
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def synchronized(method):
    """Serialize evidence changes with assessment/chat use in the local service."""
    @wraps(method)
    def call(self, *args, **kwargs):
        with self.lock:
            return method(self, *args, **kwargs)
    return call


class Workspace:
    def __init__(self, company: Mapping[str, Any], persistence: LocalPersistence, *,
                 workspace_id: str | None = None, documents=(), current_assessment_id=None,
                 session: ConversationSession | None = None):
        self.workspace_id = workspace_id or uuid4().hex
        self.company = dict(company)
        self.documents: list[DocumentRecord] = list(documents)
        self.current_assessment_id: str | None = current_assessment_id
        self.session = session or ConversationSession(company_context=self.company)
        self.upload_dir = persistence.upload_root / self.workspace_id
        self.upload_dir.mkdir(parents=True, exist_ok=True)


class ProductService:
    """Demo product composition with durable trusted-local state."""

    def __init__(self, data_dir: str | Path | None = None, *, enable_epfo: bool | None = None):
        self.lock = RLock()
        root = Path(__file__).resolve().parents[1]
        configured = data_dir or os.getenv("COMPLIANCE_DATA_DIR") or root / ".local_data"
        self.persistence = LocalPersistence(configured)
        self.workflow_service = AgenticWorkflowService(OrchestrationService(
            build_platform_registry(enable_epfo=enable_epfo)))
        self.assessments = AssessmentStore()
        self.assessments.workflows.update(self.persistence.load_workflows())
        self.workspaces: dict[str, Workspace] = {}
        for row in self.persistence.load_workspaces():
            documents = [DocumentRecord(**item) for item in row["documents"]]
            workspace = Workspace(row["company"], self.persistence,
                                  workspace_id=row["workspace_id"], documents=documents,
                                  current_assessment_id=row["current_assessment_id"],
                                  session=row["session"])
            workspace.session.company_context = workspace.company
            workspace.session.documents = tuple(documents)
            self.workspaces[workspace.workspace_id] = workspace
        self.local_agent = ConversationalAgent(
            DeterministicDemoProvider(), workflow_service=self.workflow_service,
            assessments=self.assessments)
        self._gemini_agent: ConversationalAgent | None = None
        self._ollama_agent: ConversationalAgent | None = None

    @synchronized
    def save_company(self, data: Mapping[str, Any], workspace_id: str | None = None) -> Workspace:
        if workspace_id:
            workspace = self.workspace(workspace_id)
            workspace.company = dict(data)
            workspace.session.company_context = workspace.company
        else:
            workspace = Workspace(data, self.persistence)
            self.workspaces[workspace.workspace_id] = workspace
        self.persist_workspace(workspace)
        return workspace

    def persist_workspace(self, workspace: Workspace) -> None:
        self.persistence.save_workspace(workspace)

    def persist_workflow(self, assessment_id: str, workflow) -> None:
        self.assessments.workflows[assessment_id] = workflow
        self.persistence.save_workflow(assessment_id, workflow)

    def company_for_assessment(self, assessment_id: str) -> Mapping[str, Any]:
        workflow = self.workflow(assessment_id)
        snapshot = getattr(workflow, "company_summary", None)
        if snapshot is not None:
            return snapshot
        if workflow.report is not None:
            return workflow.report.company_summary
        workspace = next((item for item in self.workspaces.values()
                          if item.current_assessment_id == assessment_id), None)
        return workspace.company if workspace else {}

    @synchronized
    def generate_report(self, assessment_id: str):
        workflow = self.workflow(assessment_id)
        workflow = self.workflow_service.generate_report(
            workflow, self.company_for_assessment(assessment_id))
        self.persist_workflow(assessment_id, workflow)
        return workflow

    def workspace(self, workspace_id: str) -> Workspace:
        try:
            return self.workspaces[workspace_id]
        except KeyError:
            raise KeyError(f"Workspace not found: {workspace_id}") from None

    def workflow(self, assessment_id: str):
        return self.assessments.get(assessment_id)

    @synchronized
    def record_human_action(self, assessment_id: str, **decision):
        workflow = self.workflow_service.record_human_action(self.workflow(assessment_id), **decision)
        self.persist_workflow(assessment_id, workflow)
        return workflow

    @synchronized
    def remove_document(self, workspace_id: str, document_id: str) -> dict[str, Any]:
        workspace = self.workspace(workspace_id)
        document = next((item for item in workspace.documents
                         if item.document_id == document_id), None)
        if document is None:
            raise KeyError("Document not found in this workspace")

        # Only this workspace's managed upload may be removed from disk.
        path = Path(document.file_path).resolve() if document.file_path else None
        if path and (path.parent != workspace.upload_dir.resolve() or
                     not path.name.startswith(document_id + "-")):
            raise ValueError("Document storage is outside this workspace's managed uploads")

        changed = {}
        now = datetime.now(timezone.utc)
        details = {"workspace_id": workspace_id, "document_id": document_id,
                   "sha256": document.metadata.get("sha256"),
                   "requires_reassessment": True}
        for identifier, workflow in self.assessments.workflows.items():
            if not any(ref.document_id == document_id
                       for ref in workflow.assessment.evidence_references):
                continue
            events = workflow.audit_trail + (WorkflowAuditEvent(
                len(workflow.audit_trail) + 1, "DOCUMENT_REMOVED", now, "USER", details),)
            changed[identifier] = replace(
                workflow, outdated_document_ids=tuple(dict.fromkeys(
                    (*getattr(workflow, "outdated_document_ids", ()), document_id))),
                audit_trail=events,
                approval_state=replace(workflow.approval_state, audit_trail=events))

        candidate = copy(workspace)
        candidate.documents = [item for item in workspace.documents if item.document_id != document_id]
        candidate.session = deepcopy(workspace.session)
        candidate.session.documents = tuple(item for item in candidate.session.documents
                                           if getattr(item, "document_id", None) != document_id)
        # Native input contexts are not extraction outputs: the orchestrator deep-copies
        # them before processing. Remove embedded upload records without clearing
        # manually supplied values or evidence supported by retained documents.
        for context in candidate.session.module_contexts.values():
            documents = getattr(context, "documents", None)
            if isinstance(documents, (list, tuple)):
                context.documents = type(documents)(item for item in documents
                    if getattr(item, "document_id", None) != document_id)
            elif isinstance(getattr(documents, "rows", None), (list, tuple)):
                documents.rows = type(documents.rows)(item for item in documents.rows
                    if getattr(item, "document_id", None) != document_id)
        if candidate.current_assessment_id in changed:
            candidate.current_assessment_id = None
        if candidate.session.current_assessment_id in changed:
            candidate.session.current_assessment_id = None
        candidate.session.recent_tool_results = []
        candidate.session.missing_input = ()
        events = getattr(candidate.session, "document_audit_trail", ())
        candidate.session.document_audit_trail = events + (WorkflowAuditEvent(
            len(events) + 1, "DOCUMENT_REMOVED", now, "USER",
            {**details, "requires_reassessment": bool(changed),
             "outdated_assessment_ids": tuple(changed)}),)

        # Stage storage deletion so a database failure can restore the original file.
        staged = path.with_name(path.name + ".removed") if path and path.exists() else None
        if staged:
            path.replace(staged)
        try:
            self.persistence.save_document_removal(candidate, changed)
        except Exception:
            if staged:
                staged.replace(path)
            raise
        workspace.documents = candidate.documents
        workspace.session = candidate.session
        workspace.current_assessment_id = candidate.current_assessment_id
        self.assessments.workflows.update(changed)
        for agent in (self.local_agent, self._gemini_agent, self._ollama_agent):
            if agent:
                agent.clear_evidence_history(workspace.session)
        if staged:
            try:
                staged.unlink()
            except OSError:
                # The committed removal remains valid; the tombstone is never evidence.
                pass
        return {"removed_document_id": document_id, "documents": plain(workspace.documents),
                "outdated_assessment_ids": list(changed),
                "requires_reassessment": bool(changed)}

    @staticmethod
    def workflow_view(assessment_id: str, workflow) -> dict[str, Any]:
        assessment = workflow.assessment
        modules = []
        for execution in assessment.module_results:
            result = execution.compliance_result
            if execution.plan.applicability_status.value == "NOT_REQUIRED":
                outcome = "NOT_APPLICABLE"
            else:
                outcome = {"READY_FOR_FILING": "PASS", "NOT_READY_FOR_FILING": "FAIL",
                           "REVIEW_REQUIRED": "REVIEW"}.get(execution.readiness, "REVIEW")
            modules.append({
                "module_id": execution.module_id,
                "canonical_id": ("EPFO." + execution.module_id[5:] if execution.module_id.startswith("EPFO_")
                                 else PLATFORM_DEFAULT_REGISTRY.get(execution.module_id).canonical_id),
                "applicability": execution.plan.applicability_status.value,
                "readiness": execution.readiness,
                "outcome": outcome,
                "findings": plain(result.findings if result else ()),
                "rules": {
                    "evaluated": result.rules_evaluated if result else 0,
                    "passed": result.rules_passed if result else 0,
                    "failed": result.rules_failed if result else 0,
                    "review": result.rules_review if result else 0,
                    "not_applicable": result.rules_not_applicable if result else 0,
                },
                "execution_error": plain(execution.execution_error),
            })
        return {
            "assessment_id": assessment_id,
            "overall_readiness": assessment.overall_readiness,
            "workflow_status": workflow.approval_state.workflow_status.value,
            "critic_verdict": workflow.critic_result.verdict.value,
            "modules": modules,
            "blocking_findings": plain(assessment.blocking_findings),
            "review_findings": plain(assessment.review_findings),
            "cross_module_findings": plain(assessment.cross_module_findings),
            "evidence_references": plain(assessment.evidence_references),
            "input_fingerprint": assessment.input_fingerprint,
        }

    @synchronized
    def assess(self, payload) -> tuple[str, Any]:
        workspace = self.workspace(payload.workspace_id)
        domain = ComplianceDomain.parse(payload.domain)
        if payload.requested_compliances == []:
            raise ValueError(f"Select at least one {domain.value} module")
        if domain is ComplianceDomain.EPFO:
            from domains.epfo.product import build_request
            request = build_request(payload, workspace, self.workflow_service.orchestrator.registry)
        elif payload.use_demo_data:
            if domain is ComplianceDomain.ESIC:
                from domains.esic.sample_cases import build_sample_case

                request = OrchestrationRequest(
                    company_context=workspace.company,
                    module_contexts={
                        "ESIC.CONTRIBUTION": build_sample_case(payload.demo_case)
                    },
                    requested_compliances=(
                        payload.requested_compliances or ["ESIC.CONTRIBUTION"]
                    ),
                    documents=tuple(workspace.documents),
                    domain=domain,
                )
            else:
                from scripts.run_orchestration_demo import build_demo_request

                request = build_demo_request(workspace.upload_dir / "demo")
                requested_compliances = (
                    tuple(payload.requested_compliances)
                    if payload.requested_compliances
                    else tuple(
                        module.canonical_id
                        for module in PLATFORM_DEFAULT_REGISTRY.for_domain(domain)
                    )
                    if domain is ComplianceDomain.GST
                    else request.requested_compliances
                )
                request = replace(
                    request,
                    domain=domain,
                    company_context=workspace.company,
                    requested_compliances=requested_compliances,
                    module_contexts=(
                        {} if domain is ComplianceDomain.GST else request.module_contexts
                    ),
                    documents=tuple(request.documents) + tuple(workspace.documents),
                )
        else:
            contexts = {}
            if domain is ComplianceDomain.ESIC:
                esic_documents = [
                    document for document in workspace.documents
                    if document.document_type.startswith("ESIC_")
                ]
                for identifier, value in payload.module_contexts.items():
                    entry = PLATFORM_DEFAULT_REGISTRY.get(identifier)
                    if ComplianceDomain.parse(entry.domain) is not ComplianceDomain.ESIC:
                        raise ValueError(f"Compliance {identifier} does not belong to ESIC")
                    contexts[entry.compliance_id] = ContributionContext.from_mapping(
                        value, documents=esic_documents)
                if not contexts:
                    contexts["CONTRIBUTION"] = ContributionContext.from_mapping(
                        {}, documents=esic_documents)
            elif domain is ComplianceDomain.MCA:
                from domains.mca.workflows.case_input import CONTEXT_TYPES, convert

                for identifier, value in payload.module_contexts.items():
                    entry = MCA_DEFAULT_REGISTRY.get(identifier)
                    context_type = CONTEXT_TYPES.get(entry.compliance_id.lower())
                    if context_type is None:
                        raise ValueError(
                            f"No input schema is registered for {entry.canonical_id}")
                    contexts[entry.compliance_id] = convert(value, context_type)
            request = OrchestrationRequest(
                company_context=workspace.company, module_contexts=contexts,
                documents=tuple(workspace.documents),
                requested_compliances=payload.requested_compliances, domain=domain)
        request = replace(request, configuration={
            **request.configuration, "workspace_id": workspace.workspace_id})
        workflow = self.workflow_service.assess(request)
        assessment_id = self.assessments.put(workflow)
        workspace.current_assessment_id = assessment_id
        workspace.session.current_assessment_id = assessment_id
        workspace.session.selected_domain = domain
        workspace.session.company_context = request.company_context
        workspace.session.module_contexts = request.module_contexts
        workspace.session.documents = request.documents
        workspace.session.module_options = request.module_options
        workspace.session.configuration = request.configuration
        self.persist_workflow(assessment_id, workflow)
        self.persist_workspace(workspace)
        return assessment_id, workflow

    @synchronized
    def chat(self, workspace_id: str, message: str, provider: str = "ollama"):
        workspace = self.workspace(workspace_id)
        if provider == "ollama":
            if self._ollama_agent is None:
                self._ollama_agent = ConversationalAgent(
                    OllamaProvider(), workflow_service=self.workflow_service,
                    assessments=self.assessments,
                    legal_service=get_default_legal_rag_service())
            agent = self._ollama_agent
        elif provider == "local":
            agent = self.local_agent
        elif provider == "gemini":
            if self._gemini_agent is None:
                self._gemini_agent = ConversationalAgent(
                    GeminiProvider(), workflow_service=self.workflow_service,
                    assessments=self.assessments,
                    legal_service=get_default_legal_rag_service())
            agent = self._gemini_agent
        else:
            raise ValueError("provider must be 'ollama', 'local', or 'gemini'")
        reply = agent.chat(message, workspace.session)
        identifier = workspace.session.current_assessment_id
        if identifier:
            workspace.current_assessment_id = identifier
            self.persist_workflow(identifier, self.workflow(identifier))
        self.persist_workspace(workspace)
        return reply, agent.audit_trail(workspace.session)

    def legal_search(self, payload):
        return get_default_legal_rag_service().explain(RetrievalQuery(
            payload.question, compliance_id=payload.module, rule_id=payload.rule_id,
            source_ids=tuple(payload.source_ids), top_k=payload.top_k))

    @synchronized
    def export_report(self, assessment_id: str, file_format: str) -> Path:
        workflow = self.workflow(assessment_id)
        if workflow.report is None:
            workflow = self.generate_report(assessment_id)
        report = workflow.report
        extension = file_format.lower()
        if extension not in {"pdf", "docx"}:
            raise ValueError("Report format must be PDF or DOCX")
        from services.report_export_service import report_domain
        path = self.persistence.export_path(assessment_id, report.report_id, extension,
                                            domain=report_domain(report))
        if extension == "pdf":
            export_report_pdf(report, path)
            self.persistence.save_report(assessment_id, report, pdf_path=path)
        else:
            export_report_docx(report, path)
            self.persistence.save_report(assessment_id, report, docx_path=path)
        return path
