# MOA Phase 1 legal verification

Verification date: **2026-09-09**. Legal clearance: **PARTIAL / NEEDS_LEGAL_REVIEW**.

This package verifies the propositions identified below against retained official
instruments. It supports a deterministic memorandum/document-readiness prototype.
It does not certify incorporation, filing acceptance, signatures or legal validity.
Phase 2 stored facts only. Phase 3/4 now provide bounded applicability,
structure, alteration classification, intake and extraction helpers; they do not
implement clause validity, full alteration effectiveness, mandatory completeness
or readiness.

## Authority and verification method

The [source manifest](source_manifest.json) records official URL, authority,
notification and publication dates, commencement where verified, actual retrieval
timestamp, SHA-256, bytes, physical PDF page locators, verified propositions,
amendment notes and review status. Source IDs below resolve there and in
[the module source registry](../../../domains/mca/compliance/moa/sources.json).
All retained instruments come from India Code or the Gazette; the supporting
consultation observation comes from PIB. Commercial summaries are not authority.

The 19 reviewed source entries represent 18 distinct PDFs: the Act and its
Schedule share one retained file. Additional downloads and India Code catalog
responses are preserved as supporting captures, **not** automatically verified
law. Failed MCA downloads remain in the retrieval audit. The separate Schedule
download failed, but the complete A-E memorandum models were recovered in the Act.

Publication metadata distinguishes the Gazette issue heading from the electronic
Gazette identifier. They can differ. Notification date is not automatically the
effective date. Null commencement means provision-dependent or unresolved, not
immediate applicability. The India Code catalog incorrectly labels the 2023
G.S.R. 42(E) instrument as 2013; the retained Gazette establishes its identity.

## Statutory basis and structural scope

Section 3 establishes formation classes and minimum subscribers: seven for a
public company, two for a private company, one for an OPC (a private company).
These are formation requirements, not a rule requiring the current membership
of an existing company to reproduce its original subscriber sheet. Limited by
shares, limited by guarantee and unlimited are separate legal structures.
Section 4(6) requires the applicable Schedule I memorandum form. Section 7(1)(a)
requires the duly signed memorandum for registration. [MOA-S01, PDF pp.27-30]

Section 10 addresses the binding effect of the registered memorandum on company
and members, including member money obligations. A structurally plausible draft
does not establish registration or commencement-of-business compliance under
section 10A. Full MCA incorporation processing is outside this module.
[MOA-S01, p.33]

| Established legal structure | Schedule I model | Capital/share commitments | Liability structure |
|---|---|---|---|
| Limited by shares | Table A | Required | Amount unpaid on shares |
| Guarantee without share capital | Table B | Not required as share-capital clauses | Specified guarantee undertaking |
| Guarantee with share capital | Table C | Required | Guarantee undertaking plus applicable capital structure |
| Unlimited without share capital | Table D | Not required as share-capital clauses | Unlimited |
| Unlimited with share capital | Table E | Required | Unlimited |

This mapping is verified in [Schedule I, MOA-S02](sources/act.pdf), physical
pp.253-258. Private/public status alone does not select a table. OPC is an overlay:
the retained A-E models contain conditional OPC subscription/nominee portions;
Table A must not be selected merely because the company is an OPC. Current OPC
eligibility and execution mechanics remain gated.

Section 8 is also an overlay. Rule 19(2) prescribes INC-13; the 2023 electronic
INC-13 expressly offers Tables A/B/C for section 8/Part I section 8 structures.
INC-13 is a document form, not an additional Schedule I table. Unlimited section 8
or other nonordinary combinations must not be inferred supported from this form.
[MOA-S03 p.114; MOA-S10 pp.194-196]

## Clause requirements

**Name.** Section 4(1)(a) prescribes Limited for a public limited company and
Private Limited for a private limited company, with a section 8 exception.
This is not a universal suffix rule for unlimited companies. Section 4(2)-(5)
addresses prohibited/undesirable names, government association, reservation and
approval. The 2019 replacement rules 8/8A/8B govern resemblance, undesirable
names and restricted expressions; rule 8A(1)(u) includes section 8 descriptors
such as Foundation and Association. Exact live MCA availability, trademark
search and unrestricted acceptance of a proposed name cannot be established
from the memorandum alone. [MOA-S01 pp.28-29; MOA-S19 pp.7-11]

