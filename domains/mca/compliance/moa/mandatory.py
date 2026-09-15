"""Actual finding-slot coverage for the MOA pipeline."""
from collections import Counter

def evaluate_mandatory_completeness(assessment, findings):
    expected={f'{rule}:{subject}' for rule,subject in assessment.expected_slots}
    keys=[f.finding_id for f in findings]
    counts=Counter(keys)
    missing=sorted(expected-set(keys)); duplicates=sorted(k for k,v in counts.items() if v>1)
    invalid=[f.finding_id for f in findings if f.compliance!='MOA' or f.status not in ('PASS','FAIL','REVIEW','NOT_APPLICABLE')]
    unresolved=[g for g in assessment.context.legal_gates if g.relevance.value in ('YES','UNKNOWN')]
    review_findings=[f.finding_id for f in findings if f.status=='REVIEW']
    complete=not missing and not duplicates and not invalid and not unresolved and not review_findings
    evidence={'expected_slots':sorted(expected),'missing':missing,'duplicates':duplicates,'invalid':invalid,'unresolved_gates':[g.gate_id.value for g in unresolved],'unresolved_evaluations':review_findings}
    return complete, evidence
