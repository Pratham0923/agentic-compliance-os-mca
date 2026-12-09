# Agentic Compliance OS — MCA

This repository is a complete local, demo-ready MCA compliance product. Its six
implemented deterministic modules are AOC-4, MGT-7/MGT-7A, ADT-1, AGM, MOA,
and AOA. Deterministic MCA rules are the sole authority for applicability,
findings, outcomes, and filing readiness.

The product combines:

- PDF Document AI with classification, extraction, reconciliation, and provenance
- domain-aware orchestration across the six MCA modules
- critic, remediation, human-review, approval, audit, and structured reporting
- provider-neutral conversational tool calling, with local Ollama by default and optional Gemini
- Legal RAG over repository-held official sources and citation metadata
- FastAPI API and a responsive local dashboard
- local SQLite persistence for workspaces, assessments, sessions, reviews, and reports
- final PDF and DOCX report export

Ollama and Gemini are limited to conversation, tool selection, and explanation of structured
results. It cannot create or override compliance decisions. Legal RAG only
explains retrieved authority; it does not decide compliance or invent citations.

## Domain layout

All MCA-specific rules, schemas, evidence handling, workflows, and legal assets
live under [`domains/mca`](domains/mca/README.md). The directories
[`domains/epfo`](domains/epfo/README.md), [`domains/esic`](domains/esic/README.md),
and [`domains/gst`](domains/gst/README.md) are placeholders only. They contain no
rules or pipelines.

## Local startup

From the repository root, create/activate a Python 3.11+ environment and install:

```text
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
```

Start Ollama if it is not already running (use the existing installed model;
no model download is required):

```powershell
ollama serve
```

In another terminal, verify the installed model and local API:

```powershell
ollama list
Invoke-RestMethod http://127.0.0.1:11434/api/version
```

The chat defaults are `OLLAMA_MODEL=qwen3:4b`,
`OLLAMA_BASE_URL=http://127.0.0.1:11434`, and `OLLAMA_TIMEOUT=180` seconds.
The provider uses native tool calling, thinking with hidden reasoning traces,
temperature 0.1, and an 8192-token context. Only loopback origins are accepted;
HTTP proxies and redirects are disabled. There is no automatic cloud fallback.
Qwen interprets questions and selects the existing tools. Structured compliance
answers use those tools' authoritative values and wording directly, preventing an
extra model rewrite from inventing statuses, amounts, provisions or corrective
actions. Complete findings stay in history and storage; the local model receives
a compact view without verbose evidence metadata on subsequent conversation turns.
These settings are read from the process environment; `.env` is not overwritten
or automatically loaded by this adapter. No additional Python package is needed.

The existing chat dropdown offers **Ollama (Offline)**, **Local Deterministic Demo**,
and **Gemini (Optional)**. If Ollama is stopped, the deterministic assessment
screens remain available. Start Ollama and retry, or manually select the demo.
After sending an Ollama chat message, run `ollama ps` to see `qwen3:4b`, GPU
placement, and the 8192-token context. `/chat` requests without `provider` use
Ollama; explicit values are `ollama`, `local`, and `gemini`.

Gemini is optional and used only when manually selected:

```text
python -m pip install -r requirements-gemini.txt
```

Set `GEMINI_API_KEY` and optionally `GEMINI_MODEL` in the process environment.
The application never returns or prints the key. Ollama, the dashboard, and
deterministic workflows work without a Gemini key.

Start the product:

```text
python -m uvicorn api.main:app --reload
```

Open `http://127.0.0.1:8000`. Runtime state defaults to `.local_data/`; set
`COMPLIANCE_DATA_DIR` to choose another local location.

## Verification and demonstrations

```text
python -m pytest -q
python scripts/run_compliance_demo.py --all
python scripts/run_orchestration_demo.py
python scripts/run_agentic_demo.py
python scripts/run_conversational_demo.py
python scripts/run_legal_rag_demo.py
python scripts/run_final_product_demo.py
python scripts/run_report_export_smoke.py
python scripts/run_persistence_smoke.py
```

Latest local verification: **1007 passed, 1 skipped**. The skipped test is the
opt-in live Gemini integration when `GEMINI_API_KEY` is unavailable to the test
process.

For real or realistic PDFs, see
[`docs/document_ai/real_document_evaluation.md`](docs/document_ai/real_document_evaluation.md).
The evaluator reports metrics only when ground truth is actually supplied.

Architecture and operating boundaries are documented in
[`docs/architecture.md`](docs/architecture.md). The final presentation flow is in
[`docs/demo/final_demo_script.md`](docs/demo/final_demo_script.md).

## Prototype limitations

This is a trusted, single-user local prototype. Production authentication,
authorization, tenancy, encrypted object storage, malware scanning, database
migrations, backups, signed exports, rate limiting, and deployment automation
remain out of scope. Full results also depend on complete, accurate company
declarations and documents. This software is not a substitute for professional
legal review.
