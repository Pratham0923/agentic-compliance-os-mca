# Agentic Compliance OS — repository verification

Verified on **20 October 2026**, using the current checkout and isolated synthetic data.

## 1. Executive verdict: PARTIAL

The repository contains substantial working MCA, EPFO and ESIC implementations, a running FastAPI application, a real browser dashboard, local persistence, deterministic assessment, remediation, human decisions and PDF/DOCX exports. It is **not yet a complete unified four-domain product**.

**GST fails the unified workflow requirement.** Its standalone algorithms have tests, but the public API discards GST module contexts. Supplying the registry's typed registration context directly to the shared orchestrator also produces an execution error. The dashboard therefore displays GST review results without executing GST rules.

The original full suite passed **1,240 tests**, despite several important defects reproduced independently. Safe fixes were made for empty-scope approval, historical report identity, assessment collisions between workspaces, chat persistence, stale reports/audit continuity, review retries, PDF validation, export content/domain labeling, date validation, a hard-coded GST tax adjustment, and empty GST audits. The final full suite passed **1,256 tests**, with **one skipped live Gemini test**, **zero failures/errors**, and two dependency deprecation warnings.

- **Academic demonstration readiness: PARTIAL.** MCA, ESIC contribution and EPFO structured-evidence workflows can be demonstrated with their stated limitations. All four selectors can be shown, but GST cannot honestly be presented as an end-to-end integrated assessment.
- **Production readiness: FAIL.** Authentication/authorization, enforced tenancy, robust entity/period binding, tamper-resistant audit storage, migrations, operational hardening and independently current legal validation are absent or incomplete.
- **Current statutory accuracy: NOT VERIFIED.** This exercise verified software against encoded rules and supplied synthetic facts. No current official statutory sources were independently checked; passing tests is not legal certification.

## 2. Repository and environment

| Item | Observed state |
|---|---|
| Repository | `C:\Users\prath\PycharmProjects\PythonProject4\agentic-compliance-os-mca` |
| Branch | `feature/epfo-integration` |
| Starting commit | `1bdbb23272de899c1ce0706624bdb1f6b9e01d71` |
| Starting working tree | Clean: `git status --short` returned no entries |
| Instructions | No applicable `AGENTS.md` found in repository or checked ancestor directories; README and domain/product instructions inspected |
| Runtime | Python 3.14.0; existing parent `.venv\Scripts\python.exe`; pip 26.2.1; Node 24.20.0 |
| Installed packages | pytest 9.1.1, httpx 0.28.1, pydantic 2.13.5, FastAPI 0.141.1, uvicorn 0.53.0, pypdf 6.16.0, PyMuPDF 1.28.2, reportlab 4.5.1, python-docx 1.2.0 |
| Manifests | `requirements.txt`, `requirements-dev.txt`, optional `requirements-gemini.txt` |
| Lockfiles / CI / build config | No tracked dependency lockfile, `.github` workflow, `pyproject.toml`, frontend package manifest, configured lint/type-check task or separate frontend build found |
| Browser | Installed Chrome, driven headlessly through its DevTools protocol; installed `websockets` used for the probe |
| Verification storage | `.tmp/verification/`, separate test/smoke/server directories; existing `.local_data` was not selected |

No dependencies were upgraded or installed. No existing changes were reset, stashed or overwritten. No commit, push, deployment, live government action, payment or message was performed.

The temporary uvicorn server and dedicated headless Chrome instance were stopped after verification. Synthetic artifacts remain under `.tmp/verification/`; the reproducible startup commands below can launch a fresh local demonstration.

The baseline is recorded in [baseline.log](verification/baseline.log) and [baseline.xml](verification/baseline.xml). Final evidence is in [final.log](verification/final.log), [final.xml](verification/final.xml), and the machine-readable [verification evidence](verification/verification_evidence.json). Logs and XML describe this local environment, not a reproducible dependency lock.

## 3. Architecture and actual execution

