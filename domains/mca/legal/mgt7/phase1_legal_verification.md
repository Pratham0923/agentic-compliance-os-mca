# MGT-7 / MGT-7A: Phase 1 legal and form verification

Assessment date: **2026-09-05 (Asia/Kolkata)**. Scope: legal research and documentation only. No schema, validators, extraction profiles, runtime inventory, deadline engine or pipeline is authorised by this document.

**Outcome: a bounded official-source matrix is established; legal clearance is partial.** The latest prescribed forms actually retrieved are the forms substituted by G.S.R. 358(E), effective 2025-07-14. Current live MCA instruction kits and an exhaustive subsequent-amendment/circular chain were not obtained. Do not describe this as certification that every rule or portal requirement is current through the assessment date.

## Evidence standard and gate semantics

- `VERIFIED_OFFICIAL_TEXT`: the stated proposition was checked against a retained PDF downloaded from India Code or the Gazette. This status applies to that proposition and instrument, not all present-day applications of it.
- `VERIFIED_FORM_REQUIREMENT`: checked against the retained prescribed form, with page/section locators. Portal behaviour and unstated conditional triggers are not implied.
- `NEEDS_LEGAL_REVIEW`: unresolved source, temporal application, exception or interpretation. The affected future rule must emit `REVIEW`, never a guessed `PASS`, `FAIL` or `NOT_APPLICABLE`.
- An unresolved applicable mandatory item prevents `READY_FOR_FILING`. Existing error precedence may still produce `NOT_READY_FOR_FILING` if a separate blocking failure exists.
- Statutory obligation, prescribed-form requirement, legal interpretation and readiness policy are separate. No executable rules are created here.

Source IDs below resolve in [source_manifest.json](source_manifest.json). Retained PDFs are in [sources/](sources/). Page references are one-based PDF pages. The manifest records original URLs, hashes, sizes, page counts, access dates and verification limits.

## 1. Applicability matrix

| ID | Proposition / situation | Official basis | Result and boundary |
| --- | --- | --- | --- |
| APP-01 | OPC and small company use MGT-7A from FY 2020-2021 onwards; other companies use MGT-7 within this annual-return regime. | SRC-2021-159, p.23, substituted rule 11(1); SRC-2025-358, pp.35,48. | `VERIFIED_OFFICIAL_TEXT`. No extension of MGT-7A to every private company, start-up or MSME. |
| APP-02 | OPC is a company with one person as member. | SRC-ACT, section 2(62), p.23. | `VERIFIED_OFFICIAL_TEXT`. Establish legal OPC status; one observed shareholder is not sufficient proof. Conversion/effective-date disputes require review. |
| APP-03 | Small-company test excludes public companies and requires both capital and turnover conditions. Holding/subsidiary companies, section 8 companies and special-Act companies/bodies are excluded. Turnover refers to the immediately preceding FY's P&L. | SRC-ACT, section 2(85), p.26; thresholds below. | `VERIFIED_OFFICIAL_TEXT`. An associate/JV label is not itself one of these listed exclusions; assess actual relationships. |
| APP-04 | Company class/category and share-capital status are requested as at FY end. Names and office details have separate filing-date and FY-end columns. | SRC-2025-358, pp.35-36,49. | `VERIFIED_FORM_REQUIREMENT`. Do not compare every fact using today's master data. |
| APP-05 | How threshold changes, conversions and filing-date/FY-end differences determine small-company classification for a historical return. | APP-03/04 and dated notifications establish parts of the question; current explanatory kit not retrieved. | `NEEDS_LEGAL_REVIEW` when outcome depends on timing. Do not apply December 2025 limits retroactively merely because assessment occurs in 2026. |
| APP-06 | Listed-company classification includes prescribed exclusions; listed securities do not always establish statutory listed-company status. | SRC-ACT, section 2(52), p.21; SRC-2021-123, pp.2-3, rule 2A, effective 2021-04-01. | Base exclusions `VERIFIED_OFFICIAL_TEXT`; current SEBI-reference/successor-rule treatment for affected debt/preference/overseas-listing cases remains `NEEDS_LEGAL_REVIEW`. |
| APP-07 | Foreign-company, IFSC, producer, dormant, government, section 8, special-Act, insolvency/liquidation and other special regimes. | Scope facts must be established; exception instruments are not fully verified in this phase. | `NEEDS_LEGAL_REVIEW` for any proposed exemption, special deadline or signing route. No blanket exemption and no empty ready result. |

