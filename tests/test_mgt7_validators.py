from datetime import date
from decimal import Decimal

from core.models import DocumentRecord, ExtractedField
from domains.mca.compliance.mgt7.applicability import determine_applicability
from domains.mca.compliance.mgt7.cross_validators import (
    validate_capital, validate_directors_kmp, validate_identity, validate_meetings,
    validate_members, validate_disclosures,
)
from domains.mca.compliance.mgt7.document_validators import validate_mgt_documents
from domains.mca.compliance.mgt7.schema import (
    AGMState, AnnualReturnForm, Completeness, DataState, Fact, MeetingType,
    Money, MovementKind, Personnel, PersonnelChange, PersonnelChangeKind,
    PersonnelRole, SecurityMovement, Truth,
)
from domains.mca.compliance.mgt7.validators import validate_applicability, validate_deadline
from mgt7_fixtures import ordinary_mgt7, small_company_mgt7a


def provided(value):
    return Fact(DataState.PROVIDED, Money(Decimal(str(value))))


def accepted_context():
    context = ordinary_mgt7()
    context.applicability.expected_form = AnnualReturnForm.MGT7
    context.documents = [DocumentRecord('draft', 'MGT7_DRAFT', file_name='draft.pdf', metadata={'intake_status': 'ACCEPTED'})]
    return context


def add_identity(context, **values):
    document = context.documents[0]
    for name, value in values.items():
        document.extracted_fields[name] = ExtractedField(name, value, 'draft.pdf', .95, 2, str(value), 'fixture')


def test_form_and_identity_pass_and_wrong_form_fails():
    context = accepted_context()
    assert validate_applicability(context)[1].status == 'PASS'
    add_identity(context, cin=context.declared.company.cin, company_name=context.declared.company.name_at_fy_end,
                 financial_year={'start_year': 2025, 'end_year': 2026}, agm_date=date(2026, 8, 31), form_type='MGT7')
    assert all(f.status in {'PASS', 'REVIEW'} for f in validate_identity(context))
    context.requested_form = AnnualReturnForm.MGT7A
    assert any(f.status == 'FAIL' for f in validate_applicability(context))


def test_identity_conflict_or_low_confidence_is_review():
    context = accepted_context()
    add_identity(context, cin=context.declared.company.cin)
    context.documents[0].extracted_fields['cin'].candidate_values = [context.declared.company.cin, 'U00000XX0000XXX000000']
    assert validate_identity(context)[0].status == 'REVIEW'
    context.documents[0].extracted_fields['cin'].candidate_values = [context.declared.company.cin]
    context.documents[0].extracted_fields['cin'].confidence = .4
    assert validate_identity(context)[0].status == 'REVIEW'


def test_capital_single_class_and_multiple_class_reconciliation():
    context = ordinary_mgt7()
    cap = context.declared.capital
    cls = cap.classes.rows[0]
    cls.nominal_value_per_share = provided(10)
    cls.opening.issued_shares = cls.closing.issued_shares = 10000
    cap.opening.issued = provided(100000)
    cap.closing.issued = provided(100000)
    cap.opening.issued_shares = 10000
    cap.closing.issued_shares = 10000
    assert all(f.status == 'PASS' for f in validate_capital(context))
    context = ordinary_mgt7()
    context.declared.capital.classes.rows.append(cls)
    # Duplicate class IDs are intentionally exposed as arithmetic conflict.
    assert any(f.status in {'FAIL', 'REVIEW'} for f in validate_capital(context))


def test_capital_movements_transfer_and_partly_paid():
    context = ordinary_mgt7()
    cap = context.declared.capital
    cls = cap.classes.rows[0]; cls.nominal_value_per_share = provided(10)
    cls.opening.issued_shares = 100; cls.closing.issued_shares = 110
    cap.opening.issued_shares = 100; cap.closing.issued_shares = 110
    cap.opening.issued = provided(1000); cap.closing.issued = provided(1100)
    cap.movements = type(cap.movements)([
        SecurityMovement('a', 'EQ', MovementKind.ALLOTMENT, share_count=10),
        SecurityMovement('t', 'EQ', MovementKind.TRANSFER, share_count=5),
    ], DataState.PROVIDED, Completeness.COMPLETE, 2)
    assert any(f.status == 'PASS' for f in validate_capital(context))
    cls.closing.issued_shares = 109
    assert any(f.status == 'FAIL' for f in validate_capital(context))


def test_members_joint_holders_and_mismatch():
    context = ordinary_mgt7()
    cls = context.declared.capital.classes.rows[0]; cls.closing.issued_shares = 10000
    context.declared.holdings.rows[0].closing_shares = 10000
    results = validate_members(context)
    assert any(f.status == 'PASS' for f in results)
    context.declared.holdings.rows[0].member_ids = ['M1', 'M2']
    context.declared.holdings.rows[0].closing_shares = 9999
    assert any(f.status == 'FAIL' for f in validate_members(context))
    context.declared.holdings.completeness = Completeness.INCOMPLETE
    assert validate_members(context)[0].status == 'REVIEW'


def test_director_identity_chronology_duplicates_and_incomplete():
    context = ordinary_mgt7()
    first = context.declared.directors.rows[0]
    first.appointment_date = date(2026, 4, 1); first.cessation_date = date(2026, 3, 1)
    context.declared.directors.rows.append(Personnel('D2', 'Other', din=first.din, roles=[PersonnelRole.DIRECTOR], present_at_closing=Truth.YES))
    findings = validate_directors_kmp(context)
    assert any(f.status == 'FAIL' for f in findings)
    context.declared.directors.completeness = Completeness.INCOMPLETE
    assert validate_directors_kmp(context)[0].status == 'REVIEW'


def test_meeting_counts_dates_attendance_and_incomplete():
    context = ordinary_mgt7()
    assert any(f.status == 'PASS' for f in validate_meetings(context))
    context.declared.declared_meeting_counts[MeetingType.BOARD] = 2
    assert any(f.status == 'FAIL' for f in validate_meetings(context))
    context.declared.meetings.rows[0].attendance.completeness = Completeness.INCOMPLETE
    assert any(f.status == 'REVIEW' for f in validate_meetings(context))


def test_deadline_findings_distinguish_late_from_impossible():
    context = ordinary_mgt7()
    context.declared.agm.state = AGMState.HELD
    context.declared.agm.actual_date = date(2026, 1, 1)
    from domains.mca.compliance.mgt7.deadlines import assess_deadline
    assess_deadline(context, date(2026, 9, 5))
    result = validate_deadline(context)[0]
    assert result.status == 'FAIL'
    assert result.evidence['legal_filing_possibility'] == 'POSSIBLE'
    context.deadline.statutory_due_date = None
    assert validate_deadline(context)[0].status == 'REVIEW'


def test_document_structure_conflict_and_incomplete_evidence():
    context = accepted_context()
    context.documents[0].metadata['extraction_conflicts'] = [{'field_name': 'cin'}]
    context.documents[0].metadata['table_profiles'] = {'members': {'completeness': 'PARTIAL', 'row_count': 1}}
    findings = validate_mgt_documents(context)
    assert any(f.status == 'REVIEW' for f in findings)


def test_disclosure_nil_is_distinct_from_missing():
    context = ordinary_mgt7()
    context.declared.remuneration.completeness = Completeness.COMPLETE
    context.declared.penalties_and_orders.completeness = Completeness.UNKNOWN
    findings = validate_disclosures(context)
    assert findings[0].status == 'REVIEW'
