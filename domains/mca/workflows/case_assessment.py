"""Run existing pipelines and project their outputs into a JSON-safe report."""
from datetime import date, time
from decimal import Decimal
from enum import Enum
import json
import math
from pathlib import Path

from domains.mca.workflows import aoc4_pipeline, mgt7_pipeline, adt1_pipeline, agm_pipeline, moa_pipeline, aoa_pipeline
from domains.mca.workflows.case_input import load_case


def safe_value(value):
    """No arbitrary object traversal, repr, or dataclass/asdict serialization."""
    if isinstance(value, Enum):
        return safe_value(value.value)
    if value is None or type(value) in (str, bool, int):
        return value
    if isinstance(value, (date, time, Decimal)):
        return str(value)
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, (list, tuple)):
        return [safe_value(v) for v in value]
    if isinstance(value, dict):
        return {str(safe_value(k)): safe_value(v) for k, v in value.items()}
    return {'unserialized_type': type(value).__name__}


def project(obj, names):
    return {name: safe_value(getattr(obj, name)) for name in names if hasattr(obj, name)}


def evidence_field(extracted, document_id, field_path=None):
    return {'document_id': document_id, 'field': field_path or extracted.field_name,
            **project(extracted, ('value', 'source_document', 'page_number', 'confidence',
                                 'extraction_method', 'candidate_values'))}


DEADLINE_FIELDS = (
    'status', 'reference_date', 'reference_basis', 'anchor_event_id', 'anchor_date',
    'anchor_basis', 'statutory_period_days', 'statutory_due_date', 'effective_due_date',
    'evaluation_date', 'days_remaining', 'days_late', 'due_today', 'late', 'late_flag',
    'filing_still_possible', 'legal_filing_possibility', 'readiness_policy_effect',
    'source_ids', 'review_gate_ids', 'legal_review_gate_ids', 'unresolved_facts',
)
APP_FIELDS = ('status', 'scope', 'expected_form', 'implementation_scope', 'event_type',
              'appointing_authority', 'decision_reason', 'unresolved_facts', 'source_ids',
              'legal_review_gate_ids', 'review_gate_ids')


