# Local Ollama migration

Ollama is the default for the existing `/chat` API and provider dropdown.
The installed `qwen3:4b` model is used through native `/api/chat`; no SDK,
model download, cloud fallback, or changes to `.env` are required.

## Files

Created:
- `llm/ollama_provider.py`
- `tests/test_ollama_provider.py`
- `docs/ollama_verification.md`

Modified for this migration:
- `agents/conversational_agent.py`: session context, grounding instructions,
  additional compliance-intent terms, and the safe Ollama unavailable message.
- `api/models.py`: chat request default is `ollama`.
- `api/product_service.py`: lazy Ollama agent sharing existing workflows,
  assessment store and session; Gemini still requires explicit selection.
- `frontend/index.html`: existing provider dropdown only.
- `README.md`: local setup and provider behavior.

Existing uncommitted changes were retained. `api/main.py`, `frontend/app.js`,
business rules, extraction, Legal RAG, approval, persistence and report services
were inspected but not edited by this migration. No commit or push was made.

## Provider behavior

- Defaults: model `qwen3:4b`, origin `http://127.0.0.1:11434`, timeout 180 seconds.
- Native tool definitions, assistant calls, system/user turns and tool results
  are mapped to the existing neutral interfaces.
- Thinking is enabled; native thinking fields and tagged thinking content are
  excluded from replies, history, audit and metadata.
- Temperature 0.1, context 8192, five-minute model keep-alive.
- Loopback IPs only; `localhost` is normalized without DNS. Proxies and HTTP
  redirects are disabled. Cloud model suffixes are rejected.
- No automatic provider switching or network retries. Model failures preserve
  deterministic state. The existing repeated-call and six-tool-turn limits remain.
- Full findings remain in history/storage. Model-facing finding copies omit verbose
  evidence metadata; large collections omit PASS/NOT_APPLICABLE rows with an
  explicit omitted-row count. Returned statuses/messages are copied unchanged.
- Qwen interprets intent and selects tools. Structured compliance outputs are
  rendered directly from the tools' authoritative wording and values, avoiding a
  second model rewrite. This includes readiness, findings, amounts, critic/review
  reasons, legal citations and corrective actions. It was necessary because live
  testing showed unsupported claims despite prompt instructions. The provider
  renders all parallel fact results and cannot turn tool errors into invented answers.

## Start locally (PowerShell)

Terminal 1, only if Ollama is not already running:

```powershell
ollama serve
```

An address-in-use message means a service is already listening; verify the API
below rather than starting another instance. Do not pull another model.

Terminal 2:

```powershell
Set-Location 'C:\Users\prath\PycharmProjects\PythonProject4\agentic-compliance-os-mca'
$env:OLLAMA_MODEL = 'qwen3:4b'
$env:OLLAMA_BASE_URL = 'http://127.0.0.1:11434'
$env:OLLAMA_TIMEOUT = '180'
& '..\.venv\Scripts\python.exe' -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`. The environment assignments above merely make the
defaults explicit; they do not edit any `.env` file. EPFO retains its existing
opt-in behavior: set `$env:ACOS_ENABLE_EPFO = 'true'` before starting the API
if you want its existing modules enabled.

## Verify the running model

```powershell
ollama list
Invoke-RestMethod http://127.0.0.1:11434/api/version
```

Select **Ollama (Offline)**, send a chat message, then run:

```powershell
ollama ps
```

The observed installation was Ollama `0.40.21`, model `qwen3:4b`, ID
`359d7dd4bcda`, Q4_K_M. Its advertised capabilities included tools and thinking.
During live inference, `ollama ps` showed **100% GPU**, **8192 context**, and
approximately **3.9 GB** model memory.

The API defaults to Ollama when `provider` is omitted. Explicit values remain
`ollama`, `local` and `gemini`. Gemini credentials or installation are unnecessary
for the Ollama and deterministic paths.

## Executed verification

- Before modification: **1262 passed**.
- Final regression run: **1329 passed**, including **67 new Ollama cases**;
  two existing Starlette/httpx deprecation warnings.
- After the final current-session tool-call examples were added, the focused
  Ollama/conversation/EPFO suite passed again: **126 passed**.
- Live Gemini integration was explicitly excluded to avoid cloud requests.
- `ollama list`, `/api/version`, `/api/show`: installed model and local API verified.
- Live basic prompt returned `LOCAL_OK`; native function calling retrieved a
  synthetic status; the tool-result response preserved `REVIEW_REQUIRED`; a
  follow-up remembered `DEMO-42`.
- Real connection refusal on a reserved, non-listening loopback port produced:
  `Ollama is unavailable. Please start Ollama and ensure qwen3:4b is installed.`
- Factory-spy tests verify no Gemini construction on default chat or failure;
  explicit Gemini selection and the deterministic demo were tested with mocks.
- Live application checks used the installed Qwen3 model and existing fixtures:

  | User query | Successful tool/output check |
  |---|---|
  | What is my current compliance status? | `get_assessment_summary`; stored MCA readiness and review state |
  | Explain the violations detected in my MCA assessment. | `get_findings`; five failure/review findings |
  | Why is my EPFO assessment marked as review required? | Final rerun: one `get_findings` call; 21 review findings covering missing evidence, provenance, linkage and legal scope |
  | Explain my ESIC contribution discrepancies. | `get_findings`; three failures, including the tool's reported/expected amounts |
  | What corrective actions should I take? | `get_remediation`; unchanged actions, owners and evidence requirements |
  | What legal provisions support this assessment? | `get_legal_basis`; GROUNDED status and original citation passages/identifiers |

  All final checks returned successful tool results without altering the stored
  assessments. Gemini was guarded against construction and was never requested.
  The final observed queries took approximately 8–50 seconds each; actual latency
  varies with reasoning length and model warm-up. Earlier exploratory runs exposed
  unsupported prose and invalid arguments; they are not counted as successful
  grounding checks. The final fact renderer and explicit empty-argument examples
  address those issues without relaxing validation.
- Complete before/after serialized assessment equality passed for eight fixtures:
  MCA six-module demo, three EPFO cases, three ESIC cases, and the GST missing-input
  case. This compares findings, calculations, readiness, audit and fingerprint,
  not just the top-level status.
- JavaScript syntax, Python compilation and `git diff --check` passed.
- `npm run test:frontend` was attempted but could not run because the pre-existing
  Playwright dependency is not installed. Browser regression is **not claimed passed**.
  The existing API frontend tests and new dropdown/error contract tests passed.

Run the offline suite without making a Gemini request:

```powershell
$env:COMPLIANCE_DATA_DIR = Join-Path (Get-Location) '.tmp/ollama_regression_data'
& '..\.venv\Scripts\python.exe' -m pytest -q --ignore=tests/test_gemini_phase_i_integration.py
```

Verification scripts, synthetic fixture snapshots and live results are retained
locally under `.tmp/ollama_*.py` and `.tmp/ollama_verification/` (Git-ignored).
Tool selection by a small local model can still require corrections or reach the
existing safe loop limit. Compliance answers deliberately use structured facts
instead of unrestricted model prose. Conversation text retains the existing in-process lifetime;
this migration does not introduce a new history persistence mechanism.
