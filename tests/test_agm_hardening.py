from dataclasses import asdict
from datetime import date, timedelta
import json
from pathlib import Path
import pytest

from domains.mca.workflows.agm_pipeline import run_agm_pipeline
from domains.mca.workflows.case_input import load_case, CaseInputError
from domains.mca.workflows.case_assessment import assess_case, safe_value
from domains.mca.compliance.agm.schema import DocumentType as D, LegalGateID, Truth
from domains.mca.compliance.agm.assessment import GateReview
from tests.agm_pipeline_fixtures import ready_case, replace_text, synthetic_review


def test_extension_actually_used_after_statutory_deadline(tmp_path):
    c, review = ready_case(tmp_path, extension=True, actual=date(2026, 11, 15))
    r = run_agm_pipeline(c, review)
    assert r.readiness == 'READY_FOR_FILING'
    assert r.metadata['deadline'].statutory_due_date < c.declared.meeting.event.actual_date.value
    assert r.metadata['deadline'].effective_due_date == date(2026, 11, 30)


def test_consent_counts_do_not_require_redundant_percentage(tmp_path):
    c, _ = ready_case(tmp_path, shorter=True)
    review = replace_text(c, D.SHORTER_NOTICE_CONSENT, 'Consent percentage: 95%', '')
    assert run_agm_pipeline(c, review).readiness == 'READY_FOR_FILING'


def test_weak_date_mismatch_never_hard_fails(tmp_path):
    c, _ = ready_case(tmp_path)
    review = replace_text(c, D.AGM_NOTICE, 'Meeting date: 2026-09-25', 'Meeting date: 09/26/2026')
    r = run_agm_pipeline(c, review)
    assert r.readiness == 'REVIEW_REQUIRED' and r.rules_failed == 0
    assert r.metadata['independent_evidence'].conflicts


def test_high_confidence_unequal_conflict_fails_but_retains_candidates(tmp_path):
    c, _ = ready_case(tmp_path)
    review = replace_text(c, D.AGM_NOTICE, 'Meeting date: 2026-09-25', 'AGM was held on 26 September 2026')
    r = run_agm_pipeline(c, review)
    assert r.readiness == 'NOT_READY_FOR_FILING'
    assert any(f.rule_id == 'AGM-XDOC-001' and f.status == 'FAIL' for f in r.findings)
    assert len(r.metadata['independent_evidence'].candidate_values[('agm-2026', 'meeting.date')]) == 2


def test_stale_review_after_pdf_change_and_forged_cached_evidence(tmp_path):
    c, review = ready_case(tmp_path)
    before = run_agm_pipeline(c, review)
    c.evidence.observations = before.metadata['independent_evidence'].observations
    c.evidence.observations[0].confidence = 1
    replace_text(c, D.AGM_NOTICE, 'Notice date: 2026-09-01', 'Notice date: 2026-09-02')
    after = run_agm_pipeline(c, review)
    assert after.readiness == 'REVIEW_REQUIRED'
    assert not any(g['case_review_accepted'] for g in after.metadata['legal_review_gates'])
    assert after.metadata['independent_evidence'] != before.metadata['independent_evidence']


def test_material_ss2_cannot_be_dismissed_or_cleared_with_missing_authority(tmp_path):
    c, _ = ready_case(tmp_path)
    next(g for g in c.legal_gates if g.gate_id == LegalGateID.SS2).relevance = Truth.YES
    review = synthetic_review(c)
    assert run_agm_pipeline(c, review).readiness == 'REVIEW_REQUIRED'
    review.gates['AGM-LR-06'] = GateReview('CASE_CLEARED', 'Pretend complete', 'ref', ('AGM-S01',))
    assert run_agm_pipeline(c, review).readiness == 'REVIEW_REQUIRED'


def test_minutes_not_failed_before_window_and_future_signature_not_accepted(tmp_path):
    c, _ = ready_case(tmp_path)
    c.evaluation_date = c.declared.meeting.event.actual_date.value + timedelta(days=1)
    review = synthetic_review(c)
    r = run_agm_pipeline(c, review)
    assert all(f.status != 'FAIL' for f in r.findings if f.rule_id.startswith('AGM-MIN'))
    assert r.readiness == 'REVIEW_REQUIRED'


def test_national_holiday_and_business_hours_explicit_breaches(tmp_path):
    c, _ = ready_case(tmp_path)
    for role in (D.AGM_NOTICE, D.AGM_MINUTES, D.ATTENDANCE_REGISTER):
        replace_text(c, role, 'Meeting time: 10:30 AM', 'Meeting time: 8:30 AM')
    replace_text(c, D.AGM_NOTICE, 'National holiday: no', 'National holiday: yes')
    r = run_agm_pipeline(c, synthetic_review(c))
    assert r.readiness == 'NOT_READY_FOR_FILING'
    assert {'AGM-PLACE-001', 'AGM-PLACE-002'} <= {f.rule_id for f in r.findings if f.status == 'FAIL'}


