# Final MCA product architecture

The system separates language interaction from legal determination. Every
readiness value and PASS/FAIL/REVIEW/NOT_APPLICABLE outcome originates in the
deterministic MCA pipelines. Neither Gemini nor Legal RAG may mutate it.

```text
User / Dashboard / Chat
          |
          v
       FastAPI
          |
          v
Conversational Agent + controlled Tool Registry  <---- Gemini
          |                                      conversation/tool selection only
          v
      Orchestrator
          |
          v
     domains/mca/  <----------------------------- Document AI
       |-- compliance pipelines                   evidence extraction + provenance
       |-- evidence
       |-- rules
       `-- legal assets  <------------------------ Legal RAG
          |                                      official grounded explanations
          v                                      + citations only
Consolidated Assessment
          |
          v
        Critic
          |
          v
     Remediation
          |
          v
    Human Review
          |
          v
Final Structured Report
          |
          v
      PDF / DOCX

SQLite <---- local workspaces, assessments, sessions, human-review state,
             structured reports, and generated-export metadata
```

## Authority and boundaries

- `domains/mca/` owns MCA-specific schemas, evidence contracts, source manifests,
  rule inventory, and six compliance workflows.
- Shared infrastructure stays outside the domain: Document AI, orchestration
  contracts, conversational providers, tool registry, Legal RAG engine, API,
  frontend, persistence, export rendering, and audit contracts.
- Tool handlers call these existing services and contain no duplicate MCA rules.
- Gemini receives strict tool descriptions and structured results. An actual
  compliance-state question must use a tool; provider failure cannot alter an
  assessment.
- Legal RAG prefers rule/source identifiers attached to deterministic findings,
  retrieves repository-held official text, and returns citation metadata.
  Missing authority yields `INSUFFICIENT_LEGAL_SOURCE`; version ambiguity yields
  `LEGAL_SOURCE_REVIEW_REQUIRED`.
- Document AI supplies extracted observations and provenance. A declaration is
  not silently inferred merely because text appears in a PDF.
- Human review records a decision around the machine result; it does not rewrite
  deterministic findings.
- Report exporters render the existing structured report without reassessment.

## Local product flow

The dashboard uses stable FastAPI endpoints to save a company, upload PDFs, run
the orchestrator, inspect module results and gaps, retrieve remediation and legal
sources, record human review, generate a structured report, and download PDF or
DOCX. SQLite preserves local continuity across restarts. Uploaded files and
exports live below the configured data directory.

EPFO, ESIC, and GST remain independent placeholder domains. Adding one later
requires its own registry entries, context/schema, applicability, pipelines,
evidence roles, legal sources, rule inventory, and tests; no identifier is
silently routed to MCA.