| Area | Actual responsibility and status |
|---|---|
| `api/main.py` | FastAPI composition root; company, PDF upload, catalog, assessment/orchestration, findings, critic, remediation, approval, report/export, chat and legal-search endpoints |
| `api/product_service.py` | Workspace/session management, domain input construction, workflow execution, persistence and exports |
| `frontend/index.html`, `app.js`, `styles.css` | Active vanilla JavaScript dashboard, mounted by FastAPI at `/` and `/assets`; same-origin API calls |
| `frontend/streamlit_app.py`, `frontend/pages/` | Empty legacy files, not the running frontend; Streamlit is not installed |
| `services/orchestration_service.py` | Domain registry selection, applicability planning, evidence routing, execution isolation, fingerprints and consolidated readiness |
| `services/platform_registry.py`, `compliance_registry.py` | Combines MCA/GST/ESIC plus opt-in EPFO; rejects unsupported/cross-domain requested module IDs |
| `services/agentic_workflow_service.py`, `agents/critic_agent.py`, `remediation_agent.py`, `report_agent.py` | Assessment → critic → remediation → human review → structured reporting |
| `services/human_approval_service.py` | Records review actions; approval requires machine READY and critic VERIFIED; human action does not rewrite machine findings |
| `domains/mca/` | Six typed module schemas, native evidence intake/extraction, validators, applicability, deadlines, legal manifests and workflows |
| `domains/epfo/` | Five structured-evidence modules; native result adapter, privacy filtering, provenance/reconciliation gates, sample cases and tests |
| `domains/esic/` | Monthly contribution module, arithmetic/timing/cross-document validators and real PDF evidence workflow |
| `domains/gst/` | Five registered scopes, schemas, standalone intake/reconciliation pipelines and tests; shared execution adapter is incomplete |
| `document_ai/` | PDF parsing, classification, fields, provenance, evaluation and bounded process-local extraction cache; OCR interface exists but default OCR provider is unavailable |
| `legal_rag/` | Local source corpus, retrieval/ranking, citations and benchmarks; retrieval success is not proof of current law |
| `llm/`, `agents/conversational_agent.py`, `services/conversation_tools.py` | Controlled conversation/tool execution; deterministic local demo provider and optional Gemini |
| `services/local_persistence.py` | SQLite tables `metadata`, `workspaces`, `assessments`, `reports`; JSON snapshots plus Python pickle blobs, local upload/export directories |
| `services/report_export_service.py` | PDF/DOCX rendering of existing structured results |
| `core/`, `contracts/`, `tests/`, `scripts/` | Shared models/readiness, JSON contracts, pytest suites and local demonstration/check scripts |

The live path is: dashboard `runAssessment()` → `POST /assessment` → `ProductService.assess()` → domain context conversion → `AgenticWorkflowService.assess()` → shared orchestrator → domain applicability and native pipeline → consolidated result → critic/remediation/review state → `AssessmentStore` and SQLite → JSON response → dashboard supporting endpoint requests. Approval records a human decision; report generation snapshots the result, and export renders it without reassessment.

For ESIC uploads, `POST /documents` saves a `DocumentRecord`; the ESIC registry selects `run_document_contribution_pipeline`, which performs intake, independent extraction, mapping and deterministic validation. EPFO deliberately accepts structured evidence and does **not** extract uploaded PDFs.

**GST disconnect:** the non-demo API branch creates typed contexts for ESIC and MCA, and a separate EPFO builder handles EPFO. There is no GST context construction. GST demo mode also explicitly uses `{}` contexts. Its registration applicability expects `GSTRegistrationContext`, while the registered pipeline expects `RegistrationIntakePayload`. Native GST result objects also lack the shared `ComplianceResult.readiness` contract. A context-parser-only patch would therefore be insufficient.

Additional structure findings:

- Root README, `docs/architecture.md`, `domains/README.md` and GST README incorrectly describe implemented domains as placeholders. The README's historic 1,007-test count is not current evidence.
- Several old agents/services are empty files: e.g. `agents/applicability_agent.py`, `audit_log_agent.py`, `compliance_checking_agent.py`, and `services/compliance_engine.py`, `rule_loader.py`, `report_builder.py`. Active implementations live elsewhere; their filenames do not establish working functionality.
- GST's `gstr1_3b_pipeline.py` and `gstr2b_pipeline.py` are compatibility re-exports, not independent implementations.
- No active-path broken import prevented startup or the full suite. This does not establish every optional runtime path: no static type/import checker is configured.
- MCA demo construction imports fixtures from `tests/`; packaging a demo without those files will break it.