The rule-11 amendment is **dated 2021-03-05**, but the retrieved Gazette cover is **2021-03-08** and commencement is publication-based (SRC-2021-159, pp.1,23). Preserve notification date, publication date and covered financial years separately. Do not equate the notification's date with its publication date.

## 2. Small-company threshold timeline

Amounts below are inclusive upper limits and both tests must be met, subject to the exclusions. These are effective dates of threshold instruments, not an automated rule for selecting a return's classification date.

| Period | Paid-up capital | Turnover | Basis | Verification |
| --- | ---: | ---: | --- | --- |
| Before 2021-04-01 | Statutory baseline: INR 50 lakh | Statutory baseline: INR 2 crore | SRC-ACT, section 2(85). | Earlier amendment chain not completed. Historical applications `NEEDS_LEGAL_REVIEW`; do not extrapolate this row to every year since 2013. |
| 2021-04-01 to 2022-09-14 | INR 2 crore | INR 20 crore | SRC-2021-92, p.2: new rule 2(1)(t), express 2021-04-01 commencement. | `VERIFIED_OFFICIAL_TEXT` |
| 2022-09-15 to 2025-11-30 | INR 4 crore | INR 40 crore | SRC-2022-700, pp.1-2: publication-based substitution. | `VERIFIED_OFFICIAL_TEXT` |
| From 2025-12-01, subject to subsequent amendment verification | INR 10 crore | INR 100 crore | SRC-2025-880, pp.1-2: publication-based substitution. | `VERIFIED_OFFICIAL_TEXT` |

Keep the classification date, paid-up-capital date, turnover period, threshold version and return FY distinct. The supplied financial statement's reporting-year turnover is not automatically the statutory preceding-year turnover. First-year cases without a preceding P&L, threshold-transition cases and inconsistent period evidence are review-gated.

The statutory ceiling on the Government's prescribing power is not itself the operative historical threshold. Small-company thresholds also do not determine certification thresholds.

## 3. Deadline and filing-possibility matrix

| ID | Case | Established basis | Legal status / required future treatment |
| --- | --- | --- | --- |
| DATE-01 | Ordinary company: AGM actually held | Section 92(4): 60 days from AGM (SRC-ACT, p.70). | `VERIFIED_OFFICIAL_TEXT`. Use evidenced actual AGM; distinguish late AGM from late return. |
| DATE-02 | Ordinary company: no AGM held | Section 92(4): 60 days from when AGM should have occurred, with reasons statement (SRC-ACT, p.70). | `VERIFIED_OFFICIAL_TEXT`. Do not treat non-holding as filing impossibility. |
| DATE-03 | First AGM | Section 96(1): nine months from first FY close (SRC-ACT, p.71). | `VERIFIED_OFFICIAL_TEXT` for ordinary case. Validate first FY; no ordinary Registrar extension for first AGM. |
| DATE-04 | Subsequent AGM | Section 96(1): six months from FY close; inter-AGM gap at most 15 months; annual obligation also applies (SRC-ACT, p.71). | `VERIFIED_OFFICIAL_TEXT`. A universal September 30 assumption is insufficient. Exceptional FY/order cases require review. |
| DATE-05 | Registrar extension | Section 96(1): special reason, non-first AGM, extension no more than three months (SRC-ACT, p.71). Forms request GNL-1 SRN and extended date (SRC-2025-358, pp.36,49-50). | Base power verified. Application/SRN alone does not establish grant. Read actual order and its scope; unresolved overlap with inter-AGM/calendar-year constraints is `NEEDS_LEGAL_REVIEW`. |
| DATE-06 | OPC annual-return deadline | Section 96 excludes OPC; section 122 provides deemed-meeting mechanics (SRC-ACT, pp.71,81). MGT-7A AGM field is expressly inapplicable to OPC (SRC-2025-358, p.49). | **`NEEDS_LEGAL_REVIEW`**: no definitive OPC annual-return reference date established. Do not choose FY-end +180 days, +60 days, +240 days, September 30, November 28/29, or a member-resolution date without resolving the legal basis. |
| DATE-07 | Adjourned, disputed, NCLT-directed or late AGM after a prior no-AGM default | Ordinary provisions do not resolve every interaction. | `NEEDS_LEGAL_REVIEW`. Do not import AOC-4 adoption-based reset rules or erase prior default. |
| DATE-08 | Overdue ordinary annual return | Section 403(1), first proviso, permits delayed section-92 submission with additional fee, without removing other liability (SRC-ACT, p.230). | `VERIFIED_OFFICIAL_TEXT`. Lateness alone is not legal impossibility. Company status, orders or special restrictions may still need review. |
| DATE-09 | Fee relief / scheme / extension circular | Current operative circular package not retrieved. Search leads included FY 2024-25 relief and CCFS-2026; none accepted as an operative rule here. | `NEEDS_LEGAL_REVIEW` when relief is relevant/claimed. No fee amount, scheme eligibility, immunity or September 2026 relief date is activated. |
| DATE-10 | Boundary-day counting and special calendar cases | Calendar-day arithmetic must be reconciled with applicable statutory time-computation provisions and any specific relief. | Ordinary 60-day period verified; holiday/business-day shifts and month-end edge policy remain review-gated until verified. |

