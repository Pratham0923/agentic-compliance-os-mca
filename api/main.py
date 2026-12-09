"""FastAPI composition root for the Phase K demo product."""

from __future__ import annotations

from pathlib import Path
from io import BytesIO
from hashlib import sha256
from uuid import uuid4

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.responses import JSONResponse

from api.models import ApprovalRequest, AssessmentRequest, ChatRequest, CompanyRequest, LegalSearchRequest
from api.product_service import ProductService, plain
from core.models import DocumentRecord
from llm.base import LLMConfigurationError
from services.conversation_tools import ToolExecutionError, OutdatedAssessmentError


ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
MAX_UPLOAD_BYTES = 20 * 1024 * 1024

app = FastAPI(title="Agentic Compliance OS", version="L.1",
              description="MCA, GST, and ESIC decision support over deterministic compliance services")
app.mount("/assets", StaticFiles(directory=FRONTEND), name="assets")
product = ProductService()


@app.exception_handler(RequestValidationError)
async def safe_epfo_validation(request, exc):
    body = exc.body
    if isinstance(body, dict) and str(body.get("domain", "")).strip().upper() == "EPFO":
        return JSONResponse(status_code=422, content={"detail": "Invalid EPFO request structure"})
    return await request_validation_exception_handler(request, exc)


def fail(exc: Exception, status: int = 400):
    if isinstance(exc, OutdatedAssessmentError):
        raise HTTPException(409, str(exc)) from exc
    raise HTTPException(status, str(exc)) from exc


def current(workspace_id: str, assessment_id: str | None = None):
    workspace = product.workspace(workspace_id)
    identifier = assessment_id or workspace.current_assessment_id
    if not identifier:
        raise ValueError("No assessment exists for this workspace")
    return identifier, product.workflow(identifier)


@app.get("/", include_in_schema=False)
def frontend():
    return FileResponse(FRONTEND / "index.html")


@app.get("/health")
def health():
    return {"status": "ok", "service": "agentic-compliance-os", "phase": "L",
            "deterministic_engine": "authoritative", "persistence": "LOCAL_SQLITE"}


@app.post("/company")
def save_company(payload: CompanyRequest):
    try:
        data = payload.model_dump(exclude={"workspace_id"})
        workspace = product.save_company(data, payload.workspace_id)
        return {"workspace_id": workspace.workspace_id, "company": workspace.company}
    except (KeyError, ValueError) as exc:
        fail(exc, 404 if isinstance(exc, KeyError) else 400)


@app.get("/company/{workspace_id}")
def get_company(workspace_id: str):
    try:
        workspace = product.workspace(workspace_id)
        return {"workspace_id": workspace_id, "company": workspace.company}
    except KeyError as exc:
        fail(exc, 404)


@app.post("/documents")
async def upload_document(workspace_id: str = Form(), document_type: str = Form(),
                          compliance_id: str | None = Form(default=None), file: UploadFile = File()):
    try:
        workspace = product.workspace(workspace_id)
        safe_name = Path(file.filename or "document.pdf").name
        if Path(safe_name).suffix.lower() != ".pdf":
            raise ValueError("Phase K accepts PDF uploads only")
        content = await file.read(MAX_UPLOAD_BYTES + 1)
        if len(content) > MAX_UPLOAD_BYTES:
            raise ValueError("Document exceeds the 20 MB upload limit")
        from pypdf import PdfReader
        try:
            pdf = PdfReader(BytesIO(content))
            if pdf.is_encrypted or not pdf.pages:
                raise ValueError("PDF must be unencrypted and contain at least one page")
        except Exception as exc:
            raise ValueError("Upload must contain a readable, unencrypted PDF") from exc
        document_id = uuid4().hex
        target = workspace.upload_dir / f"{document_id}-{safe_name}"
        record = DocumentRecord(document_id=document_id, document_type=document_type,
                                file_name=safe_name, file_path=str(target),
                                uploaded=True, metadata={"compliance_id": compliance_id,
                                                         "size_bytes": len(content),
                                                         "sha256": sha256(content).hexdigest()})
        with product.lock:
            target.write_bytes(content)
            workspace.documents.append(record)
            workspace.session.documents = tuple(workspace.documents)
            product.persist_workspace(workspace)
        return {"document": plain(record)}
    except (KeyError, ValueError) as exc:
        fail(exc, 404 if isinstance(exc, KeyError) else 400)


@app.get("/documents/{workspace_id}")
def list_documents(workspace_id: str):
    try:
        workspace = product.workspace(workspace_id)
        events = getattr(workspace.session, "document_audit_trail", ())
        return {"documents": plain(workspace.documents),
                "requires_reassessment": bool(not workspace.current_assessment_id and
                    any(event.details.get("outdated_assessment_ids") for event in events))}
    except KeyError as exc:
        fail(exc, 404)


@app.delete("/documents/{workspace_id}/{document_id}")
def remove_document(workspace_id: str, document_id: str):
    try:
        return product.remove_document(workspace_id, document_id)
    except (KeyError, ValueError) as exc:
        fail(exc, 404 if isinstance(exc, KeyError) else 400)
    except OSError as exc:
        fail(ValueError("Document could not be removed from storage. Please retry."), 500)


