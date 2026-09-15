# Phase I: Conversational Tool Calling

## Authority boundary

Phase I adds a conversational interface around the existing deterministic workflow. It does not add a legal decision engine.

```text
User
  -> Conversational LLM
  -> controlled tool call
  -> Agentic Workflow / Orchestrator
  -> deterministic compliance pipelines
  -> structured result
  -> LLM explanation
```

The model may identify intent, request missing inputs, select a tool, and explain returned findings or remediation. It cannot create or alter PASS, FAIL, REVIEW, applicability, readiness, critic findings, remediation objects, or human-review state. Questions about an organization's actual state require a deterministic tool call. A provider response that attempts to answer such a question without a tool is rejected safely.

Phase I has no general Legal RAG. An explanation may repeat legal-source metadata already attached to a deterministic finding, but it must not invent a citation. Source-grounded legal explanation is reserved for Phase J.

## Domain-aware identifiers

`ComplianceDomain` defines four known namespaces:

- `MCA` — implemented
- `EPFO` — future extension point
- `ESIC` — future extension point
- `GST` — future extension point

Registry entries now expose `domain`, legacy `compliance_id`, `canonical_id`, `display_name`, pipeline, applicability function, supported evidence roles, aliases, and version. MCA local identifiers remain compatible:

```text
AOC4       -> MCA.AOC4
MCA.AOC4   -> MCA.AOC4
AGM        -> MCA.AGM
```

An omitted orchestration domain defaults to MCA. A request can use local IDs such as `AOC4` and `AGM`, or canonical IDs such as `MCA.AOC4` and `MCA.AGM`. Known future domains have no registry entries and fail explicitly as not yet implemented. They are never mapped to an MCA pipeline.

## Provider abstraction

`llm.base.LLMProvider` accepts neutral `LLMMessage` and `ToolDefinition` objects and returns an `LLMResponse`. Business and tool logic never consumes Gemini-specific response objects.

The deterministic `MockProvider` supports scripted unit tests. `DeterministicDemoProvider` is an offline intent fixture used by the default demo; it contains no compliance rules or decisions.

`GeminiProvider` is an optional adapter for a configurable Gemini Flash-class model:

```powershell
$env:GEMINI_API_KEY = "..."
$env:GEMINI_MODEL = "gemini-2.0-flash"
pip install google-genai
python scripts/run_conversational_demo.py --provider gemini
```

The API key is never hard-coded or printed. `GEMINI_MODEL` may select another compatible model. A missing key or optional SDK raises a safe configuration error. Timeouts, malformed responses, and provider errors return a safe conversational failure without changing an existing deterministic result. Unit tests never require Gemini. The live integration test skips automatically when `GEMINI_API_KEY` is absent.

## Controlled tools

The tool registry is separate from the compliance-module registry. Inputs reject unknown properties, and outputs use a common typed execution envelope. Tool handlers delegate to existing Phase G/H services rather than reproducing legal logic.

| Tool | Purpose |
| --- | --- |
| `assess_compliance` | Run deterministic orchestration, critic, remediation, and human-review initialization |
| `get_assessment_summary` | Return authoritative overall and module readiness |
| `get_module_result` | Return one module's applicability, readiness, and findings |
| `get_findings` | Return preserved deterministic findings |
| `get_missing_evidence` | Return missing context from execution plans and evidence from remediation |
| `get_remediation` | Return authoritative Phase H remediation actions |
| `get_critic_result` | Return the critic verdict and issues |
| `get_workflow_status` | Return machine readiness and human-review state |
| `get_report` | Generate or retrieve the existing structured Phase H report |
| `list_supported_domains` | Distinguish implemented and future domains |
| `list_supported_compliances` | List actual registry entries for one domain |

`assess_compliance` stores the resulting workflow behind a short assessment reference. Query tools use an explicit assessment ID or the session's current ID. Unsupported tools, arguments, domains, compliances, or missing assessment references return structured errors.

## Session and missing-input flow

`ConversationSession` keeps the selected domain, typed company/module contexts, evidence references or document objects supplied by the host, requested module IDs, current assessment ID, a bounded list of tool-result summaries, and missing-input paths. It does not copy uploaded document text into the conversational audit trail.

Missing context is not guessed by the model. The assessment tool returns `missing_required_context` paths produced by the orchestrator's execution plan. Missing evidence is assembled from that plan and the existing deterministic remediation plan. A host application can add the requested typed context or documents to the session and reassess.

The provider-independent in-memory `AssessmentStore` is intentionally lightweight for this phase. Production persistence, tenancy, authentication, and retention controls are outside Phase I.

## Tool-use safety and audit

The system policy requires tools for actual compliance-state questions and treats structured workflow objects as authoritative. The agent enforces a configurable `max_tool_turns`, detects repeated identical calls, validates tool names and arguments, and stops safely on a loop.

The conversational audit records:

- session ID and sequence
- requested tool and a allow-listed argument summary
- execution start and success/error status
- sanitized error text
- a bounded model-response record

It does not record API keys, full documents, or arbitrary tool arguments. Existing orchestration and workflow audit trails remain intact and independent.

## Future domain plug-in contract

A future domain implementation must provide, without changing shared conversational logic:

```text
Domain
  |-- module registry entries (domain + local/canonical IDs + aliases + version)
  |-- typed organization and module context/schema
  |-- deterministic applicability function
  |-- deterministic pipeline
  |-- supported evidence roles and Document AI mappings
  |-- reviewed legal-source metadata
  |-- versioned rule inventory
  `-- unit, pipeline, orchestration, safety, and regression tests
```

Register only completed pipelines. Merely reserving a domain must never create placeholder applicability or legal results.

## Enterprise Compliance OS direction

```text
Enterprise Compliance OS

Shared
  Document AI
  Orchestrator
  LLM conversational layer
  Critic
  Remediation
  Human Approval
  Reporting
  Audit

Domains
  MCA      [IMPLEMENTED]
  EPFO     [FUTURE]
  ESIC     [FUTURE]
  GST      [FUTURE]
```

## Demo

The offline demo runs a real deterministic six-module MCA workflow through the mock conversational provider:

```powershell
python scripts/run_conversational_demo.py
```

The live provider is opt-in:

```powershell
python scripts/run_conversational_demo.py --provider gemini
```

Phase I intentionally excludes full Legal RAG, frontend work, authentication, production deployment, and EPFO/ESIC/GST legal rules.
