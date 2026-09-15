from copy import deepcopy
from datetime import date, time
from decimal import Decimal
import inspect

import pytest
from pypdf import PdfWriter

from domains.mca.compliance.agm.document_intake import IntakeStatus, identify_document, intake_document
from domains.mca.compliance.agm.evidence_extraction import extract_evidence, merge_evidence
from domains.mca.compliance.agm.schema import DocumentType
from agm_phase34_fixtures import TEXTS, ordinary, write_pdf


def evidence(text, document='doc', event='agm-2026'):
    return extract_evidence([{'page_number': 1, 'text': text}], document, event_id=event)


def selected(text):
    return {path: o.value.value for (_, path), o in merge_evidence(evidence(text)).selected.items()}


@pytest.mark.parametrize('kind', TEXTS)
def test_supported_real_pdf_identities(tmp_path, kind):
    path = write_pdf(tmp_path / 'input.pdf', [TEXTS[kind]])
    r = intake_document(path, 'doc-1', DocumentType(kind))
    assert r.status == IntakeStatus.ACCEPTED and r.document_type.value == kind
    assert r.sha256 and r.pages[0]['page_number'] == 1


@pytest.mark.parametrize('text,status', [
    ('Form AOC-4\nAGM date: 2026-09-25', IntakeStatus.DOCUMENT_TYPE_MISMATCH),
    ('A grocery receipt', IntakeStatus.IDENTITY_REVIEW_REQUIRED),
    ('AGM notice\nAGM minutes', IntakeStatus.IDENTITY_REVIEW_REQUIRED),
    ('AGM notice\nForm ADT-1', IntakeStatus.IDENTITY_REVIEW_REQUIRED),
])
def test_wrong_unknown_and_ambiguous_pdf(tmp_path, text, status):
    path = write_pdf(tmp_path / 'input.pdf', [text])
    assert intake_document(path, 'doc', DocumentType.AGM_NOTICE).status == status


def test_missing_paths_types_and_bad_pdf(tmp_path):
    assert intake_document(None, 'doc').status == IntakeStatus.MISSING_FILE_PATH
    assert intake_document(' ', 'doc').status == IntakeStatus.MISSING_FILE_PATH
    assert intake_document(tmp_path / 'absent.pdf', 'doc').status == IntakeStatus.FILE_NOT_FOUND
    path = tmp_path / 'text.txt'
    path.write_text('AGM notice')
    assert intake_document(path, 'doc').status == IntakeStatus.INVALID_FILE_TYPE
    path = tmp_path / 'broken.pdf'
    path.write_text('%PDF broken')
    assert intake_document(path, 'doc').status == IntakeStatus.PDF_READ_ERROR


def test_blank_and_partially_blank_pdf_require_ocr(tmp_path):
    path = tmp_path / 'blank.pdf'
    writer = PdfWriter()
    writer.add_blank_page(300, 300)
    writer.write(path)
    assert intake_document(path, 'doc').status == IntakeStatus.OCR_REQUIRED
    path = write_pdf(tmp_path / 'partial.pdf', [TEXTS['AGM_NOTICE'], ''])
    r = intake_document(path, 'doc')
    assert r.status == IntakeStatus.OCR_REQUIRED and r.pages[0]['text']


def test_observed_type_mismatch_does_not_use_expected_type():
    pages = [{'page_number': 1, 'text': TEXTS['AGM_MINUTES']}]
    r = identify_document(pages, expected_type=DocumentType.AGM_NOTICE)
    assert r.status == IntakeStatus.DOCUMENT_TYPE_MISMATCH
    assert r.document_type == DocumentType.AGM_MINUTES


def test_notice_company_dates_venue_and_business_fields():
    fields = selected(TEXTS['AGM_NOTICE'])
    assert fields['company.cin'] == 'U62000KA2020PTC000001'
    assert fields['company.name'] == 'Independent Example Private Limited'
    assert fields['meeting.date'] == date(2026, 9, 25)
    assert fields['notice.date'] == date(2026, 9, 1)
    assert fields['meeting.time'] == time(10, 30)
    assert fields['meeting.venue'] == '12 Lake Road, Bengaluru'
    assert fields['business.special'] == fields['business.explanatory_statement'] == 'YES'
    assert fields['resolution.type'] == 'special'


def test_quorum_representatives_governance_minutes_and_adjournment():
    fields = selected(TEXTS['ATTENDANCE_REGISTER'] + TEXTS['AGM_MINUTES'])
    assert fields['attendance.members_present'] == 5
    assert fields['attendance.proxies'] == 2
    assert fields['attendance.corporate_representatives'] == 1
    assert fields['attendance.chairman'] == 'Independent Chair'
    assert fields['governance.auditor_present'] == 'YES'
    assert fields['governance.secretarial_auditor_present'] == 'NO'
    assert fields['minutes.signing_date'] == date(2026, 10, 1)
    assert fields['minutes.signatory'] == 'Independent Chair'
    assert 'adjourned' in fields['meeting.adjournment']


def test_consent_extension_and_voting_fields():
    f = selected(TEXTS['SHORTER_NOTICE_CONSENT'] + TEXTS['EXTENSION_ORDER'] + TEXTS['VOTING_SCRUTINIZER_REPORT'])
    assert f['notice.consent_percent'] == Decimal('95')
    assert f['notice.consenting_members'] == 95 and f['notice.eligible_members'] == 100
    assert f['extension.granted'] == 'YES' and f['extension.months'] == 2
    assert f['extension.original_due_date'] == date(2026, 9, 30)
    assert f['extension.extended_date'] == date(2026, 11, 30)
    assert f['extension.order_reference'] == 'ROC/AGM/42'
    assert f['voting.mode'] == 'e-voting' and f['resolution.result'] == 'passed'