Section 12(3)'s OPC proviso addresses the words One Person Company in brackets
below the name wherever it is printed, affixed or engraved. It does not establish
an exact universal inline `(OPC)` string validator for the MOA. Preserve the
approved name and the display/marker facts separately. Reservation extensions
under rule 9A and name-change default/cure conditions under rule 29 also prevent
simple date-only approval assumptions. [MOA-S01 p.34; MOA-S04 p.11; MOA-S18 p.3]

**State.** Section 4(1)(b) requires the State in which the registered office is
to be situated. A full street address is not the statutory State clause.
Separate section 12 address evidence and a change of Registrar within the same
State must not be conflated with an interstate MOA alteration. [MOA-S01 pp.28,33-35]

**Objects.** Section 4(1)(c) and Schedule I use objects for incorporation and
matters considered necessary in furtherance. Preserve both text groups. Do not
impose the historical 1956 main/ancillary/other-object structure on a current
memorandum, or mechanically reject an old registered memorandum for retaining
it. Do not invent minimum text lengths, commercial feasibility scores, an
exhaustive activity whitelist or a subjective lawfulness classifier. Any future
red flag needs its own authoritative predicate and review treatment where
context is uncertain. [MOA-S01 p.28; MOA-S02 pp.253-258]

**Liability.** Section 4(1)(d) requires limited/unlimited liability to be stated.
Limited-by-shares liability is limited to unpaid amounts on the shares.
Guarantee structures require the member's maximum contribution and undertaking
covering winding up while a member or within one year afterwards, qualifying
prior debts/liabilities, winding-up costs and contributory adjustment. Tables B
and C must preserve that structure; Tables D and E state unlimited liability.
Sections 4(7)/13(11) prohibit a guarantee/no-capital provision conferring a
divisible-profit right on a nonmember. [MOA-S01 pp.28-29,35; MOA-S02]

**Capital.** Section 4(1)(e) applies to a company having share capital: capital
amount, division into shares of fixed amount and subscriber commitments must be
represented. Each applicable subscriber takes at least one share and indicates
the count. Store authorised capital, classes, share counts, face values,
currencies, stated class amounts and totals independently. Future arithmetic is
a derived check, not a new statutory minimum-capital requirement. It must not
equate authorised capital, subscribed capital and paid-up capital. Complex
class rights/preferences and capital conversion remain review-gated.
[MOA-S01 p.28; MOA-S02; MOA-S10 pp.266-267]

**Association/subscription.** Models record subscribers' intention to form the
company and, where applicable, take the indicated shares. No-capital structures
do not acquire a share-subscription requirement merely because the parser has
a share table. The company class determines formation minima; share-capital
status determines share commitments. [MOA-S01 pp.27-28; MOA-S02]

Rule 13 requires subscriber particulars and execution in the presence of a
witness who attests and records identifying particulars. It has distinct
thumb-impression/contents-explained, body-corporate/LLP authority and foreign
execution branches. The 2016 amendment permits typed/printed particulars; it
does not dispense with authentication. Foreign notarisation, apostille,
consular authentication and relevant visa conditions require the correct
case branch, not one universal witness regex. A digital-signature field is
evidence to inspect, not proof of a valid DSC. [MOA-S03 pp.112-113; MOA-S04 p.10]

The 2018 declaration amendment and 2022 foreign investment/security declarations
belong to incorporation mechanics. They are not universal standalone MOA clauses.
Historical affidavit/form assumptions must be reconciled with the substituted
2023 forms. Full foreign investment/security law is not verified here.
[MOA-S17 p.2; MOA-S15 pp.6-9; MOA-S10]

**OPC.** Sections 3 and 4 require nominee particulars and prior written consent
for the statutory succession arrangement. A nominee change is expressly not
an alteration of the memorandum. The 2021 amendment removed resident-only
eligibility for Indian citizens; do not apply the original rule 3 unchanged.
The 2023 changes place the nominee consent declaration in INC-32 SPICe+ and
omit INC-3. Other eligibility, subsequent INC-4 events and foreign execution
remain gated. [MOA-S01 pp.27-28; MOA-S08 pp.9-10; MOA-S10 pp.162-164]

