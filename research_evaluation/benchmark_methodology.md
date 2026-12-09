# Benchmark methodology and scope

## Research questions

RQ1 asks whether the normal ACOS selected-module workflow agrees with provisional scenario judgments more often than real Gemini-only (B1), Gemini plus repository retrieval (B2), and a small task-specific rules reference (B3). **Legal decision correctness is not established:** independent legal labels are missing. RQ2 measures READY on provisionally non-ready cases, alongside false blocking and internal failures. RQ3 separates literal extraction provenance from compliance-finding entailment, which remains unmeasured. RQ4 probes deterministic repetition, duplicate evidence, conflicting facts, dated rule selection and reassessment. RQ5 records successful-call latency, token usage, failures and review frequency; end-to-end practitioner time and actual bills are unavailable. RQ6 uses narrow isolated interventions and explicitly identifies unsupported ablations.

These restrictions follow the capability audit. They preserve the requested questions as future confirmatory questions, while avoiding claims the current system/data cannot support.

## Dataset, construction and ground truth

`build_dataset.py` contains **no ACOS imports**, does not read model outputs and explicitly assigns labels/reasons. `dataset.jsonl` contains 48 synthetic scenarios: 12 per domain, with 2 development and 10 evaluation cases per domain. The hash and creation time in `raw/dataset_freeze.json` precede benchmark runs. Labels have not been revised after results. No source application fixture is used as a held-out label oracle. Existing fixtures informed interface discovery and the audit, which is a potential source of author familiarity.

The 40 evaluation cases have 7 READY, 19 BLOCKED and 14 REVIEW labels. They are **reserved pilot cases, not a final independently held-out research benchmark**: all cases share four investigator-authored template families, the investigator inspected implementation before authoring scenarios, and no qualified second annotator adjudicated labels. The eight development cases check adapters; no production repair or prompt tuning was performed based on evaluation outputs. No inter-annotator agreement, reviewer qualifications or adjudication record exists, and none is invented.

Independent of ACOS outputs, labels use explicit arithmetic, entity/period equality, stipulated evidence requirements and limited official-source checks. MCA's ordinary adopted-statement deadline is anchored to [Companies Act section 137](https://www.indiacode.nic.in/bitstream/123456789/2114/5/A2013-18.pdf). ESIC rates and the daily-wage exemption are corroborated by an [ESIC annual report](https://www.esic.gov.in/attachments/publicationfile/b830b6c5a968aae81fdbc3a09e9063fb.pdf). These sources do not validate every scenario or establish complete 2026 legal currentness. GST and EPFO cases emphasize arithmetic/record consistency, not independent legal certification.

`rule_version` in the frozen dataset records the scenario period, **not a certified statutory version identifier**. `label_register.csv` supplies explicit task-rule/version interpretations and review requirements without changing frozen labels. Pre-July-2019 ESIC cases deliberately require REVIEW because the task's legal source coverage excludes that regime; they do not assert what the historical lawful contribution should be. EPFO never has a READY label because statutory scope is expressly unverified.

## Coverage and missing evidence

| Requested dimension | Pilot coverage | Remaining work |
|---|---|---|
| MCA applicability/form selection | Ordinary AOC4, signing uncertainty, deadline boundaries | Independent MGT7/MGT7A and exceptional-branch cases, form/version annotations |
| GST invoices/returns/conflicts | Invoice arithmetic, totals, duplicate, wrong entity and period | Working shared adapter, end-to-end GST documents, qualified tax labels |
| EPFO wages/eligibility/rates/ECR | Payment reconciliation, unknown wage and ceiling-adjacent inputs routed for review | Actual eligibility/rate/ceiling engine and legally adjudicated employee cases |
| ESIC coverage/wages/contributions | Stipulated coverage, wage/exemption arithmetic, missing IP, payment and month mismatches | State/establishment coverage, membership transitions, independently verified rounding |
| Missing/duplicate/conflicting evidence | Selected cases in all applicable paths | Independently varied real-document formats, OCR, adversarial layouts |
| Statutory updates | ESIC supported-version boundary and explicit unsupported history | Multiple historically verified versions per domain and legal-source update workflow |
| Incorrect extraction | MCA parser errors observed; generic extraction probes | Independent gold field annotations across realistic PDFs/scans |

## Baseline boundaries and fairness

- **B1:** the configured real Gemini model, same task/facts and MCA source transcripts; no retrieval or deterministic enforcement. Prompt requests structured label, reasons and citations. `temperature=0`, `max_output_tokens=2048`, JSON response mode, no tools. SDK thinking/seed/top-p defaults are not pinned, a reproducibility limit. Raw responses preserve reported model versions and usage.
- **B2:** identical B1 generation configuration plus `LegalRAGService.search`, top-k 3, official-only default, with the repository corpus. Query uses the same task description, not the expected label. Full retrieved chunks/citations/status are frozen in `raw/prompts`. Insufficient retrieval is retained, not filled with invented law. Retrieval access is the intended B1/B2 difference.
- **B3:** independently written minimal rules implementing the **bounded task specification** over author-constructed structured facts. This is a decision-stage reference, not a reproduction of a published system and not complete statutory coverage. It shares the investigator's specification with label construction, so perfect agreement is a specification-consistency check, not independent evidence of generalization or superior legal accuracy. The inputs are known by construction but not practitioner-verified; a genuine expert-fact upper-bound baseline remains incomplete.
- **B4:** actual `AgenticWorkflowService.assess` → platform registry with EPFO enabled → selected domain pipeline → consolidation → critic → review request. The reported label uses `critic_result.effective_readiness`. It uses normal production validation without weakened rules. This is full workflow execution **for one selected module**, not all obligations for an enterprise, not a browser/API end-to-end filing, and not human approval.

