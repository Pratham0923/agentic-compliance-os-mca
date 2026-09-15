"""Actual finding coverage, conditional role slots and fresh evaluation identity."""
from collections import Counter

from .validators import EVENT_RULES
from .document_validators import required_roles
from .assessment import fingerprint


def expected_slots(a):
    slots = {f'{rid}:event' for rid in EVENT_RULES + ['AGM-XDOC-001', 'AGM-XDOC-002', 'AGM-COMP-002']}
    slots.update('AGM-STRUCT-001:role:' + role.value for role in required_roles(a))
    slots.update('AGM-STRUCT-002:document:' + d.document_id for d in a.context.documents.rows)
    return slots


def evaluate_mandatory_completeness(a, findings):
    expected = expected_slots(a)
    keys = [f.evidence.get('evaluation_key') for f in findings]
    counts = Counter(keys)
    missing = sorted(expected - set(keys))
    duplicates = [str(k) for k, count in counts.items() if count != 1]
    unexpected = [str(k) for k in set(keys) - expected]
    invalid = [f.finding_id for f in findings if f.compliance != 'AGM'
               or f.evidence.get('evaluation_id') != a.evaluation_id
               or f.finding_id != f.evidence.get('evaluation_key')
               or not f.finding_id.startswith(f.rule_id + ':')
               or f.status not in ('PASS', 'FAIL', 'REVIEW', 'NOT_APPLICABLE')
               or f.severity != ('ERROR' if f.status == 'FAIL' else 'REVIEW' if f.status == 'REVIEW' else 'INFO')]
    ids = [d.document_id for d in a.context.documents.rows]
    hashes = [i.sha256 for i in a.intakes if i.sha256]
    duplicate_evidence = len(ids) != len(set(ids)) or len(hashes) != len(set(hashes))
    gates = a.gates()
    unresolved = [g['gate_id'] for g in gates if not g['case_review_accepted']]
    unresolved_evaluations = [f.finding_id for f in findings if f.status == 'REVIEW']
    stale_input = fingerprint(a.context) != a.input_fingerprint
    complete = not (missing or duplicates or unexpected or invalid or duplicate_evidence or unresolved or stale_input or unresolved_evaluations)
    coverage = a.finding('AGM-COMP-001', 'PASS' if complete else 'REVIEW',
                         'Actual evaluation coverage checked; unresolved material gates prevent unqualified readiness.',
                         expected_slots=sorted(expected), missing=missing, duplicates=duplicates,
                         unexpected=unexpected, invalid_or_stale=invalid,
                         duplicate_evidence=duplicate_evidence, unresolved_gates=unresolved, stale_input=stale_input,
                         unresolved_evaluations=unresolved_evaluations)
    return complete, [coverage]