## 4. Domain verification matrix

Counts below classify baseline tests by filename; shared tests also exercise domains.

| Domain | Implemented scope | Backend / frontend result | Tests | End-to-end verdict and limits |
|---|---|---|---:|---|
| MCA | AOC-4, MGT-7/MGT-7A, ADT-1, AGM, MOA, AOA | Six modules exposed; actual native execution, findings, review and exports | 805 named MCA cases, plus shared coverage | **PARTIAL overall; representative MGT-7 workflow PASS.** CIN mismatch blocked; correction reached READY, approval and both exports succeeded. Combined demo remains NOT_READY: intentional MGT-7 mismatch, unresolved ADT-1 applicability and MOA review. API supports richer contexts than UI forms. |
| EPFO | Registration, Form 5A, UAN, ECR, contribution | All five available only when flag enabled; structured JSON UI and API work | 96; separately rerun with flag enabled | **PASS for supported structured-review workflow.** Invalid wage blocks; correction returns REVIEW. Legal-scope gate deliberately prevents READY. No live verification, PDF/OCR extraction, filing or payment. |
| GST | Registration, GSTR-1, GSTR-3B, 2B reconciliation, 1/3B reconciliation | Catalog/UI present; API runs zero native GST rules; direct shared execution contract mismatch | 114 standalone/planning cases, plus new guards | **FAIL for unified workflow.** Standalone calculations and synthetic reconciliations run; integrated assessment/remediation/approval cannot be demonstrated as substantive GST execution. |
| ESIC | Monthly contribution only | Structured and PDF workflows execute, demo scenarios and downloads work | 20 named cases, plus API/shared coverage | **PASS for representative supported contribution workflow; PARTIAL domain coverage.** Correct arithmetic/payment succeeds; contribution/payment mismatches block. Registration, insured-person onboarding and statutory establishment coverage are not implemented. |

EPFO applicability means “structured assessment requested,” not an independent coverage determination. ESIC applicability checks supplied employer/period/evidence sufficiency, not full statutory coverage; its `NOT_APPLICABLE` enum is not a demonstrated coverage exclusion path. MCA tests include real non-applicable branches such as OPC AGM handling. GST non-applicability is tested within standalone modules, not the integrated API.

## 5. Environment, startup and persistence

The documented application command is `python -m uvicorn api.main:app --reload`. Verification used the same entry point without reload, bound to `127.0.0.1:8765`, with a dedicated data directory. FastAPI serves the frontend; no npm install, second server or frontend build is needed.

- `/health`, `/`, assets, OpenAPI-backed routes and real browser API connectivity worked.
- API calls are same-origin. No CORS middleware was found; an unrelated-origin preflight did not receive an allow-origin header. Separate-origin hosting is not configured.
- No environment variable is needed for the deterministic local path. `COMPLIANCE_DATA_DIR` selects storage. `ACOS_ENABLE_EPFO` defaults off and accepts `1`, `true`, `yes`; restart is required.
- `.env` contains configured values, but application code does not load dotenv. Only names/presence were inspected, never secret values. Verification processes explicitly cleared Gemini/Google credentials.
- Gemini without process credentials returned HTTP 503. Live Gemini was **NOT VERIFIED**, intentionally not invoked.
- The default OCR provider is `UnavailableOCRProvider`; scanned-document OCR with a real provider is **NOT VERIFIED**. OCR test doubles are not live OCR evidence.
- SQLite initializes automatically using `CREATE TABLE IF NOT EXISTS`, schema metadata version `1`. No migration framework or upgrade/rollback migration sequence exists.
- The actual uvicorn process was stopped and restarted against the same synthetic database. MCA/GST/ESIC/EPFO saved assessments retained their fingerprints and readiness; report company snapshots and PDF exports remained accessible. SQLite `PRAGMA integrity_check` returned `ok`.
- Restarting with EPFO disabled removed its catalog entries and rejected new EPFO assessment with HTTP 400, while old EPFO assessment/report reads and exports still worked.
- **NOT VERIFIED:** crash recovery, concurrent multi-process writes, backup restoration, incompatible pickle/schema upgrades or production storage.

