"""Synthetic ADT-1 declarations, not legally cleared or ready-to-file examples."""

from copy import deepcopy
from datetime import date

from domains.mca.compliance.adt1.schema import (
    ADT1Context, AGMStatus, AppointmentType, AuditorAppointment, AuditorIdentity,
    AuditorPerson, AuditorFirm, AuditorType, Authority, CompanyClass, CompanyIdentity,
    Completeness, ConsentFacts, Contact, DataState, EligibilityFacts, EndCondition,
    Fact, FirmKind, FormVersion, IntimationFacts, OfficeTenure, Period, PriorTenure,
    PreviousAuditorTransition, Resolution, ResolutionKind, Schedule, Truth, VacancyCause,
)


def complete(rows):
    return Schedule(rows, DataState.PROVIDED, Completeness.COMPLETE, len(rows))


def ordinary_agm_appointment():
    context = ADT1Context(
        evaluation_date=date(2026, 9, 7), requested_filing_date=date(2026, 9, 8),
        legal_regime_date=date(2026, 9, 1),
        form_version=FormVersion("GSR359E-2025", date(2025, 7, 14), source_ids=["ADT-S04"]),
    )
    d = context.declared
    d.company = CompanyIdentity(
        "U62000KA2020PTC000001", "Synthetic Example Private Limited",
        registered_office=Contact(address_line_1="1 Synthetic Street", country="India",
                                  postal_code="000001", city="Synthetic City",
                                  state_ut="Karnataka", email="company@example.invalid"),
        incorporation_date=date(2020, 1, 1),
    )
    d.classification.company_class = CompanyClass.PRIVATE
    d.classification.classification_date = date(2026, 9, 1)
    d.government.government_company = Truth.NO
    d.government.central_government_owned_or_controlled = Truth.NO
    d.government.state_government_owned_or_controlled = Truth.NO
    d.government.joint_government_owned_or_controlled = Truth.NO
    d.government.indirect_control = Truth.NO
    d.government.accounts_subject_to_cag_appointed_audit = Truth.NO
    d.financial_year = Period(date(2025, 4, 1), date(2026, 3, 31))
    e = d.event
    e.event_id = "synthetic-event-1"
    e.appointment_type = AppointmentType.AGM_APPOINTMENT
    e.appointing_authority = Authority.MEMBERS
    e.appointment_provision_declared = "139(1)"
    e.decision_date = date(2026, 9, 1)
    e.meetings.agm_status = AGMStatus.HELD
    e.meetings.agm_date = date(2026, 9, 1)
    e.meetings.agm_ordinal = 7
    e.meetings.appointment_at_agm = Truth.YES
    e.agm_resolution = Resolution(DataState.PROVIDED, "AGM-01", ResolutionKind.ORDINARY,
                                  Authority.MEMBERS, date(2026, 9, 1), "AGM-7")
    e.board_recommendation = Resolution(DataState.PROVIDED, "BR-01", ResolutionKind.BOARD,
                                        Authority.BOARD, date(2026, 8, 20))
    e.joint_auditors = Truth.NO
    e.number_of_auditors = Fact(DataState.PROVIDED, 1)
    auditor = AuditorAppointment(
        auditor=AuditorIdentity(
            "A1", AuditorType.FIRM,
            AuditorPerson("P1", "Synthetic Signing Partner", "000001", "ABCDE0001F"),
            AuditorFirm("Synthetic Audit LLP", "000001N", FirmKind.LLP, "AAAAA0001A"),
        ),
        office=OfficeTenure(start_date=date(2026, 9, 1), start_at_meeting_conclusion=Truth.YES,
                            start_meeting_id="AGM-7", end_condition=EndCondition.SIXTH_AGM_CONCLUSION,
                            end_agm_ordinal=12, legal_basis_declared="139(1)"),
        account_periods=complete([Period(date(2026, 4, 1), date(2031, 3, 31))]),
        number_of_financial_years=Fact(DataState.PROVIDED, 5),
        consent=ConsentFacts(Truth.YES, Truth.YES, date(2026, 8, 15), date(2026, 8, 16), e.event_id),
        eligibility=EligibilityFacts(certificate_received=Truth.YES, issued_on=date(2026, 8, 15),
                                     received_on=date(2026, 8, 16), section_141_declared=Truth.YES),
        intimation=IntimationFacts(Truth.YES, date(2026, 9, 2), date(2026, 9, 2), e.event_id, "A1"),
    )
    e.auditors = complete([auditor])
    d.signatory.name = "Synthetic Director"
    d.signatory.designation = "DIRECTOR"
    d.signatory.din = "00000001"
    d.signatory.authorisation_resolution = Resolution(
        DataState.PROVIDED, "AUTH-01", ResolutionKind.BOARD, Authority.BOARD, date(2026, 9, 3))
    return context


