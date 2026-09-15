# ADT-1 Phase 1 legal verification

Assessment: 2026-09-07, Asia/Kolkata. Legal clearance: **PARTIAL**.
Purpose: deterministic pre-filing readiness, not MCA submission or a legal opinion.
Phase 1 is complete as an evidence package with explicit unresolved questions; it is
not complete legal clearance. No applicability/deadline executable logic is authorized
by this document. All material unresolved questions must later produce REVIEW.

## 1. Sources and retrieval quality

The authoritative artifact register is [source_manifest.json](source_manifest.json).
PDF page numbers below are one-based. Only official sources support legal propositions.

| ID | Material inspected | Evidence quality |
|---|---|---|
| ADT-S01 | India Code Companies Act consolidated PDF; pp. 81, 96–100, 230 | Existing official repository copy, originally retrieved 2026-09-05; copied without alteration. Consolidation is not blanket proof of current law. |
| ADT-S02 | G.S.R. 246(E), 31 March 2014; principal Audit and Auditors Rules, English pp. 13–17 | Official India Code PDF downloaded; historical principal text, reconcile amendments. |
| ADT-S03 | G.S.R. 432(E), 7 May 2018; Rule 3 ratification omissions and Rule 9 omission | MCA-host indexed text inspected; direct PDF returned 403. Full artifact/commencement reconciliation remains NEEDS_LEGAL_REVIEW. |
| ADT-S04 | G.S.R. 359(E), 30 May 2025; English commencement/ADT-1 pp. 18–22 | Official Gazette PDF downloaded. Effective 14 July 2025. Latest prescribed version retrieved, not verified live kit. |
| ADT-S05 | Current MCA ADT-1 instruction kit | Candidate endpoint returned 403; exact current publication/package unverified. NEEDS_LEGAL_REVIEW. |
| ADT-S06 | Corporate Laws (Amendment) Bill, 2026; official Parliament/Gazette search | Introduced Bill and committee listing, not an operative amendment. Not a source for runtime law. |
| ADT-S07 | G.S.R. 621(E), 22 June 2017, p. 2 | Official PDF: Rule 5(b) private-company threshold changes from twenty to fifty crore. |
| ADT-S08 | G.S.R. 174(E), 16 February 2018, pp. 7–10 | Official PDF substitutes historical ADT-1/ADT-2; superseded for current-form purposes by ADT-S04. |
| ADT-S09 | G.S.R. 307(E), 30 March 2017, p. 2 | Official PDF; Rule 11 specified-bank-notes reporting amendment, not an ADT-1 appointment rule. |
| ADT-S10 | India Code item dated 7 May 2018 and its supplied attachment | **Metadata/content mismatch**: attachment actually contains G.S.R. 174(E), February 2018. Preserved for audit, rejected as proof of G.S.R. 432(E). |

Direct MCA principal-rules, ratification-amendment and candidate kit downloads returned
HTTP 403. India Code's item/bundle/bitstream API supplied the preserved rule PDFs.
Raw item metadata and a download ledger are preserved alongside them. Metadata dates,
search timestamps, filenames and PDF contents are not interchangeable evidence.
No inference of current law is made from India Code's catalog classification alone.

The indexed MCA text for ADT-S03 expressly identifies G.S.R. 432(E), omits the Rule 3
explanation and proviso to sub-rule (7), and omits Rule 9. The research note in sources/
is labelled an indexed-text observation, not a downloaded Gazette artifact.

## 2. Act provisions: appointment is separate from filing