## 6. Exact checks and results

Commands were run from the repository root with isolated `COMPLIANCE_DATA_DIR`, `ACOS_ENABLE_EPFO=false` unless specified, and empty `GEMINI_API_KEY`/`GOOGLE_API_KEY`.

| Command/check | Exit | Result |
|---|---:|---|
| `python -m pytest -q -ra --junitxml=.tmp/verification/baseline.xml` | 0 | **1,240 passed, 1 skipped, 0 failed, 0 errors**, 55.54 s |
| `python -m pytest tests/test_project_verification_regressions.py -q --junitxml=.tmp/verification/regression-baseline.xml` before fixes | 1 | **11 failed, 1 passed**: independently reproduced defects |
| `python -m pytest tests/test_project_verification_regressions.py -k standalone -q` before GST guards | 1 | **4 failed, 12 deselected** |
| `python -m pytest tests/test_project_verification_regressions.py tests/test_gst_gstr1.py tests/test_phase_l_product_completion.py tests/test_decision_support_phase_h.py -q --junitxml=.tmp/verification/affected.xml` | 1 | **49 passed, 1 failed**: changed disclaimer broke an existing wording contract; wording compatibility restored |
| `python -m pytest -q -ra --junitxml=.tmp/verification/full-after.xml` before the four additional GST guard cases | 0 | **1,252 passed, 1 skipped**, 51.57 s |
| `python -m pytest tests/test_project_verification_regressions.py tests/test_gst_registration.py tests/test_gst_integration.py tests/test_gst_gstr1.py tests/test_phase_l_product_completion.py tests/test_decision_support_phase_h.py -q --junitxml=.tmp/verification/affected-final.xml` | 0 | **67 passed** |
| `python -m pytest -q -ra --junitxml=.tmp/verification/final.xml` | 0 | **1,256 passed, 1 skipped, 0 failed, 0 errors**, 51.36 s |
| With `ACOS_ENABLE_EPFO=true`: `python -m pytest tests/test_epfo_integration.py domains/epfo/tests -q --junitxml=.tmp/verification/epfo-enabled.xml` | 0 | **96 passed**, 1.25 s |
| `python scripts/verify_project_workflows.py --output .tmp/verification/live-baseline.json` | 0 | Completed live baseline observations; exit 0 means probe completed, **not** all observations passed |
| `python scripts/verify_project_workflows.py --output .tmp/verification/live-after.json` | 0 | Completed post-fix HTTP observations |
| `python -m compileall -q agents api core domains document_ai frontend legal_rag llm services scripts tests` | 0 | Python syntax compilation passed |
| `node --check frontend/app.js` | 0 | JavaScript syntax passed |
| `python -m pip check` | 0 | No broken installed requirements |
| `git diff --check` | 0 | No whitespace errors; Git emitted LF/CRLF conversion notices |

Each of these existing scripts also exited **0**, using separate synthetic storage:

```text
python scripts/run_compliance_demo.py --all
python scripts/run_orchestration_demo.py
python scripts/run_agentic_demo.py
python scripts/run_conversational_demo.py
python scripts/run_legal_rag_demo.py
python scripts/run_final_product_demo.py
python scripts/run_report_export_smoke.py
python scripts/run_persistence_smoke.py
python scripts/run_api_frontend_smoke.py
```

The final product smoke reported 161 findings, 16 remediation actions, a closed blocker-review state, and successful PDF/DOCX exports. Legal RAG's local 20-question benchmark reported 88.9% top-1 source hit and 100% top-k/citation/no-answer metrics; these are fixture benchmark outputs, **not** independent legal validation.