## Alteration branches and evidence boundaries

Original structural completeness and subsequent alteration effectiveness are
different assessments. Store previous/amended memorandum IDs, changed clauses,
resolution kind/date, approvals and conditions, filing acknowledgement,
registration evidence, fresh certificate and claimed effective date separately.

| Branch | Verified statutory relationship | Proposed prototype boundary |
|---|---|---|
| Voluntary name alteration | Section 13 special resolution; written Central Government approval, with the specified Private addition/deletion conversion exception; effective on fresh certificate | Structural comparisons may be supported later; approval, delegation and effectiveness remain gated |
| Directed name rectification | Section 16 direction and ordinary-resolution route; default allotment under rule 33A | Separate branch; never impose section 13 special resolution universally |
| Interstate office | Section 13(4)-(7) approval, creditor interests and registration of order with both Registrars, followed by fresh certificate | Store and compare evidence; unresolved current process or order conditions require REVIEW |
| Same-State address/different Registrar | Section 12 and rule 28, distinct from changing the State clause | Separate facts and scope; do not invent an interstate MOA requirement |
| Objects | Section 13 resolution and registration; subsections (8)-(9) additional public-money requirements as applicable | Public-proceeds facts and effectiveness are explicit gates |
| Capital | Section 13(1) expressly saves section 61; applicable articles authority/general-meeting action, section 64 notice and altered memorandum | Do not apply section 13 registration dependence to every section 61 change; no full SH-7/PAS validator |
| Other liability/conversion | Specific statutory/conversion route needed; section 18/65 and rule 37 may be relevant | REVIEW pending a separate branch-specific source package |

[MOA-S01 pp.34-36,53,55; MOA-S04 p.11; MOA-S06 pp.9-11; MOA-S09 pp.3-4]

For section 13 alterations, section 13(10) requires registration before effect;
name changes additionally have the express fresh-certificate condition.
Section 15 requires alterations to be noted in every copy. A filed application,
resolution, director declaration or proposed amended text is not registration.
Do not infer an effective date when evidence is absent. [MOA-S01 pp.35-36]

For companies that raised money through a public prospectus and retain unutilised
amounts, section 13(8) adds special-resolution, publication/website and dissenting
shareholder exit protections. Rule 32 adds disclosures including amounts raised,
used and remaining, proposed use, reasons/impact and inspection information,
with its prescribed resolution/publication process. The complete current SEBI
exit regime and interaction with current voting exemptions are not retained;
this branch remains REVIEW. Unknown public-money facts are not NO.
[MOA-S01 p.35; MOA-S03 p.119]

The interstate chain includes the 2017 replacement rule 30, 2019 circulation
amendment, 2023 digital-process amendments and G.S.R. 790(E)'s conditional
insolvency/new-management exception. It is not sufficient to apply the original
2014 rule 30. Rule 31's order-filing mechanics and current delegations also need
case-specific verification. RD-1 was substituted in 2023 and again effective
2025-09-15; it is not itself an MOA. [MOA-S03; MOA-S06; MOA-S10-S12; MOA-S14; MOA-S16]

## Prescribed e-MOA and physical evidence

The 2016 rule 38 amendment establishes the SPICe/e-MOA INC-33 mechanism and
subscriber/witness digital signatures. The latest **obtained** prescribed
INC-33 is in G.S.R. 42(E), effective 2023-01-23. It contains Tables A-E, name,
State, objects/furtherance, alternative liability/capital portions, subscriber
and witness details, nominee fields and a first-subscriber-sheet attachment.
It also contains an amendment declaration signed for the board: it must not be
described as exclusively an original-incorporation form, nor treated as
superseding section 13 approval/registration. [MOA-S05 pp.15-16; MOA-S10 pp.266-267]

The same notification substitutes electronic INC-13 for section 8 and omits
INC-3/14/15. A blanket claim that section 8 always requires physical MOA because
an older FAQ said so would be outdated. [MOA-S10 pp.162-164,194-196]