Source: ADT-S01, [official Act URL](https://www.indiacode.nic.in/bitstream/123456789/2114/5/A2013-18.pdf).
These are verified propositions in the retained text; subsequent amendments and
special exemption conditions remain subject to ADT-LR-08.

| Provision | Verified requirement | ADT-1 consequence / limit |
|---|---|---|
| 139(1), pp. 96–97 | Members appoint at first AGM; office from that meeting's conclusion to sixth AGM conclusion; subsequent cycles governed by provision. Written consent and certificate obtained before appointment. Certificate addresses section 141. Company informs auditor and files notice within fifteen days of meeting in which auditor is appointed. Appointment includes reappointment. | Ordinary member appointment/reappointment has notice obligation. Meeting date is anchor, not automatically office/account-period start or letter date. No executable calculation in Phase 2. |
| 139(2)–(4), p. 97 | Rotation for listed/prescribed companies; individual one five-year term, firm two; cooling-off and common-partner restrictions; joint audits permitted. Firm includes LLP. | Requires class and prior-tenure evidence; not a blanket ADT-1 exemption or universal maximum for all companies. |
| 139(5), p. 97 | Government/other government-owned or controlled company: CAG appointment within 180 days of FY commencement, office until AGM conclusion. | Appointment schedule only; filing obligation/deadline unresolved, ADT-LR-03. |
| 139(6), p. 97 | Non-government first auditor: Board within 30 days of registration; Board failure triggers informing members, who appoint within 90 days at EGM; office until first AGM conclusion. | Do not treat 30/90 days as notice deadlines or silently choose the member-fallback anchor. ADT-LR-01. |
| 139(7), p. 98 | CAG first appointment within 60 days of registration; Board next 30 days on failure; members' fallback as specified; office until first AGM conclusion. | CAG authority/fallback facts separate from filing; ADT-LR-01/03. |
| 139(8)(i), p. 98 | Ordinary casual vacancy: Board within 30 days; resignation replacement also approved at general meeting convened within three months of Board recommendation; office until next AGM conclusion as stated. | Vacancy, recommendation, appointment and member approval are separate events. Do not assume ADT-1 anchor or equate three months to 90 days. ADT-LR-02. |
| 139(8)(ii), p. 98 | CAG casual vacancy within 30 days, Board fallback in next 30 days. | No ordinary-branch filing fallback. ADT-LR-03. |
| 139(9), p. 98 | Retiring auditor reappointment subject to eligibility, no written unwillingness, and resolution conditions. | Explicit reappointment differs from mere continuation. |
| 139(10), p. 98 | Existing auditor continues if AGM makes no appointment/reappointment. | Do not automatically classify disputed continuation as a new appointment or exemption. ADT-LR-10. |
| 139(11), p. 98 | Where section 177 Audit Committee required, recommendations must be taken into account, including vacancies. | Capture applicability and recommendation separately; committee constitution rules/exemptions remain ADT-LR-05/08. |
| 140(1), p. 98 | Early removal requires previous Central Government approval, special resolution and reasonable opportunity to be heard. | Removal evidence and replacement appointment are separate. ADT-LR-10. |
| 140(2), p. 98 | Resigning auditor files statement within 30 days with company/Registrar; also CAG in relevant companies. | Auditor's ADT-3 obligation is not company's ADT-1 deadline. |
| 140(3), pp. 98–99 | Separate resignation default penalty provision, with amendment footnotes. | No fee/penalty calculator in this foundation. |
| 140(4), p. 99 | Special notice for AGM replacement/non-reappointment of retiring auditor, with rotation-tenure exception; representation/service mechanics. | Do not demand special notice universally or equate non-reappointment to early removal. ADT-LR-10. |
| 140(5), p. 99 | Tribunal can direct change for fraud; specified CG application/order/appointment mechanics and disqualification consequence. | Preserve order terms and dates; no guessed ADT-1 deadline. ADT-LR-10. |
| 141(1)–(2), pp. 99–100 | CA qualification; firm majority of partners practising in India qualified; only CA partners act/sign for firm/LLP. | Separate appointed firm from signing individual. |
| 141(3)–(4), p. 100 | Disqualifications including employment, interests, debt/security, relationships, appointment limits, fraud conviction, prohibited services; subsequent disqualification vacates office and creates casual vacancy. | Certificate completeness is not independent proof of all facts; exemptions/current thresholds and actual qualification verification remain ADT-LR-05/08/11. |
| 122(3)–(4), p. 81 | OPC signed/dated member minutes provide deemed meeting date; sole-director mechanics separately specified. | Preserve communication/entry/signature dates and member vs director role. ADT-1 mapping remains ADT-LR-04. |
| 403, p. 230 | Delayed submission with prescribed additional fees remains possible without removing other liability. | Lateness does not itself establish filing impossibility. ADT-LR-09 covers fees/relief. |

OPC/private/public distinctions affect meeting, rotation, committee and exemption
questions; no blanket filing exemption is inferred. Government-company status and
CAG ownership/control/audit status must be separate facts.

## 3. Rules and historical reconciliation

ADT-S02 [official PDF](https://indiacode.gov.in/server/api/core/bitstreams/2abbdb99-cfae-45f9-85b3-2a32ce76e3c3/content):

| Rule | Inspected text / reconciliation |
|---|---|
| 3(1)–(6), p. 13 | Selection considers qualifications, experience and professional proceedings; Board/Audit Committee recommendation and disagreement procedure. |
| 3(7), p. 13 | Appointment-to-sixth-AGM tenure; appointing meeting counted first. Historical ratification proviso/explanation must be read with 2018 omission. |
| 4(1), p. 14 | Certificate covers eligibility/non-disqualification under Act, CA Act/rules/regulations; statutory term; appointment limits; truth of disclosed pending professional proceedings against auditor/firm/partners. Not just a generic sentence saying section 141 complied with. |
| 4(2), p. 14 | ADT-1 specified for notice under fourth proviso to section 139(1). Historical ordinal reference must be reconciled with omitted first proviso, not mechanically renumbered into a new obligation. |
| 5, p. 14 | Principal text excludes OPC/small companies from prescribed rotation classes and specifies public/private/capital/borrowing tests. ADT-S07 substitutes fifty for twenty in private-company clause (b). Historical twenty-crore text is not current threshold evidence. Current classification/exemptions still gated. |
| 6, pp. 14–15 | Prior service, network/common-control and partner movement, five-year break and joint-auditor rotation mechanics. Prior schedules cannot be flattened to a single appointment date. |
| 7, p. 15 | ADT-2 removal application within 30 days of Board resolution; special-resolution meeting within 60 days of receipt of CG approval. These are not ADT-1 deadlines. |
| 8, p. 15 | Resignation statement is ADT-3 under section 140(2). |
| 9, p. 15 | Historical provision; official indexed ADT-S03 text omits it. Do not implement principal text as current law. |
| 10, pp. 15–16 | Prescribed disqualification amounts and business-relationship exceptions; relative security corrective period. Present in principal text, not cleared as exhaustive current eligibility/exemption rules. |
| 11, p. 16 | Auditor reporting; ADT-S09 changes specified-bank-note reporting. Not an ADT-1 appointment test. |
| 13, pp. 16–17 | Historical fraud reporting. ADT-S04 changes Rule 13(2)(d) and omits (e)/(f), separately from form substitution. Not an ADT-1 filing trigger. |

Ratification: ADT-S01 p. 96 footnote 9 records removal of first proviso to section
139(1) by Act 1 of 2018 section 40, effective 7 May 2018. ADT-S03 official indexed
text removes Rule 3 explanation and Rule 3(7) proviso. No annual-ratification input
or rule is created for the current foundation. Full G.S.R. 432(E) and commencement
artifact remain to be preserved under ADT-LR-05/08; ADT-S10 is not a substitute.

Amendment-chain limit: ADT-S02 is the original rules, not a consolidation. The 2025
notification's footnote identifies G.S.R. 248(E), 1 April 2021 as the preceding
amendment. Full intervening 2014/2015/2018 corrigendum/2021 packages, special
exemptions and later changes have not all been reconciled. Partial retrieval is
not an assertion that none affects an individual case. ADT-LR-05/08 stay open.

## 4. Prescribed form versus live mechanics

ADT-S04 [official Gazette](https://egazette.gov.in/WriteReadData/2025/263595.pdf),
English ADT-1 pp. 18–22, effective 2025-07-14:

- Company CIN, name, registered office, email; rotation-class question and nature
  of appointment; AGM flag/date; appointment date; joint-auditor flag/count.
- Appointment categories explicitly include first auditor, AGM appointment and
  reappointment, CAG, vacancy, non-reappointment/removal, CG, Tribunal and others.
  **A category does not establish a filing obligation or deadline.**
- Firm name/FRN/PAN/contact slots; separately starred named auditor membership,
  name/PAN and address/email fields. Do not equate firm FRN with personal membership.
  Firm-specific conditional visibility/mandatory status remains ADT-LR-06.
- Account-period from/to, number of financial years, appointment-limit declaration,
  prior audit/tenure schedule; these are not the legal office end date.
- Audit Committee recommendation yes/no/NA; Tribunal INC-28 SRN; vacancy cause,
  relevant-form SRN, date, previous auditor identifiers and reasons.
- Starred attachments: company intimation and written auditor consent. Resignation
  letter and CG appointment-order slots exist but are not starred in printed form.
  Their live conditional requirements remain ADT-LR-06.
- Separate eligibility certificate and appointment resolution are not established
  as universally mandatory ADT-1 uploads. Ordinary statutory evidence and internal
  readiness evidence are distinct from mandatory form attachments.
- Board authorisation resolution number/date and signatory designation/identifier
  fields are present. Do not confuse signing authorisation with appointment authority.
- Printed attachment slots display Max 2 MB; live size/type/signing/validation
  mechanics are unverified. No portal enforcement is implemented.

The current instruction-kit candidate URL is only a discovery lead. A 403 does not
prove its path/version exists. No historical instruction kit is silently used as
current authority. No MCA submission, payment or signature execution is in scope.

## 5. Future applicability and deadline contract (not implementation)

Preserve REQUIRED / NOT_REQUIRED / UNRESOLVED separately from appointment validity.
All Phase 2 contexts, including ordinary fixtures, remain UNRESOLVED/NOT_IMPLEMENTED.
Do not infer decisions from date, company label, selected form category or SRN.

For future ordinary logic, section 139(1) identifies fifteen days from the appointing
meeting. Time computation/holidays remain ADT-LR-07. First auditor, casual vacancy,
CAG/government, OPC, removal/Tribunal/CG branches have no cleared filing deadline
in this package and must remain review-gated.

Keep statutory due date, any separately sourced effective due date, evaluation and
planned/actual filing dates, days remaining/late, late flag, filing possibility and
internal readiness-policy effect. Unknown dates/counters remain null, not zero.
No automatic AGM extension, holiday relief, fee waiver or appointment-date fallback.
Future late-readiness policy is internal control, distinct from statutory timeliness
and section 403 filing possibility. This phase calculates neither.

## 6. Preserved legal-review register

Every row has status **NEEDS_LEGAL_REVIEW** and future material outcome **REVIEW**.
The 11 approved IDs are stable; retrieved propositions narrow questions but do not
silently clear a gate. Relevance remains UNKNOWN until a future evaluator assesses it.

| Gate | Scope and clearance evidence needed |
|---|---|
| ADT-LR-01 | First-auditor filing obligation under 139(6)/(7), Rule 4(2) and current form/kit; exact fallback/filing anchors. |
| ADT-LR-02 | Casual-vacancy filing obligation and anchor, especially Board appointment versus member approval after resignation. |
| ADT-LR-03 | Government ownership/control, CAG regime/fallback, exemptions and ADT-1 filing obligation/deadline. |
| ADT-LR-04 | OPC member/sole-director deemed meetings and current ADT-1 filing/form mapping. |
| ADT-LR-05 | Full current Rules 3–8/10 and amendment chain; rotation/committee class tests, certificates and qualification exceptions; correct full 2018 ratification artifact. |
| ADT-LR-06 | Current kit/version, conditional fields/attachments, joint auditors, special signatories, upload/signing mechanics. |
| ADT-LR-07 | Day counting, holidays, adjournments, disputed resolutions and order-specific dates. |
| ADT-LR-08 | Special exemptions and all operative amendments/commencements through assessment date; consolidate law without applying Bills. |
| ADT-LR-09 | Current fee/relief instruments, distinguishing fee concessions from extensions and legal filing possibility. |
| ADT-LR-10 | Early removal, non-reappointment/special notice, 139(10) continuation, Tribunal/CG replacement and related filing implications. |
| ADT-LR-11 | Eligibility evidence assurance: completeness of declarations is not external verification of qualification/independence/limits. |

## 7. Foundation and next-phase boundary

Phase 2 may store declared facts, independent observations, document records,
source-backed profiles, preliminary rules and unevaluated placeholders. No law
runs at object construction or import. No thresholds, due dates or readiness are
inferred. Sources and profiles describe verified requirements and gaps, not a rule
engine. Synthetic fixture assertions are not legal conclusions.

Phase 3 requires separate approval. It can start only as bounded ordinary-branch
and review-gate work after source/contract review; this package does not authorize
unconditional READY results or activate exceptional branches. Relevant unresolved
gates must prevent a future unqualified readiness result.
