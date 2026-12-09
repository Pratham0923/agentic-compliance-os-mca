"""Generate figures, review summary and LaTeX exclusively from recorded analyses."""
import csv
import json
from pathlib import Path
from collections import Counter
from reportlab.graphics.shapes import Drawing, String, Line, Circle
from reportlab.graphics import renderPDF
from reportlab.lib.colors import HexColor
import pymupdf
from analyze_results import HERE, wilson

def read(name):
    with (HERE / name).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))

def chart(name, title, subtitle, items, footer):
    folder = HERE / 'figures'
    folder.mkdir(exist_ok=True)
    drawing = Drawing(540, 265)
    ink, grey, blue = map(HexColor, ('#182939', '#607080', '#176B92'))
    drawing.add(String(20, 242, title, fontName='Helvetica-Bold', fontSize=13, fillColor=ink))
    drawing.add(String(20, 225, subtitle, fontName='Helvetica', fontSize=9, fillColor=grey))
    left, width, bottom = 205, 260, 68
    for tick in range(6):
        x = left+width*tick/5
        drawing.add(Line(x, bottom, x, 203, strokeColor=HexColor('#E0E5E8'), strokeWidth=.5))
        drawing.add(String(x, bottom-14, str(tick*20), textAnchor='middle', fontSize=9, fillColor=grey))
    drawing.add(String(left+width/2, bottom-29, 'Percent of cases', textAnchor='middle', fontSize=9, fillColor=ink))
    for i, (label, numerator, denominator, color) in enumerate(items):
        y = 187-i*43
        low, high = wilson(numerator, denominator)
        c = HexColor(color)
        drawing.add(String(20, y-3, label, fontName='Helvetica', fontSize=10, fillColor=ink))
        drawing.add(Line(left+low*width, y, left+high*width, y, strokeColor=c, strokeWidth=2))
        for value in (low, high):
            drawing.add(Line(left+value*width, y-4, left+value*width, y+4, strokeColor=c, strokeWidth=1))
        drawing.add(Circle(left+numerator/denominator*width, y, 3.8, fillColor=c, strokeColor=c))
        drawing.add(String(485, y-3, f'{numerator}/{denominator}', fontName='Helvetica-Bold', fontSize=10, fillColor=ink))
    for i, text in enumerate(footer):
        drawing.add(String(20, 24-i*11, text, fontSize=8, fillColor=grey))
    target = folder / (name+'.pdf')
    renderPDF.drawToFile(drawing, str(target))
    doc = pymupdf.open(target)
    doc[0].get_pixmap(matrix=pymupdf.Matrix(2, 2)).save(folder / (name+'.png'))
    doc.close()

def pct(value):
    return f'{100*float(value):.1f}'

