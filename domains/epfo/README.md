# EPFO in ACOS

EPFO is an opt-in structured-evidence domain, executed through the existing ACOS
orchestrator, critic, remediation, human-review, persistence and report services.
The imported rules originated in `Agentic-AI-Compliance-System/domains/epfo`;
the source repository is unchanged.

## Enable and run (PowerShell, from TARGET)

```powershell
$env:ACOS_ENABLE_EPFO = "true"
& '..\.venv\Scripts\python.exe' -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. The EPFO selector appears only when enabled.
The existing MCA/GST/ESIC selectors and endpoints remain available. The server
reads environment variables; editing `.env.example` alone does not enable EPFO.
Restart after changing the switch. `python` currently resolves to an inaccessible
Windows app alias on this machine; the command above uses the working interpreter.

EPFO modules: `EPFO.REGISTRATION`, `EPFO.FORM5A`, `EPFO.UAN`, `EPFO.ECR`,
`EPFO.CONTRIBUTION`. Internal module IDs have an `EPFO_` prefix, avoiding GST's
`REGISTRATION` and ESIC's `CONTRIBUTION`. Public canonical IDs retain their names.

## Structured input

Create a workspace using `POST /company`. Submit the existing `POST /assessment`
or `POST /orchestration` route:

```json
{
  "workspace_id": "RETURNED_WORKSPACE_ID",
  "domain": "EPFO",
  "requested_compliances": ["EPFO.ECR", "EPFO.CONTRIBUTION"],
  "module_contexts": {
    "EPFO.ECR": {"context": {}, "evidence": {}},
    "EPFO.CONTRIBUTION": {"context": {}, "evidence": {}}
  },
  "use_demo_data": false
}
```

Each module accepts an envelope with `context` and `evidence`. Supply the same
complete evidence envelope to selected modules for cross-checks. The UI's JSON
field does this automatically. Missing contexts remain unresolved; conflicting
module envelopes create cross-module review findings. Empty selection is rejected.

Use `sample_cases/compliant_case.json` for synthetic field structure, or select
the demo checkbox. This example is internally consistent, not certified compliant.
The expected result is REVIEW_REQUIRED. Do not use real personal data in demos.

Evidence sections are `registration`, `form5a`, `uan_records`, `ecr`, `contribution`.
Independent `challan` and `payment` objects support amount, establishment, period
and TRRN linkage; use `challan_amount`, `paid_amount`, and `payment_status` as
appropriate. Establishment syntax currently follows the upstream seven-digit
code convention; other code representations need review before support.

Optional `_documents` records contain `document_id`, `document_type`, `sha256`.
`_provenance` records link `document_id` to a positive `page` or `row` number.
Required types are defined in `evidence/evidence_requirements.py`; an `EPFO_`
prefix is also accepted. Declaring document types alone does not meet provenance
gates. Hash/page assertions remain USER_SUPPLIED_NOT_VERIFIED. Public document
IDs are pseudonymous; originals and original evidence remain in the local session.

## Supported checks and boundaries

- Typed structure, finite non-negative amounts, valid dates/periods, UAN/PAN syntax,
  normalized duplicate UAN detection and wage-component consistency.
- Member populations/identity, establishment and period comparisons; exact Decimal
  row aggregates against declared ECR/contribution totals; independent payment linkage.
- Document-presence and hash/page/row provenance gates; deterministic findings and
  replay; masked finding details, reports, errors and EPFO conversation inputs.
- Existing approvals, PDF/DOCX reports, SQLite restart persistence and local chat.

Amounts above 1e15 and collections above 10000 records are rejected. Money is
compared with the upstream 0.01 tolerance; computed monetary output is serialized
as decimal strings. Missing amounts are not silently turned into reconciled zeroes.
Invalid values are retained for validation, separately from missing values.

There is no EPFO PDF/OCR, TXT/CSV/XLSX extraction, portal verification, filing or
payment execution. Uploaded PDFs are not passed off as extracted EPFO evidence.
Coverage, statutory rates, ceilings, exemptions and deadlines are not verified.
Imported legal references retain upstream dates but are marked UNVERIFIED; no
local authoritative legal passages have been supplied. Legal search returns
INSUFFICIENT_LEGAL_SOURCE for EPFO. Source IDs and effective dates are carried
in finding metadata; rule IDs are aligned in `legal/rule_inventory.json`.

All EPFO assessments retain a LEGAL_SCOPE_REVIEW finding until those capabilities
are implemented and verified. Errors take precedence (NOT_READY_FOR_FILING);
otherwise readiness remains REVIEW_REQUIRED. Human actions cannot change that
machine conclusion. No switch enables an unsupported READY verdict.

Raw structured records remain in ACOS's trusted-local session persistence to
support reproducibility. Redacted results are not a promise of encrypted storage
or multi-user access control; production PII retention/access policy is outside
this integration. Avoid putting personal data in arbitrary free-text metadata.

## Disable / rollback

Set `ACOS_ENABLE_EPFO=false` and restart. EPFO disappears from the catalog/UI and
new EPFO assessments are rejected. Existing assessments and reports remain
readable, including PDF/DOCX export. Keep the EPFO Python package installed:
persisted sessions refer to `domains.epfo.context.EPFOAssessmentContext` through
ACOS's existing pickle storage. No database schema migration was introduced.
A complete code rollback must use a compatible database snapshot; never delete
EPFO classes while retaining sessions that pickle those classes. No data cleanup
or rollback is performed automatically.

## Verification

```powershell
& '..\.venv\Scripts\python.exe' -m pytest -q
$env:ACOS_ENABLE_EPFO = "true"
& '..\.venv\Scripts\python.exe' -m pytest tests/test_epfo_integration.py domains/epfo/tests -q
```

Run the complete legacy suite with EPFO disabled: an unchanged API test explicitly
expects EPFO to be absent by default. New acceptance tests construct both enabled
and disabled services, including restart rollback. Imported source READY fixture
expectations were strengthened to REVIEW; no pre-existing TARGET test was changed.
See `docs/epfo_integration.md` for the recorded baseline and final verification.