The single skip is `tests/test_gemini_phase_i_integration.py`: no process API key. Both full runs emitted the same two warnings: Starlette's httpx TestClient deprecation and the anyio `BlockingPortal` alias deprecation. A standalone PDF probe additionally warned that the `fitz` import alias is deprecated. No dependency upgrade was attempted.

**Frontend unit tests, a packaged browser E2E suite, lint and static type checking: NOT VERIFIED / not configured.** Their absence is not a PASS. Browser verification was performed separately using installed Chrome.

### Test quality

The suite has substantial behavioral coverage: native PDF intake/extraction, contradictory evidence, unknown facts, financial reconciliation, deadlines, legal-regime boundaries, privacy masking and API/persistence behavior. It is not merely an import suite.

However, some “end-to-end” tests use a synthetic registry returning preset readiness; GST extraction tests often supply already-parsed tables or document names without real files; OCR uses a `MockOCR`; original export tests checked signatures/size rather than report contents; original frontend tests checked HTML labels. The missing GST adapter and eleven reproduced regressions passed unnoticed in the original full suite.

Sixteen focused regression cases were added, including parameterized scope and missing-evidence/period cases. One existing GST expected tax total was corrected from 8,740,000 to **8,640,000**, matching its input arithmetic: 5,200,000 IGST + 1,720,000 CGST + 1,720,000 SGST. The implementation had added 100,000 for one specific HSN amount. This was an arithmetic correction, not a compliance-rule relaxation or weakened assertion.

## 7. Workflow evidence

### MCA

A synthetic company and PDFs were used through the public API. The combined demo produced real findings, remediation, blocker acknowledgment, legal retrieval and exports. A separate MGT-7 reassessment supplied a declared CIN conflicting with its synthetic document: **NOT_READY_FOR_FILING**. Correcting the declaration to the document value produced **READY_FOR_FILING**. `APPROVE_REPORT` returned 200; regenerated PDF and DOCX contained the synthetic company and approval action. Audit events retained both report generation and the later human action.

ADT-1 in the combined fixture remained unresolved; it was not counted as successful execution. Its native tests passed. No live MCA filing or external signatory/portal verification was attempted.

### EPFO

Enabled catalog showed registration, Form 5A, UAN, ECR and contribution. The bundled structured example returned **REVIEW_REQUIRED** with the legal-scope limitation. An invalid ECR wage returned **NOT_READY_FOR_FILING**; correcting it returned **REVIEW_REQUIRED**, with remediation/report routes available. Repeated execution preserved substantive readiness. Approval of a review result was rejected. Disabling EPFO after restart preserved historical reads and exports.

Structured provenance assertions remain user-supplied; no PDF or live portal evidence was inferred.

### ESIC

Structured contribution mismatch and payment/challan mismatch cases returned **NOT_READY_FOR_FILING**; the consistent case returned **READY_FOR_FILING** and accepted approval. Four newly generated text PDFs—employee register, monthly contribution, challan and payment proof—were uploaded through HTTP. Document-only assessment evaluated **31 findings** and returned READY. Adding supplied structured rows produced **REVIEW_REQUIRED** when those rows differed from extracted records; changing the supplied month produced additional conflict findings.

This verifies the synthetic document path, not extraction reliability for arbitrary payroll formats or scans. Reports were exported and audit events inspected.

### GST

All five modules were listed in the UI. Both demo and supplied-context API requests returned review outcomes with **zero GST rules evaluated**. Two different supplied registration contexts produced the same fingerprint because both were discarded. Direct shared orchestration with a `GSTRegistrationContext` produced:

```text
AttributeError: 'GSTRegistrationContext' object has no attribute 'gstin'
```

Standalone GST synthetic reconciliation tests ran successfully. Its audit previously returned COMPLIANT for absent evidence and missing/malformed periods; new guards return REVIEW_REQUIRED instead. **The full entity → evidence → integrated GST assessment → remediation → approval workflow remains BLOCKED by the adapter defect.**

### Browser and isolation