def test_narrative_patterns_and_negative_assertions_are_preserved():
    f = selected('AGM was held on 25 September 2026\n5 members were personally present\n'
                 'Minutes signed on 1 October 2026\nVoting was by show of hands.\n'
                 'Extension was not granted.\nExplanatory statement attached: no\n')
    assert f['meeting.date'] == date(2026, 9, 25)
    assert f['attendance.members_present'] == 5
    assert f['minutes.signing_date'] == date(2026, 10, 1)
    assert f['voting.mode'] == 'show of hands'
    assert f['extension.granted'] == f['business.explanatory_statement'] == 'NO'


@pytest.mark.parametrize('mode', ['show of hands', 'poll', 'e-voting'])
def test_explicit_voting_modes_and_dispatch(mode):
    f = selected(f'Voting was by {mode}.\nDispatch date: 2026-09-02\n')
    assert f['voting.mode'] == mode
    assert f['notice.dispatch_date'] == date(2026, 9, 2)


def test_bad_numeric_fields_and_missing_assertions_stay_uncertain():
    r = evidence('Members present: many\nConsent percentage: NaN\nMeeting date: 2026-02-30\n')
    assert all(o.confidence < .8 for o in r.observations)
    assert not any(o.field_path == 'business.explanatory_statement' for o in r.observations)
    assert merge_evidence(r).review_keys


def test_identity_mentions_in_business_do_not_override_notice():
    r = identify_document([{'page_number': 1, 'text': 'AGM notice\nPlease bring your proxy form.\n'
                           'The Board resolution approving AGM notice is available for inspection.'}])
    assert r.status == IntakeStatus.ACCEPTED and r.document_type == DocumentType.AGM_NOTICE


def test_multi_page_provenance_retains_every_field_source(tmp_path):
    path = write_pdf(tmp_path / 'minutes.pdf', [TEXTS['AGM_MINUTES'], 'Signing date: 2026-10-02'])
    intake = intake_document(path, 'minutes')
    result = extract_evidence(intake.pages, 'minutes', event_id='agm-2026')
    for o in result.observations:
        assert o.reference.document_id == 'minutes' and o.reference.event_id == 'agm-2026'
        assert o.reference.page_number in (1, 2)
        assert o.raw_text and o.extraction_method and o.candidate_values
        assert 0 < o.confidence <= 1
    dates = [o for o in result.observations if o.field_path == 'minutes.signing_date']
    assert [o.reference.page_number for o in dates] == [1, 2]
    assert merge_evidence(result).conflicts


@pytest.mark.parametrize('label,left,right', [
    ('Meeting date', '2026-09-25', '2026-09-26'),
    ('Venue', 'Lake Road', 'River Road'),
    ('Members present', '5', '6'),
    ('Extended due date', '2026-11-30', '2026-12-30'),
])
def test_equal_confidence_conflicts_preserve_all_candidates(label, left, right):
    a, b = evidence(f'{label}: {left}', 'notice'), evidence(f'{label}: {right}', 'minutes')
    r = merge_evidence(a, b)
    assert len(r.observations) == 2 and len(r.conflicts) == 1
    assert r.conflicts[0].reason == 'Equal-confidence conflict'
    assert r.conflicts[0].future_outcome_if_material == 'REVIEW'
    key = next(iter(r.selected))
    assert r.selected[key] is a.observations[0]
    assert len(r.candidate_values[key]) == 2 and key in r.review_keys


def test_stronger_survives_weaker_in_both_orders_without_mutation():
    a, b = evidence('Venue: Lake Road'), evidence('Venue: River Road')
    b.observations[0].confidence = .3
    original = deepcopy(a)
    for r in (merge_evidence(a, b), merge_evidence(b, a)):
        assert next(iter(r.selected.values())).value.value == 'Lake Road'
        assert r.conflicts[0].reason == 'Lower-confidence contradiction'
    assert a == original


def test_ambiguous_dates_keep_candidates_and_distinct_event_dates_do_not_merge():
    a = evidence('Meeting date: 09/10/2026')
    assert a.observations[0].confidence == .4
    assert set(a.observations[0].candidate_values) == {date(2026, 9, 10), date(2026, 10, 9)}
    assert merge_evidence(a).review_keys
    b = evidence('Meeting date: 2026-09-25', event='other-agm')
    assert not merge_evidence(a, b).conflicts
    assert len(merge_evidence(a, b).selected) == 2


def test_unbound_documents_stay_separate_and_extraction_is_independent():
    c = ordinary()
    first = evidence(TEXTS['AGM_NOTICE'])
    c.declared.company.name.value = 'Wrong declared name'
    c.declared.meeting.event.scheduled_date.value = date(2000, 1, 1)
    assert evidence(TEXTS['AGM_NOTICE']) == first
    assert set(inspect.signature(extract_evidence).parameters) == {'pages', 'document_id', 'event_id'}
    assert c.evidence.observations == [] and c.findings == []
    r = merge_evidence(evidence('Venue: A', 'a', ''), evidence('Venue: B', 'b', ''))
    assert len(r.selected) == 2 and not r.conflicts and len(r.review_keys) == 2