def assess_case(case, compliance, form=None):
    context = load_case(case, compliance, form)
    pipeline = {'aoc4': aoc4_pipeline.run_aoc4_pipeline,
                'agm': agm_pipeline.run_agm_pipeline,
                'mgt7': mgt7_pipeline.run_mgt7_pipeline,
                'adt1': adt1_pipeline.run_adt1_pipeline,
                'moa': moa_pipeline.run_moa_pipeline,
                'aoa': aoa_pipeline.run_aoa_pipeline}[compliance]
    result = pipeline(context)
    intakes, evidence, conflicts = [], [], []
    if compliance == 'aoa':
        for intake in result.metadata['document_intakes']:
            intakes.append({'document_id': intake.document_id,
                            'file_name': Path(intake.file_path).name if intake.file_path else None,
                            'status': intake.status.value, 'document_type': intake.document_type.value,
                            'reason': intake.reason, 'page_count': len(intake.pages)})
        independent = result.metadata['independent_evidence']
        evidence = [{'document_id': o.reference.document_id, 'source_document': o.reference.document_id,
                     'field': o.field_path, 'value': safe_value(o.value.value),
                     'page_number': o.reference.page_number, 'confidence': o.confidence,
                     'raw_text': o.raw_text, 'extraction_method': o.extraction_method,
                     'candidate_values': safe_value(o.candidate_values)}
                    for o in independent.observations if o.reference]
        conflicts = [{'field': c.field_path, 'reason': c.reason} for c in independent.conflicts]
        app = next((f for f in result.findings if f.rule_id == 'AOA-APP-001'), None)
        applicability = {'status': app.status if app else 'REVIEW',
                         'legal_review_gates': result.metadata['legal_review_gates']}
        deadline = {}
        company = context.declared.company.name.value
    elif compliance == 'moa':
        for intake in result.metadata['document_intakes']:
            intakes.append({'document_id': intake.document_id, 'file_name': Path(intake.file_path).name if intake.file_path else None,
                            'status': intake.status.value, 'document_type': intake.document_type.value,
                            'reason': intake.reason, 'page_count': len(intake.pages)})
        independent=result.metadata['independent_evidence']
        evidence=[{'document_id':o.reference.document_id,'source_document':o.reference.document_id,'field':o.field_path,
                   'value':safe_value(o.value.value),'page_number':o.reference.page_number,'confidence':o.confidence,
                   'raw_text':o.raw_text,'extraction_method':o.extraction_method,'candidate_values':safe_value(o.candidate_values)} for o in independent.observations]
        conflicts=[{'field':c.field_path,'reason':c.reason} for c in independent.conflicts]
        applicability=project(result.metadata['applicability'], ('decision','schedule_model','required_clauses','reason','review_gate_ids'))
        deadline={}
        company=context.declared.company.proposed_name.value or context.declared.company.existing_name.value
    elif compliance == 'agm':
        for intake in result.metadata['document_intakes']:
            intakes.append({**project(intake, ('document_id', 'status', 'document_type', 'candidate_types', 'reason')),
                            'file_name': Path(intake.file_path).name if intake.file_path else None,
                            'page_count': len(intake.pages)})
        def agm_observation(o):
            return {'document_id': o.reference.document_id, 'source_document': o.reference.document_id,
                    'event_id': o.reference.event_id, 'field': o.field_path, 'value': safe_value(o.value.value),
                    'page_number': o.reference.page_number, 'confidence': o.confidence,
                    'raw_text': o.raw_text, 'extraction_method': o.extraction_method,
                    'candidate_values': safe_value(o.candidate_values)}
        independent = result.metadata['independent_evidence']
        evidence = [agm_observation(o) for o in independent.observations]
        conflicts = [{'subject_key': safe_value(c.key), 'reason': c.reason,
                      'selected': agm_observation(c.selected), 'competing': agm_observation(c.competing)} for c in independent.conflicts]
        applicability = project(result.metadata['applicability'], APP_FIELDS + ('reason',))
        deadline = project(result.metadata['deadline'], DEADLINE_FIELDS +
                           ('financial_year_limit', 'gap_limit', 'actual_meeting_date', 'extension_status', 'controlling_basis'))
        company = context.declared.company.name.value
    elif compliance == 'adt1':
        for intake in result.metadata['document_intakes']:
            intakes.append({**project(intake, ('document_id', 'status', 'document_type', 'candidate_types', 'reason')),
                            'file_name': Path(intake.file_path).name if intake.file_path else None,
                            'page_count': len(intake.pages)})
        independent = result.metadata['independent_evidence']
        for observation in independent.observations:
            evidence.append({**evidence_field(observation.extracted, observation.document_id, observation.field_path),
                             'event_id': observation.event_id, 'auditor_id': observation.auditor_id})
        for conflict in independent.conflicts:
            conflicts.append({'subject_key': safe_value(conflict.key),
                              'reason': conflict.reason,
                              'selected': evidence_field(conflict.selected.extracted, conflict.selected.document_id),
                              'competing': evidence_field(conflict.competing.extracted, conflict.competing.document_id)})
        applicability = project(result.metadata['applicability'], APP_FIELDS)
        deadline = project(result.metadata['deadline'], DEADLINE_FIELDS)
        company = context.declared.company.name
    else:
        for document in context.documents:
            intakes.append({'document_id': document.document_id, 'file_name': document.file_name,
                            'document_type': document.document_type,
                            **{key: safe_value(document.metadata.get(key)) for key in
                               ('intake_status', 'detected_document_type', 'page_count', 'intake_error')}})
            intakes[-1]['status'] = intakes[-1].pop('intake_status')
            for name, field in document.extracted_fields.items():
                evidence.append(evidence_field(field, document.document_id, name))
            conflicts.extend({'document_id': document.document_id, 'details': safe_value(c)}
                             for c in document.metadata.get('extraction_conflicts', []))
        if compliance == 'mgt7':
            applicability = project(context.applicability, APP_FIELDS)
            deadline = project(context.deadline, DEADLINE_FIELDS)
            company = context.declared.company.name_at_fy_end
        else:
            group = next((f for f in result.findings if f.rule_id == 'AOC4-APP-GROUP-001'), None)
            applicability = {'scope': 'Group reporting only; standalone form applicability not exposed',
                             'status': group.status if group else 'UNRESOLVED',
                             'evidence': safe_value(group.evidence) if group else {}}
            deadline = {'evaluations': [{'rule_id': f.rule_id, 'status': f.status,
                                        'message': f.message, 'evidence': safe_value(f.evidence)}
                                       for f in result.findings if f.rule_id in aoc4_pipeline._DEADLINE_RULE_IDS]}
            deadline['statutory_due_date'] = next((f.evidence['due_date'] for f in result.findings
                                                    if 'due_date' in f.evidence), None)
            company = context.company.company_name
    return {
        'schema_version': 1, 'case': str(Path(case).resolve()), 'company': company,
        'evaluation_date': safe_value(getattr(context, 'evaluation_date', None)),
        'compliance': result.compliance, 'status': result.readiness,
        'applicability': applicability, 'deadline': deadline,
        'filing_action': result.metadata.get('filing_action'),
        'counts': {'PASS': result.rules_passed, 'FAIL': result.rules_failed,
                   'REVIEW': result.rules_review, 'NOT_APPLICABLE': result.rules_not_applicable},
        'mandatory_rules_complete': result.metadata.get('mandatory_rules_complete'),
        'findings': [project(f, ('finding_id', 'rule_id', 'status', 'severity', 'title', 'message',
                                 'evidence', 'remediation', 'confidence', 'source')) for f in result.findings],
        'intake_results': intakes, 'extracted_evidence': evidence, 'extraction_conflicts': conflicts,
    }