Chrome exercised all 11 navigation sections, four domain catalogs, assessment handlers, supporting views and PDF download requests. Invalid EPFO JSON displayed an error. No JavaScript exceptions or failed network events were captured in the exercised flow. Domain switching initially retained the previous domain's assessment and report link; the fix cleared both, verified in a fresh browser load. The asset version was incremented to prevent stale cached JavaScript.

The first sandboxed headless-browser launch did not expose its connection; the permitted launch outside the sandbox succeeded. Browser checks were desktop/headless checks, not a full accessibility, mobile or cross-browser audit. Company/date validation, upload rejection and approval gates were checked through the real HTTP API; not every form permutation was exercised visually.

Separate workspace document lists remained separate. Identical-profile workspaces initially shared an assessment ID; workspace identity is now included in API assessment fingerprints, and a regression verifies separation. Cross-domain requested module selection is rejected. These checks **do not establish tenant authorization or complete semantic evidence isolation**: workspace evidence pools, module contexts and company/period declarations still lack comprehensive binding.

### Negative and boundary coverage

Live probes covered empty input, empty scope, unknown obligations, wrong-domain module selection, malformed company/payment dates, repeated uploads, contradictory periods, absent provider configuration and repeated execution. Existing passing tests cover MCA duplicate/contradictory documents and calendar-month boundaries, EPFO invalid/non-finite amounts and duplicate UANs, and ESIC February month-end deadlines and refusal to use an unconfigured historical rule set. For example, `tests/test_esic_contribution.py` checks the encoded pre-2019-07 rule gap; this is an implementation test, not independent validation of the legal cutoff.

There is no established platform-wide policy for evidence expiry. **Expired-evidence behavior across every domain is NOT VERIFIED.** Current rule availability/effective-date enforcement across all GST obligations is also NOT VERIFIED. A successful named boundary test must not be generalized to all obligations or dates.

## 8. Findings and fixes

Severity reflects the intended unified compliance scope, not a claim of production deployment.

