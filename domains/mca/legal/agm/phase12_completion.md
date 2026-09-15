# AGM Phase 1 + Phase 2 resumption audit

Assessment date: 8 September 2026.

Before any edit, `git status --short` showed only untracked AGM directories,
four AGM authoring/retrieval scripts and scripts bytecode. `git diff --stat`
was empty because that work was untracked. No repository reset or source
retrieval rerun was performed.

| Approved deliverable | At resumption | Final status |
|---|---|---|
| Legal verification report | COMPLETE with explicit open legal gates | Preserved |
| Source manifest and usable official sources | COMPLETE with rejected/failed sources distinguished | Preserved; hashes checked |
| Full current-law clearance, including operative SS-2 | PARTIAL | PARTIAL; NEEDS_LEGAL_REVIEW gates retained |
| Six AGM module/schema/registry/README files | COMPLETE, verification pending | COMPLETE, verified |
| AGM fixtures | NOT STARTED | COMPLETE, nine factory scenarios |
| AGM schema and registry tests | NOT STARTED | COMPLETE, 17 passing cases |
| Final regression and artifact checks | NOT STARTED in resumed evidence | COMPLETE |

The existing legal report covers applicability; first/subsequent AGM timing;
six/nine/fifteen-month and annual obligations; Registrar extensions; day/time/place;
notice and shorter-notice consent; Section 102; quorum; chair/proxy/representatives;
voting/resolutions; minutes; adjournment; default; and SS-2 status/applicability limits.
Its topic-level verified propositions and ten unresolved gates remain authoritative
for this package. COMPLETE describes delivery, not an unconditional legal opinion.

Retained manifest: 16 VERIFIED_WITH_LIMITS source records (Act, Gazette amendments
and exemptions, and six ICSI rules-text reproductions), three rejected metadata/
content mismatches, two non-operative AGM sources, one version-observation record,
and two unresolved full-authority records. Two application shells are separately
rejected. Thirteen failed retrieval attempts remain logged, including original
Act/exemption URLs later recovered or reused, base Rules, SS-2 and VC circulars.
No completed retrieval was repeated and no new legal authority was promoted.

New files in this resumption:

- `tests/agm_fixtures.py`
- `tests/test_agm_schema.py`
- `tests/test_agm_registries.py`
- `domains/mca/legal/agm/phase12_completion.md`

All six requested `domains/mca/compliance/agm/` files already existed and were preserved,
as were `phase1_legal_verification.md`, `source_manifest.json`, the source directory,
and the four AGM source/registry scripts. The inventory has **41 rules across
17 groups**, all `NOT_IMPLEMENTED`; ten document profiles remain preliminary.

Validation: `python -m pytest -q` passed **450 tests**, including **17 AGM tests**.
All **37 AGM JSON files** parsed; all **nine AGM Python files** passed AST syntax
checks; AGM package/schema imports passed; retained artifact hashes and sizes
matched the manifest; `git diff --check` passed. Test-generated changes to tracked
bytecode were restored. No existing compliance source or runner was changed.

Phase 3 + 4 can begin only as a separately authorised bounded implementation that
preserves material legal-review gates. Unrestricted AGM readiness is not cleared:
full SS-2, current virtual authority, amendment completeness, class/exemption,
historical relief, venue, time/extension, adjournment and disputed-fact issues
remain open. Neither phase has started; no applicability, deadlines, extraction,
validators or readiness logic was implemented.
