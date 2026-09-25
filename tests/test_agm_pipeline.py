from copy import deepcopy
from datetime import date, timedelta

import pytest
from pypdf import PdfWriter

from domains.mca.compliance.agm.assessment import fingerprint
from domains.mca.compliance.agm.schema import CompanyClass, MeetingMode, Truth, DocumentType as D
from domains.mca.workflows.agm_pipeline import run_agm_pipeline, prepare_assessment
from domains.mca.compliance.agm.validators import validate_agm
from domains.mca.compliance.agm.document_validators import validate_documents
from domains.mca.compliance.agm.cross_validators import validate_cross_documents
from domains.mca.compliance.agm.mandatory import evaluate_mandatory_completeness
from agm_pipeline_fixtures import ready_case, replace_text, synthetic_review


def statuses(result):
    return [(f.rule_id, f.status, f.message) for f in result.findings if f.status in ('FAIL', 'REVIEW')]


@pytest.mark.parametrize('options', [{}, {'public': True}, {'first': True}, {'extension': True}, {'shorter': True}, {'special': True}])
def test_supported_synthetic_reviewed_scenarios_ready(tmp_path, options):
    c, review = ready_case(tmp_path, **options)
    r = run_agm_pipeline(c, review)
    assert r.readiness == 'READY_FOR_FILING', statuses(r)
    assert r.metadata['mandatory_rules_complete']
    assert r.metadata['agm_action'] == 'MEETING_COMPLIANT'
    assert all(g['status'] == 'NEEDS_LEGAL_REVIEW' for g in r.metadata['legal_review_gates'])


@pytest.mark.parametrize('options', [{'first': True, 'actual': date(2027, 1, 1)}, {'actual': date(2026, 10, 1)}])
def test_late_meetings_fail_without_impossibility(tmp_path, options):
    c, review = ready_case(tmp_path, **options)
    r = run_agm_pipeline(c, review)
    assert r.readiness == 'NOT_READY_FOR_FILING', statuses(r)
    assert r.metadata['deadline'].late_flag == Truth.YES
    assert r.metadata['late_is_not_legal_impossibility']


def test_gap_breach(tmp_path):
    c, _ = ready_case(tmp_path)
    c.declared.requirement.prior_agm_date.value = date(2025, 5, 31)
    r = run_agm_pipeline(c, synthetic_review(c))
    assert r.readiness == 'NOT_READY_FOR_FILING'
    assert any(f.rule_id == 'AGM-GAP-001' and f.status == 'FAIL' for f in r.findings)


def test_invalid_first_extension(tmp_path):
    c, _ = ready_case(tmp_path, first=True)
    c.declared.requirement.extension.applied = Truth.YES
    r = run_agm_pipeline(c, synthetic_review(c))
    assert r.readiness == 'NOT_READY_FOR_FILING'


@pytest.mark.parametrize('public,count', [(False, 1), (True, 4)])
def test_quorum_deficiency(tmp_path, public, count):
    c, _ = ready_case(tmp_path, public=public)
    old = 'Members personally present: ' + ('8' if public else '5')
    review = replace_text(c, D.ATTENDANCE_REGISTER, old, f'Members personally present: {count}')
    c.declared.meeting.attendance.members_personally_present.value = count
    r = run_agm_pipeline(c, synthetic_review(c))
    assert r.readiness == 'NOT_READY_FOR_FILING', statuses(r)


@pytest.mark.parametrize('role,old,new', [
    (D.SHORTER_NOTICE_CONSENT, 'Consenting members: 95\nConsent percentage: 95%', 'Consenting members: 94\nConsent percentage: 94%'),
    (D.AGM_NOTICE, 'Explanatory statement attached: yes', 'Explanatory statement attached: no'),
    (D.AGM_NOTICE, 'Meeting time: 10:30 AM', 'Meeting time: 8:30 AM'),
])
def test_deterministic_failures(tmp_path, role, old, new):
    c, _ = ready_case(tmp_path, shorter=True, special=True)
    review = replace_text(c, role, old, new)
    r = run_agm_pipeline(c, review)
    # Conflicting notice/minutes time is equal-confidence REVIEW, not hard failure.
    expected = 'REVIEW_REQUIRED' if role == D.AGM_NOTICE and 'time' in old else 'NOT_READY_FOR_FILING'
    assert r.readiness == expected, statuses(r)


def test_invalid_venue(tmp_path):
    c, _ = ready_case(tmp_path)
    for role in (D.AGM_NOTICE, D.AGM_MINUTES, D.ATTENDANCE_REGISTER):
        replace_text(c, role, 'Meeting city: Bengaluru', 'Meeting city: Mysuru\nAll members advance venue consent: no')
    r = run_agm_pipeline(c, synthetic_review(c))
    assert r.readiness == 'NOT_READY_FOR_FILING', statuses(r)


@pytest.mark.parametrize('variant', ['virtual', 'hybrid', 'section8', 'adjourned', 'no_review', 'incomplete_attendance',
                                    'ocr', 'random', 'malformed', 'wrong_identity', 'date_conflict', 'venue_conflict', 'count_conflict',
                                    'consent_conflict', 'extension_conflict'])
