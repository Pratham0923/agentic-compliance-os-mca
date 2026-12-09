# ACOS research evaluation checkpoint

Resumed 2026-11-01. Repository outputs, not prior narrative, establish execution.

## Completed

- Whole-repository structural inventory and focused capability audit; original application preserved. Initial 745-file hashes matched at the previous finalization check.
- Six-paper literature review, bibliography and capability comparison; two publisher DOI confirmations remain pending.
- Frozen 48-case synthetic pilot (8 development, 40 evaluation), labels and prompts; all labels explicitly provisional, not independently legally adjudicated.
- B1/B2/B3/B4 implementations and three scoped interventions plus one review-policy counterfactual.
- 540 local evaluation records, 16 development records, and independent component probes.
- Live recovery finished. B1:120/120 successful slots; B2:119/120. All 40 first-run cases per baseline succeeded. Preserve original throttling failures and recovery records.
- Existing default suite:1256 passed/1 skipped; EPFO-enabled:1253 passed/3 failed/1 skipped. Failures and logs retained.
- Methodology, limitations, reproduction guide, audit, and initial statistical scripts exist.
- Final summaries regenerated from all 928 recorded attempts (780 effective evaluation slots plus 16 development slots; repeated failed attempts remain separate). B2's one uncompleted slot is preserved as JSONDecodeError.
- IEEE replacement LaTeX with nine subsections, summary README, and two vector PDF/PNG figures generated. Both figures visually inspected: legible labels, intervals and caveats, no clipping.
- B2 corpus coverage audited: MCA3 chunks/case, ESIC1; GST/EPFO0. This limitation is now explicit in the final interpretation.

## Recovered interruption and final status

Recovered interruption: live outputs were complete but summaries were stale and publication generation had not run. Those steps are now completed. One LaTeX row-terminator defect was repaired. The effective-output selector retains the final failure when neither attempt succeeds, preserving all attempts separately. No successful experiment was rerun.

**Available-resource pilot finalized.** All ten originally requested files exist and are nonempty. Six targeted integrity checks pass (`raw/research_integrity_tests.xml` and `.log`). Final validation confirms 745 initially inventoried application files unchanged. Both figures have zero text blocks outside their page bounds and passed visual inspection. LaTeX structure and citation keys passed checks; no LaTeX compiler was available, so no compiled manuscript is claimed. A raw JSON hash manifest is saved as `raw_evidence_manifest.json`.

Final first-run results: B1 21/40, B2 20/40, B3 40/40 (same-author specification reference), B4 29/40 raw and 23/40 without internal errors. B4 false-ready 0/33, false-blocking5/7; nominal false-ready upper Wilson bound10.4%. B4 versus B1/B2 valid-agreement p=.824/.629, Holm p=1; false-ready paired p=.125 each (Holm within safety=.25). No general superiority or equivalence established. Labels remain provisional.

## Last successful experiment

Final recorded recovery: `EPFO-overpayment__B2__2.json`; recovery log ends `Recovery finished. Original attempts retained.` No successful experiments need rerunning.

## Current blockers and limitations

- B2 `ESIC-payment_mismatch`, run2: initial HTTP429, recovery JSONDecodeError. Bounded recovery exhausted; leave this as a recorded failure, not an endless retry. Failed-response text/token metadata were not retained.
- Independent qualified legal labels and a genuinely fresh final held-out corpus are unavailable. This cannot be repaired by generating more synthetic variants.
- Normal B4 GST shared route fails internally in all ten cases; production code is not being changed for scoring.
- Common semantic citation ground truth, actual API billing, human review time, production OCR, and broad historical law coverage are incomplete.

## Exact next action

No further automated experiment is required to complete this pilot. Read `README.md` and deliver the recorded findings. The next substantive research action requires independently qualified adjudication and a fresh held-out corpus, followed by a separately authorized engineering/evaluation cycle for the documented defects. Do not relabel this pilot as independently validated or rerun successful experiments merely to seek better scores.

```powershell
python research_evaluation/analyze_results.py
python research_evaluation/supplementary_analysis.py
python research_evaluation/publication_materials.py
python -m pytest research_evaluation/test_research_integrity.py -q --junitxml=research_evaluation/raw/research_integrity_tests.xml
```

Full execution commands and immutable-output behavior are documented in `reproduction_guide.md`. Environment versions are in `raw/environment.json`; source integrity is in `raw/source_integrity_check.json`.
