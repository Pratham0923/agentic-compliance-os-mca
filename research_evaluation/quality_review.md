# Final research-artifact review

Resumed and finalized on 1 November 2026 from immutable experiment outputs dated 31 October 2026. No successful experiment was rerun on resume.

- All ten requested deliverables exist; final tables and figures derive from recorded outputs.
- 928 recorded attempts resolve to 780 evaluation slots and 16 development slots. Evaluation includes 540 local runs, 239 successful live runs and one final failed live slot. Attempts and effective slots are separate units.
- The B2 failure is preserved: initial HTTP429, recovery JSONDecodeError. The failure handler did not preserve the malformed response or usage metadata. Its cause and token cost cannot be reconstructed.
- Six integrity checks passed: dataset hash/split, prompt label exclusion, reference statistics, internal-error credit, complete first-run accounting, and LaTeX structure/citation keys. Test XML/log are retained.
- All 745 initially inventoried application files match the initial audit hashes. Existing dirty changes were preserved. No existing manuscript was changed.
- Both vector figure PDFs were rendered and visually inspected. Text, intervals, counts and caveats are legible and unclipped; automated text bounding-box checks also passed. Figures use nominal intervals with their dependence caveat visible.
- No LaTeX compiler is available. The replacement section has nine subsections and resolvable bibliography keys, but compiled IEEE layout remains unverified.
- Frozen B2 retrieval is incomplete for 20/40 cases. No complete-RAG claim is justified.
- Statistical comparisons include internal-error-adjusted label agreement, conservative output rates, repeat variability and a clearly posthoc disputed-case sensitivity. These are not independently validated legal accuracy or population-risk estimates.
- This skeptical review is performed by the same investigator. It is not an independent human peer review. The absent qualified legal adjudication is a substantive blocker to a strong empirical IEEE claim.

Disposition: **reproducible engineering pilot / architecture-paper foundation**. Broad superiority, complete legal coverage, semantic citation accuracy, and methodological novelty remain unsupported. See `limitations.md` for the evidence needed before submission and `PROGRESS.md` for the exact resumption state.