@app.get("/compliances")
def compliances(domain: str = "MCA"):
    try:
        entries = product.workflow_service.orchestrator.registry.for_domain(domain)
        return {"domain": domain.upper(), "implementation_status": "IMPLEMENTED" if entries else "NOT_YET_IMPLEMENTED",
                "compliances": [{"compliance_id": item.compliance_id, "canonical_id": item.canonical_id,
                                  "display_name": item.display_name, "version": item.version,
                                  "supported_evidence_roles": item.supported_evidence_roles}
                                 for item in entries]}
    except ValueError as exc:
        fail(exc)


def run_assessment(payload: AssessmentRequest):
    try:
        assessment_id, workflow = product.assess(payload)
        return product.workflow_view(assessment_id, workflow)
    except (KeyError, ValueError, TypeError) as exc:
        if payload.domain.strip().upper() == "EPFO":
            fail(ValueError("EPFO request rejected: check enabled status, selected modules and input structure"))
        fail(exc, 404 if isinstance(exc, KeyError) else 400)


@app.post("/assessment")
def assessment(payload: AssessmentRequest):
    return run_assessment(payload)


@app.get("/assessment/{assessment_id}")
def assessment_result(assessment_id: str):
    try:
        return product.workflow_view(assessment_id, product.workflow(assessment_id))
    except ToolExecutionError as exc:
        fail(exc, 404)


@app.post("/orchestration")
def orchestration(payload: AssessmentRequest):
    return run_assessment(payload)


@app.get("/findings/{assessment_id}")
def findings(assessment_id: str):
    try:
        workflow = product.workflow(assessment_id)
        rows = [plain(item) for result in workflow.assessment.module_results
                for item in (result.compliance_result.findings if result.compliance_result else ())]
        missing = sorted({value for plan in workflow.assessment.execution_plan
                          for value in plan.missing_required_context} |
                         {value for action in workflow.remediation_plan.actions
                          for value in action.evidence_needed})
        return {"assessment_id": assessment_id, "findings": rows,
                "blocking": plain(workflow.assessment.blocking_findings),
                "review": plain(workflow.assessment.review_findings),
                "missing_evidence": [{"requirement": value} for value in missing]}
    except ToolExecutionError as exc:
        fail(exc, 404)


@app.get("/critic/{assessment_id}")
def critic(assessment_id: str):
    try:
        return {"assessment_id": assessment_id, "critic": plain(product.workflow(assessment_id).critic_result)}
    except ToolExecutionError as exc:
        fail(exc, 404)


@app.get("/remediation/{assessment_id}")
def remediation(assessment_id: str):
    try:
        return {"assessment_id": assessment_id,
                "remediation": plain(product.workflow(assessment_id).remediation_plan)}
    except ToolExecutionError as exc:
        fail(exc, 404)


@app.get("/approval/{assessment_id}")
def approval_state(assessment_id: str):
    try:
        return {"assessment_id": assessment_id,
                "approval": plain(product.workflow(assessment_id).approval_state)}
    except ToolExecutionError as exc:
        fail(exc, 404)


@app.post("/approval/{assessment_id}")
def approve(assessment_id: str, payload: ApprovalRequest):
    try:
        workflow = product.record_human_action(assessment_id, **payload.model_dump())
        return {"assessment_id": assessment_id, "approval": plain(workflow.approval_state),
                "machine_readiness_unchanged": workflow.assessment.overall_readiness}
    except (ToolExecutionError, ValueError, TypeError) as exc:
        fail(exc, 404 if isinstance(exc, ToolExecutionError) else 400)


@app.get("/report/{assessment_id}")
def get_report(assessment_id: str):
    try:
        workflow = product.workflow(assessment_id)
        return {"assessment_id": assessment_id, "report": plain(workflow.report),
                "status": "AVAILABLE" if workflow.report else "NOT_GENERATED"}
    except ToolExecutionError as exc:
        fail(exc, 404)


@app.post("/report/{assessment_id}")
def generate_report(assessment_id: str):
    try:
        workflow = product.generate_report(assessment_id)
        return {"assessment_id": assessment_id, "report": plain(workflow.report), "status": "AVAILABLE"}
    except ToolExecutionError as exc:
        fail(exc, 404)


@app.get("/report/{assessment_id}/export/{file_format}")
def export_report(assessment_id: str, file_format: str):
    try:
        path = product.export_report(assessment_id, file_format)
        media_type = ("application/pdf" if path.suffix == ".pdf" else
                      "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        return FileResponse(path, media_type=media_type, filename=path.name)
    except ToolExecutionError as exc:
        fail(exc, 404)
    except ValueError as exc:
        fail(exc)


@app.post("/chat")
def chat(payload: ChatRequest):
    try:
        reply, audit = product.chat(payload.workspace_id, payload.message, payload.provider.lower())
        return {"reply": plain(reply), "audit": plain(audit[-12:]),
                "deterministic_engine": "authoritative"}
    except KeyError as exc:
        fail(exc, 404)
    except LLMConfigurationError as exc:
        fail(exc, 503)
    except ValueError as exc:
        fail(exc)


@app.post("/legal-search")
def legal_search(payload: LegalSearchRequest):
    try:
        result = product.legal_search(payload)
        return plain(result)
    except (ValueError, TypeError) as exc:
        fail(exc)
