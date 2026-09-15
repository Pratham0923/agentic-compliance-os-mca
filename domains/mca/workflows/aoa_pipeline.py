"""End-to-end AOA validation and shared readiness aggregation."""
from core.readiness_engine import build_compliance_result

from domains.mca.compliance.aoa import schema as s
from domains.mca.compliance.aoa.cross_validators import validate_moa_consistency
from domains.mca.compliance.aoa.document_validators import validate_documents
from domains.mca.compliance.aoa.mandatory import evaluate_mandatory_completeness
from domains.mca.compliance.aoa.validators import validate_alterations, validate_case, validate_conversions
from services.document_ai_integration import attach_shared_extraction


def _deduplicate(findings):
    rank = {'NOT_APPLICABLE': 0, 'PASS': 1, 'REVIEW': 2, 'FAIL': 3}
    chosen = {}
    for item in findings:
        previous = chosen.get(item.rule_id)
        if previous is None or rank[item.status] > rank[previous.status]:
            chosen[item.rule_id] = item
    return list(chosen.values())


def run_aoa_pipeline(case: s.AOACase):
    findings = _deduplicate(validate_case(case) + validate_alterations(case) + validate_conversions(case) +
                            validate_moa_consistency(case) + validate_documents(case))
    controls = evaluate_mandatory_completeness(findings)
    result = build_compliance_result('AOA', findings + controls,
                                     all_mandatory_rules_evaluated=controls[0].status == 'PASS')
    result.metadata = {
        'case_id': case.case_id,
        'mandatory_rules_complete': controls[0].status == 'PASS',
        'legal_review_gates': [gate.gate_id.value for gate in case.legal_gates],
        'material_review_rule_ids': [x.rule_id for x in result.findings if x.status == 'REVIEW'],
        'document_intakes': list(getattr(case, '_document_intakes', [])),
        'independent_evidence': case.evidence,
    }
    attach_shared_extraction(
        result,
        [getattr(intake, 'file_path', None) for intake in getattr(case, '_document_intakes', [])],
        document_ids={getattr(getattr(intake, 'file_path', None), 'value', getattr(intake, 'file_path', None)): getattr(intake, 'document_id', None)
                      for intake in getattr(case, '_document_intakes', [])},
    )
    return result


run_pipeline = run_aoa_pipeline
