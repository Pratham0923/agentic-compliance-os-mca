# Phase K: API and frontend product integration

Phase K exposes the completed deterministic MCA platform as a demo-ready product. It does not add, copy, or change legal rules. The deterministic module results, consolidated readiness, critic verdict, remediation plan, human workflow, and source-grounded legal retrieval remain authoritative.

## Run locally

Install `requirements.txt` and `requirements-dev.txt`, then run:

```text
uvicorn api.main:app --reload
```

Open `http://127.0.0.1:8000`. The application uses a transient in-memory workspace and local temporary upload files. The default chat option is the deterministic offline Phase I provider. Gemini remains optional; selecting it requires `GEMINI_API_KEY`, optional `GEMINI_MODEL`, and the optional `google-genai` package. Credentials are never returned or rendered.

## API surface

| Area | Endpoints | Existing authority used |
|---|---|---|
| Health | `GET /health` | Product boundary |
| Company | `POST /company`, `GET /company/{workspace_id}` | Workspace context |
| Documents | `POST /documents`, `GET /documents/{workspace_id}` | Existing `DocumentRecord` and orchestrator evidence routing |
| Compliances | `GET /compliances?domain=MCA` | Domain-aware compliance registry |
| Assessment | `POST /assessment`, `GET /assessment/{assessment_id}` | Phase G orchestrator and Phase H workflow |
| Orchestration | `POST /orchestration` | Alias for the same composed assessment service |
| Findings | `GET /findings/{assessment_id}` | Preserved module findings and evidence gaps |
| Critic | `GET /critic/{assessment_id}` | Phase H critic result |
| Remediation | `GET /remediation/{assessment_id}` | Phase H remediation plan |
| Approval | `GET/POST /approval/{assessment_id}` | Audited human-review service |
| Report | `GET/POST /report/{assessment_id}` | Phase H structured report agent |
| Chat | `POST /chat` | Phase I controlled tool registry, including Phase J tools |
| Legal search | `POST /legal-search` | Phase J authoritative corpus and grounded explanation |

HTTP input models are separate from legal schemas. A normal assessment can submit typed `module_contexts`; the demonstration path selects `use_demo_data` to exercise all six pipelines with existing synthetic fixtures. Uploaded PDFs are capped at 20 MB and filenames are reduced to their basename.

## Frontend screens and flow

The responsive single-page frontend includes Dashboard, Company Profile, Document Upload, Compliance Assessment, Compliance Detail, Findings and Evidence Gaps, Remediation, Human Review, Legal Sources, Chat Assistant, and Report views.

The intended flow is:

```text
Company profile -> PDF evidence -> deterministic MCA assessment
 -> readiness and module outcomes -> findings/evidence gaps
 -> remediation -> critic -> human decision -> structured report
                         -> tool-calling chat -> cited legal retrieval
```

Readiness is displayed as `READY_FOR_FILING`, `NOT_READY_FOR_FILING`, or `REVIEW_REQUIRED`. Module outcome labels are the presentation mapping `PASS`, `FAIL`, `REVIEW`, and `NOT_APPLICABLE`; the response retains the underlying readiness alongside that mapping. Empty, loading, success, and error states are visible and status meaning is conveyed with text as well as color.

## Safety boundaries

- API routes and browser code contain no MCA tests, thresholds, or legal decisions.
- The chat endpoint delegates to `ConversationalAgent` and its controlled tool registry. It cannot manufacture assessment state.
- Legal search delegates to `LegalRAGService`; citations come from retrieved repository source metadata. No source returns the existing insufficient-source status.
- Human actions are validated by `HumanApprovalService` and cannot alter machine readiness.
- The API does not print or return Gemini credentials, uploaded document content, or unnecessary PII in chat audit events.
- EPFO, ESIC, and GST remain visible only through the existing domain model as unimplemented extension points.

## Demo and deferred production concerns

Run `python scripts/run_api_frontend_smoke.py` for an in-process end-to-end path, or use the dashboard's **Run demo assessment** action. The demo uses synthetic repository fixtures.

Persistence, authentication/authorization, malware scanning, distributed file storage, rate limiting, production audit storage, deployment configuration, and PDF/DOCX report export are deliberately deferred beyond Phase K. The process-local store is suitable for tests and demonstrations only; restarting the API discards workspaces and assessments.