Future assessment must preserve statutory due date, any verified adjusted date, evaluation date, reference basis, days remaining/days late, late flag, legal filing possibility and readiness-policy effect separately. If a basis is unresolved, dates and lateness stay unknown; no zero-day or guessed-date fallback.

The earlier plan's blocking treatment of lateness is a **readiness policy**, not a statement of statutory impossibility. This phase does not implement or modify that policy. Fee relief must not automatically alter an AGM deadline or eliminate the historical late flag.

## 4. Signing and certification matrix

| ID | Situation | Verified result | Remaining boundary |
| --- | --- | --- | --- |
| SIGN-01 | Ordinary MGT-7, company secretary appointed | Director plus company secretary: SRC-ACT, p.69; SRC-2025-358, p.47. | `VERIFIED_OFFICIAL_TEXT` / `VERIFIED_FORM_REQUIREMENT`. Establish relevant identity, role and authority. |
| SIGN-02 | Ordinary MGT-7, no company secretary | Director plus company secretary in practice: statutory text read with two prescribed signature blocks, same sources. | `VERIFIED_OFFICIAL_TEXT` / `VERIFIED_FORM_REQUIREMENT`; ordinary case only. |
| SIGN-03 | OPC/small company, company secretary appointed | Company secretary signs; where none, director signs: section 92(1) proviso, SRC-ACT, p.69. MGT-7A has the corresponding single signature block, SRC-2025-358, p.58. | `VERIFIED_OFFICIAL_TEXT`. Do not impose MGT-7's two ordinary signers on MGT-7A. |
| SIGN-04 | Private company claiming start-up signing relaxation | Official MCA-indexed notification shows a modified section-92 proviso covering private start-ups. Full source/conditions and current recognition definition not retrieved. | `NEEDS_LEGAL_REVIEW`; see LEAD-PRIVATE. Start-up status alone does not grant MGT-7A eligibility. |
| SIGN-05 | Liquidator/IRP/RP signing | Prescribed forms include these designations: SRC-2025-358, pp.47,58. | Role fields verified; legal authority, displacement of normal signers and company-status requirements `NEEDS_LEGAL_REVIEW`. |
| SIGN-06 | Board authority declaration | Both forms request resolution number/date and declaration of authority: SRC-2025-358, pp.47,58. | `VERIFIED_FORM_REQUIREMENT`. No live DSC validation or filing action is in scope. OPC resolution mechanics need separate treatment. |
| CERT-01 | MGT-7 certification trigger | Section XV states listed company OR paid-up capital >= INR 10 crore OR turnover >= INR 50 crore: SRC-2025-358, p.45. Certification obligation also appears in section 92(2), SRC-ACT, p.70. | Thresholds `VERIFIED_FORM_REQUIREMENT`. Principal rule 11(2) text/current amendment chain was not fully retrieved: `NEEDS_LEGAL_REVIEW` for full rule-level clearance and measurement-date questions. |
| CERT-02 | Certification content and professional capacity | MGT-7 section XV contains detailed certification and professional particulars/DSC, pp.45-47. | `VERIFIED_FORM_REQUIREMENT`. Professional certification is distinct from ordinary return signing. An automated readiness result cannot provide the professional's certification. |
| CERT-03 | Separate uploaded MGT-8 required in every current case? | The 2025 MGT-7 integrates certification content; its attachment list differs from the 2021 form. | `NEEDS_LEGAL_REVIEW` for separate-PDF necessity/equivalence. Do not copy the 2021 standalone MGT-8 attachment check into 2025 forms. |
| CERT-04 | MGT-7A meeting certification thresholds | New small-company limits can overlap the certification thresholds printed in MGT-7. MGT-7A has no equivalent section XV block. | **`NEEDS_LEGAL_REVIEW`**. Absence of a field is not proof of a statutory exemption. Establish rule 11(2), any exemption/clarification and accepted compliance route. Do not auto-pass or mark certification not applicable. |

