# Run a folder of compliance PDFs

From the repository root, with the project's Python dependencies installed:

```powershell
python scripts/run_case.py --compliance aoc4 --case domains/mca/sample_cases/aoc4_example
python scripts/run_case.py --compliance mgt7 --form mgt7 --case domains/mca/sample_cases/mgt7_example
python scripts/run_case.py --compliance adt1 --case domains/mca/sample_cases/adt1_example --verbose --json-output result.json
```

For MGT-7A, set `context.requested_form` to `MGT7A`, declare the actual company
classification, and change the draft role to `MGT7A_DRAFT`. Run with `--form mgt7a`.
`--form` cannot contradict the JSON or be used with another compliance.
Absolute case paths and invocation from outside the repository also work.

## Layout

```text
my_case/
  context.json
  documents/
    any_filename.pdf
    supporting_document.pdf
```

The included folders contain synthetic starting declarations and instructions,
not PDFs or complete filing cases. Replace all sample facts with your own facts.
Missing template PDFs are assessed as missing evidence; the templates are not
expected to be READY. No live legal approval is implied by a sample value.

## Input format

`context.json` has exactly two permitted top-level keys:

```json
{
  "context": {
    "evaluation_date": "2026-09-07",
    "declared": {
      "company": {"name": "Synthetic Example Private Limited"},
      "event": {"appointment_type": "AGM_APPOINTMENT"}
    }
  },
  "documents": [
    {
      "path": "documents/any_filename.pdf",
      "document_type": "ADT1_DRAFT",
      "document_id": "draft"
    }
  ]
}
```

This example uses the ADT-1 schema. `context` maps directly to existing dataclasses:

| Compliance | Schema | Writable context fields |
|---|---|---|
| AOC-4 | `domains/mca/compliance/aoc4/schema.py: AOC4Context` | company, filing, agm, financial_statement_signatories, board_report_signatories, auditor, group_structure, reporting, evaluation_date |
| MGT-7/7A | `domains/mca/compliance/mgt7/schema.py: AnnualReturnContext` | declared, requested_form, form_version, evaluation_date, filing_type, previous_return_srn |
| ADT-1 | `domains/mca/compliance/adt1/schema.py: ADT1Context` | declared, form_version, evaluation_date, requested_filing_date, legal_regime_date |

Nested field names and enum values are those in these schemas. No alternate
compliance model exists. Dates use `YYYY-MM-DD`; money uses decimal strings.
The older AOC-4 categorical strings use the uppercase values documented in its
schema comments (for example PRIVATE/PUBLIC/OPC and ADOPTED/PROVISIONAL_UNADOPTED/REVISED_130/REVISED_131).
Booleans must be JSON `true`/`false`, not strings or integers. Generic `Fact`
objects use `state`, `value`, etc., and `Schedule` objects use `rows`, `state`,
`completeness`, and `declared_count`, exactly as defined by each schema.
For example, MGT paid-up capital is
`{"state":"PROVIDED","value":{"amount":"100000","currency":"INR"}}`.
Missing newer-schema facts retain their existing MISSING/UNKNOWN/None defaults;
an empty array does not establish a complete nil schedule.

An evaluation date is required. AOC-4 requires its company, filing, AGM and
group-structure objects; schema booleans that otherwise default to false must be
explicit. Optional unknown facts can remain null where the schema allows it.
Unknown keys, enum values, invalid dates, wrong types, duplicate JSON keys and
non-finite numbers are rejected with field paths. The runner does not accept
cached applicability, deadline, legal gates, readiness or extracted evidence.
It supplies no ADT-1 branch, time or case-review clearances.

## Documents and discovery

`documents` is an optional array; each entry accepts `path`, optional
`document_type`, and optional `document_id`. Paths are relative to the case root
and must stay under `documents/`, including after symlink resolution. IDs and
paths must be unique. The default ID is the path relative to `documents/`.

Every PDF under `documents/` (including subfolders and `.PDF`) is discovered.
Mapped roles are expected roles, never proof of document identity. Each pipeline
rechecks file contents and performs its own extraction. Unmapped roles are first
identified by the compliance-specific content intake and then rechecked by the
pipeline. No filename recognition or declaration-based extraction is used.

