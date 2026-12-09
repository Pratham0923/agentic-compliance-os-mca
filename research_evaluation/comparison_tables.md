# Comparative evidence

## Table A — Published research capability comparison

S = Supported in inspected source; P = Partially supported or limited to a component; NR = Not reported in inspected evidence. NR does **not** mean absent. Oversight refers to system design, not proof that every output was professionally reviewed.

| System | Task / jurisdiction | Reasoning technique | Deterministic verification | Evidence provenance | Temporal handling | Human oversight | Available evaluation evidence |
|---|---|---|---|---|---|---|---|
| ACOS | Selected Indian MCA/GST/EPFO/ESIC workflows | Python rules, deterministic orchestration, optional retrieval/LLM explanation | S, encoded checks; legal correctness unproven | P, domain-dependent locations and references | P, selected dated rules | S, software review/approval states | Local regression logs and provisional synthetic pilot |
| Hsia et al. | Taiwan financial enforcement | LLM + SMT + optimization | S, encoded constraints | P, constraint/case trace | NR | S, interactive design and encoding inspection | 87 cases; encoding/solver experiments |
| Hassani et al. | GDPR / DPAs | Rule-conditioned LLM prompts | NR | P, generated explanations | NR; limitation stated | P, expert collaboration | Preliminary paragraph/sentence experiments |
| MURCIA | Financial regulatory change | Language models + change taxonomy | NR | P, paired provisions | S, change analysis | S, analyst assistance | Four regulations; annotated artifact |
| LegalBench-RAG | Legal document retrieval | Retrieval/chunking/reranking | NR | S, gold evidence spans | NR | P, expert source annotation | Public retrieval benchmark; preprint |
| ContractNLI | Contract inference | NLI + evidence-span classification | NR | S, annotated spans | NR | P, annotations | 607 contracts; baseline research |
| LexGLUE | English legal NLU, multiple tasks | Supervised language models | NR | P, task-dependent | NR | P, dataset annotations | Standardized tasks, multiple seeds |

**No directly comparable published implementation was evaluated.** Hsia and Hassani are architecture comparators; the other works inform component evaluation. Published numbers belong only in this literature table/text, never in the common-benchmark performance table. Novelty claims require a broader systematic review and a precisely delimited contribution beyond combining already-established techniques.


## Table B — Controlled-input pilot, first run

All labels are provisional investigator judgments. This is not the requested final expert-adjudicated held-out benchmark. B3 is a task-specific reference sharing the task specification, not an end-to-end baseline. MCA LLMs receive exact text; B4 parses PDFs. Other domains use structured records. Legal access and scope differ as documented.

| System | Cases / completed | Label agreement | Valid agreement* | Macro-F1 | False-ready / non-ready | False-blocked / ready | REVIEW rate | Median / p95 s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| B1 | 40 / 40 | 21/40 (52.5%) | 21/40 | 0.497 | 4/33 | 4/7 | 37.5% | 2.031 / 4.886 |
| B2 | 40 / 40 | 20/40 (50.0%) | 20/40 | 0.479 | 4/33 | 4/7 | 60.0% | 2.334 / 3.667 |
| B3 | 40 / 40 | 40/40 (100.0%) | 40/40 | 1.000 | 0/33 | 0/7 | 35.0% | 0.000 / 0.000 |
| B4 | 40 / 40 | 29/40 (72.5%) | 23/40 | 0.649 | 0/33 | 5/7 | 20.0% | 0.003 / 0.042 |

*Valid agreement additionally requires no internal module execution error. BLOCKED after a crash is not credited as correct compliance reasoning. Missing runs and source-access failures are not REVIEW predictions. Denominators cover recorded first runs; planned first runs = 40 per system. Full runs and domains are in the CSVs. Latency is successful call time, excluding retries, preparation and human work.