def main():
    summaries = read('summary_metrics.csv')
    m = {r['system']: r for r in summaries if r['domain'] == 'ALL'}
    esic = {r['system']: r for r in summaries if r['domain'] == 'ESIC'}
    operational = {r['system']: r for r in read('operational_performance.csv')}
    pairs = {r['comparison']: r for r in read('paired_statistics.csv')}
    stability = {r['system']: r for r in read('stability_results.csv')}
    chart('decision_agreement', 'Provisional task-label agreement', 'First run; internal execution errors receive no reasoning credit',
          [(name, int(m[s]['valid_correct']), int(m[s]['n']), color) for s,name,color in
           [('B1','B1: LLM only','#768896'), ('B2','B2: LLM + retrieval','#176B92'), ('B4','B4: ACOS selected path','#A65429')]],
          ['Bars: nominal 95% Wilson intervals; four template families violate independent-case assumptions.',
           'B3 specification reference: 40/40; excluded from this plot because its validation is not independent.'])
    chart('esic_safety_ablation', 'ESIC false-ready sensitivity', 'First run; READY predictions among eight provisionally non-ready cases',
          [(name, int(esic[s]['false_ready']), int(esic[s]['unsafe_n']), color) for s,name,color in
           [('B4','ACOS selected path','#176B92'), ('A_no_temporal_ESIC','Force current version','#A65429'),
            ('A_no_cross_document_ESIC','Remove cross-document checks','#9D3C51')]],
          ['Bars: nominal 95% Wilson intervals. Synthetic, provisional labels; no population-risk inference.',
           'Cross-document intervention removes a bundle of identity, period and reconciliation checks.'])
    table = []
    for s in ('B1', 'B2', 'B3', 'B4'):
        r = m[s]
        table.append(f"{s} & {r['correct']}/{r['n']} & {r['valid_correct']}/{r['n']} & {float(r['macro_f1']):.3f} & {r['false_ready']}/{r['unsafe_n']} & {r['false_blocked']}/{r['ready_n']} " + chr(92)*2)
    b4 = m['B4']
    tex = r'''% Generated from recorded output CSVs. Replacement sections for review only.
% Include references.bib with \bibliographystyle{IEEEtran} in the host manuscript.
% Requires graphicx and booktabs if figures/tables are included.
\subsection{Experimental Setup}
We evaluated the existing ACOS working tree without changing production rules.
The host ran Windows 11, Python 3.14.0 and 16 logical CPU threads;
package versions, dirty-source hashes, prompts and raw outputs accompany the artifact.
Default regression testing yielded 1,256 passes and one skip; enabling EPFO
yielded 1,253 passes, three configuration-dependent failures and one skip.
These counts are software checks, not compliance-accuracy observations.
The live baselines used Gemini 3.5 Flash-Lite (observed version), temperature zero,
JSON responses and a 2,048-output-token limit. Model aliases and provider defaults
limit exact remote reproducibility. Each evaluation configuration had three scheduled repeats;
B1 completed 120/120 and B2 119/120 calls successfully. B2's final failed slot had
a JSON parsing error after its bounded recovery attempt. Its response and token
usage were not retained by the failure handler, limiting postmortem analysis.
First-run reporting is an exploratory convention, not a preregistered analysis.

\subsection{Dataset and Ground Truth}
The pilot contains 48 synthetic cases: 12 per domain, comprising two development
and ten evaluation cases per domain. Evaluation labels comprise seven READY,
19 BLOCKED and 14 REVIEW judgments. Labels and dataset hashes were frozen before
execution and were not generated from ACOS outputs. Nevertheless, the same
investigator designed the cases, labels and bounded rules reference; qualified
independent adjudication was unavailable. Consequently, these are provisional
task-label agreement results, not established legal accuracy or a final held-out benchmark.
Four template families constrain diversity. One GST applicability label conflicts
with its stipulated scope; an explicitly posthoc exclusion sensitivity is supplied.
Statutory scope is limited to selected MCA deadline and ESIC contribution rules;
GST arithmetic and EPFO reconciliation do not establish comprehensive legal coverage.

\subsection{Baseline Methods}
B1 uses an LLM with a fixed structured decision prompt. B2 uses the same prompt
and model with up to three authoritative repository legal chunks. B3 is a small
deterministic decision-stage reference on investigator-constructed facts;
its perfect agreement is specification consistency, not independent validation.
B4 executes ACOS's normal registry, selected-module pipeline, consolidation,
critic and readiness policy. It does not call an LLM or legal retrieval on these paths.
All systems receive the same scenarios, but MCA LLM inputs contain exact PDF
transcripts, while B4 parses generated PDFs; the other domains use structured
records. Legal knowledge and adapter projection differ. Thus this is a controlled-input
pilot with explicit asymmetries, not an equal end-to-end document benchmark.
No published external implementation was reproduced.

\subsection{Evaluation Metrics}
We report three-class agreement, macro-F1, confusion matrices, unsafe-decision
precision/recall, review rate, false blocking and false-ready counts.
Non-ready ground truth includes BLOCKED and REVIEW; known-BLOCKED results are
also recorded separately. Internal failures that yield BLOCKED are excluded from
valid reasoning agreement. Nominal 95\% Wilson intervals use cases, not repeats,
as denominators. Exploratory exact paired McNemar tests, Holm correction and
5,000 paired-case bootstrap resamples use seed 20261031. Template dependence
and uncertain labels preclude confirmatory population inference.
Traceability checks distinguish literal location matching from semantic entailment.

\subsection{Comparative Results}
Table~\ref{tab:acos-pilot} summarizes the common 40-case first run.
\begin{table}[t]
\centering
\caption{Provisional pilot results. Agree.: raw label agreement; valid: excludes
internal errors; FR: false-ready; FB: false blocking. B3 is a specification reference.}
\label{tab:acos-pilot}
\begin{tabular}{lrrrrr}
\toprule
System & Agree. & Valid & Macro-F1 & FR & FB \\
\midrule
''' + '\n'.join(table) + r'''
\bottomrule
\end{tabular}
\end{table}
'''
    tex += f"ACOS achieved {b4['correct']}/{b4['n']} raw agreement and {b4['valid_correct']}/{b4['n']} valid agreement ({pct(b4['valid_accuracy'])}\\%; nominal Wilson interval [{pct(b4['valid_accuracy_low95'])}, {pct(b4['valid_accuracy_high95'])}]\\%). "
    tex += f"It produced {b4['false_ready']}/{b4['unsafe_n']} false-ready predictions, with a nominal upper 95\\% Wilson bound of {pct(b4['false_ready_high95'])}\\%, and falsely blocked {b4['false_blocked']}/{b4['ready_n']} READY-labeled cases. "
    tex += f"B1 and B2 each produced {m['B1']['false_ready']}/{m['B1']['unsafe_n']} false-ready predictions in the first run. "
    tex += f"Paired valid-agreement differences for ACOS versus B1 and B2 were {pct(pairs['B4-B1']['accuracy_difference'])} and {pct(pairs['B4-B2']['accuracy_difference'])} percentage points; exact McNemar $p$ values were {float(pairs['B4-B1']['mcnemar_exact_p']):.3f} and {float(pairs['B4-B2']['mcnemar_exact_p']):.3f}, respectively. Both Holm-adjusted values were 1.000. "
    tex += r'''These data establish neither superiority nor equivalence. Zero observed
false-ready decisions do not prove zero underlying risk.

Successful-call latency excludes input preparation, retry waiting and human work.
'''
    for s in ('B1','B2','B4'):
        r=operational[s]
        tex += f"{s} median/p95 call latency across successful repeats was {float(r['call_median_seconds']):.4f}/{float(r['call_p95_seconds']):.4f} seconds. "
    cost=sum(float(operational[s]['estimated_standard_paid_usd']) for s in ('B1','B2'))
    tex += f"Recorded live tokens totalled {sum(int(operational[s]['tokens_recorded']) for s in ('B1','B2')):,}; standard paid-price estimated usage cost was USD {cost:.4f}, excluding unreported failed-call usage and preflights. Actual billing was unavailable. "
    tex += r'''These differing boundaries do not support an end-to-end speedup claim.

\subsection{Ablation Study}
On the ten ESIC cases, forcing the current regime reduced agreement from 8/10
to 7/10 and produced one false-ready decision among eight non-ready cases.
Removing the bundled cross-document checks reduced agreement to 5/10 and
produced three false-ready decisions. These support narrow sensitivity to
encoded temporal and reconciliation controls, not independent causal attribution
to each check. Disabling the critic's provenance requirement alone did not
change labels; domain evidence checks remained active. A downstream REVIEW-to-READY
counterfactual produced 8/33 false-ready decisions, but is not a true single-component
ablation. RAG and LLM-extraction removal were inapplicable to the selected B4 paths.

\subsection{Error Analysis}
All ten GST cases encountered a shared-registry argument mismatch and returned
conservative BLOCKED outputs. Six coincided with expected BLOCKED labels;
none received valid reasoning credit. MCA extraction misread company names
and signatories and left auditor evidence unresolved. Some BLOCKED-versus-REVIEW
disagreements reflect unresolved label policy rather than demonstrated legal mistakes.
The native-PDF component probe correctly recovered and located 24/24 expected
fields across six two-page synthetic documents. An image-only PDF yielded no
observations because the default OCR provider was unavailable. Neither finding
source-field coverage nor literal LLM quote matches establish semantic legal
entailment. A common independently annotated finding-level traceability comparison
remains incomplete. ACOS produced identical outputs over three repeats of all
40 cases, including stable internal failures; repeatability is not correctness.

\subsection{Threats to Validity}
Threats include investigator-authored provisional labels, shared template families,
same-author specification-reference bias, a disputed scope/label case, adapter
information loss, exact-text access for LLMs, small class counts and limited
statutory versions. Live throttling required a documented pacing change;
all original failures remain available. One successful recovery per slot was
used without selecting predictions by correctness. Billing, production OCR,
expert review time and deployment-scale behavior were not measured.
Regression tests and technical repeats are not independent legal observations.
Confidence intervals do not incorporate annotation uncertainty or family clustering.

\subsection{Discussion of Research Contributions}
Prior work combines LLMs with formal verification~\cite{hsia2025}, explores
LLM compliance assessment~\cite{hassani2024}, and analyzes regulatory
changes~\cite{abualhaija2024}. LegalBench-RAG evaluates precise retrieval
as a preprint~\cite{pipitone2024}; ContractNLI and LexGLUE provide evidence
and evaluation methodologies~\cite{koreeda2021,chalkidis2022}. Their published
scores concern different tasks and datasets and are not performance comparators here.
This artifact contributes a transparent audit, frozen synthetic pilot, executable
baselines, failure accounting and narrowly scoped ablation evidence. It does not
establish a new reasoning method, superior legal accuracy or production safety.
The present evidence supports an engineering prototype evaluation and an
architecture-paper foundation. A strong empirical IEEE submission requires repaired
adapters, independently adjudicated fresh cases, broader document distributions,
verified statutory versions and appropriately powered paired evaluation.
'''
    tex = tex.replace('valid reasoning agreement', 'agreement without internal execution errors')
    repeats = read('repeat_metrics.csv')
    repeat_text = 'Across the three technical repeats, label agreement counts were '
    repeat_text += '; '.join(s+': '+', '.join(r['correct']+'/40' for r in repeats if r['system']==s) for s in ('B1', 'B2'))
    repeat_text += '. ACOS agreement without internal errors remained 23/40. Repeats do not increase independent sample size. '
    tex = tex.replace('Successful-call latency excludes', repeat_text+'\n\nSuccessful-call latency excludes')
    tex = tex.replace('No published external implementation was reproduced.',
        'Frozen B2 retrieval returned three chunks per MCA case, one per ESIC case, '
        'and no authoritative chunks for all ten GST and all ten EPFO cases. '
        'Thus B2 tests the available corpus, not an ideal legally complete RAG system. '
        'No published external implementation was reproduced.')
    (HERE / 'ieee_experimental_results.tex').write_text(tex, encoding='utf-8')
    counts=Counter()
    for r in read('finding_provenance.csv'):
        for k in ('findings','findings_with_nonempty_source_field','findings_with_nonempty_evidence_field'):
            counts[k]+=int(r[k])
    citation=read('citation_audit.csv')
    lines=['# ACOS empirical evaluation: recorded pilot', '',
        '**Conclusion:** no defensible overall superiority claim. ACOS was more conservative on this provisional pilot, with a substantial false-blocking cost and an exposed GST integration defect. This is engineering evidence and an architecture-paper foundation, not a completed independently validated legal benchmark.', '',
        '## Executed scope', '',
        '- 48 frozen synthetic cases; 8 development and 40 evaluation. Evaluation: 7 READY, 19 BLOCKED, 14 REVIEW. All labels remain provisional.',
        '- B1 LLM-only, B2 LLM plus legal retrieval, B3 bounded deterministic reference and B4 normal selected ACOS module paths. Three planned repeats per evaluation case; completion and failures are recorded below.',
        '- Three research interventions plus one review-policy counterfactual; six native PDF location probes, a scanned PDF probe, duplicate stability, temporal selection and evidence-update checks.',
        '- Two full pre-existing test-suite configurations; six primary-source literature records. External research implementations were not reproduced.', '',
        '## First-run results', '',
        '| System | Label agreement | Valid reasoning agreement | False-ready / non-ready | False-blocked / ready |',
        '|---|---:|---:|---:|---:|']
    for s in ('B1','B2','B3','B4'):
        r=m[s]
        lines.append(f"| {s} | {r['correct']}/{r['n']} | {r['valid_correct']}/{r['n']} | {r['false_ready']}/{r['unsafe_n']} | {r['false_blocked']}/{r['ready_n']} |")
    lines += ['', f"B4 valid agreement: {pct(b4['valid_accuracy'])}%, nominal Wilson 95% CI [{pct(b4['valid_accuracy_low95'])}, {pct(b4['valid_accuracy_high95'])}]%. Its 0/33 false-ready result has a nominal 95% upper bound of {pct(b4['false_ready_high95'])}%. Four shared template families and provisional labels prevent population-risk interpretation. B3's 40/40 is a same-author specification consistency check, not validated legal accuracy.", '',
        'B4 versus B1/B2 paired valid-agreement tests do not establish superiority (exact p=.824/.629; Holm p=1 for both). This also does not establish equivalence. All ten GST cases fail internally; six matching BLOCKED labels are excluded from valid reasoning credit. Full domain/class metrics and confusion matrices are preserved.', '',
        '## Operational and repeat evidence', '',
        '| System | Successful slots / planned | Recorded attempts / failures | Median / p95 call seconds | Recorded tokens | Estimated paid USD | Label-unstable cases / 3-run cases |',
        '|---|---:|---:|---:|---:|---:|---:|']
    for s in ('B1','B2','B3','B4'):
        r,t=operational[s],stability[s]
        lines.append(f"| {s} | {r['successful_slots']}/{r['scheduled_slots']} | {r['recorded_attempts']}/{r['failed_attempts']} | {float(r['call_median_seconds']):.5f}/{float(r['call_p95_seconds']):.5f} | {r['tokens_recorded']} | {float(r['estimated_standard_paid_usd']):.5f} | {t['label_unstable_cases']}/{t['cases_with_three_successful_runs']} |")
    lines += ['', 'Costs are standard paid-tier estimates, not bills; failed-call usage and preflights are excluded. Timing excludes preparation, pacing and human work. No comparable end-to-end speedup or expert-workload reduction is claimed.', '',
        '## Traceability and component evidence', '',
        f"The literal field probe verified 24/24 locations/values; default scanned OCR was unavailable. B4 produced {counts['findings']} first-run module findings, of which {counts['findings_with_nonempty_source_field']} had a nonempty `source` field and {counts['findings_with_nonempty_evidence_field']} had a nonempty `evidence` field. These are field-presence counts, not verified citations. Of {len(citation)} first-run LLM citations, {sum(r['exact_supplied_document_page_quote']=='True' for r in citation)} matched an exact supplied MCA document/page/quote; other citation types are unverified by that checker, not automatically fabricated. No cross-system semantic traceability advantage is demonstrated.", '',
        'ESIC temporal removal introduced 1/8 false-ready outcomes; removing bundled cross-document checks introduced 3/8. The partial critic-provenance intervention changed no labels. REVIEW-to-READY postprocessing introduced 8/33 false-ready outcomes, but does not isolate the production gating component. RAG/extraction-LLM ablations are inapplicable to these B4 paths.', '',
        '## Evidence required before submission', '',
        'Independent legal adjudication and disagreement analysis; a fresh held-out multi-template document corpus; repaired shared GST adapter and evaluated extraction improvements; equivalent evidence access; historical and current statutory verification across all four domains; semantic finding/citation labels; powered multi-run comparisons; production OCR and operational/user studies. Two proceedings DOI confirmations remain pending. No new-method novelty or general safety claim is justified.', '',
        'Start with [architecture audit](architecture_audit.md), [methodology](benchmark_methodology.md), [comparison tables](comparison_tables.md), [statistics](statistical_analysis.md), [limitations and integrity review](limitations.md), and [reproduction guide](reproduction_guide.md). Replacement manuscript material: [LaTeX](ieee_experimental_results.tex), [bibliography](references.bib), [figures](figures/).']
    summary = '\n'.join(lines)+'\n'
    summary = summary.replace('Valid reasoning agreement', 'Agreement without internal errors')
    summary = summary.replace('valid reasoning credit', 'error-free agreement credit')
    summary += '\nB2 retrieval supplied three chunks per MCA case and one per ESIC case, but no authoritative chunks for any GST or EPFO case (20/40 cases). This is an evaluation of the available corpus, not ideal RAG. See `retrieval_coverage.csv`. The remaining B2 run2 failure is a JSON parsing error; its raw response and token usage were not retained.\n'
    (HERE / 'README.md').write_text(summary, encoding='utf-8')
    print('Generated two vector PDF/PNG figures, IEEE replacement sections and review summary.')

if __name__ == '__main__':
    main()
