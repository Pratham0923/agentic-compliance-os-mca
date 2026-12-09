# ACOS empirical evaluation: recorded pilot

**Conclusion:** no defensible overall superiority claim. ACOS was more conservative on this provisional pilot, with a substantial false-blocking cost and an exposed GST integration defect. This is engineering evidence and an architecture-paper foundation, not a completed independently validated legal benchmark.

## Executed scope

- 48 frozen synthetic cases; 8 development and 40 evaluation. Evaluation: 7 READY, 19 BLOCKED, 14 REVIEW. All labels remain provisional.
- B1 LLM-only, B2 LLM plus legal retrieval, B3 bounded deterministic reference and B4 normal selected ACOS module paths. Three planned repeats per evaluation case; completion and failures are recorded below.
- Three research interventions plus one review-policy counterfactual; six native PDF location probes, a scanned PDF probe, duplicate stability, temporal selection and evidence-update checks.
- Two full pre-existing test-suite configurations; six primary-source literature records. External research implementations were not reproduced.

## First-run results

| System | Label agreement | Agreement without internal errors | False-ready / non-ready | False-blocked / ready |
|---|---:|---:|---:|---:|
| B1 | 21/40 | 21/40 | 4/33 | 4/7 |
| B2 | 20/40 | 20/40 | 4/33 | 4/7 |
| B3 | 40/40 | 40/40 | 0/33 | 0/7 |
| B4 | 29/40 | 23/40 | 0/33 | 5/7 |

B4 valid agreement: 57.5%, nominal Wilson 95% CI [42.2, 71.5]%. Its 0/33 false-ready result has a nominal 95% upper bound of 10.4%. Four shared template families and provisional labels prevent population-risk interpretation. B3's 40/40 is a same-author specification consistency check, not validated legal accuracy.

B4 versus B1/B2 paired valid-agreement tests do not establish superiority (exact p=.824/.629; Holm p=1 for both). This also does not establish equivalence. All ten GST cases fail internally; six matching BLOCKED labels are excluded from error-free agreement credit. Full domain/class metrics and confusion matrices are preserved.

## Operational and repeat evidence

| System | Successful slots / planned | Recorded attempts / failures | Median / p95 call seconds | Recorded tokens | Estimated paid USD | Label-unstable cases / 3-run cases |
|---|---:|---:|---:|---:|---:|---:|
| B1 | 120/120 | 185/65 | 2.57855/7.68563 | 75198 | 0.05726 | 11/40 |
| B2 | 119/120 | 187/68 | 2.58500/7.98608 | 224928 | 0.11240 | 6/39 |
| B3 | 120/120 | 120/0 | 0.00002/0.00004 | 0 | 0.00000 | 0/40 |
| B4 | 120/120 | 120/0 | 0.00319/0.04223 | 0 | 0.00000 | 0/40 |

Costs are standard paid-tier estimates, not bills; failed-call usage and preflights are excluded. Timing excludes preparation, pacing and human work. No comparable end-to-end speedup or expert-workload reduction is claimed.

## Traceability and component evidence

The literal field probe verified 24/24 locations/values; default scanned OCR was unavailable. B4 produced 614 first-run module findings, of which 344 had a nonempty `source` field and 305 had a nonempty `evidence` field. These are field-presence counts, not verified citations. Of 55 first-run LLM citations, 41 matched an exact supplied MCA document/page/quote; other citation types are unverified by that checker, not automatically fabricated. No cross-system semantic traceability advantage is demonstrated.

ESIC temporal removal introduced 1/8 false-ready outcomes; removing bundled cross-document checks introduced 3/8. The partial critic-provenance intervention changed no labels. REVIEW-to-READY postprocessing introduced 8/33 false-ready outcomes, but does not isolate the production gating component. RAG/extraction-LLM ablations are inapplicable to these B4 paths.

## Evidence required before submission

Independent legal adjudication and disagreement analysis; a fresh held-out multi-template document corpus; repaired shared GST adapter and evaluated extraction improvements; equivalent evidence access; historical and current statutory verification across all four domains; semantic finding/citation labels; powered multi-run comparisons; production OCR and operational/user studies. Two proceedings DOI confirmations remain pending. No new-method novelty or general safety claim is justified.

Start with [architecture audit](architecture_audit.md), [methodology](benchmark_methodology.md), [comparison tables](comparison_tables.md), [statistics](statistical_analysis.md), [limitations and integrity review](limitations.md), and [reproduction guide](reproduction_guide.md). Replacement manuscript material: [LaTeX](ieee_experimental_results.tex), [bibliography](references.bib), [figures](figures/).

B2 retrieval supplied three chunks per MCA case and one per ESIC case, but no authoritative chunks for any GST or EPFO case (20/40 cases). This is an evaluation of the available corpus, not ideal RAG. See `retrieval_coverage.csv`. The remaining B2 run2 failure is a JSON parsing error; its raw response and token usage were not retained.