MCA inputs to B4 are synthetic native PDFs created from exactly the text supplied to LLMs. B1/B2 have an oracle transcription advantage: no PDF parsing/OCR burden. Other domains provide typed structured inputs. B4 receives a native schema projection; B3 and LLMs receive the full bounded task manifest. EPFO wage annotations are outside its contribution schema. ACOS also evaluates broader evidence requirements than the minimal B3 task. These differences are recorded, not disguised as equal end-to-end conditions. **An aggregate system superiority or latency-speedup claim is not justified.**

The audit found a registered GST GSTR1 signature mismatch. The benchmark invokes the existing registry unchanged and records internal execution errors. A blocked crash is not valid legal reasoning: both raw label agreement and error-free (“valid”) agreement are reported. No fallback repairs the source pipeline during evaluation.

## Protocol and metrics

Evaluation order is shuffled with seed 20261031. Local B3/B4 and interventions run three times. B1/B2 target the same 40 cases and three runs. The initial live protocol used two workers and one API attempt per call. After repeated 429 responses, the batch was interrupted. A successful access recheck motivated one-worker paced recovery, minimum 4.5 s between starts, one additional attempt per failed slot, with a three-consecutive-error circuit breaker. Original attempts remain immutable. Recovery does not retry valid but inaccurate answers. This protocol change is disclosed; initial and recovery latency regimes must not be conflated with intrinsic model speed.

Effective predictions choose a successful original attempt, otherwise a successful recovery, otherwise the original failure. `attempts.csv` retains every recorded attempt. Missing calls remain missing. Errors are neither REVIEW nor READY. Primary descriptive tables use run 0; all repeats are in CSV. This convention was implemented during the exploratory pilot, not preregistered. Never choose the best-performing repeat.

Mapping: READY_FOR_FILING → READY; NOT_READY_FOR_FILING → BLOCKED; REVIEW_REQUIRED → REVIEW. NOT_REQUIRED maps conservatively to REVIEW for this filing-ready task (no intended NOT_REQUIRED evaluation case). Macro-F1 averages three fixed classes; ERROR is a fourth prediction column counted as incorrect. Class-specific precision/recall and confusion matrices are retained. “Unsafe” in CSV means **provisionally non-ready = BLOCKED ∪ REVIEW**; separately report the BLOCKED-only denominator. False-ready = predicted READY / provisionally non-ready. False blocking = predicted BLOCKED or REVIEW / READY-labeled cases. Review workload is a classification frequency, not measured human minutes.

Timings start after input construction. Local B4 includes normal orchestration, MCA parsing and critic. LLM timing includes client creation, network and response parsing; B2 preparation/retrieval is separately recorded on original calls. Neither includes queue delay, corpus construction amortization, retry waiting, human review, UI uploads or real filing. Report domains separately. Token counts are provider-reported; local model tokens are zero. Estimated standard paid-tier token cost is separate from unknown actual billing. Hardware/software metadata is recorded; no dedicated-machine or performance isolation claim is made.

## Traceability, determinism and interventions

Six independently generated two-page native PDFs contain 24 literal field/page expectations. A source-location match requires value, filename, SHA-256 and page agreement with the authored manifest, not mere citation presence. All emitted observations are checked too. One raster-only scan tests default OCR availability. These are component checks, not finding-level legal entailment. `citation_audit.csv` checks LLM document/page/quote matches against supplied MCA transcripts; unmatched references are unverified under that contract, not automatically fabricated. RAG legal citation attribution and semantic relevance still require source-specific expert evaluation.

Repeated B4 output hashes test frozen-input determinism. A byte-identical duplicate tests extraction invariance. ESIC rule selection is probed on pre-effective, effective, supported and malformed months. Reassessment changes payment/period on the same base facts and records updated fingerprints and labels. This is in-memory reassessment, not a persistent upload/update lifecycle experiment.

| Requested ablation | Executed intervention | Interpretation |
|---|---|---|
| Without provenance validation | Disable critic `_requires_provenance` only | Partial; domain evidence gates remain. No global causal claim. |
| Without temporal selection | Replace both ESIC selector references with current rule | Narrow actual intervention on ESIC only. |
| Without evidence-conflict handling | Remove ESIC cross-document validator | Removes identity/period/payment reconciliation together; bundled, not an isolated conflict detector. |
| Without conservative review gating | Map final REVIEW to READY | Downstream policy counterfactual; not a single-component implementation ablation. |
| Without Legal RAG | Not executed as a removal | B4 decision path does not call RAG; decision effect not identifiable here. B1/B2 examine retrieval with a different decision mechanism. |
| Without LLM extraction | Not executable | No LLM extraction component is implemented in the inspected path. |

All weakened configurations operate on isolated synthetic data in separate processes/patch contexts. Production source and manuscript files remain untouched. See `statistical_analysis.md` for assumptions, paired sensitivity tests and confidence interval limitations.