def reappointment():
    c = ordinary_agm_appointment()
    c.declared.event.appointment_type = AppointmentType.AGM_REAPPOINTMENT
    a = c.declared.event.auditors.rows[0]
    a.previously_audited_company = Truth.YES
    a.prior_tenures = complete([PriorTenure("A1", "000001N", "000001",
                                          Period(date(2021, 4, 1), date(2026, 3, 31)))])
    return c


def first_auditor_unresolved():
    c = ordinary_agm_appointment()
    c.declared.company.incorporation_date = date(2026, 8, 15)
    c.declared.financial_year = Period(date(2026, 8, 15), date(2027, 3, 31))
    e = c.declared.event
    e.appointment_type = AppointmentType.FIRST_AUDITOR
    e.appointing_authority = Authority.BOARD
    e.appointment_provision_declared = "139(6)"
    e.agm_resolution = Resolution()
    e.board_appointment_resolution = Resolution(DataState.PROVIDED, "FIRST-01", ResolutionKind.BOARD,
                                               Authority.BOARD, e.decision_date)
    e.meetings.agm_status = AGMStatus.NOT_HELD
    e.meetings.agm_date = None
    e.meetings.agm_ordinal = None
    e.meetings.appointment_at_agm = Truth.NO
    e.auditors.rows[0].office = OfficeTenure(start_date=e.decision_date,
                                            end_condition=EndCondition.FIRST_AGM_CONCLUSION)
    e.auditors.rows[0].account_periods = complete([Period(date(2026, 8, 15), date(2027, 3, 31))])
    e.auditors.rows[0].number_of_financial_years = Fact(DataState.PROVIDED, 1)
    return c


def casual_vacancy_unresolved():
    c = ordinary_agm_appointment()
    e = c.declared.event
    e.appointment_type = AppointmentType.CASUAL_VACANCY
    e.appointing_authority = Authority.BOARD
    e.appointment_provision_declared = "139(8)"
    e.agm_resolution = Resolution()
    e.meetings.appointment_at_agm = Truth.NO
    e.meetings.agm_date = None
    e.meetings.agm_status = AGMStatus.UNKNOWN
    e.board_appointment_resolution = Resolution(DataState.PROVIDED, "VAC-01", ResolutionKind.BOARD,
                                               Authority.BOARD, date(2026, 9, 1))
    e.previous_auditors = complete([PreviousAuditorTransition(
        previous_auditor=AuditorIdentity("OLD", AuditorType.INDIVIDUAL,
                                        AuditorPerson("OLD-P", "Synthetic Previous Auditor", "000009")),
        successor_auditor_ids=["A1"], vacancy_date=date(2026, 8, 22), cause=VacancyCause.DEATH,
    )])
    e.auditors.rows[0].office = OfficeTenure(start_date=e.decision_date,
                                            end_condition=EndCondition.NEXT_AGM_CONCLUSION)
    e.auditors.rows[0].account_periods = complete([Period(date(2026, 4, 1), date(2027, 3, 31))])
    e.auditors.rows[0].number_of_financial_years = Fact(DataState.PROVIDED, 1)
    return c