Example requiring CERT-04 review: a company otherwise qualifying as small under the new limits, with paid-up capital exactly INR 10 crore or relevant turnover meeting the certification threshold. The threshold conditions and measurement periods must be evaluated independently; this example is not an eligibility determination.

## 5. Prescribed form-version and disclosure matrix

| Version | Evidence | Status |
| --- | --- | --- |
| Pre-2021 forms / pre-FY-2020-21 MGT-7A request | Full historical chain not established. | `NEEDS_LEGAL_REVIEW`; no retrospective MGT-7A assumption. |
| 2021 substitution | SRC-2021-159, pp.1,23-46. Rule 11(1) specifies FY 2020-2021 onward for MGT-7A. | Verified historical baseline. Do not use its attachment list as current. |
| 2025 substitution, effective 2025-07-14 | SRC-2025-358, p.34; English MGT-7 pp.35-48, MGT-7A pp.48-59. Notification dated 2025-05-30; Gazette identifier CG-DL-E-04062025-263573. | **Latest verified prescribed version**; not proof of the current live portal build. |
| Current live kits, spreadsheet templates, validation behaviour and subsequent amendments | MCA kit endpoint attempts returned 403; exhaustive current package unavailable. | `NEEDS_LEGAL_REVIEW`. A 403 does not establish that a guessed kit URL exists. |

The following comparisons come directly from SRC-2025-358. They describe form content, not universal substantive exemptions. Unstated conditional logic must await the official kits.

| Area | MGT-7 | MGT-7A | Evidence / implication |
| --- | --- | --- | --- |
| Company identity | FY/filing-date columns, CIN, PAN, contact information, coordinates; starred office photograph | Same core additions | pp.35,49. Office photograph is a prescribed requirement, not optional corroboration. Future evidence support cannot be exclusively text PDF. |
| Filing type | Original/revised; previous same-FY MGT-7 SRN | Original/revised; previous same-FY MGT-7A/MGT-7 SRN | pp.35,49. Revision eligibility, replacement effects and portal restrictions remain review-gated. |
| AGM | Held/date/due date/extension/GNL-1 SRN/reasons | Same branch, explicitly not applicable for OPC | pp.36,49-50. Reasons can be represented within the form; a separate reasons PDF is not established solely by section 92(4). |
| Business and group | Activities; holding/subsidiary/associate/JV | Activities; associate/JV block not applicable for OPC | pp.36-37,50. Do not copy MGT-7 group disclosure scope wholesale. |
| Capital and securities | Classes, movements, physical/demat breakup, split/consolidation, transfers, debentures, other securities | Classes and debentures; several movement/transfer/other-security blocks expressly not applicable for OPC | pp.37-40,51-54. Exclude only the specific labelled OPC blocks, not all capital evidence. |
| Indebtedness | Summary under debentures covers the three debenture categories | Debenture balances/movements; no matching general indebtedness summary | pp.39-40,53-54. Do not restore historical all-borrowings disclosure or a general charges register as mandatory return data. Certification may still concern borrowings/charges (p.46). |
| Turnover / net worth | Both starred | Both starred | pp.40,54. Net worth was missing from the preliminary context discussion and must be considered in later design. |
| Shareholding | Promoter/non-promoter classes, gender-wise holder counts, FII detail | Promoter/non-promoter pattern marked not applicable for OPC; holder counts retained | pp.40-42,54-55. Gender/class denominators and conditional visibility need exact mapping. |
| Directors / KMP | Separate Board composition, FY-end persons and changes; post-FY cessation column | No equivalent comprehensive directors/KMP section in this prescribed abridged form; director attendance and remuneration remain | pp.42-44,56-57. Keep MGT-7A internal corroboration separate from legally required form fields. |
| Meetings | Member, Board, committee and director attendance tables | Member/Board/director attendance blocks expressly not applicable for OPC; no separate committee table equivalent | pp.43-44,56. Form non-disclosure is not a universal exemption from meeting law. |
| Remuneration | Directors and KMP categories | Directors/MD/WTD/manager categories | pp.44-45,56-57. Do not require all MGT-7 KMP remuneration columns for MGT-7A. |
| Compliance, penalties, compounding | Present | Present | pp.45-46,57-58. Nil is explicit; missing evidence is not nil. |
| Holder attachment | Spreadsheet-template attachment slot | Spreadsheet-template attachment slot | pp.45,58. Exact template, exemptions and upload mechanics unresolved. |
| Transfer attachment | Separate transfer-detail slot | Transfer-detail slot, block not applicable for OPC | pp.39,53. Conditional on actual disclosed transfers; resolve nil-case mechanics. |
| Designated person | Rule 9(4) declaration, name and DIN/PAN/membership identifier | Same | pp.47,58. Field verified; full designation/default-person/change requirements need underlying rule verification. |