| ID / severity | Evidence and reproduction | Disposition |
|---|---|---|
| V01 **Critical** | Send `requested_compliances: []` to MCA/GST/ESIC assessment. Baseline returned READY with zero modules and accepted `APPROVE_REPORT`. `services/orchestration_service.py:227`, `api/product_service.py:174`. | **FIXED:** empty scope rejected at API composition and shared orchestration boundaries. All four domain regressions pass. |
| V02 **High** | GST API ignores context; typed shared registration execution fails. `api/product_service.py:174`, `domains/gst/registry.py`, `registration_pipeline.py`, `services/orchestration_service.py`. | **OPEN / integration blocker.** Implement domain input builders and native-result adapters for all five modules; normalize severity/readiness, required evidence and period handling; add real shared/API tests before claiming completion. |
| V03 **High** | Standalone GST audit with valid GSTIN, absent evidence and `raw_period=None`, malformed or `132026` returned COMPLIANT with fabricated `000000`/2026 period. | **FIXED for reproduced audit cases:** explicit period required; missing inward/outward evidence produces review. Native low-level GSTR1 still reports `is_success=True` with no evidence; it must not be interpreted as compliance. Full evidence-completeness enforcement across standalone pipelines remains **OPEN**. |
| V04 **High** | GSTR1 tax result added 100,000 when HSN taxable amount equaled 48,000,000. `domains/gst/workflows/gstr1_pipeline.py:286`. | **FIXED:** result equals tax-component sum; independent boundary regression and corrected existing arithmetic expectation pass. |
| V05 **High** | Generate a report for an older assessment after another assessment or company edit: company became `{}` or used current mutable profile. `api/product_service.py:106`. | **FIXED for new assessments:** immutable workflow company snapshot survives reassessment/restart. Legacy records without snapshots cannot always be reconstructed; no fabricated backfill was attempted. |
| V06 **High** | Two workspaces with identical company/context shared an assessment ID and therefore review state. | **FIXED for API-created assessments:** workspace-scoped fingerprints. This is record separation, not access control. |
| V07 **High** | Generate report, then escalate review: old report still advertised approval; report audit events disappeared from subsequent approval trail. | **FIXED:** invalidate stale report and persisted report metadata; maintain audit continuity. Exact repeat of the last review action is idempotent. Historical export files are not deleted; no general distributed idempotency protocol exists. |
| V08 **High** | Chat-created assessment disappeared after restart because only the session was persisted. `api/product_service.py:267`. | **FIXED:** persist chat-selected workflow and workspace current pointer; restart regression passes. |
| V09 **High** | Company financial year can differ from ESIC contribution month/EPFO period; module identity need not match workspace identity. All workspace evidence references can appear in a different-domain report. | **OPEN:** add explicit domain/entity/period ownership and consistent binding rules. Current reports preserve company snapshots but do not provide a verified per-module assessment-period summary. Do not equate displayed company FY with every module's evaluated period. |
| V10 **High for production** | New unauthenticated HTTP client can read another known workspace ID (observed 200); assessment/review/export routes have no auth dependencies. | **OPEN, documented prototype boundary.** Add authenticated principals, authorization and tenant-bound storage before shared deployment. IDs are not authorization. |
| V11 **Medium** | Invalid bytes named `fake.pdf` accepted and persisted. `api/main.py:85`. | **FIXED:** parse, require pages and reject encrypted/unreadable PDFs before writing; retain existing 20 MB limit and add SHA-256. Malware scanning/resource-exhaustion limits are not implemented. Identical uploads still create separate records. |
| V12 **Medium** | GST/ESIC downloads said MCA; PDF/DOCX omitted evidence-reference and audit sections. | **FIXED:** correct domain title/filename, evidence IDs/hashes and audit events included. Monthly-period/source-detail reporting remains incomplete (V09). |
| V13 **Medium** | Domain switch left prior domain results/report clickable. `frontend/app.js:14`. | **FIXED and browser verified.** UI still lacks a multi-entity selector, historical assessment picker and general MCA/GST/ESIC structured-context forms. Reload restores company/documents, not a full assessment dashboard. |
| V14 **Medium** | Malformed and reversed company dates accepted. `api/models.py:11`. | **FIXED:** strict ISO dates and chronological period validation return 422. This does not validate statutory periods or incorporation eligibility. |
| V15 **Medium / operational** | Mutable SQLite JSON/pickle snapshots; many system audit events have no timestamps; reviewer identity/time supplied by caller; no hash chain/signature or separate append-only event store. | **OPEN:** audit trace exists, tamper resistance does not. Report hash is not a signature. Pickle requires a trusted database. |
| V16 **Medium / operational** | Workflow, report, workspace and file writes occur in separate operations; process-local mutable stores; schema version is written without migrations. | **OPEN:** transactional ownership/state updates, concurrency tests, migration/version checks, backups and failure recovery needed. |
| V17 **Medium** | Docs call GST/ESIC/EPFO placeholders, and historic test counts differ; empty legacy module names imply capabilities they do not supply. | **OPEN documentation cleanup:** use this report and domain-specific implementation notes as current evidence; update README/architecture after fixing GST integration. |
| V18 **Medium** | Repeating an identical EPFO assessment after generating its report produced another ID with `-2`; `AssessmentStore.put()` compares complete mutable workflow state, including report/review state. | **OPEN:** assessment replay is not fully idempotent. Separate immutable assessment identity from review/report revisions and add request idempotency. No external filing/payment exists to duplicate; exact immediate review retries are fixed, not every replay pattern. |

Additional security observations: upload basename handling and server-generated document IDs reduce filename traversal; SQL operations use parameterized values. However, MCA typed document contexts can contain filesystem paths, document API responses expose local paths, and non-EPFO exception text can disclose internal details. There is no upload malware scan, request-rate limit, storage encryption, enforced retention or comprehensive path allowlist. EPFO redaction tests pass, but original structured records remain in trusted-local persistence. No destructive exploit or real-secret extraction was performed.

## 9. What changed and validation limits

Implementation changes are limited to the API models/composition, shared workflow/readiness boundary, report/persistence handling, frontend domain reset, and two GST arithmetic/input guards. Existing architecture and statutory thresholds/rates were preserved. No government connector was added.