def test_agm_case_loader_and_report_do_not_import_clearance(tmp_path):
    folder = tmp_path / 'case'
    c, _ = ready_case(folder / 'documents')
    data = {'context': {k: safe_value(v) for k, v in asdict(c).items()
                        if k in ('declared', 'evaluation_date', 'legal_regime_date', 'context_id')},
            'documents': [{'path': 'documents/' + Path(d.file_path.value).name,
                           'document_type': d.document_type.value, 'document_id': d.document_id} for d in c.documents.rows]}
    (folder / 'context.json').write_text(json.dumps(data), encoding='utf-8')
    loaded = load_case(folder, 'agm')
    assert loaded.declared.meeting.event.start_time.value == c.declared.meeting.event.start_time.value
    report = assess_case(folder, 'agm')
    assert report['status'] == 'REVIEW_REQUIRED'
    assert report['extracted_evidence'] and all(i['status'] == 'ACCEPTED' for i in report['intake_results'])
    assert json.loads(json.dumps(report, allow_nan=False)) == report


def test_agm_demo_does_not_change_original_default_scenarios(tmp_path):
    from scripts.run_compliance_demo import run_scenarios
    outputs = run_scenarios(tmp_path, ('agm',))
    assert [o.result.readiness for o in outputs] == ['READY_FOR_FILING', 'NOT_READY_FOR_FILING', 'REVIEW_REQUIRED']


@pytest.mark.parametrize('members,present,expected', [(1000, 5, 'PASS'), (1001, 14, 'FAIL'),
                                                    (5000, 15, 'PASS'), (5001, 29, 'FAIL')])
def test_public_quorum_population_boundaries(tmp_path, members, present, expected):
    c, _ = ready_case(tmp_path, public=True)
    replace_text(c, D.ATTENDANCE_REGISTER, 'Member count: 8', f'Member count: {members}')
    replace_text(c, D.ATTENDANCE_REGISTER, 'Members personally present: 8', f'Members personally present: {present}')
    c.declared.meeting.attendance.members_personally_present.value = present
    r = run_agm_pipeline(c, synthetic_review(c))
    assert next(f.status for f in r.findings if f.rule_id == 'AGM-QUOR-002') == expected


def test_unknown_or_unreviewed_legal_gate_cannot_be_forged_ready(tmp_path):
    c, review = ready_case(tmp_path)
    review.gates['AGM-LR-08'] = GateReview('CASE_CLEARED', 'bad source', 'reference', ('REJECTED-HTML',))
    assert run_agm_pipeline(c, review).readiness == 'REVIEW_REQUIRED'


def test_proxies_do_not_fill_personal_quorum(tmp_path):
    c, _ = ready_case(tmp_path)
    replace_text(c, D.ATTENDANCE_REGISTER, 'Members personally present: 5', 'Members personally present: 1')
    replace_text(c, D.ATTENDANCE_REGISTER, 'Proxies: 0', 'Proxies: 20')
    c.declared.meeting.attendance.members_personally_present.value = 1
    r = run_agm_pipeline(c, synthetic_review(c))
    assert next(f.status for f in r.findings if f.rule_id == 'AGM-QUOR-001') == 'FAIL'
    assert r.readiness == 'NOT_READY_FOR_FILING'


def test_unknown_conditional_slot_is_not_not_applicable(tmp_path):
    c, _ = ready_case(tmp_path)
    c.declared.requirement.extension.granted = Truth.UNKNOWN
    r = run_agm_pipeline(c, synthetic_review(c))
    slot = next(f for f in r.findings if f.finding_id == 'AGM-STRUCT-001:role:EXTENSION_ORDER')
    assert slot.status == 'REVIEW'


def test_properly_rejected_resolution_does_not_make_meeting_noncompliant(tmp_path):
    c, _ = ready_case(tmp_path)
    replace_text(c, D.AGM_MINUTES, 'Votes for: 5\nVotes against: 0', 'Votes for: 1\nVotes against: 4')
    review = replace_text(c, D.AGM_MINUTES, 'Resolution result: passed', 'Resolution result: not passed')
    assert run_agm_pipeline(c, review).readiness == 'READY_FOR_FILING'


def test_alternative_minutes_signer_requires_review_not_guessed_invalidity(tmp_path):
    c, _ = ready_case(tmp_path)
    review = replace_text(c, D.AGM_MINUTES, 'Signed by: Independent Chair', 'Signed by: Authorised Director')
    r = run_agm_pipeline(c, review)
    assert r.readiness == 'REVIEW_REQUIRED'
    assert next(f.status for f in r.findings if f.rule_id == 'AGM-MIN-002') == 'REVIEW'
