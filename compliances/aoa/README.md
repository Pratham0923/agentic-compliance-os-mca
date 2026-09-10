# AOA — Phase 1 + Phase 2 foundation

Typed Articles of Association document-readiness contracts only. All 42 preliminary
rules are `NOT_IMPLEMENTED`. There is no applicability, extraction, validation,
readiness, pipeline or UI integration. Completed compliance modules are unchanged.

`schema.py` uses inert Python dataclasses, following the repository convention.
Type annotations are a Python input contract, not runtime JSON validation/coercion.
Use `Fact`, `Schedule`, `DataState` and `Completeness` to distinguish unknown,
unresolved, missing, explicit zero, incomplete and not applicable. Empty lists do
not prove complete coverage. `CompanyClass` records private/public separately from
OPC and Section 8. Liability/share-capital structure selects no model automatically.

`AOACase.declared` contains company facts, article versions, article groups,
private-company restriction text, entrenchment, alteration/conversion/approval/
filing records and comparable MOA snapshots. Observed values belong separately in
`evidence.observations`, with document/page/article provenance and unresolved
conflicts. Declared/identified document types are separate. An SRN, order date,
registration date and claimed effective date are separate facts.

Article groups are recognisable categories, not mandatory headings. Whole/partial/
not-adopted/unknown model declarations are preserved without deciding statutory
default adoption. Custom clauses and malformed/inconsistent declarations remain
representable for later assessment. MOA snapshots only capture comparable facts;
the MOA engine is neither imported nor duplicated.

`document_profiles.json` contains ten inert profiles, including INC-34, distinct
Section 8 INC-31, amended articles and UNKNOWN. `rule_inventory.json` records stable
IDs, provenance, sources, intended outcomes and legal gates across 17 groups.
`sources.json` mirrors the curated legal manifest. Thirteen unresolved gates always
carry `NEEDS_LEGAL_REVIEW` and future `REVIEW` when material; no routing is executed.

See [legal verification](../../docs/legal/aoa/phase1_legal_verification.md) and
[source manifest](../../docs/legal/aoa/source_manifest.json). Legal clearance is
partial, with current law, special branches and portal behavior explicitly gated.

Synthetic fixtures in `tests/aoa_fixtures.py` and schema/registry tests exercise
storage, provenance, registry integrity and phase boundaries only. They do not
encode legal outcomes. Authoring scripts `scripts/aoa_fetch_sources.py` and
`scripts/aoa_build_registries.py` capture official bytes and reproduce registries;
the latter requires the retained source archives. Neither is runtime module code.

Validation: `python -m pytest -q`; parse every AOA JSON file; syntax/import checks;
`git diff --check`. Any later Phase 3+4 work requires separate authorisation and
must preserve review gates for every unresolved material legal branch.
