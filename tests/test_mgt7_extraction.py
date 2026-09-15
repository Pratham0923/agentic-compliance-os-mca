from pathlib import Path
from decimal import Decimal

from pypdf import PdfWriter

from core.models import DocumentRecord, ExtractedField
from domains.mca.compliance.mgt7.document_intake import (
    AGM_RECORDS, MGT7A_DRAFT, MGT7_DRAFT, UNKNOWN, identify_mgt_document,
    validate_mgt_document_file,
)
from domains.mca.compliance.mgt7.evidence_extraction import (
    extract_mgt_document_evidence, extract_mgt_pages, merge_mgt_fields,
)


def doc(kind=MGT7_DRAFT):
    return DocumentRecord('d1', kind, file_name='return.pdf', uploaded=True)


PAGES = [
    {'page_number': 1, 'text': '''FORM NO. MGT-7
CIN: U62000MH2018PLC123456
Name of the company: Example Industries Limited
Financial Year: 2025-2026
MGT-7 version: 2025 prescribed form
AGM held on: 31/08/2026
Authorised capital: INR 10,00,000
Issued capital: INR 8,00,000
Subscribed capital: INR 8,00,000
Paid-up capital: INR 7,50,000
Share Class: Equity | Nominal Value: INR 10 | Shares: 75000
Member: Alice | Shares: 50000 | Percentage: 66.67% | Promoter: Yes
Director: Alice | DIN: 00123456 | Designation: Director | Appointment: 01/04/2025
Board Meeting: 10/06/2025 | Attendance: Alice
'''} ,
    {'page_number': 2, 'text': '''Share Class: Preference | Nominal Value: INR 100 | Shares: 100
Member: Bob and Carol | Shares: 100 | Percentage: 33.33%
Director: Bob | DIN: 00876543 | Designation: CFO | Cessation: 31/03/2026
Meeting: AGM - 31/08/2026 | Attendance: 2
'''}
]


def test_identity_distinguishes_forms_and_unknowns():
    assert identify_mgt_document('FORM NO. MGT-7A Annual Return') == (MGT7A_DRAFT, .98)
    assert identify_mgt_document('FORM NO. MGT-7 Annual Return') == (MGT7_DRAFT, .98)
    assert identify_mgt_document('NOTICE OF ANNUAL GENERAL MEETING') [0] == AGM_RECORDS
    assert identify_mgt_document('unrelated invoice')[0] == UNKNOWN


def test_independent_page_aware_fields_and_provenance():
    document = doc()
    fields = extract_mgt_pages(document, PAGES)
    assert fields['form_type'].value == 'MGT7'
    assert fields['cin'].value == 'U62000MH2018PLC123456'
    assert fields['company_name'].page_number == 1
    assert fields['agm_date'].value.isoformat() == '2026-08-31'
    assert fields['paid_up_capital'].value == Decimal('750000')
    assert fields['share_classes'].value[1]['name'] == 'Preference'
    assert fields['share_classes'].candidate_values[1]['page_number'] == 2
    assert fields['directors_kmp'].value[0]['din'] == '00123456'
    assert fields['directors_kmp'].value[1]['cessation_date'].isoformat() == '2026-03-31'
    assert fields['meetings'].candidate_values[0]['page_number'] == 1


def test_table_completeness_never_turns_absence_into_zero():
    document = doc()
    extract_mgt_document_evidence(document, [{'page_number': 3, 'text': 'FORM NO. MGT-7\nMembers schedule'}])
    assert document.metadata['table_profiles']['members']['completeness'] == 'UNKNOWN'
    assert document.metadata['table_profiles']['members']['row_count'] == 0
    explicit = doc()
    extract_mgt_document_evidence(explicit, [{'page_number': 1, 'text': 'FORM NO. MGT-7\nNil members\nNo directors'}])
    assert explicit.metadata['table_profiles']['members']['completeness'] == 'COMPLETE'
    assert explicit.metadata['table_profiles']['members']['row_count'] == 0
    assert explicit.metadata['table_profiles']['directors_kmp']['completeness'] == 'COMPLETE'


def test_conflict_merge_preserves_candidates_and_stronger_value():
    document = doc()
    merge_mgt_fields(document, {'paid_up_capital': ExtractedField('paid_up_capital', Decimal('800000'), 'p1', .8, 1, '₹8 crore', 'regex')})
    merge_mgt_fields(document, {'paid_up_capital': ExtractedField('paid_up_capital', Decimal('900000'), 'p2', .4, 2, '₹9 crore', 'regex')})
    assert document.extracted_fields['paid_up_capital'].value == Decimal('800000')
    assert {Decimal('800000'), Decimal('900000')} <= set(document.extracted_fields['paid_up_capital'].candidate_values)
    assert document.metadata['extraction_conflicts'][0]['pages'] == [1, 2]
    equal = ExtractedField('paid_up_capital', Decimal('700000'), 'p3', .8, 3, '₹7 crore', 'regex')
    merge_mgt_fields(document, {'paid_up_capital': equal})
    assert document.extracted_fields['paid_up_capital'].value == Decimal('800000')
    assert Decimal('700000') in document.extracted_fields['paid_up_capital'].candidate_values


def test_mgt_intake_is_separate_and_statuses_are_deterministic(tmp_path, monkeypatch):
    missing = DocumentRecord('missing', MGT7_DRAFT, file_path=str(tmp_path / 'none.pdf'))
    assert validate_mgt_document_file(missing).metadata['intake_status'] == 'FILE_NOT_FOUND'
    wrong = tmp_path / 'wrong.txt'; wrong.write_text('FORM NO. MGT-7')
    assert validate_mgt_document_file(DocumentRecord('wrong', MGT7_DRAFT, file_path=str(wrong))).metadata['intake_status'] == 'INVALID_FILE_TYPE'
    image_pdf = tmp_path / 'scan.pdf'
    writer = PdfWriter(); writer.add_blank_page(width=300, height=300)
    with image_pdf.open('wb') as stream: writer.write(stream)
    scanned = DocumentRecord('scan', MGT7_DRAFT, file_path=str(image_pdf))
    assert validate_mgt_document_file(scanned).metadata['intake_status'] == 'OCR_REQUIRED'


def test_extraction_does_not_use_declared_context_values():
    document = doc()
    document.metadata['declared_cin'] = 'U00000XX0000XXX000000'
    fields = extract_mgt_pages(document, [{'page_number': 4, 'text': 'FORM NO. MGT-7\nCIN: U62000MH2018PLC123456'}])
    assert fields['cin'].value == 'U62000MH2018PLC123456'
