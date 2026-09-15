"""AOA/MOA factual consistency validation without interpreting legal powers."""
from . import schema as s
from .applicability import provided
from .structure import compare_moa_facts
from .validators import finding


def validate_moa_consistency(case: s.AOACase):
    context = case.declared.moa_consistency
    supplied = provided(context.moa_reference) or bool(context.moa.document_id)
    if not supplied:
        return [
            finding('AOA-MOA-001', 'NOT_APPLICABLE', 'AOA/MOA factual consistency', 'No MOA comparison is established.'),
            finding('AOA-MOA-002', 'NOT_APPLICABLE', 'MOA conditions and objects', 'No MOA interpretation issue is established.'),
        ]
    result = compare_moa_facts(context)
    certain = [x for x in result.comparisons if x.comparable == s.Truth.YES and x.equal == s.Truth.NO]
    raw = [x for x in result.comparisons if x.equal == s.Truth.NO]
    status = 'FAIL' if certain else 'REVIEW' if raw or result.decision.value != 'SUPPORTED' else 'PASS'
    first = finding('AOA-MOA-001', status, 'AOA/MOA factual consistency',
                    'Comparable MOA and AOA facts conflict.' if certain else
                    'The snapshots or conflict evidence are not fully comparable.' if status == 'REVIEW' else
                    'Comparable company identity, structure and capital facts agree.',
                    {'certain_mismatches': [x.field_path for x in certain],
                     'observed_mismatches': [x.field_path for x in raw]})
    interpret = provided(context.moa.objects_text) or bool(context.moa.relevant_conditions.rows)
    second = finding('AOA-MOA-002', 'REVIEW' if interpret else 'NOT_APPLICABLE', 'MOA conditions and objects',
                     'MOA object, power or condition interpretation requires legal review.' if interpret else 'No object/power interpretation is requested.')
    return [first, second]
