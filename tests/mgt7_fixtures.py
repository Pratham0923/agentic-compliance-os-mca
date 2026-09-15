"""Synthetic declared scenarios, never determinations of applicability/readiness."""

from dataclasses import replace
from datetime import date
from decimal import Decimal

from core.models import DocumentRecord, ExtractedField

from domains.mca.compliance.mgt7.schema import (
    AGMState, AnnualReturnContext, AnnualReturnForm, Attendance, CompanyClass,
    Completeness, DataState, Fact, FormVersion, Holding, LegalGateID,
    ListingStatus, Meeting, MeetingType, Member, Money, MovementKind, Period,
    Personnel, PersonnelChange, PersonnelChangeKind, PersonnelRole, Schedule,
    SecurityMovement, ShareClass, ShareKind, Signatory, Truth,
)


def money(value: str) -> Fact[Money]:
    return Fact(DataState.PROVIDED, Money(Decimal(value)))


def complete(rows):
    return Schedule(rows, DataState.PROVIDED, Completeness.COMPLETE, len(rows))


def mark_material(context, *ids):
    context.legal.gates = [
        replace(gate, relevance=Truth.YES) if gate.gate_id in ids else gate
        for gate in context.legal.gates
    ]


def ordinary_mgt7() -> AnnualReturnContext:
    context = AnnualReturnContext(
        requested_form=AnnualReturnForm.MGT7,
        evaluation_date=date(2026, 9, 5),
        form_version=FormVersion('GSR-358-2025', date(2025, 7, 14),
                                 ['SRC-2025-358'], Truth.UNKNOWN),
    )
    facts = context.declared
    facts.company.cin = 'U62000MH2018PLC123456'  # Synthetic, no real entity claim.
    facts.company.name_at_fy_end = 'Synthetic Annual Return Example Limited'
    facts.classification.company_class = CompanyClass.PUBLIC
    facts.classification.opc = Truth.NO
    facts.classification.declared_small_company = Truth.NO
    facts.classification.listing_status = ListingStatus.UNLISTED
    facts.classification.holding_company = Truth.NO
    facts.classification.subsidiary_company = Truth.NO
    facts.classification.section_8 = Truth.NO
    facts.classification.special_act = Truth.NO
    facts.classification.classification_date = date(2026, 3, 31)
    facts.classification.paid_up_capital = money('100000.00')
    facts.classification.paid_up_capital_date = date(2026, 3, 31)
    facts.classification.turnover = money('1000000.00')
    facts.classification.turnover_reference_period = Period(date(2024, 4, 1), date(2025, 3, 31))
    facts.financial_year.period = Period(date(2025, 4, 1), date(2026, 3, 31))
    facts.agm.state = AGMState.HELD
    facts.agm.actual_date = date(2026, 8, 31)
    share = ShareClass('EQ', ShareKind.EQUITY, 'Ordinary equity', money('10'))
    share.opening.issued_shares = share.closing.issued_shares = 10000
    share.opening.paid_up = money('100000')
    share.closing.paid_up = money('100000')
    facts.capital.has_share_capital = Truth.YES
    facts.capital.classes = complete([share])
    facts.capital.movements = complete([])
    facts.members = complete([Member('M1', 'Synthetic Member One')])
    facts.holdings = complete([Holding('H1', 'EQ', ['M1'], opening_shares=10000,
                                      closing_shares=10000, paid_up_per_share=money('10'))])
    facts.directors = complete([Personnel('D1', 'Synthetic Director', din='00123456',
                                         roles=[PersonnelRole.DIRECTOR],
                                         present_at_opening=Truth.YES,
                                         present_at_closing=Truth.YES)])
    facts.kmp = complete([Personnel('K1', 'Synthetic Secretary',
                                   roles=[PersonnelRole.COMPANY_SECRETARY])])
    facts.meetings = complete([Meeting('B1', MeetingType.BOARD, date(2025, 6, 10),
                                      complete(['D1']),
                                      complete([Attendance('D1', Truth.YES, Truth.YES)]))])
    facts.declared_meeting_counts = {MeetingType.BOARD: 1}
    return context


def small_company_mgt7a() -> AnnualReturnContext:
    """User-declared qualifying case; temporal legal clearance is not inferred."""
    context = ordinary_mgt7()
    context.requested_form = AnnualReturnForm.MGT7A
    context.declared.company.cin = 'U62000MH2018PTC123456'
    context.declared.classification.company_class = CompanyClass.PRIVATE
    context.declared.classification.declared_small_company = Truth.YES
    return context


