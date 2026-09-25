from copy import deepcopy
from datetime import date

import pytest

from domains.mca.compliance.aoa import schema as s
from domains.mca.compliance.aoa.document_intake import IntakeStatus, identify_document, intake_document
from domains.mca.compliance.aoa.evidence_extraction import extract_evidence, extract_document, merge_evidence
from aoa_phase34_fixtures import pages, ORDINARY, AMENDED, write_pdf
from aoa_fixtures import FACTORIES


def selected(text=ORDINARY, document_id='doc', articles_id=''):
    return merge_evidence(extract_evidence(pages(text), document_id, articles_id=articles_id))


@pytest.mark.parametrize('title,typ', [
    ('Articles of Association','AOA'), ('Amended Articles of Association','AMENDED_AOA'),
    ('Form No. INC-34\ne-AOA (e-Articles of Association)','EAOA_INC34'),
    ('Form No. INC-31\ne-AOA (e-Articles of Association)','SECTION8_EAOA_INC31'),
    ('Special resolution altering articles','SPECIAL_RESOLUTION'),
    ('Regional Director order','GOVERNMENT_ORDER'), ('Conversion certificate','CONVERSION_EVIDENCE'),
    ('Entrenchment evidence','ENTRENCHMENT_EVIDENCE'), ('Memorandum of Association','MOA')])
def test_supported_content_identities(title, typ):
    result = identify_document(pages(title), 'doc')
    assert result.status == IntakeStatus.ACCEPTED and result.document_type.value == typ
    assert result.identity_evidence[0].page_number == 1


def test_real_text_pdf_and_independent_extraction(tmp_path):
    path = write_pdf(tmp_path / 'ordinary.pdf', ORDINARY)
    result = intake_document(path, 'doc', s.DocumentType.AOA)
    assert result.status == IntakeStatus.ACCEPTED and len(result.sha256) == 64
    extracted = extract_document(result)
    assert extracted.intake_status == IntakeStatus.ACCEPTED and extracted.text_coverage_complete
    fields = merge_evidence(extracted.evidence).selected
    assert fields['doc','company.name'].value.value == 'Synthetic Example Private Limited'
    assert fields['doc','company.cin'].value.value == 'U62000MH2024PTC123456'
    assert fields['doc','schedule.model'].value.value == 'TABLE_F'


@pytest.mark.parametrize('group', ['DEFINITIONS','SHARE_CAPITAL_CLASSES','TRANSFER_TRANSMISSION',
    'LIEN_CALLS_FORFEITURE','MEETINGS','VOTING','DIRECTORS_BOARD','BOARD_PROCEEDINGS',
    'DIVIDENDS_RESERVES','ACCOUNTS','WINDING_UP_INDEMNITY'])
def test_article_heading_and_section_text_provenance(group):
    merged = selected()
    path = 'article_groups.' + group
    assert merged.selected['doc',path + '.present'].value.value is True
    assert merged.repeated_fields['doc',path + '.heading']
    assert merged.repeated_fields['doc',path + '.text']
    for obs in merged.repeated_fields['doc',path + '.text']:
        assert obs.reference.document_id == 'doc' and obs.reference.page_number == 1
        assert obs.reference.locator and obs.raw_text and obs.confidence and obs.extraction_method


def test_private_restrictions_and_absence_not_inferred():
    result = selected()
    assert result.selected['doc','private.transfer_restriction'].value.value is True
    assert result.selected['doc','private.member_limit'].value.value == 200
    assert result.selected['doc','private.public_invitation_prohibited'].value.value is True
    empty = selected('Articles of Association\nTransfer of shares')
    assert ('doc','private.transfer_restriction') not in empty.selected


def test_shares_only_prohibition_not_upgraded_to_securities():
    result = selected('Articles of Association\nAny invitation to the public to subscribe for any shares is prohibited.')
    assert ('doc','private.public_invitation_prohibited') not in result.selected
    assert result.selected['doc','private.shares_only_invitation_prohibited'].value.value is True


def test_negative_restriction_does_not_become_positive():
    result = selected('Articles of Association\nThe right to transfer shares is not restricted.\nAny invitation to the public to subscribe for any securities is permitted.')
    assert result.selected['doc','private.transfer_restriction'].value.value is False
    assert result.selected['doc','private.public_invitation_prohibited'].value.value is False


def test_entrenchment_evidence_stage_and_approval():
    result = selected('Entrenchment evidence\nArticles 5 and 6 are entrenched.\nEntrenchment stage: later insertion\nAll members agreed: yes\nRegistrar notice: SYNTHETIC-MGT14')
    assert result.selected['doc','entrenchment.present'].value.value is True
    assert result.selected['doc','entrenchment.stage'].value.value == 'later insertion'
    assert result.selected['doc','entrenchment.approval'].value.value == 'yes'
    assert result.selected['doc','entrenchment.notice'].value.value == 'SYNTHETIC-MGT14'