def test_review_scenarios(tmp_path, variant):
    c, review = ready_case(tmp_path, shorter=True, extension=True)
    if variant == 'virtual':
        c.declared.meeting.event.mode = MeetingMode.VC_OAVM
    elif variant == 'hybrid':
        c.declared.meeting.event.mode = MeetingMode.HYBRID
    elif variant == 'section8':
        c.declared.company.section8 = Truth.YES
    elif variant == 'adjourned':
        c.declared.meeting.event.adjourned = Truth.YES
    elif variant == 'incomplete_attendance':
        replace_text(c, D.ATTENDANCE_REGISTER, 'Attendance coverage complete: yes', 'Attendance coverage complete: no')
    elif variant in ('ocr', 'random', 'malformed', 'wrong_identity'):
        doc = c.documents.rows[0]
        if variant == 'ocr':
            writer = PdfWriter(); writer.add_blank_page(200, 200); writer.write(doc.file_path.value)
        elif variant == 'malformed':
            from pathlib import Path
            Path(doc.file_path.value).write_text('%PDF broken')
        else:
            from agm_phase34_fixtures import write_pdf
            write_pdf(doc.file_path.value, ['A random receipt' if variant == 'random' else 'Form AOC-4'])
    elif variant == 'date_conflict':
        replace_text(c, D.AGM_NOTICE, 'Meeting date: 2026-09-25', 'Meeting date: 2026-09-26')
    elif variant == 'venue_conflict':
        replace_text(c, D.AGM_NOTICE, 'Venue: 12 Lake Road, Bengaluru', 'Venue: River Road')
    elif variant == 'count_conflict':
        replace_text(c, D.AGM_MINUTES, 'Annual history complete: yes', 'Annual history complete: yes\nMembers personally present: 6')
    elif variant == 'consent_conflict':
        replace_text(c, D.SHORTER_NOTICE_CONSENT, 'Consenting members: 95', 'Consenting members: 94')
    elif variant == 'extension_conflict':
        replace_text(c, D.EXTENSION_ORDER, 'Extended due date: 2026-11-30', 'Extended due date: 2026-11-30\nExtended due date: 2026-12-30')
    review = None if variant == 'no_review' else synthetic_review(c)
    r = run_agm_pipeline(c, review)
    assert r.readiness == 'REVIEW_REQUIRED', statuses(r)


def test_opc_conservative_no_action(tmp_path):
    c, review = ready_case(tmp_path)
    c.declared.company.company_class = CompanyClass.OPC
    c.declared.company.opc = Truth.YES
    r = run_agm_pipeline(c, synthetic_review(c))
    assert r.metadata['agm_action'] == 'NO_AGM_ACTION'
    assert r.readiness == 'REVIEW_REQUIRED'


def test_fresh_repeated_pipeline_ignores_cached_outputs_and_review_goes_stale(tmp_path):
    c, review = ready_case(tmp_path)
    before = deepcopy(c)
    r1, r2 = run_agm_pipeline(c, review), run_agm_pipeline(c, review)
    assert c == before and r1.readiness == r2.readiness == 'READY_FOR_FILING'
    assert r1.metadata['evaluation_id'] != r2.metadata['evaluation_id']
    assert r1.metadata['independent_evidence'] == r2.metadata['independent_evidence']
    c.findings = r1.findings
    c.evidence.observations = r1.metadata['independent_evidence'].observations
    assert run_agm_pipeline(c, review).rules_evaluated == r1.rules_evaluated
    c.declared.company.name.value = 'Other declaration'
    r3 = run_agm_pipeline(c, review)
    assert r3.metadata['independent_evidence'] == r1.metadata['independent_evidence']
    assert not r3.metadata['mandatory_rules_complete']


@pytest.mark.parametrize('variant', ['missing', 'duplicate', 'stale', 'duplicate_evidence'])
def test_mandatory_coverage_defects(tmp_path, variant):
    c, review = ready_case(tmp_path)
    if variant == 'duplicate_evidence':
        c.documents.rows.append(deepcopy(c.documents.rows[0]))
        review = synthetic_review(c)
    a = prepare_assessment(c, review)
    findings = validate_agm(a) + validate_documents(a) + validate_cross_documents(a)
    if variant == 'missing':
        findings.pop()
    elif variant == 'duplicate':
        findings.append(findings[0])
    elif variant == 'stale':
        findings[0].evidence['evaluation_id'] = 'previous-run'
    complete, coverage = evaluate_mandatory_completeness(a, findings)
    assert not complete and coverage[0].status == 'REVIEW'


def test_multiple_failures_stable_precedence(tmp_path):
    c, _ = ready_case(tmp_path, special=True, actual=date(2026, 10, 1))
    replace_text(c, D.AGM_NOTICE, 'Explanatory statement attached: yes', 'Explanatory statement attached: no')
    r = run_agm_pipeline(c, synthetic_review(c))
    assert r.readiness == 'NOT_READY_FOR_FILING' and r.rules_failed >= 2


@pytest.mark.parametrize('variant', ['missing', 'duplicate'])
def test_pipeline_incomplete_evaluation_blocks_readiness(tmp_path, monkeypatch, variant):
    from domains.mca.compliance.agm import validators
    original = validators.validate_agm

    def interrupted(a):
        findings = original(a)
        return findings[:-1] if variant == 'missing' else findings + [findings[0]]

    monkeypatch.setattr(validators, 'validate_agm', interrupted)
    c, review = ready_case(tmp_path)
    result = run_agm_pipeline(c, review)
    assert result.readiness == 'REVIEW_REQUIRED'
    assert not result.metadata['mandatory_rules_complete']
    assert result.metadata['coverage']['missing' if variant == 'missing' else 'duplicates']