def opc_unresolved_deadline() -> AnnualReturnContext:
    context = small_company_mgt7a()
    context.declared.classification.company_class = CompanyClass.OPC
    context.declared.classification.opc = Truth.YES
    context.declared.classification.declared_small_company = Truth.UNKNOWN
    context.declared.agm.state = AGMState.NOT_REQUIRED
    context.declared.agm.actual_date = None
    context.deadline.review_gate_ids = [LegalGateID.OPC_DEADLINE]
    mark_material(context, LegalGateID.OPC_DEADLINE)
    return context


def threshold_ambiguous() -> AnnualReturnContext:
    context = small_company_mgt7a()
    context.requested_form = AnnualReturnForm.UNRESOLVED
    facts = context.declared.classification
    facts.paid_up_capital = money('60000000')
    facts.turnover = money('600000000')
    facts.classification_date = None
    facts.declared_small_company = Truth.UNKNOWN
    facts.threshold_source_ids = ['SRC-2022-700', 'SRC-2025-880']
    context.applicability.review_gate_ids = [LegalGateID.THRESHOLD_TIMING]
    mark_material(context, LegalGateID.THRESHOLD_TIMING)
    return context


def excluded_small_company() -> AnnualReturnContext:
    context = small_company_mgt7a()
    context.requested_form = AnnualReturnForm.MGT7
    context.declared.classification.subsidiary_company = Truth.YES
    context.declared.classification.declared_small_company = Truth.NO
    return context


def multiple_share_classes() -> AnnualReturnContext:
    context = ordinary_mgt7()
    preference = ShareClass('PREF', ShareKind.PREFERENCE, 'Preference', money('100'))
    preference.opening.issued_shares = preference.closing.issued_shares = 100
    context.declared.capital.classes = complete([context.declared.capital.classes.rows[0], preference])
    context.declared.members = complete([Member('M1', 'Synthetic One'), Member('M2', 'Synthetic Two')])
    context.declared.holdings.rows.append(Holding('H2', 'PREF', ['M1', 'M2'],
                                                 opening_shares=100, closing_shares=100))
    context.declared.holdings.declared_count = 2
    return context


def partly_paid_shares() -> AnnualReturnContext:
    context = ordinary_mgt7()
    context.declared.holdings.rows[0].paid_up_per_share = money('4.50')
    context.declared.holdings.rows[0].closing_paid_up = money('45000')
    share = context.declared.capital.classes.rows[0]
    share.opening.paid_up = money('45000')
    share.closing.paid_up = money('45000')
    context.declared.classification.paid_up_capital = money('45000')
    return context


def director_changes() -> AnnualReturnContext:
    context = ordinary_mgt7()
    old = context.declared.directors.rows[0]
    old.cessation_date = date(2025, 7, 1)
    old.present_at_closing = Truth.NO
    new = Personnel('D2', 'Synthetic New Director', din='00876543',
                    roles=[PersonnelRole.DIRECTOR], appointment_date=date(2025, 7, 1),
                    present_at_opening=Truth.NO, present_at_closing=Truth.YES)
    context.declared.directors = complete([old, new])
    context.declared.personnel_changes = complete([
        PersonnelChange('D1', PersonnelChangeKind.CESSATION, date(2025, 7, 1)),
        PersonnelChange('D2', PersonnelChangeKind.APPOINTMENT, date(2025, 7, 1)),
    ])
    return context


def agm_not_held() -> AnnualReturnContext:
    context = ordinary_mgt7()
    context.declared.agm.state = AGMState.NOT_HELD
    context.declared.agm.actual_date = None
    context.declared.agm.declared_due_date = date(2026, 9, 30)
    context.declared.agm.due_date_basis = 'Synthetic user-declared date; not engine-calculated'
    context.declared.agm.reasons_not_held = Fact(DataState.PROVIDED, 'Synthetic postponement')
    return context


def incomplete_legal_facts() -> AnnualReturnContext:
    context = AnnualReturnContext(requested_form=AnnualReturnForm.MGT7A)
    context.declared.members = Schedule([Member('M1')], DataState.PROVIDED, Completeness.INCOMPLETE)
    mark_material(context, LegalGateID.THRESHOLD_TIMING, LegalGateID.CERTIFICATION)
    return context


FACTORIES = {
    'ordinary_mgt7': ordinary_mgt7,
    'small_company_mgt7a': small_company_mgt7a,
    'opc_unresolved_deadline': opc_unresolved_deadline,
    'threshold_ambiguous': threshold_ambiguous,
    'excluded_small_company': excluded_small_company,
    'multiple_share_classes': multiple_share_classes,
    'partly_paid_shares': partly_paid_shares,
    'director_changes': director_changes,
    'agm_not_held': agm_not_held,
    'incomplete_legal_facts': incomplete_legal_facts,
}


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
