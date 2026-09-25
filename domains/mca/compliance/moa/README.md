# MOA — Phase 1 + Phase 2 foundation

This package contains a typed memorandum/company-structure foundation and
preliminary legal metadata for a deterministic document-readiness prototype.
It implements bounded applicability/structure facts, alteration classification,
document intake and independent extraction. It does not implement clause
validators, mandatory evaluation or readiness. It is not integrated into either
runner. No AOA module is included.

See [legal verification](../../domains/mca/legal/moa/phase1_legal_verification.md) and
[source manifest](../../domains/mca/legal/moa/source_manifest.json). Legal clearance is
**PARTIAL**: 13 material review gates remain explicitly represented.

## Contract

`schema.py` uses Python dataclasses and enums, consistent with the repository's
typed engineering approach. It stores typed Python values; it is not a JSON
parser or a runtime type/legality validator. Construction performs no legal
calculations or decisions.

`MOAContext.declared` contains `Company`, one primary `Memorandum`, optional
related memoranda and an alteration schedule. `CompanyClass`, `LegalStructure`,
OPC/section 8 status and share-capital facts are independent. They may conflict;
a future evaluator must detect that rather than silently normalize it away.
The five Schedule models are distinct from document forms such as INC-33 and
INC-13. Legal regime and evaluation dates are explicit.

The memorandum has name, State, objects, liability, capital and subscription
groups. Money uses `Decimal`; class amounts, counts, face values and stated
totals are stored without calculating consistency. Subscribers, share
commitments, witnesses, entity authority and OPC nominees have separate models.

Alteration records identify previous/amended memorandum, branch, resolution,
approval/order, filing, registration and claimed effective date. Filing is not
registration. The capital branch is distinguishable from section 13 alterations,
and directed name rectification from voluntary name change. Structural validity
does not establish procedural alteration effectiveness.

`documents` stores supplied/declared identity independently of identified type.
`evidence` stores observations, raw text, candidates, confidence, references and
unresolved conflicts; it never populates itself from declarations. `Fact` and
`Schedule` preserve UNKNOWN, MISSING, NOT_APPLICABLE and completeness. Defaults
are conservative, including an empty schedule with unknown completeness.

`applicability` and `alteration_assessment` remain schema placeholders; the Phase
3 functions return separate deterministic assessment objects and never write
final findings or readiness.
`findings` can hold the existing shared `Finding` type but starts empty. Every
legal gate defaults to NEEDS_LEGAL_REVIEW, unknown relevance and intended REVIEW
when material. No schema construction returns PASS/FAIL or readiness.

## Metadata and fixtures

- `sources.json`: 19 reviewed official source entries, five model mappings and
  13 gates, mirrored from the legal package. Source currentness remains partial.
- `document_profiles.json`: 11 declarative profiles separating statutory,
  prescribed-form and product-evidence requirements. No profile is an evaluator.
- `rule_inventory.json`: 49 stable IDs in 16 groups; **0 IMPLEMENTED,
  49 NOT_IMPLEMENTED**. Outcomes are design semantics only. NA is an alias for
  the existing NOT_APPLICABLE outcome.
- `tests/moa_fixtures.py`: 19 synthetic examples, including all five models,
  private/public/OPC, section 8, defective clauses, capital mismatch, subscriber
  insufficiency, object/interstate alteration and unknown facts. “Valid” labels
  describe intended fixture structure, not legal clearance or readiness.

Later phases must use PASS, FAIL, REVIEW and NOT_APPLICABLE with the shared
READY_FOR_FILING, NOT_READY_FOR_FILING and REVIEW_REQUIRED engine. Material
unknown law or evidence must never become an automatic pass or exemption.

Authoring utilities `scripts/moa_fetch_sources.py` and
`scripts/moa_build_registries.py` capture official sources and reproduce reviewed
metadata. They are not imported by compliance runtime code. Rebuilding metadata
does not re-verify law; review the source propositions when changing captures.

Run `python -m pytest -q tests/test_moa_schema.py tests/test_moa_registries.py`
for the storage and metadata contracts. Full regression is `python -m pytest -q`.
Phase 3 + Phase 4 can be combined only within the documented gated scope after
explicit authorization; they have not started.
