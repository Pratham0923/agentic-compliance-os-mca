from datetime import date
from decimal import Decimal
from pathlib import Path
from pypdf import PdfWriter

from domains.mca.compliance.moa import schema as s
from domains.mca.compliance.moa.applicability import Decision, assess_applicability
from domains.mca.compliance.moa.structure import capital_arithmetic, assess_structure
from domains.mca.compliance.moa.alterations import classify_alteration
from domains.mca.compliance.moa.document_intake import IntakeStatus, intake_document, identify_document
from domains.mca.compliance.moa.evidence_extraction import extract_evidence, merge_evidence
from moa_fixtures import FACTORIES


def pages(*texts): return [{'page_number': i + 1, 'text': text} for i, text in enumerate(texts)]


def test_schedule_and_clause_matrix_by_company_type():
    expected = {'valid_private_shares': 'TABLE_A', 'valid_public_shares': 'TABLE_A',
                'guarantee_without_capital': 'TABLE_B', 'guarantee_with_capital': 'TABLE_C',
                'unlimited_without_capital': 'TABLE_D', 'unlimited_with_capital': 'TABLE_E'}
    for key, table in expected.items():
        result = assess_applicability(FACTORIES[key]())
        assert result.schedule_model.value == table
        assert 'name' in result.required_clauses and 'liability' in result.required_clauses
        assert result.capital_clause_applies.value == ('YES' if table in ('TABLE_A', 'TABLE_C', 'TABLE_E') else 'NO')
    assert assess_applicability(FACTORIES['guarantee_without_capital']()).guarantee_wording_applies is s.Truth.YES


def test_unknown_type_and_section8_are_conservative():
    unknown = FACTORIES['unknown']()
    assert assess_applicability(unknown).decision is Decision.UNRESOLVED
    section8 = assess_applicability(FACTORIES['section8_review']())
    assert section8.decision is Decision.REVIEW and section8.schedule_model is s.ScheduleModel.TABLE_A


def test_structure_and_capital_helpers_do_not_validate_clause_content():
    context = FACTORIES['valid_private_shares']()
    assert capital_arithmetic(context.declared.memorandum.capital) is s.Truth.YES
    context.declared.memorandum.capital.authorised_capital.value.amount = Decimal('99')
    assert capital_arithmetic(context.declared.memorandum.capital) is s.Truth.NO
    assessment = assess_structure(FACTORIES['capital_mismatch']())
    assert assessment.capital_arithmetic is s.Truth.NO


def test_subscriber_count_and_alteration_classification():
    assert assess_structure(FACTORIES['valid_private_shares']()).subscriber_count is s.Truth.YES
    assert assess_structure(FACTORIES['valid_public_shares']()).subscriber_count is s.Truth.YES
    assert assess_structure(FACTORIES['valid_opc']()).subscriber_count is s.Truth.YES
    assert assess_structure(FACTORIES['insufficient_subscribers']()).subscriber_count is s.Truth.NO
    alteration = FACTORIES['objects_alteration']().declared.alterations.rows[0]
    result = classify_alteration(alteration)
    assert result.kind is s.AlterationType.OBJECTS and result.decision == 'REVIEW'
    assert result.filing_reference is None and result.effective_date is None


def test_intake_statuses_and_supported_identities(tmp_path):
    assert intake_document(None, 'x').status is IntakeStatus.MISSING_FILE_PATH
    assert intake_document(tmp_path / 'none.pdf', 'x').status is IntakeStatus.FILE_NOT_FOUND
    txt = tmp_path / 'x.txt'; txt.write_text('MOA'); assert intake_document(txt, 'x').status is IntakeStatus.INVALID_FILE_TYPE
    bad = tmp_path / 'bad.pdf'; bad.write_bytes(b'not pdf'); assert intake_document(bad, 'x').status is IntakeStatus.PDF_READ_ERROR
    pdf = tmp_path / 'moa.pdf'; writer = PdfWriter(); writer.add_blank_page(200, 200)
    with pdf.open('wb') as handle: writer.write(handle)
    assert intake_document(pdf, 'x').status is IntakeStatus.OCR_REQUIRED
    assert identify_document(pages('Form INC-33\nName clause'), 'x').document_type is s.DocumentType.EMOA_INC33
    assert identify_document(pages('Special resolution altering memorandum'), 'x').document_type is s.DocumentType.SPECIAL_RESOLUTION


def test_extraction_provenance_and_conflicts_are_independent():
    evidence = extract_evidence(pages('Company name: Alpha Private Limited\nState clause: Karnataka\nAuthorised capital: INR 100,000\nNumber of shares: 10000\nFace value: INR 10\nSubscriber name: One Person\nShares subscribed: 100\nSpecial resolution date: 2026-08-01'), 'doc-a', memorandum_id='m1')
    paths = {o.field_path for o in evidence.observations}
    assert {'company.name', 'office.state', 'capital.authorised', 'capital.shares', 'capital.face_value', 'subscriber.name', 'subscriber.shares', 'alteration.resolution_date'} <= paths
    assert all(o.reference.document_id == 'doc-a' and o.reference.page_number == 1 and o.raw_text and o.extraction_method for o in evidence.observations)
    first = extract_evidence(pages('Company name: Alpha Private Limited'), 'a')
    second = extract_evidence(pages('Company name: Beta Private Limited'), 'b')
    merged = merge_evidence(first, second)
    assert merged.selected['company.name'].value.value == 'Alpha Private Limited'
    assert len(merged.conflicts) == 1 and merged.conflicts[0].future_outcome_if_material == 'REVIEW'


def test_low_confidence_numeric_date_preserves_candidates():
    evidence = extract_evidence(pages('Special resolution date: 03/04/2026'), 'doc')
    obs = evidence.observations[0]
    assert obs.confidence < .5 and len(obs.candidate_values) == 2