def test_altered_references_dates_orders_and_conversion_are_separate():
    result = selected(AMENDED)
    assert result.selected['doc','document.amended'].value.value is True
    assert result.repeated_fields['doc','alteration.article_references'][0].value.value == '5 and 6'
    assert result.selected['doc','alteration.special_resolution_date'].value.value == date(2026, 8, 1)
    assert result.selected['doc','alteration.conversion'].value.value == 'PUBLIC_TO_PRIVATE'
    assert result.selected['doc','alteration.registration_date'].value.value == date(2026, 8, 15)
    assert result.selected['doc','alteration.effective_date'].value.value == date(2026, 8, 16)
    assert result.selected['doc','alteration.order_received_on'].value.value == date(2026, 8, 11)


def test_no_effective_date_inferred_from_resolution_or_registration():
    result = selected('Amended Articles of Association\nSpecial resolution date: 2026-08-01\nRegistration date: 2026-08-15')
    assert ('doc','alteration.effective_date') not in result.selected


def test_moa_comparable_fields_separate_from_aoa_engine():
    moa = extract_evidence(pages('Memorandum of Association\nCompany name: Synthetic Example Private Limited\nCompany class: Private\nAuthorised capital: INR 200,000'), 'moa-doc', articles_id='v1')
    aoa = extract_evidence(pages(ORDINARY), 'aoa-doc', articles_id='v1')
    merged = merge_evidence(moa, aoa)
    assert merged.selected['v1','moa.capital.authorised'].value.value.amount == 200000
    assert merged.selected['v1','capital.authorised'].value.value.amount == 100000
    assert not merged.conflicts


def test_missing_wrong_corrupt_and_ocr_files(tmp_path):
    assert intake_document(None, 'x').status == IntakeStatus.MISSING_FILE_PATH
    assert intake_document(tmp_path / 'missing.pdf', 'x').status == IntakeStatus.FILE_NOT_FOUND
    txt = tmp_path / 'wrong.txt'
    txt.write_text('Articles of Association')
    assert intake_document(txt, 'x').status == IntakeStatus.INVALID_FILE_TYPE
    bad = tmp_path / 'bad.pdf'
    bad.write_bytes(b'not pdf')
    assert intake_document(bad, 'x').status == IntakeStatus.PDF_READ_ERROR
    blank = write_pdf(tmp_path / 'blank.pdf', None)
    assert intake_document(blank, 'x').status == IntakeStatus.OCR_REQUIRED
    mixed = write_pdf(tmp_path / 'mixed.pdf', ORDINARY, None)
    result = extract_document(intake_document(mixed, 'x'))
    assert result.intake_status == IntakeStatus.OCR_REQUIRED and not result.text_coverage_complete
    assert result.evidence.observations


def test_wrong_expected_type_does_not_change_observed_identity(tmp_path):
    path = write_pdf(tmp_path / 'aoa.pdf', 'Memorandum of Association\nCompany name: Other Limited')
    result = intake_document(path, 'x', s.DocumentType.AOA)
    assert result.status == IntakeStatus.DOCUMENT_TYPE_MISMATCH and result.document_type == s.DocumentType.MOA
    assert all(o.field_path.startswith('moa.') for o in extract_document(result).evidence.observations)


def test_unknown_pdf_and_body_mentions_not_accepted(tmp_path):
    path = write_pdf(tmp_path / 'aoa.pdf', 'Invoice\nThis invoice mentions articles of association.\nCompany name: Unrelated Limited')
    result = intake_document(path, 'x', s.DocumentType.AOA)
    assert result.status == IntakeStatus.IDENTITY_REVIEW_REQUIRED
    assert not extract_document(result).evidence.observations


def test_competing_form_identities_are_preserved():
    result = identify_document(pages('Form INC-34\nForm INC-31'))
    assert result.status == IntakeStatus.IDENTITY_REVIEW_REQUIRED
    assert set(result.candidate_types) == {s.DocumentType.EAOA_INC34, s.DocumentType.SECTION8_EAOA_INC31}
    merged = selected('Form INC-34\nForm INC-31')
    assert len(merged.conflicts) == 1


def test_eaoa_general_heading_is_corroboration_not_false_conflict():
    result = selected('Form No. INC-34\nArticles of Association\nTable F')
    assert result.selected['doc','document.identity'].value.value == 'EAOA_INC34'
    assert not result.conflicts


def test_equal_confidence_names_and_tables_across_pages_preserved():
    evidence = extract_evidence(pages('Articles of Association\nCompany name: Alpha Limited\nTable F',
        'Company name: Beta Limited\nTable H'), 'x')
    merged = merge_evidence(evidence)
    assert merged.selected['x','company.name'].value.value == 'Alpha Limited'
    assert merged.selected['x','schedule.model'].value.value == 'TABLE_F'
    assert {c.field_path for c in merged.conflicts} == {'company.name','schedule.model'}
    assert all(c.reason == 'Equal-confidence conflict' and c.competing.reference.page_number == 2 for c in merged.conflicts)
    assert all(c.future_outcome_if_material == 'REVIEW' for c in merged.conflicts)


def test_strongest_evidence_selected_independent_of_order():
    weak = extract_evidence(pages('Articles of Association\nWeak Limited'), 'weak', articles_id='v1')
    strong = extract_evidence(pages('Articles of Association\nCompany name: Strong Limited'), 'strong', articles_id='v1')
    for sets in ((weak,strong),(strong,weak)):
        result = merge_evidence(*sets)
        assert result.selected['v1','company.name'].value.value == 'Strong Limited'
        assert result.conflicts[0].reason == 'Lower-confidence contradiction'