def format_assessment(report, verbose=False):
    lines = ['=' * 50, f'{report["compliance"]} COMPLIANCE ASSESSMENT', '=' * 50,
             f'Case: {report["case"]}', f'Company: {report["company"] or "Unknown"}',
             f'Evaluation date: {report["evaluation_date"]}']

    def section(title):
        lines.extend(['', title, '-' * 50])

    section('DOCUMENT INTAKE')
    for intake in report['intake_results']:
        lines.append(f'{intake["file_name"] or intake["document_id"]:<30} {intake["status"]}')
        reason = intake.get('reason') or intake.get('intake_error')
        if reason:
            lines.append(f'  {reason}')
    if not report['intake_results']:
        lines.append('No PDFs supplied; required-document findings follow.')
    section('EXTRACTED EVIDENCE')
    for field in report['extracted_evidence']:
        lines.append(f'{field["field"]:<30} {json.dumps(field["value"], ensure_ascii=False)}')
        if verbose:
            lines.append(f'  source document: {field["source_document"]}; ID: {field["document_id"]}; '
                         f'page: {field["page_number"]}; confidence: {field["confidence"]}; '
                         f'extraction method: {field["extraction_method"]}')
            lines.append(f'  candidate values: {json.dumps(field["candidate_values"], ensure_ascii=False)}')
    if not report['extracted_evidence']:
        lines.append('No independently extracted fields available.')
    if report['extraction_conflicts']:
        lines.append(f'Conflicts: {len(report["extraction_conflicts"])}')
        if verbose:
            lines.append(json.dumps(report['extraction_conflicts'], ensure_ascii=False, indent=2))
    section('COMPLIANCE')
    lines.append(f'Applicability: {json.dumps(report["applicability"], ensure_ascii=False)}')
    lines.append(f'Filing action: {report["filing_action"] or "Not exposed by pipeline"}')
    due = report['deadline'].get('effective_due_date') or report['deadline'].get('statutory_due_date')
    lines.append(f'Due date: {due or "Unresolved / not applicable"}')
    lines.extend(f'{key:<30} {value}' for key, value in report['counts'].items())
    lines.append(f'Mandatory completeness: {report["mandatory_rules_complete"]}')
    section('FINDINGS')
    findings = [f for f in report['findings'] if verbose or f['status'] in ('FAIL', 'REVIEW')]
    lines.extend(f'[{f["status"]}] {f["rule_id"]} {f["message"]}' for f in findings)
    if not findings:
        lines.append('No FAIL or REVIEW findings.')
    section('FINAL READINESS')
    lines.append(report['status'])
    return '\n'.join(lines)
