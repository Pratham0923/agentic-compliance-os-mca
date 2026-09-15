from datetime import date

from core.models import DocumentRecord, ExtractedField
from domains.mca.compliance.mgt7.schema import (
    AnnualReturnForm, Completeness, DataState, Personnel, Schedule, Signatory, Truth,
)
from domains.mca.compliance.mgt7.signing import validate_certification
from domains.mca.workflows.mgt7_pipeline import run_mgt7_pipeline
from domains.mca.compliance.mgt7.mandatory import evaluate_mgt_mandatory_completeness
from domains.mca.compliance.mgt7.validators import finding
from mgt7_fixtures import ordinary_mgt7, small_company_mgt7a


from tests.mgt7_fixtures import ready_context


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