def resignation_replacement():
    c = casual_vacancy_unresolved()
    e = c.declared.event
    e.appointment_type = AppointmentType.RESIGNATION_REPLACEMENT
    p = e.previous_auditors.rows[0]
    p.cause = VacancyCause.RESIGNATION
    p.resignation_letter_date = date(2026, 8, 19)
    p.resignation_received_date = date(2026, 8, 20)
    p.resignation_effective_date = date(2026, 8, 22)
    p.reason = Fact(DataState.PROVIDED, "Synthetic resignation scenario")
    p.board_recommendation = Resolution(DataState.PROVIDED, "VAC-01", ResolutionKind.BOARD,
                                       Authority.BOARD, date(2026, 9, 1))
    p.member_approval = Resolution(DataState.PROVIDED, "GM-01", ResolutionKind.ORDINARY,
                                  Authority.MEMBERS, date(2026, 9, 5))
    e.meetings.general_meeting_date = date(2026, 9, 5)
    return c


def cag_government_uncertainty():
    c = ADT1Context(evaluation_date=date(2026, 9, 7))
    c.declared.government.government_company = Truth.YES
    c.declared.government.indirect_control = Truth.UNKNOWN
    c.declared.event.appointment_type = AppointmentType.CAG_APPOINTMENT
    c.declared.event.appointing_authority = Authority.UNKNOWN
    return c


def opc_member_appointment():
    c = ordinary_agm_appointment()
    c.declared.classification.company_class = CompanyClass.OPC
    e = c.declared.event
    e.appointment_type = AppointmentType.OPC_MEMBER_APPOINTMENT
    e.appointing_authority = Authority.SOLE_MEMBER
    e.agm_resolution = Resolution()
    e.meetings.agm_status = AGMStatus.NOT_REQUIRED
    e.meetings.agm_date = None
    e.meetings.agm_ordinal = None
    e.meetings.appointment_at_agm = Truth.NO
    e.meetings.opc_member_resolution = Resolution(DataState.PROVIDED, "OPC-01", ResolutionKind.ORDINARY,
                                                 Authority.SOLE_MEMBER, date(2026, 9, 1))
    e.meetings.opc_member_communication_date = date(2026, 8, 31)
    e.meetings.opc_minutes_entry_date = date(2026, 9, 1)
    e.meetings.opc_member_signed_date = date(2026, 9, 1)
    e.auditors.rows[0].office = OfficeTenure(start_date=e.decision_date)
    return c


def individual_auditor():
    c = ordinary_agm_appointment()
    a = c.declared.event.auditors.rows[0].auditor
    a.category = AuditorType.INDIVIDUAL
    a.firm = AuditorFirm()
    return c


def audit_firm():
    return ordinary_agm_appointment()


def joint_auditors():
    c = ordinary_agm_appointment()
    e = c.declared.event
    second = deepcopy(e.auditors.rows[0])
    second.auditor = AuditorIdentity("A2", AuditorType.INDIVIDUAL,
                                     AuditorPerson("P2", "Synthetic Joint Auditor", "000002", "ABCDE0002G"))
    second.office.end_condition = EndCondition.SPECIFIED_AGM_CONCLUSION
    second.office.end_agm_ordinal = 10
    second.account_periods = complete([Period(date(2026, 4, 1), date(2029, 3, 31))])
    second.number_of_financial_years = Fact(DataState.PROVIDED, 3)
    second.intimation.recipient_auditor_id = "A2"
    e.auditors = complete([e.auditors.rows[0], second])
    e.joint_auditors = Truth.YES
    e.number_of_auditors = Fact(DataState.PROVIDED, 2)
    return c


def missing_legal_facts():
    return ADT1Context()


def unknown_legal_facts():
    c = ADT1Context(evaluation_date=date(2026, 9, 7))
    c.declared.government.ownership_control_description = Fact(DataState.UNKNOWN)
    c.declared.event.number_of_auditors = Fact(DataState.UNKNOWN)
    return c


FACTORIES = {
    "ordinary_agm_appointment": ordinary_agm_appointment,
    "reappointment": reappointment,
    "first_auditor_unresolved": first_auditor_unresolved,
    "casual_vacancy_unresolved": casual_vacancy_unresolved,
    "resignation_replacement": resignation_replacement,
    "cag_government_uncertainty": cag_government_uncertainty,
    "opc_member_appointment": opc_member_appointment,
    "individual_auditor": individual_auditor,
    "audit_firm": audit_firm,
    "joint_auditors": joint_auditors,
    "missing_legal_facts": missing_legal_facts,
    "unknown_legal_facts": unknown_legal_facts,
}
