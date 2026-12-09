# Reproduction guide

This directory is a completed executable pilot with explicit missing evidence, not a certified legal benchmark. Read `limitations.md` before using numerical results. The existing application and manuscript were not edited. Original dirty changes were preserved; use the recorded file hashes rather than Git HEAD alone to identify the evaluated implementation.

## Environment and inputs

Recorded host: Windows 11 build 26300, Python 3.14.0, 16 logical CPUs, Intel64 Family 6 Model 197. RAM/peak memory were not measured. The interpreter was the parent project's `.venv/Scripts/python.exe`. Exact installed package versions are in `raw/environment.json` and `requirements_snapshot.txt`; the latter is an environment snapshot, not a promise that every package is required. Use the repository's dependency management first. Principal evaluation dependencies already installed: pytest, google-genai, pydantic, ReportLab, PyMuPDF, pypdf.

Source identity: Git HEAD and initial dirty status in `raw/environment.json`; inventoried source hashes and AST names in `raw/source_inventory.json`; final integrity check in `raw/source_integrity_check.json`. No private runtime stores, credentials, or `.env` values were copied. Synthetic documents contain fictitious entities and employee identities.

`dataset.jsonl` contains 48 cases (8 development, 40 evaluation); `raw/dataset_freeze.json` records its SHA-256 before benchmark execution. Do not regenerate, relabel, or tune on this pilot and call it held-out validation. `label_register.csv` supplements statutory/task scope; all labels require independent adjudication. A frozen `rule_version` field contains the scenario period, not a universally verified legal version ID.

## Inspect and recompute without API access

Run from the repository root in PowerShell:

```powershell
python research_evaluation/analyze_results.py
python research_evaluation/supplementary_analysis.py
python research_evaluation/publication_materials.py
python -m pytest research_evaluation/test_research_integrity.py -q
```

These commands derive tables, charts, statistics and LaTeX from existing recorded results; they do not call Gemini or run production assessments. Run after all live execution has finished. Figure PDFs are rendered to PNG using PyMuPDF; visual QA is recorded separately. No LaTeX compiler was assumed and no compiled IEEE paper is claimed.

## Execute fresh experiments

Use a **separate copy of the complete evaluated working tree**, preserving this original evidence bundle. In that copy archive the existing `research_evaluation/raw/runs`, `raw/recovery`, `raw/prompts`, derived result files and synthetic output directories before execution. The runner refuses to overwrite recorded runs and otherwise skips existing slots. Do not delete the only copy of raw evidence. The dataset generator intentionally refuses to overwrite the frozen dataset.

```powershell
python research_evaluation/run_benchmark.py --systems B3 B4 --split development --repeats 1
python research_evaluation/run_benchmark.py --systems B3 B4 A_no_provenance_critic A_no_temporal_ESIC A_no_cross_document_ESIC A_review_to_ready_policy --repeats 3
python research_evaluation/component_probes.py
```

The local runner executes patches sequentially within its research process. They never modify application source. Local assessment records include full workflow outputs, findings, critic results, and internal execution errors. Synthetic PDF creation occurs before the timed assessment call.

For live baselines, configure a Gemini key locally using the existing environment or `.env`; never put a key in a command, report, or commit. Model alias in this run was `gemini-flash-lite-latest`, observed provider version `gemini-3.5-flash-lite`. A later alias may change; use the observed version if still available and report any substitution. Temperature 0, JSON response mode and maximum 2,048 output tokens were set. Provider defaults for seed, top-p and thinking remain uncontrolled. Repeated temperature-zero calls are not assumed deterministic.

```powershell
python research_evaluation/run_benchmark.py --systems B1 B2 --repeats 3 --workers 1 --live
python research_evaluation/recover_live.py
```

These commands transmit only the synthetic task inputs and repository legal excerpts, and can incur API charges. The recorded original batch used two workers and was interrupted after throttling; one recovery per failed/unattempted slot used one worker and a minimum 4.5-second start interval, with a three-consecutive-failure circuit breaker. The first command still does not pace successful calls. Inspect account quotas and retain all failures; the recovery command is the recorded bounded recovery protocol, not an indefinite retry loop. Network access may require the host's normal execution approval. A rerun can differ in latency, output, quota behavior and model version.

## Existing application tests

The preserved logs and JUnit XML are the authoritative results. Fresh equivalents:

```powershell
python -m pytest tests domains/epfo/tests -q
$env:ACOS_ENABLE_EPFO = '1'
python -m pytest tests domains/epfo/tests -q
Remove-Item Env:ACOS_ENABLE_EPFO
```

Original runs used `python -m pytest -q` before research integrity tests were added. They reported 1,256 passes/1 skip in default configuration, and 1,253 passes/3 failures/1 skip with EPFO enabled. New full-suite counts will include any newly added research checks; do not rewrite historical logs or treat counts as accuracy.

## Output contract and accounting

- `raw/runs/*.json`: immutable first attempts, including errors; `raw/recovery/*.json`: immutable recovery attempts. Preflights are separate and excluded from benchmark case counts.
- `raw/prompts/*.json`: exact frozen system prompt and task payloads. Labels/reasons are absent. B2 retains retrieved chunks, provenance and version metadata.
- `benchmark_results.csv`, `ablation_results.csv`: one effective row per case/system/run. Original success wins; otherwise successful recovery replaces failure in this classification view only.
- `attempts.csv`, `operational_performance.csv`: preserve failure/retry accounting and measured call times. Sleep/pacing and unmeasured failed-call tokens are not invented.
- `summary_metrics.csv`, `raw/metrics.json`: first-run metrics, confusion matrices, class-specific precision/recall, review and false-blocking rates. `repeat_metrics.csv` and `stability_results.csv` retain all three runs without pooling them as independent cases.
- `paired_statistics.csv`: exploratory paired valid-agreement comparisons; `sensitivity_excluding_disputed_case.csv`: posthoc sensitivity excluding the known GST scope/label dispute.
- `traceability_results.csv`: independently specified literal field-location probe. `citation_audit.csv` checks LLM document/page/quote matching only; `finding_provenance.csv` audits ACOS finding field presence. These are different units, not a common semantic-citation leaderboard.
- `cost_estimates.csv`: standard paid-price estimates using measured provider token usage. Input USD0.30/million; output including thinking USD2.50/million, verified 31 October 2026 against [Google pricing](https://ai.google.dev/gemini-api/docs/pricing). Actual account tier and billed amounts are unknown; free-tier billing could be zero. Unknown failed-request consumption is excluded, not imputed.
- `error_analysis.csv`: machine-readable mismatches/internal errors with raw-record links. `figures/`: source-backed vector PDF and PNG plots. `ieee_experimental_results.tex` and `references.bib`: reviewable replacement sections and bibliography, not edits to the user's manuscript.

Random schedule/bootstrap seed: 20261031. First-run reporting is an exploratory convention, not preregistration. Statistical intervals do not account for template dependence or legal-label uncertainty. Full conclusions require a fresh independently adjudicated corpus and fair end-to-end adapters.