New files:

- `tests/test_project_verification_regressions.py`: 16 focused regression cases.
- `scripts/verify_project_workflows.py`: repeatable synthetic HTTP observation harness; only accepts loopback URLs.
- This report and `docs/verification/` evidence.

Existing test modification: the mathematically incorrect GST expected total described above. No test was disabled and no skip was added.

Remaining caveats are explicit: a clean suite does not repair GST's adapter, validate current law, make user-supplied evidence authentic, prove full evidence isolation, or make the local prototype safe for production. No claim of complete coverage for all statutory obligations is made.

## 10. Exact local startup and verification

Use the existing environment; no reinstall is required on the verified machine.

```powershell
Set-Location C:\Users\prath\PycharmProjects\PythonProject4\agentic-compliance-os-mca
$env:COMPLIANCE_DATA_DIR = Join-Path (Get-Location) '.tmp\verification-demo'
$env:ACOS_ENABLE_EPFO = 'true'
$env:GEMINI_API_KEY = ''
$env:GOOGLE_API_KEY = ''
python -m uvicorn api.main:app --host 127.0.0.1 --port 8765
```

Open `http://127.0.0.1:8765`. If `python` does not resolve to the existing environment, use `& '..\.venv\Scripts\python.exe'` in its place. Do not point verification at real/production data. For a clean fresh run, choose another unused data-directory name; deletion is unnecessary.

In a second PowerShell terminal:

```powershell
python scripts/verify_project_workflows.py --output .tmp/verification/recheck.json

$env:COMPLIANCE_DATA_DIR = Join-Path (Get-Location) '.tmp\verification-tests'
$env:ACOS_ENABLE_EPFO = 'false'
$env:GEMINI_API_KEY = ''
$env:GOOGLE_API_KEY = ''
python -m pytest -q -ra
node --check frontend/app.js
python -m pip check

$env:ACOS_ENABLE_EPFO = 'true'
python -m pytest tests/test_epfo_integration.py domains/epfo/tests -q
```

The full legacy suite intentionally expects EPFO disabled by default in one API test. Use the separate enabled-domain command for the enabled configuration. Environment changes in the second terminal do not alter the running server.

For a fresh environment, the repository's setup is `python -m pip install -r requirements.txt` followed by `python -m pip install -r requirements-dev.txt`; optional Gemini dependencies are in `requirements-gemini.txt`. Those installation commands were **not needed or run** during verification. No lockfile guarantees identical future resolution.

## 11. Remaining actions, in order

1. **Complete GST's platform adapter**, preserving native inputs, periods, evidence and findings; enforce evidence completeness and severity mapping before allowing READY. Add an actual four-domain API/browser workflow test.
2. **Bind entity, domain, assessment period and evidence explicitly.** Include per-module periods in reports, reject mismatched identities/periods and distinguish uploaded input evidence from evidence actually evaluated.
3. **Finish product navigation/context management:** entity/assessment selection, restoration after reload, structured input for supported non-demo workflows and unambiguous review/report freshness.
4. **Independently validate legal scope and effective dates** against applicable official sources; maintain versioned evidence and professional review. EPFO's legal gate must remain until supported.
5. **Before multi-user deployment**, implement authentication/authorization, tenant ownership, path controls, privacy/retention, upload scanning/limits and error sanitization.
6. Add durable append-only audit records with trusted timestamps, transactional persistence, migrations, concurrency/crash recovery tests and backup restoration.
7. Update stale documentation, remove or clearly label empty legacy modules, pin a reproducible dependency set, and add CI plus appropriately configured lint/type/browser checks.

## 12. Demonstration decision

You can reliably demonstrate **MCA assessment/remediation/approval**, **ESIC contribution assessment including synthetic text PDFs**, and **EPFO structured evidence with an explicit REVIEW outcome**. Demonstrate unresolved findings honestly; not every domain or obligation should turn green.

You **cannot yet reliably demonstrate all four domains as one complete operational compliance system**. GST's integrated execution is the immediate blocker. Production and current-law claims remain unverified or unsupported.
