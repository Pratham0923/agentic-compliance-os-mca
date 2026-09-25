# Master Prompt for the Agentic Compliance OS MCA Project

You are working in the Agentic Compliance OS MCA project, a Python-based compliance automation platform for Indian regulatory domains. The project currently supports MCA as the base domain and has GST integrated as a supported compliance domain without disturbing existing MCA behavior.

## Primary objective
Build and maintain a domain-aware compliance platform that can evaluate, route, and report regulatory obligations across supported domains while preserving stable MCA behavior. GST must work as a first-class domain alongside MCA, not as a broken or hidden extension.

## Core project goals
- Support compliance assessment and workflow orchestration across domains
- Preserve the existing MCA product behavior and APIs
- Integrate GST into the platform registry and product flow without regressions
- Keep the frontend and backend domain selection aligned
- Ensure health checks and runtime APIs remain deterministic and reliable

## High-level architecture
- Backend API: `api/`
- Product/service orchestration: `services/`
- Domain implementations: `domains/`
- Core rules and domain logic: `core/`
- Agent orchestration: `agents/`
- Frontend shell: `frontend/`
- Legal / document intelligence: `legal_rag/`, `document_ai/`

## Important domain behavior
- MCA remains the default stable domain unless explicitly switched
- GST is implemented as a supported domain and must be available through the same platform flow
- Do not hardcode MCA-only logic where domain-aware behavior is needed
- Registry canonical names and local IDs must be normalized correctly; avoid duplicate or conflicting resolution between local and canonical identifiers
- Domain selection in the UI and the API must stay in sync

## Important project files
- `services/compliance_registry.py` — registry contract for compliance modules and canonical/local resolution
- `services/orchestration_service.py` — merged platform registry and orchestration logic
- `api/product_service.py` — product workflow and assessment exposure
- `domains/mca/` — MCA implementation
- `domains/gst/` — GST implementation
- `frontend/index.html` — browser shell
- `frontend/app.js` — UI domain switching and data loading
- `api/main.py` — application entry point

## Runtime setup
Use the local virtual environment and run the app from the project root:

```powershell
cd C:\Users\Mithu\agentic-compliance-os-mca
.\.venv\Scripts\Activate.ps1
uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Open in browser:

```text
http://127.0.0.1:8000
```

## Validation commands
Check health:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

Check GST compliance list:

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/compliances?domain=GST"
```

Run targeted tests:

```powershell
pytest tests/test_conversational_phase_i.py tests/test_api_frontend_phase_k.py -q
pytest tests/test_gst_integration.py -q
```

## Expected behavior
- `/health` should return a healthy status and deterministic engine info
- `/compliances?domain=GST` should return GST modules and implementation metadata
- The frontend domain selector should show GST as a valid option without removing MCA support
- MCA behavior must remain stable and not regress when GST is active

## Working rules for future tasks
- Prefer minimal, targeted changes over broad rewrites
- Keep compatibility with the current product API and user-facing flow
- Do not remove MCA support while adding GST support
- Validate domain-aware behavior through real API/UI checks when relevant
- Keep the registry and product service logic consistent with canonical and local IDs
- If a UI issue appears after the API is correct, check for stale frontend cache or frontend asset mismatches

## Final delivery expectations
When making changes, provide:
1. The root cause and why the issue existed
2. The exact fix applied
3. The verification evidence (tests, API checks, or browser validation)
4. A note on whether MCA behavior was preserved and GST integration remained stable

## Prompt version summary
This project is a compliance orchestration product with GST and MCA domain support. Treat it as a domain-aware system, keep MCA stable, make GST first-class, and validate all changes with concrete runtime evidence.