For missing, scanned, corrupt or unidentified PDFs, specify the expected role in
the manifest so the pipeline can assess that evidence slot. Without a discoverable
role, the loader gives a clear error requesting a manifest entry. A declared
unknown role is rejected. Missing mapped PDFs retain FILE_NOT_FOUND assessments.
OCR_REQUIRED means OCR is needed; this runner does not perform OCR.

Common roles:

| Compliance | Roles |
|---|---|
| AOC-4 | FINANCIAL_STATEMENTS, BOARD_REPORT, AUDITORS_REPORT, AOC_1, NO_AGM_STATEMENT, AGM_EXTENSION_APPROVAL, NON_ADOPTION_STATEMENT |
| MGT | MGT7_DRAFT, MGT7A_DRAFT, AGM_RECORDS, DIRECTORS_KMP_EVIDENCE, MEMBERS_SHAREHOLDING_EVIDENCE, FINANCIAL_STATEMENTS |
| ADT-1 | ADT1_DRAFT, AUDITOR_CONSENT, ELIGIBILITY_CERTIFICATE, COMPANY_INTIMATION, MEMBER_AGM_RESOLUTION, BOARD_RESOLUTION, RESIGNATION_VACANCY, GOVERNMENT_ORDER |

Support for recognizing a role remains limited by the existing classifier. A
declared conditional AOC-4 role may still need identity review.

## Output and integration

The report prints intake, independently extracted values, applicability,
available filing action, due date, counts, nonpassing findings and actual
pipeline readiness. `--verbose` also prints every finding and evidence source,
page, confidence, extraction method, candidates and conflicts.

`--json-output result.json` writes a UTF-8, version-1 projection with `compliance`,
`status`, `applicability`, `deadline`, `filing_action`, `counts`, `findings`,
`intake_results`, `extracted_evidence`, and `extraction_conflicts`. It omits full
PDF page text and internal assessment objects. Unexpected internal values in
finding evidence are represented by an `unserialized_type` marker, not repr or
blind dataclass dumps. IDs, values and provenance may still be sensitive.
The output parent folder must exist. The runner refuses to overwrite
`context.json` or anything under the input documents folder.
On legacy Windows consoles, unrepresentable characters are escaped for display;
the UTF-8 JSON retains their original values.

Exit code 0 means assessment completed, including NOT_READY or REVIEW. Code 2
means a CLI, case-input or I/O error. For a local frontend, call
`domains.mca.workflows.case_assessment.assess_case()` and handle `CaseInputError`/`OSError`;
the returned JSON-safe dictionary is also the CLI's source of truth.

## Existing runtime scope

- AOC-4 exposes group-reporting applicability, not a separate standalone-form
  applicability assessment. The output says so rather than inferring one.
  The retained synthetic financial-statements PDF fails its structure check
  when used without the demo fixture's supplied section evidence. The case
  runner reports that FAIL; it does not recreate that supplied evidence.
- MGT retains other uniqueness limitations for repeated per-document or
  per-class rule evaluations; multiple supporting PDFs can trigger completeness
  REVIEW. This runner does not suppress them.
- ADT-1 ordinarily remains REVIEW without externally supplied review clearances;
  this JSON interface intentionally cannot manufacture those clearances.
- Extraction is deterministic and heuristic. Arbitrary layouts, OCR, ambiguous
  identities and unsupported events can require review. No portal submission or
  live legal verification occurs.

### MGT duplicate schedule-review finding

`evaluate_mgt_mandatory_completeness` counts stable rule IDs and has no subject-key
contract. Previously, each incomplete table and each conflict emitted another
`MGT7-STRUCT-EVIDENCE-001`, creating an engineering identity violation. The narrow
fix emits one REVIEW evaluation whose `evidence.issues` retains every document,
schedule, conflict and message. A case with incomplete schedules still requires
REVIEW; only the spurious duplicate-coverage review is removed. Genuine duplicate
evaluations remain rejected. No legal rule or readiness precedence changed.