Neither 2025 attachment list independently proves that an AGM extension approval PDF or standalone MGT-8 PDF is always mandatory. Orders/certification can still be necessary evidence for readiness. Registers, financial statements, Board records and prior returns are not all mandatory MCA attachments merely because they support cross-validation.

## 6. Open legal-review register

Every row below has status **`NEEDS_LEGAL_REVIEW`** and future outcome **`REVIEW`** when material to the assessed case.

| Gate | Unresolved issue | What closes it |
| --- | --- | --- |
| LR-01 | OPC annual-return reference date/deadline, including section 122 interaction | Current official OPC instructions/clarification and reconciled statutory interpretation; do not substitute AOC-4 rules. |
| LR-02 | Classification date and preceding-FY treatment for transitions, first year and historical late returns | Official instruction/clarification or documented legal review fixing the precise temporal test. |
| LR-03 | Full current rule 11(2), threshold measurement period, MGT-7A overlap, certification route | Retrieved operative rule chain and applicable clarifications/exemptions. |
| LR-04 | Live current instruction kits, holder/transfer templates and conditional attachments | Official package with version/date and field-level comparison to G.S.R. 358(E). |
| LR-05 | No later amendment / operative circular assurance through 2026-09-05 | Complete official notification/circular check; a search with no results does not prove absence. |
| LR-06 | Relief for FY 2024-25 and reported CCFS-2026 developments | Official circulars, annexures and FAQ; map scope, dates, fees, default consequences separately. |
| LR-07 | Special-company exemptions, including start-up signers, IFSC, government, section 8 and producer cases | Full applicable notification and conditions, including recognition and prior-default conditions where relevant. |
| LR-08 | IRP/RP/liquidator authority and revised returns | Relevant official authority and current instructions; no automatic ordinary-company signing assumptions. |
| LR-09 | Adjournment/NCLT/disputed AGM and unusual extension chronology | Applicable order and resolved reference-date interpretation. |
| LR-10 | Statutory time-computation edge cases | Verify governing counting provisions; no presumed holiday rollover. |
| LR-11 | Consolidated Act's section 92(3) freshness | Retrieved PDF p.70 still contains extract-in-Board-report wording. Reconcile amendment and commencement before any website/MGT-9 rule; do not change AOC-4 in this phase. |
| LR-12 | Current rule 9 designated-person details and detailed listed-company exclusions | Full operative underlying rules/amendments; form labels and 2021 text alone do not resolve every current case. |

## 7. Retrieval record and limits

Seven official PDFs were retained. The browser initially failed on Gazette and old India Code endpoints. Direct Windows HTTPS requests successfully retrieved the Gazette PDFs and consolidated Act. A new official India Code bitstream endpoint supplied the 2021 amendment and two definition amendments. TLS verification was not disabled.

Old MCA URLs for the 2021 amendment, principal Chapter VII rules, private-company exemptions and IFSC exemptions returned 403. The old India Code upload URL timed out; its Act index returned 404. The principal rules' new India Code item was discovered, but its original bundle yielded no downloadable file in the inspected response. This does not prove the rule was repealed or that no official copy exists elsewhere.

Two candidate current instruction-kit endpoints under MCA's instructionkits directory also returned 403. They remain attempted locations, not verified publication URLs. Third-party mirrors/indexes were used only to locate official endpoints and identify questions for review; they are not accepted legal authority in this record. Search-only official leads are listed separately in the manifest and cannot silently promote a rule to verified.

## 8. Phase boundary and review checks

This phase adds only this research record, its source manifest and official evidence PDFs. No compliance module or executable legal rule has been created. No schema/implementation phase is started by completing this document.

Documentation checks: confirm each retained PDF parses, hashes match the manifest, source URLs use official hosts, IDs are unique, page locators are within the retained documents, and every unresolved gate is explicitly identified. No runtime tests are needed for these documentation-only additions.

Before later implementation, convert only verified propositions into candidate rules, carry all material review gates forward, and separately agree any limited supported-case scope. Partial official verification must not become a blanket filing-ready conclusion.
