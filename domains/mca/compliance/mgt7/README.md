# Annual-return contract (Phase 2)

`AnnualReturnContext` is shared by MGT-7 and MGT-7A. It stores declarations,
independent extracted observations, document records, and unevaluated decision
placeholders. It does not select a form or compute a deadline. Form-specific
requirements belong to later rules, not inheritance or constructor checks.

Use `Fact(PROVIDED, Money(Decimal("0")))` for a known zero. `MISSING`, `UNKNOWN`
and `NOT_APPLICABLE` are separate states. A schedule is a declared nil schedule
only when explicitly `PROVIDED` and `COMPLETE` with no rows; an empty default
schedule supplies no such evidence. Optional scalar dates/identifiers use `None`
for absence, with surrounding state fields where legal meaning differs.
These are typed Python dataclasses, not a JSON parser or runtime validation layer.
Only Money enforces its Decimal representation; do not construct Decimal from a
float. Monetary values retain currency and units, and percentages retain their
denominator. Serialization and input validation remain future work.

Holdings identify share classes and an ordered list of joint members. Distinct
paid-up lots can be separate holdings. Opening/closing balances and individual
movements are independent facts; transfers/transmissions do not automatically
change issued capital. Director and KMP records share a personnel structure;
DIN is optional, and roles and population changes are explicit. Meeting rows,
eligible populations, attendance, and declared counts retain separate completeness.

Core `DocumentRecord` and `ExtractedField` are reused unchanged. DocumentRecord's
legacy boolean flags are intake metadata, not resolved legal applicability or
attachment obligations. Evidence references identify document IDs or observation
keys; multiple extracted candidates keep their original provenance. No confidence
merging occurs here, and observations must not overwrite declarations.

`sources.json` snapshots the Phase 1 manifest and all twelve unresolved issues.
Every context starts with all twelve gates, unknown relevance, immutable
`NEEDS_LEGAL_REVIEW` status and a future `REVIEW` outcome when material. This is
metadata, not executed routing. Do not remove gates or infer irrelevance from
missing data. Both placeholders start as `NOT_IMPLEMENTED`; Phase 3 functions
populate them with deterministic results or explicit review metadata.
The prescribed form version is explicitly supplied; the live kit is not assumed
verified. `LEGAL_VERIFIED` inventory entries describe only a bounded Phase 1
proposition, never an implemented validator or complete current-law clearance.

Evidence profiles distinguish product inputs, mandatory/conditional attachments,
internal comparisons and supporting records. Only the office photograph is marked
as a legally mandatory attachment, scoped to the verified 2025 prescribed forms.
No blanket standalone MGT-8, no-AGM reasons PDF or extension-order attachment is
required by this foundation. The fixtures are synthetic declarations, not complete
filing examples or assertions that unresolved legal questions have been settled.

Before Phase 3, approve the form-specific branches over this common contract and
the policy for material unresolved gates. Legal resolution is still needed for
OPC deadlines, threshold timing, certification overlap, live kits, subsequent
amendments, filing relief, special exemptions, exceptional signers/revisions,
exceptional AGM chronology, time computation, section 92(3), and designated-person
and listing details. Unresolved branches must remain review-gated. Lateness and
filing possibility must be evaluated separately; no policy is encoded here.
