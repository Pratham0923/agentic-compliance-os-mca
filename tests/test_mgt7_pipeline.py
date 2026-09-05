from datetime import date

from core.models import DocumentRecord, ExtractedField
from compliances.mgt7.schema import (
    AnnualReturnForm, Completeness, DataState, Personnel, Schedule, Signatory, Truth,
)
from compliances.mgt7.signing import validate_certification
from services.mgt7_pipeline import run_mgt7_pipeline
from compliances.mgt7.mandatory import evaluate_mgt_mandatory_completeness
from compliances.mgt7.validators import finding
from mgt7_fixtures import ordinary_mgt7, small_company_mgt7a


def ready_context(form=AnnualReturnForm.MGT7):
    context = ordinary_mgt7() if form is AnnualReturnForm.MGT7 else small_company_mgt7a()
    context.requested_form = form
    context.documents = [DocumentRecord('draft', 'MGT7A_DRAFT' if form is AnnualReturnForm.MGT7A else 'MGT7_DRAFT', file_name='draft.pdf', metadata={'intake_status': 'ACCEPTED'})]
    fields = {
        'form_type': form.value, 'cin': context.declared.company.cin,
        'company_name': context.declared.company.name_at_fy_end,
        'financial_year': {'start_year': 2025, 'end_year': 2026},
        'agm_date': context.declared.agm.actual_date,
    }
    context.documents[0].extracted_fields = {k: ExtractedField(k, v, 'draft.pdf', .98, 1, str(v), 'fixture') for k, v in fields.items()}
    context.declared.signing.company_secretary_appointed = Truth.YES if form is AnnualReturnForm.MGT7 else Truth.NO
    signers = [Signatory('S1', 'Signer', role='DIRECTOR', authority_established=Truth.YES)]
    if form is AnnualReturnForm.MGT7:
        signers.append(Signatory('S2', 'Secretary', role='COMPANY SECRETARY', authority_established=Truth.YES))
    context.declared.signing.signatories = Schedule(signers, DataState.PROVIDED, Completeness.COMPLETE, len(signers))
    context.declared.remuneration.completeness = Completeness.COMPLETE
    context.declared.penalties_and_orders.completeness = Completeness.COMPLETE
    context.declared.personnel_changes.completeness = Completeness.COMPLETE
    context.declared.signing.certification_required = Truth.UNKNOWN
    return context


def test_valid_ordinary_pipeline_is_ready():
    result = run_mgt7_pipeline(ready_context())
    assert result.readiness == 'READY_FOR_FILING'


def test_valid_small_company_mgt7a_pipeline_is_ready():
    result = run_mgt7_pipeline(ready_context(AnnualReturnForm.MGT7A))
    assert result.readiness == 'READY_FOR_FILING'


def test_opc_unresolved_deadline_is_review_required():
    context = ready_context(AnnualReturnForm.MGT7A)
    context.declared.classification.opc = Truth.YES
    result = run_mgt7_pipeline(context)
    assert result.readiness == 'REVIEW_REQUIRED'
    assert any('OPC' in f.message for f in result.findings if f.status == 'REVIEW')


def test_wrong_form_and_missing_draft_are_not_ready():
    context = ready_context()
    context.requested_form = AnnualReturnForm.MGT7A
    assert run_mgt7_pipeline(context).readiness == 'NOT_READY_FOR_FILING'
    missing = ready_context(); missing.documents = []
    assert run_mgt7_pipeline(missing).readiness == 'NOT_READY_FOR_FILING'


def test_incomplete_members_and_director_mismatch_are_review_or_fail():
    context = ready_context()
    context.declared.members.completeness = Completeness.INCOMPLETE
    result = run_mgt7_pipeline(context)
    assert result.readiness == 'REVIEW_REQUIRED'
    context = ready_context()
    context.documents[0].extracted_fields['cin'].value = 'U00000XX0000XXX000000'
    assert run_mgt7_pipeline(context).readiness == 'NOT_READY_FOR_FILING'


def test_required_certification_missing_is_not_ready_and_unknown_is_review():
    context = ready_context()
    context.declared.signing.certification_required = Truth.YES
    assert validate_certification(context)[0].status == 'FAIL'
    context.declared.signing.certification_required = Truth.UNKNOWN
    context.declared.classification.paid_up_capital = type(context.declared.classification.paid_up_capital)()
    assert validate_certification(context)[0].status == 'REVIEW'


def test_late_fileable_case_has_policy_metadata_and_not_ready():
    context = ready_context()
    context.evaluation_date = date(2027, 1, 1)
    result = run_mgt7_pipeline(context)
    assert result.readiness == 'NOT_READY_FOR_FILING'
    assert result.metadata['late_is_not_legal_impossibility'] is True
    assert any('legally possible' in f.message for f in result.findings if f.status == 'FAIL')


def test_duplicate_mandatory_rule_and_multiple_failures_have_deterministic_precedence():
    context = ready_context()
    context.documents[0].metadata['extraction_conflicts'] = [{'field_name': 'cin'}]
    context.documents[0].extracted_fields['cin'].value = 'wrong'
    result = run_mgt7_pipeline(context)
    assert result.readiness == 'NOT_READY_FOR_FILING'
    assert result.metadata['pipeline_phases'][-1] == 'READINESS_AGGREGATION'


def test_mandatory_completeness_detects_missing_and_duplicate_slots():
    complete, missing, duplicates, generated = evaluate_mgt_mandatory_completeness([
        finding('MGT7-APP-SCOPE-001', 'PASS', 'scope', 'ok'),
        finding('MGT7-APP-SCOPE-001', 'PASS', 'scope', 'duplicate'),
    ])
    assert complete is False
    assert 'MGT7-APP-FORM-001' in missing[0]
    assert 'MGT7-APP-SCOPE-001' in duplicates
    assert generated
