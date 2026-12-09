# Verified related work and comparison boundaries

Search/access date: 2026-10-31. Six relevant works are considered: five conference publications and one explicitly identified preprint. Primary evidence is author manuscripts, official conference/ACL pages, institutional repositories and author artifacts. Publisher DOI endpoints for two IEEE papers were inaccessible. A DOI candidate is not silently promoted to verified metadata. Public artifact availability is distinct from successful reproduction: **none of the external systems was executed in this study**.

## Bibliographic and methodological evidence

### [1] Hsia, Yu and Jiang — neuro-symbolic financial compliance

Yung-Shen Hsia, Fang Yu, and Jie-Hong Roland Jiang, *Neuro-Symbolic Compliance: Integrating LLMs and SMT Solvers for Automated Financial Legal Analysis*, AIware 2025. The [conference program](https://conf.researchr.org/track/aiware-2025/aiware-2025-papers) abbreviates the title to “LLMs and SMT”; the [author manuscript](https://arxiv.org/abs/2601.06181) appeared in January 2026. Verified preprint DOI: **10.48550/arXiv.2601.06181**. Proceedings DOI candidate **10.1109/AIWARE69974.2025.00010** was surfaced by indexing, but its publisher endpoint could not be accessed; primary-source DOI confirmation remains pending.

The approach translates Taiwanese financial statutes/cases into SMT, repairs encodings and uses Z3 optimization. The [paper, Table I and Section IV](https://arxiv.org/html/2601.06181v1) reports 87 enforcement cases, SMT-generation correctness 0.8621, and mean generation time 36.85 s. These measure encoding quality, not filing readiness. Its violation-oriented selection and expected-UNSAT refinement limit application to mixed compliant/non-compliant populations. The [author repository](https://github.com/shiayongshen/Neuro-symbolic-compliance) exposes code, dataset and experiments; reproduction was not attempted. ACOS uses manually programmed checks rather than generated SMT. Comparison type: **conceptual architecture**, with possible future adapted implementation comparison.

### [2] Hassani et al. — LLM compliance assessment

Shabnam Hassani, Mehrdad Sabetzadeh, Daniel Amyot, and Jain Liao, *Rethinking Legal Compliance Automation: Opportunities with Large Language Models*, IEEE RE 2024, RE@Next! track. [Official program](https://conf.researchr.org/details/RE-2024/RE-2024-re-next--papers/19/Rethinking-Legal-Compliance-Automation-Opportunities-with-Large-Language-Models) and [manuscript](https://arxiv.org/abs/2404.14356) confirm publication; the program spells the last author's first name “Jian,” while the manuscript spells “Jain,” followed here. Verified preprint DOI: **10.48550/arXiv.2404.14356**. Proceedings DOI candidate **10.1109/RE59067.2024.00051** needs publisher confirmation.

The system prompts LLMs with GDPR rules and DPA passages. [Table I](https://arxiv.org/html/2404.14356v1) reports preliminary GPT-4-0125-preview mean accuracy increasing from 41% for sentences to 81% for paragraphs. Section VII explicitly limits generalizability, justification evaluation and temporal handling. It describes public Python material and a reimplemented BERT baseline; linked implementation retrieval was not independently completed. This supports a **conceptual baseline design**, not direct replication: our B1/B2 use different models, laws, cases and labels. Its percentages cannot establish a ranking against ACOS.

### [3] Abualhaija et al. — MURCIA

Sallam Abualhaija, Marcello Ceci, Nicolas Sannier, Domenico Bianculli, Lionel C. Briand, Dirk Zetzsche, and Marco Bodellini, *AI-enabled Regulatory Change Analysis of Legal Requirements*, IEEE RE 2024, pp. 5–17. DOI **10.1109/RE59067.2024.00012** is verified by the [institutional publication record](https://orbilu.uni.lu/handle/10993/60766). The author postprint is linked there; direct PDF retrieval timed out during this audit.

MURCIA uses language models and a taxonomy to assist analysts with regulatory changes. Evaluation covers four financial regulations. The verified abstract reports F1 of 90.5% for textual change, 90.8% for meaning change and 83.7% for legal interpretation. These are distinct outcomes, not compliance classification accuracy. The [versioned artifact](https://zenodo.org/records/10959276), DOI **10.5281/zenodo.10959276**, contains annotated data, notebook and requirements under a non-commercial license. Annotation details and numerical table denominators were not independently re-extracted from the inaccessible PDF. Comparison type: **component/conceptual temporal capability**. ACOS selects some encoded versions; it does not implement MURCIA's change-analysis task.

### [4] Pipitone and Houir Alami — LegalBench-RAG

Nicholas Pipitone and Ghita Houir Alami, *LegalBench-RAG: A Benchmark for Retrieval-Augmented Generation in the Legal Domain*, 2024, arXiv:2408.10343; DOI **10.48550/arXiv.2408.10343**. [Author record](https://arxiv.org/abs/2408.10343) confirms metadata. A peer-reviewed venue was **not verified**; template keywords such as ICML do not establish acceptance.

The [paper](https://arxiv.org/html/2408.10343v1) evaluates precise evidence retrieval, using 6,858 query-answer pairs derived from expert-annotated legal datasets. It compares chunking and reranking through precision/recall at varying k. For example, Table 5 reports PrivacyQA precision@1 of 14.38% and recall@64 of 84.19% for recursive splitting; these describe retrieval, not decision quality. [Code and data](https://github.com/zeroentropy-ai/legalbenchrag) are public; repository relocation is visible. Comparison type: **component-level retrieval benchmark**. ACOS's small local source store and synthetic page probes do not reproduce this evaluation, and source-ID coverage cannot substitute for precise retrieval correctness.

### [5] Koreeda and Manning — ContractNLI

Yuta Koreeda and Christopher Manning, *ContractNLI: A Dataset for Document-level Natural Language Inference for Contracts*, Findings of EMNLP 2021, pp. 1907–1919. DOI **10.18653/v1/2021.findings-emnlp.164**, verified by [ACL Anthology](https://aclanthology.org/2021.findings-emnlp.164/).

The task predicts entailment, contradiction or absence for hypotheses and identifies evidence spans in 607 annotated contracts. The proposed baseline combines span classification and context segmentation. The ACL abstract identifies exception/negation and long-context difficulties. [Author data repository](https://github.com/stanfordnlp/contract-nli) is accessible; complete model reproduction was not inspected. Direct PDF retrieval timed out, so no model-performance percentages are quoted. Comparison type: **component-level evidence and uncertainty methodology**. NLI neutral is not legally equivalent to ACOS REVIEW, and contracts do not test Indian statutory applicability or filing readiness.

### [6] Chalkidis et al. — LexGLUE

Ilias Chalkidis, Abhik Jana, Dirk Hartung, Michael Bommarito, Ion Androutsopoulos, Daniel Martin Katz, and Nikolaos Aletras, *LexGLUE: A Benchmark Dataset for Legal Language Understanding in English*, ACL 2022, pp. 4310–4330. DOI **10.18653/v1/2022.acl-long.297**, verified by [ACL](https://aclanthology.org/2022.acl-long.297/); the full middle name for Katz follows the [paper](https://aclanthology.org/2022.acl-long.297.pdf).

LexGLUE standardizes legal NLU tasks and compares generic and legal-language models. Section 5.1 reports five seeds, selection using development performance, and micro/macro-F1. No task score is used as an ACOS comparator. The [author repository](https://github.com/coastalcph/lex-glue) and ACL software artifact provide reproducibility material. Comparison type: **evaluation methodology/component context**. Task, jurisdiction and input differences preclude direct performance inference; this study adopts explicit splits and class-sensitive metrics, not LexGLUE's dataset as a substitute compliance test.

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
