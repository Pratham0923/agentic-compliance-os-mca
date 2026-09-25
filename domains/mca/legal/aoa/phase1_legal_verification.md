# AOA Phase 1 — legal verification

Verification date: **2026-09-10**. Clearance: **PARTIAL**. This is a deterministic
pre-compliance/document-readiness foundation, not a legal opinion, MCA filing
service, DSC verification or legal certification. Phase 2 is storage and registry
design only. No Phase 3 applicability, extraction, validation or readiness exists.

## Sources and currentness

[source_manifest.json](source_manifest.json) records 11 source entries over ten
official PDFs, with URL, authority, notification/publication/effectiveness dates,
retrieval timestamps, SHA-256, physical PDF page locators, propositions,
supersession limits and review status. AOA-S01 and S02 deliberately reference the
same Act PDF. [The India Code Act](https://www.indiacode.nic.in/bitstream/123456789/2114/5/A2013-18.pdf)
was downloaded afresh and matches the archived official bytes. Relevant Gazette
PDFs were copied from the existing archive after hash verification; their original
retrieval dates are preserved, not replaced with the copy date. Completed modules
were not edited. The 2018 G.S.R. 49(E) was newly obtained through India Code.

The source IDs below resolve to official links and retained bytes in the manifest:

| ID | Instrument | Date/effectiveness and scope |
|---|---|---|
| AOA-S01 | Companies Act, 2013, India Code consolidation | Original Act 2013-08-29; provision-specific commencement/amendments |
| AOA-S02 | Schedule I within S01 | F–J; commencement 2014-04-01; 2018 seal amendments reflected in footnotes |
| AOA-S03 | Incorporation Rules, G.S.R. 250(E) | Notification 2014-03-31; retained issue/effectiveness 2014-04-01; historical principal instrument |
| AOA-S04 | G.S.R. 743(E) | 2016-07-27; rule 13 electronic particulars |
| AOA-S05 | G.S.R. 1184(E) | 2016-12-29; effective 2017-01-01; rules 10/38 |
| AOA-S06 | G.S.R. 49(E) | Notification 2018-01-20; Gazette 2018-01-22; effective 2018-01-26 |
| AOA-S07 | G.S.R. 1219(E) | Notification 2018-12-18; issue/effectiveness 2018-12-19; rule 41 |
| AOA-S08 | G.S.R. 91(E) | 2021-02-01; effective 2021-04-01; OPC changes |
| AOA-S09 | G.S.R. 42(E) | 2023-01-19; effective 2023-01-23; e-articles/forms/conversion |
| AOA-S10 | G.S.R. 426(E) | 2025-06-27; effective 2025-07-14; INC-22A substitution |
| AOA-S11 | G.S.R. 579(E) | 2025-08-26; effective 2025-09-15; RD-1 substitution |

**Verified** below means verified against retained primary text, subject to the
stated temporal limits. It does not certify that every later notification through
the verification date has been obtained. Official-domain searches and fresh India
Code 2018/2026 catalogs are discovery aids; results include unrelated dates and
are not an exhaustive amendment history. Neither a search miss nor an unchanged
Act hash establishes absence of later law. A duplicate catalog title for the 2018
Fourth Amendment led to an unrelated PDF; the actual G.S.R. 1219(E) text was checked
before selection. Catalog titles alone are not authority.

MCA e-AOA kit and V3 FAQ downloads returned HTTP 403 even with network access.
Their indexed snippets are not operative evidence. Current portal exceptions,
form availability and post-retained-instrument changes remain AOA-LR-01/07.
Publication dates are taken from the instruments, not search-engine labels.

## Statutory foundation

* **Section 5(1)–(2):** articles contain management regulations and prescribed
  matters; additional management matters are permitted. This does not turn a
  list of familiar headings into mandatory statutory clauses. **5(6)–(7)** specify
  applicable F–J forms and permit adoption of all or some model regulations.
* **Section 5(8):** for a company registered after commencement, applicable model
  regulations not excluded or modified by registered articles operate as its
  regulations. Silence may therefore involve statutory default adoption. A
  declaration of `NOT_ADOPTED` does not itself disapply section 5(8).
* **Section 5(9):** the section does not apply to articles registered under previous
  company law unless amended under this Act. Historical versions require review.
* **Section 6:** subject to express provisions of the Act, the Act overrides
  contrary MOA/AOA, agreements and resolutions; repugnant provisions are void to
  the extent of repugnancy. This principle is verified; identifying legal
  repugnancy in free text is not a deterministic language exercise.
* **Section 10:** registered MOA/AOA bind company and members, subject to the Act;
  monies payable under them are a debt. A supplied draft is not evidence of
  registration. A registered copy is not a certificate of substantive legality.
* **Section 7(1)(a), rule 13 and Schedule I execution notes:** incorporation
  articles require subscriber signing and prescribed particulars/attestation.
  Capture document evidence. Foreign execution, representative authority,
  stamping and authentication need separate review; no cryptographic checks.

Authority: AOA-S01 pp. 29–33; S02 execution notes pp. 270–275; S03 pp. 112–113;
S04 p. 10. Core sections 5–10 and 14–15 commenced 2014-04-01, as reflected in the
Act's commencement material. Dates for special/historical branches stay explicit.

## Company and model mapping

| Established legal structure | AOA model | Model relationship |
|---|---|---|
| Limited by shares | F | Share-company model |
| Guarantee with share capital | G | Incorporates Table F |
| Guarantee without share capital | H | Membership/governance model |
| Unlimited with share capital | I | Incorporates Table F |
| Unlimited without share capital | J | Incorporates Table H |

Authority: section 5(6)–(8), rule 11, AOA-S02 pp. 258–275 (G/H p. 271; I/J p. 275).
Tables A–E belong to MOA and must not be used as AOA models. Private/public status
alone does not select a table. OPC is an independent fact and is a private company
under section 3(1)(c); it has no separate Schedule I article table. Section 8
likewise has no sixth table: its limited-company structure and special statutory
and licence conditions matter. S09 INC-31 offers F/G/H; INC-34 offers F/G/H/I/J.
Form choices do not establish substantive applicability.

G/H/I/J model wording about an initial hundred members is not the statutory private
company maximum and is not a universal factual member count. Share groups cannot
be required of a non-share-capital company merely because Table F contains them.

## Private-company restrictions: article terms versus facts

Section **2(68)** expressly requires restrictions **by the articles**:

1. Restriction of the right to transfer shares. It does not prescribe an absolute
   transfer ban. No-share-capital/private special cases require review rather than
   inventing share provisions or automatically treating the requirement as NA.
2. Except for an OPC, limitation of members to 200, with joint holders counted as
   one, employees excluded and qualifying former employee members excluded.
3. Prohibition of an invitation to the public to subscribe for **any securities**;
   a shares-only statement must not automatically be accepted as equivalent.

The constitution must impose the applicable limitations; it need not reproduce
every statutory word verbatim. Semantic equivalence or unusual tighter provisions
require legal review where deterministic identification is insufficient. Actual
member count, employee status, joint holdings, company classification and OPC
status are company facts, not mandatory AOA recitals. A member count below 200
does not prove the AOA contains the required limitation. Conversely, a clause
does not prove the actual count. Record raw and section-2(68) count separately,
including date, exclusions and counting basis. The old one-lakh paid-up wording
was removed effective 2015-05-29; do not import that obsolete threshold.

Section **2(71)** can deem a subsidiary of a non-private company public even if
its articles retain private-company wording. Class/exemption ambiguity is review.
Authority: AOA-S01 pp. 23–24, 27–28.

## Article groups and classification

| Group | Model locator | Treatment |
|---|---|---|
| Interpretation/definitions | F I; H I | Model or custom; not universal heading requirement |
| Membership | G 1; H II 1–2; I 1; J 1–2 | Structure-specific; separate statutory member facts |
| Share capital/classes | F II 1–8 | Model; sections 43/48/55 and special rights require conditional review |
| Lien/calls/forfeiture | F 9–18, 28–34 | Adopted model/custom powers, not universal mandatory provisions |
| Transfer/transmission | F 19–27 | Model; private restriction is independently statutory |
| Alteration of capital | F 35–38 | Model; section 61 requires AOA authority for its specified actions |
| General meetings | F 42–49; H 3–9 | Model; actual meeting compliance belongs outside this module |
| Voting/proxy | F 50–59; H 10–16 | Model plus applicable Act/class/exemption context |
| Directors/Board | F 60–66; H 17–18 | Model; section 152 supplies defaults where first directors not named |
| Board proceedings | F 67–76; H 19–27 | Model; OPC and exemptions reviewed |
| Dividends/reserves | F 80–88 | Model subject to Act; Section 8 restrictions override ordinary assumptions |
| Accounts | F 89 | Model; no requirement to reproduce accounts law in full |
| Winding-up/indemnity | F 90–91 | Model subject to law; specialist/custom interpretation reviewed |
| Entrenchment | Section 5(3)–(5) | Optional; conditional statutory process if present |
| Custom provisions | Section 5(2), 6, 14(1) | Permitted management additions subject to Act/MOA |

F 39–40 capitalisation, 41 buyback, 77–78 officers and 79 seal are also identifiable
model provisions; group coverage is not an exhaustive checklist of compulsory
clauses. H differs substantially from F. The 2018 G.S.R. 362(E) amendments shown
in S02 footnotes make seal assumptions unsafe; no missing-seal failure is planned.

Other directly relevant boundaries inspected in S01: sections 4(7) and 13(11)
prohibit non-member divisible-profit rights for guarantee companies without
capital; 48 concerns class-right variation; 58 covers transfer refusal/public
transferability; 61 conditions capital changes on articles authority; 114 defines
special resolution; 117 concerns filing resolutions and constitutional changes;
122 provides OPC meeting/record exceptions; 123 and 128 govern distributions and
accounts; 152 and 173 concern directors and Board. These identify dependencies,
not complete transaction validators. Relevant exemptions, subordinate share rules,
insolvency law or special company regimes not fully verified become review gates.

## Entrenchment

Section 5(3) permits specified provisions to have alteration conditions/procedures
more restrictive than a special resolution. Section 5(4) permits entrenchment at
formation, or later by amendment agreed to by **all members of a private company**
or by **special resolution of a public company**. The later-insertion approval
wording must not be imposed as a separate universal incorporation-stage vote.
Section 5(5) requires Registrar notice in either case. Record identified articles,
restrictive text, stage, agreement/resolution evidence and notice separately.

Rule 10 originally specified INC-2/INC-7 at incorporation and MGT-14 within 30 days
for an existing company. S05 adds INC-32; S06 omits INC-7 and substitutes rule 12
with INC-32. S06 does **not** expressly remove the original INC-2 wording in rule
10. Do not silently normalise that chain into a verified current form rule.
The existing-company 30-day MGT-14 text is verified in the retained instruments;
current form/notice mechanics and satisfaction of entrenchment remain review.
Authority: S01 pp. 29–30; S03 p. 112; S05 p. 16; S06 p. 45.

## Alteration and conversion

Section 14(1) permits alteration by special resolution subject to the Act and any
MOA conditions. Removing required private-company restrictions causes cessation
of private status from the date of alteration under its first proviso. Public to
private conversion is asymmetric: it requires a Central Government approval order.
The Act records the CG substitution effective 2018-11-02 and saves pending Tribunal
applications under the earlier regime. Do not demand a CG order for every ordinary
alteration or assume identical effects for both conversion directions.

Section 14(2) specifies filing the alteration and applicable order with a printed
copy of altered articles within 15 days; Registrar registration follows. Section
14(3) gives registered alterations validity as though originally contained in the
articles, subject to the Act. **Do not import section 13(10)'s general MOA
effectiveness formula into section 14 or compute a single effective date.**
Section 15 requires every alteration noted in every copy. Section 18 adds conversion
registration/certificate context. A receipt/SRN alone is not registration, approval
or effectiveness evidence. Authority: S01 pp. 35–37.

S07 rule 41 provides a public-to-private RD-1 application within 60 days of special
resolution, with constitutional and supporting material, and rule 41(11) INC-28
order filing within 15 days of receipt of approval. S09 replaces rule 33(2): RD-1
SRN in INC-27, fee and altered e-MOA/e-AOA within 15 days of receipt of the RD order.
It also changes rule 41(1)(a) to e-MOA/e-AOA. S11 replaces RD-1 effective 2025-09-15.
Record the distinct requirements and dates; full MGT-14/INC-27/INC-28/RD-1 procedure,
deadline reconciliation, current delegation, exceptions and legal effectiveness
remain gated. These are evidence needs, not implemented filing validation.

## Section 8, OPC and MOA consistency

Section 8(1) concerns charitable objects, income applied to objects and prohibition
on member dividends; 8(4)(i) requires previous CG approval to alter MOA/AOA.
Licence conditions, exemptions, distribution/winding-up provisions and INC-31
special articles require AOA-LR-02. Section 8 status is not inferred from a name.
OPC requires AOA-LR-03: the 200-member clause exception does not erase all private
restrictions; sections 122/173 and Table F have special governance mechanics.
S08 amended OPC rules effective 2021-04-01; historical thresholds must not be reused.

AOA cannot override the Act (s6); s14(1) subjects alteration to MOA conditions.
Cross-document design compares identity, legal structure and capital only when
the same company, operative versions, dates, class identifiers, currency and
capital concept are comparable. Authorised capital is not subscribed/paid-up
capital. Objects need not be repeated in articles. A claimed AOA management power
does not itself amend MOA objects. Obvious comparable factual contradictions may
later support a deterministic finding; object/power interpretation, conflicting
versions or unclear scope require review. No MOA engine is duplicated or invoked.

## e-AOA / INC-34

S05 rule 38 establishes INC-34 with electronic incorporation and subscriber/witness
signatures. S06 rule 38(1) proviso verifies, for that instrument, attachment of
Schedule I MOA/AOA formats to INC-32 without INC-33/34 where subscribers exceed
seven or any subscriber signs outside India. Current applicability and portal
exceptions are not fully cleared; filename/snippet claims do not override the rule.

S09 is the **latest retained prescribed INC-34 version**, effective 2023-01-23,
not a guarantee of the current live portal version. Its fields include applicable
table, company name, article not-applicable/altered markers and execution details.
INC-31 is separately retained for Section 8. S09 INC-34 p. 269 still contains seal
wording unlike amended Schedule F. Record the discrepancy; never use a form label,
checkbox or portal acceptance as a substantive legal certificate. S10/S11 were
inspected for later form changes but do not prove no later INC-34 amendment exists.

## Review gates and handoff

All gates are explicitly **NEEDS_LEGAL_REVIEW**, with intended later **REVIEW**
when material. Relevance defaults UNKNOWN. None is automatically cleared by schema
construction, declared facts, absence of evidence or a plausible model selection.

| Gate | Unresolved branch |
|---|---|
| AOA-LR-01 | Current law and commencement coverage |
| AOA-LR-02 | Section 8 special articles/licence/exemptions |
| AOA-LR-03 | OPC mechanics |
| AOA-LR-04 | Entrenchment conditions/approval/notice |
| AOA-LR-05 | Private/public and other conversion regimes |
| AOA-LR-06 | Historical articles and amendments |
| AOA-LR-07 | e-AOA versions, physical exceptions and portal discrepancies |
| AOA-LR-08 | Specialised companies/share classes/distribution provisions |
| AOA-LR-09 | Alteration registration and effectiveness |
| AOA-LR-10 | Model adoption/defaults/modification ambiguity |
| AOA-LR-11 | MOA conflict requiring interpretation |
| AOA-LR-12 | Execution/authentication/stamping evidence |
| AOA-LR-13 | Deemed-public status and statutory exemptions |

Phase 3+4 may be separately authorised for a bounded deterministic subset only
if these gates remain effective. They cannot safely begin as an unrestricted AOA
legal validator or deem all branches verified. Phase 2 fixtures deliberately
preserve defects/unknowns without deciding PASS/FAIL/REVIEW/NA. No Phase 3 work
has started.

## Phase 2 validation record

On 2026-09-10, `python -m pytest -q` completed with **752 passed in 15.60s**:
the existing 659 plus 93 AOA schema/registry tests. There are 22 synthetic fixture
factories, 42 unimplemented rules, 17 rule groups, ten profiles and 13 review gates.
All 11 AOA JSON files parsed successfully; all seven new Python files passed AST
syntax checks and the AOA schema imported successfully. `git diff --check` passed.
Generated regression-test bytecode was removed/restored to preserve completed
modules. The pre-existing root README modification was left untouched.
