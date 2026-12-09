# Statistical analysis

Exploratory primary summary: run 0; no best-of-three selection. This pilot was not preregistered. Nominal 95% Wilson intervals use cases, never test counts or repeated executions, as the denominator. These are descriptive conditional intervals under an iid assumption that the four template families do not satisfy. They do not measure legal-label uncertainty or population safety.

Repeated calls are technical replicates. Paired exact McNemar and 5,000 paired-case bootstrap resamples (seed 20261031) are exploratory sensitivity analyses. Three comparisons use Holm adjustment. Family-level uncertainty is not reliably estimable with four domains; no confirmatory significance or equivalence conclusion is justified.

- B1: label agreement 21/40, nominal Wilson 95% CI [0.375, 0.671]; false-ready 4/33, CI [0.048, 0.273]. Valid agreement excludes 0 internal-error cases.
- B2: label agreement 20/40, nominal Wilson 95% CI [0.352, 0.648]; false-ready 4/33, CI [0.048, 0.273]. Valid agreement excludes 0 internal-error cases.
- B3: label agreement 40/40, nominal Wilson 95% CI [0.912, 1.000]; false-ready 0/33, CI [0.000, 0.104]. Valid agreement excludes 0 internal-error cases.
- B4: label agreement 29/40, nominal Wilson 95% CI [0.572, 0.839]; false-ready 0/33, CI [0.000, 0.104]. Valid agreement excludes 10 internal-error cases.

Zero observed false-ready decisions do not establish zero risk. Here non-ready includes both provisional BLOCKED and REVIEW; the separate known-blocked denominator is in summary_metrics.csv. False blocking includes both REVIEW and BLOCKED predictions on READY-labeled cases.

## Paired valid-agreement sensitivity

| Comparison | Pairs | B4-only / other-only correct | Difference | Nominal bootstrap CI | Exact p / Holm p |
|---|---:|---:|---:|---:|---:|
| B4-B1 | 40 | 11 / 9 | 0.050 | [-0.175, 0.275] | 0.82380 / 1.00000 |
| B4-B2 | 40 | 10 / 7 | 0.075 | [-0.125, 0.275] | 0.62906 / 1.00000 |
| B4-B3 | 40 | 0 / 17 | -0.425 | [-0.575, -0.275] | 0.00002 / 0.00005 |

## Safety and repeat sensitivity

Paired first-run false-ready comparisons use the same 33 provisionally non-ready cases. They count crash-induced BLOCKED as non-READY, so they measure output conservatism, not successful legal assessment. This is an additional exploratory endpoint; within-endpoint adjustment does not constitute preregistered study-wide error control.
- B4-B1: false-ready difference -0.121; discordant cases other-only/B4-only 4/0; exact p=0.125, Holm within two safety comparisons=0.250.
- B4-B2: false-ready difference -0.121; discordant cases other-only/B4-only 4/0; exact p=0.125, Holm within two safety comparisons=0.250.

All repeat outcomes are retained; the following are three technical runs of the same cases, not three independent test sets. Averages do not increase the independent sample size.
- B1: agreement without internal errors by repeat = 0.525, 0.400, 0.475; mean=0.467.
- B2: agreement without internal errors by repeat = 0.500, 0.475, 0.550; mean=0.508.
- B3: agreement without internal errors by repeat = 1.000, 1.000, 1.000; mean=1.000.
- B4: agreement without internal errors by repeat = 0.575, 0.575, 0.575; mean=0.575.

Posthoc exclusion of the disputed GST-unknown_applicability case leaves B4 at 23/39 agreement without internal errors and 0/32 false-ready; B1 at 21/39 and 3/32; B2 at 19/39 and 4/32. This is a sensitivity calculation, not relabeling or a replacement primary dataset.

Confusion matrices and class-specific precision/recall/F1 are in raw/metrics.json. CSV summaries use all three fixed classes; absent-class F1 is zero. ERROR is an additional prediction column and counts as incorrect. Failed requests remain in attempts.csv; recovery successes replace failures only in the effective classification view, never in attempt/failure accounting.

Costs: local paths made no paid model calls. Gemini token usage is measured, but actual billed cost and applicable account price tier were not available; cost is NA, not zero. Mean/median/p95 reflect host and network conditions and different task boundaries, so no end-to-end speedup claim is warranted. Review rate is a workload proxy; practitioner minutes were not measured.