Physical execution remains a fact type under rule 13 and historical/existing
document evidence. Official MCA search-index observations mention attachment
routes for more than seven subscribers and some foreign subscribers. The full
current kit/FAQ downloads were denied, so those precise portal exceptions and
any current version requirements are **not legally cleared here**. They must
not become executable hard-coded limits from snippets. No live portal submission,
name query or DSC execution was attempted. [MOA-LR-08; manifest retrieval audit]

## Section 8 statutory/form inconsistencies

The retained 2023 INC-13 clause 6 refers to prior approval by the Registrar;
section 8(4)(i) names Central Government prior approval. Delegation may explain
the authority relationship, but no case-independent reconciliation is assumed.
The same form's dissolution clause still refers to the section 269
Rehabilitation and Insolvency Fund, while the consolidated section 8(9) refers
to the Insolvency and Bankruptcy Fund under section 224 of the IBC.
This is a material form/statute inconsistency, not a reason to encode obsolete
wording as a statutory requirement. [MOA-S10 pp.195-196; MOA-S01 pp.31-32]

Section 8 objects, income application, dividend prohibition, licence conditions,
alteration approvals and current accepted form wording therefore remain
**NEEDS_LEGAL_REVIEW**. Code or a prescribed form's existence cannot clear this
gate. The preliminary rules preserve the baseline statutory propositions and
the unresolved overlay separately.

## Material legal review gates

| ID | Unresolved scope that requires future REVIEW |
|---|---|
| MOA-LR-01 | Case-date current-law coverage; incomplete amendment/consolidation chain and publication boundaries |
| MOA-LR-02 | 1956/earlier and special historical memorandum regimes |
| MOA-LR-03 | Section 8 licence, special wording, authority and statutory/form inconsistencies |
| MOA-LR-04 | OPC eligibility, nominee and current electronic mechanics |
| MOA-LR-05 | Multiple share classes, rights and complex capital |
| MOA-LR-06 | Branch-specific alteration registration/effectiveness |
| MOA-LR-07 | Interstate/Registrar jurisdiction, orders and current procedure |
| MOA-LR-08 | Current e-MOA version, portal validation and physical attachment routes |
| MOA-LR-09 | Special classes, exemptions, foreign/security restrictions and Part I registration |
| MOA-LR-10 | Name authority, availability, restricted names and approval/rectification evidence |
| MOA-LR-11 | Public-prospectus unutilised proceeds, disclosures and SEBI exit mechanism |
| MOA-LR-12 | Witness, entity/foreign execution and signature authentication |
| MOA-LR-13 | Liability alteration and conversion |

All gates default to unknown relevance, NEEDS_LEGAL_REVIEW and intended REVIEW
when material. Phase 2 does not execute routing. Later applicability must
establish irrelevance or obtain supported clearance; silence cannot bypass a
gate. Future readiness must reuse the shared outcomes and block unqualified
READY_FOR_FILING for unresolved material law.

The full 2020 SPICe+ amendment and intervening G.S.R. 411(E) of 2024 were not
obtained. The latter is identified in the retained 2025 Gazette footnote; it
must not be confused with the obtained 2019 notification of the same number.
The 2025 instruments obtained change ACTIVE/RD-1 forms, not the MOA clauses.
PIB's April 2026 draft consultation is an observation only; absence of a final
instrument in this search is not proof that none was enacted. These gaps prevent
an exhaustive current-law or portal certification. [MOA-S13-S14; manifest]

## Phase 2 handoff

The typed context is centred on the memorandum plus legal structure, with
declared model/form facts separate from an unimplemented applicability
assessment. Evidence observations retain document/page/subject references,
raw text, confidence and conflicts without rewriting declarations. Unknown,
missing, zero and not applicable remain distinguishable; an empty list is not
automatically complete evidence.

The preliminary inventory contains **49 rules, all NOT_IMPLEMENTED**. Consistency
labels describe the requirement design only, not an implemented legal audit.
The eleven profiles distinguish statutory requirements, form requirements and
product evidence needs. Nineteen synthetic fixtures are schema examples, not
legal pass/fail results.

Phase 3 + Phase 4 may be combined next for bounded applicability/intake and
independent extraction, provided unsupported regimes and material legal gaps
remain review-gated. Full alteration/legal readiness cannot be claimed from
this package. Phase 3 requires a separate user instruction and has not started.