def test_different_document_versions_do_not_silently_merge():
    old = extract_evidence(pages('Articles of Association\nCompany name: Old Limited'), 'old', articles_id='v1')
    new = extract_evidence(pages('Articles of Association\nCompany name: New Limited'), 'new', articles_id='v2')
    merged = merge_evidence(old, new)
    assert not merged.conflicts
    assert merged.selected['v1','company.name'].value.value == 'Old Limited'
    assert merged.selected['v2','company.name'].value.value == 'New Limited'


@pytest.mark.parametrize('value', ['03/04/2026','impossible','2026-02-30'])
def test_ambiguous_dates_preserve_parse_conflicts(value):
    result = selected('Special resolution\nSpecial resolution date: ' + value)
    obs = result.selected['doc','alteration.special_resolution_date']
    assert obs.value.state == s.DataState.UNRESOLVED and obs.confidence < .5
    assert obs.candidate_values and result.parse_conflicts


@pytest.mark.parametrize('value', ['100000','INR 10 lakh','INR 1,2,3'])
def test_unsupported_money_not_fabricated(value):
    result = selected('Articles of Association\nAuthorised capital: ' + value)
    obs = result.selected['doc','capital.authorised']
    assert obs.value.value == value and obs.value.state == s.DataState.UNRESOLVED


def test_context_independence_and_no_mutation():
    before = extract_evidence(pages(ORDINARY), 'x')
    contexts = [FACTORIES['ordinary_private_shares'](), FACTORIES['section8_review']()]
    for case in contexts:
        original = deepcopy(case)
        case.declared.company.name.value = 'Unrelated declaration'
        assert extract_evidence(pages(ORDINARY), 'x') == before
        assert case.evidence == original.evidence
    with pytest.raises(TypeError):
        extract_evidence(pages(ORDINARY), 'x', context=contexts[0])


def test_every_field_has_document_page_raw_method_candidates():
    evidence = extract_evidence(pages(ORDINARY, AMENDED.replace('Amended Articles of Association','')), 'x', articles_id='v1')
    assert evidence.observations
    for obs in evidence.observations:
        assert obs.observation_id and obs.reference.document_id == 'x'
        assert obs.reference.articles_id == 'v1' and obs.reference.page_number in (1,2)
        assert obs.raw_text and obs.confidence is not None and obs.extraction_method and obs.candidate_values
        assert obs.value.evidence_refs == [obs.reference]


def test_conflicting_numbered_article_indicators_remain_reviewable():
    evidence = extract_evidence(pages('Articles of Association\n5. Transfer of shares', '5. Calls on shares'), 'x')
    result = merge_evidence(evidence)
    assert result.selected['x','articles.5.group'].value.value == 'TRANSFER_TRANSMISSION'
    assert any(c.field_path == 'articles.5.group' and c.reason == 'Equal-confidence conflict' for c in result.conflicts)


def test_explicit_narrative_dates_are_observations_only():
    result = selected('Amended Articles of Association\nThe altered articles were registered on 15 August 2026.\nThe alteration is effective from 16 August 2026.')
    assert result.selected['doc','alteration.registration_date'].value.value == date(2026, 8, 15)
    assert result.selected['doc','alteration.effective_date'].value.value == date(2026, 8, 16)


def test_nonfinite_confidence_cannot_beat_observed_evidence():
    normal = extract_evidence(pages('Articles of Association\nCompany name: Normal Limited'), 'normal', articles_id='v1')
    invalid = extract_evidence(pages('Articles of Association\nCompany name: Invalid Limited'), 'invalid', articles_id='v1')
    for obs in invalid.observations:
        obs.confidence = float('nan')
    result = merge_evidence(invalid, normal)
    assert result.selected['v1','company.name'].value.value == 'Normal Limited'
    assert result.conflicts


def test_unsupported_negated_prose_cannot_invent_positive_restrictions():
    result = selected('Articles of Association\nThe company no longer restricts the right to transfer its shares.\nThe company no longer prohibits any invitation to the public to subscribe for any securities.')
    assert ('doc','private.transfer_restriction') not in result.selected
    assert ('doc','private.public_invitation_prohibited') not in result.selected


def test_numbered_statutory_wording_is_independently_captured():
    result = selected('Articles of Association\n(i) restricts the right to transfer its shares;\n(iii) prohibits any invitation to the public to subscribe for any securities of the company;')
    assert result.selected['doc','private.transfer_restriction'].value.value is True
    assert result.selected['doc','private.public_invitation_prohibited'].value.value is True


def test_explicit_class_wins_over_weak_name_indicator_with_conflict():
    result = selected('Articles of Association\nSynthetic Example Private Limited\nThe company is a public company.')
    assert result.selected['doc','company.class'].value.value == 'PUBLIC'
    assert any(c.field_path == 'company.class' and c.reason == 'Lower-confidence contradiction' for c in result.conflicts)
