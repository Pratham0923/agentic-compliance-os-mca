"""Appointment-event contracts backed by domains/mca/legal/adt1.

These dataclasses store declarations and independent observations. Construction
does not coerce inputs, determine applicability, calculate dates, validate legal
requirements, or aggregate readiness. Dates are date objects; identifiers are
strings. None is an absent value, not evidence of NO or NOT_APPLICABLE.
"""

import datetime as dt
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Generic, Literal, TypeVar

from core.models import DocumentRecord, ExtractedField


class Truth(str, Enum):
    YES = "YES"
    NO = "NO"
    UNKNOWN = "UNKNOWN"
    MISSING = "MISSING"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class DataState(str, Enum):
    PROVIDED = "PROVIDED"
    MISSING = "MISSING"
    UNKNOWN = "UNKNOWN"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class Completeness(str, Enum):
    COMPLETE = "COMPLETE"
    INCOMPLETE = "INCOMPLETE"
    UNKNOWN = "UNKNOWN"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class CompanyClass(str, Enum):
    PRIVATE = "PRIVATE"
    PUBLIC = "PUBLIC"
    OPC = "OPC"
    UNKNOWN = "UNKNOWN"


class AuditorType(str, Enum):
    INDIVIDUAL = "INDIVIDUAL"
    FIRM = "FIRM"
    UNKNOWN = "UNKNOWN"


class FirmKind(str, Enum):
    PARTNERSHIP = "PARTNERSHIP"
    LLP = "LLP"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


class AppointmentType(str, Enum):
    AGM_APPOINTMENT = "AGM_APPOINTMENT"
    AGM_REAPPOINTMENT = "AGM_REAPPOINTMENT"
    FIRST_AUDITOR = "FIRST_AUDITOR"
    CASUAL_VACANCY = "CASUAL_VACANCY"
    RESIGNATION_REPLACEMENT = "RESIGNATION_REPLACEMENT"
    CAG_APPOINTMENT = "CAG_APPOINTMENT"
    CAG_REAPPOINTMENT = "CAG_REAPPOINTMENT"
    OPC_MEMBER_APPOINTMENT = "OPC_MEMBER_APPOINTMENT"
    NON_REAPPOINTMENT_REPLACEMENT = "NON_REAPPOINTMENT_REPLACEMENT"
    REMOVAL_REPLACEMENT = "REMOVAL_REPLACEMENT"
    CENTRAL_GOVERNMENT = "CENTRAL_GOVERNMENT"
    TRIBUNAL = "TRIBUNAL"
    CONTINUATION = "CONTINUATION"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


class Authority(str, Enum):
    BOARD = "BOARD"
    MEMBERS = "MEMBERS"
    SOLE_MEMBER = "SOLE_MEMBER"
    SOLE_DIRECTOR = "SOLE_DIRECTOR"
    CAG = "CAG"
    CENTRAL_GOVERNMENT = "CENTRAL_GOVERNMENT"
    TRIBUNAL = "TRIBUNAL"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


class AGMStatus(str, Enum):
    HELD = "HELD"
    NOT_HELD = "NOT_HELD"
    NOT_REQUIRED = "NOT_REQUIRED"
    UNKNOWN = "UNKNOWN"


class ResolutionKind(str, Enum):
    ORDINARY = "ORDINARY"
    SPECIAL = "SPECIAL"
    BOARD = "BOARD"
    UNKNOWN = "UNKNOWN"


class EndCondition(str, Enum):
    FIRST_AGM_CONCLUSION = "FIRST_AGM_CONCLUSION"
    NEXT_AGM_CONCLUSION = "NEXT_AGM_CONCLUSION"
    SIXTH_AGM_CONCLUSION = "SIXTH_AGM_CONCLUSION"
    SPECIFIED_AGM_CONCLUSION = "SPECIFIED_AGM_CONCLUSION"
    SPECIFIED_DATE = "SPECIFIED_DATE"
    ORDER_DEFINED = "ORDER_DEFINED"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


class VacancyCause(str, Enum):
    RESIGNATION = "RESIGNATION"
    DEATH = "DEATH"
    DISQUALIFICATION = "DISQUALIFICATION"
    REMOVAL = "REMOVAL"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


class ApplicabilityStatus(str, Enum):
    REQUIRED = "REQUIRED"
    NOT_REQUIRED = "NOT_REQUIRED"
    UNRESOLVED = "UNRESOLVED"


class ImplementationScope(str, Enum):
    SUPPORTED = "SUPPORTED"
    REVIEW_ONLY = "REVIEW_ONLY"
    UNRESOLVED = "UNRESOLVED"


class FilingPossibility(str, Enum):
    POSSIBLE = "POSSIBLE"
    NOT_POSSIBLE = "NOT_POSSIBLE"
    UNKNOWN = "UNKNOWN"


class LegalGateID(str, Enum):
    FIRST_AUDITOR = "ADT-LR-01"
    CASUAL_VACANCY = "ADT-LR-02"
    CAG_GOVERNMENT = "ADT-LR-03"
    OPC = "ADT-LR-04"
    CURRENT_RULES = "ADT-LR-05"
    CURRENT_KIT = "ADT-LR-06"
    TIME_COMPUTATION = "ADT-LR-07"
    CURRENT_LAW_EXEMPTIONS = "ADT-LR-08"
    FEES_RELIEF = "ADT-LR-09"
    AUDITOR_TRANSITIONS = "ADT-LR-10"
    ELIGIBILITY_ASSURANCE = "ADT-LR-11"


T = TypeVar("T")


@dataclass
class Fact(Generic[T]):
    state: DataState = DataState.MISSING
    value: T | None = None
    evidence_refs: list[str] = field(default_factory=list)
    note: str | None = None


@dataclass
class Schedule(Generic[T]):
    """Empty rows do not establish nil without explicit state/completeness."""

    rows: list[T] = field(default_factory=list)
    state: DataState = DataState.MISSING
    completeness: Completeness = Completeness.UNKNOWN
    declared_count: int | None = None


@dataclass
class Period:
    start: date | None = None
    end: date | None = None


@dataclass
class Contact:
    address_line_1: str | None = None
    address_line_2: str | None = None
    country: str | None = None
    postal_code: str | None = None
    area_locality: str | None = None
    city: str | None = None
    district: str | None = None
    state_ut: str | None = None
    email: str | None = None


@dataclass
class CompanyIdentity:
    cin: str | None = None
    name: str | None = None
    previous_names: list[str] = field(default_factory=list)
    registered_office: Contact = field(default_factory=Contact)
    incorporation_date: date | None = None


@dataclass
class ClassificationFacts:
    company_class: CompanyClass = CompanyClass.UNKNOWN
    classification_date: date | None = None
    listed: Truth = Truth.UNKNOWN
    small_company: Truth = Truth.UNKNOWN
    section_8: Truth = Truth.UNKNOWN
    special_regime_claimed: Truth = Truth.UNKNOWN
    special_regimes: list[str] = field(default_factory=list)
    exemption_claimed: Truth = Truth.UNKNOWN
    exemption_source_ids: list[str] = field(default_factory=list)
    rotation_class_declared: Truth = Truth.UNKNOWN
    paid_up_capital_inr: Fact[Decimal] = field(default_factory=Fact)
    public_borrowings_and_deposits_inr: Fact[Decimal] = field(default_factory=Fact)
    financial_facts_as_of: date | None = None


@dataclass
class GovernmentFacts:
    government_company: Truth = Truth.UNKNOWN
    central_government_owned_or_controlled: Truth = Truth.UNKNOWN
    state_government_owned_or_controlled: Truth = Truth.UNKNOWN
    joint_government_owned_or_controlled: Truth = Truth.UNKNOWN
    indirect_control: Truth = Truth.UNKNOWN
    accounts_subject_to_cag_appointed_audit: Truth = Truth.UNKNOWN
    ownership_control_description: Fact[str] = field(default_factory=Fact)
    cag_failed_to_appoint: Truth = Truth.UNKNOWN
    cag_failure_reference_date: date | None = None
    evidence_document_ids: list[str] = field(default_factory=list)


@dataclass
class Resolution:
    """Role-specific record; different resolution dates are never auto-equated."""

    state: DataState = DataState.MISSING
    number: str | None = None
    kind: ResolutionKind = ResolutionKind.UNKNOWN
    authority: Authority = Authority.UNKNOWN
    date: dt.date | None = None
    meeting_id: str | None = None
    evidence_document_ids: list[str] = field(default_factory=list)


@dataclass
class MeetingFacts:
    agm_status: AGMStatus = AGMStatus.UNKNOWN
    agm_date: date | None = None
    agm_ordinal: int | None = None
    appointment_at_agm: Truth = Truth.UNKNOWN
    general_meeting_date: date | None = None
    adjourned_agm_date: date | None = None
    disputed_or_order_directed: Truth = Truth.UNKNOWN
    opc_member_resolution: Resolution = field(default_factory=Resolution)
    opc_member_communication_date: date | None = None
    opc_minutes_entry_date: date | None = None
    opc_member_signed_date: date | None = None
    opc_sole_director_resolution: Resolution = field(default_factory=Resolution)


@dataclass
class AuditorPerson:
    person_id: str | None = None
    name: str | None = None
    membership_number: str | None = None
    pan: str | None = None
    contact: Contact = field(default_factory=Contact)
    chartered_accountant: Truth = Truth.UNKNOWN
    partner_authorised_to_sign: Truth = Truth.UNKNOWN


@dataclass
class AuditorFirm:
    name: str | None = None
    frn: str | None = None
    kind: FirmKind = FirmKind.UNKNOWN
    pan: str | None = None
    contact: Contact = field(default_factory=Contact)
    majority_practising_india_partners_qualified: Truth = Truth.UNKNOWN


@dataclass
class AuditorIdentity:
    auditor_id: str | None = None
    category: AuditorType = AuditorType.UNKNOWN
    person: AuditorPerson = field(default_factory=AuditorPerson)
    firm: AuditorFirm = field(default_factory=AuditorFirm)


@dataclass
class ConsentFacts:
    received: Truth = Truth.UNKNOWN
    written: Truth = Truth.UNKNOWN
    issued_on: date | None = None
    received_on: date | None = None
    appointment_event_id: str | None = None
    evidence_document_ids: list[str] = field(default_factory=list)


@dataclass
class EligibilityFacts:
    certificate_received: Truth = Truth.UNKNOWN
    issued_on: date | None = None
    received_on: date | None = None
    section_141_declared: Truth = Truth.UNKNOWN
    eligible_under_act_and_ca_act: Truth = Truth.UNKNOWN
    term_compliant_declared: Truth = Truth.UNKNOWN
    appointment_limits_compliant_declared: Truth = Truth.UNKNOWN
    proceedings_disclosure_true_declared: Truth = Truth.UNKNOWN
    pending_professional_proceedings: Schedule[str] = field(default_factory=Schedule)
    known_disqualifications: Schedule[str] = field(default_factory=Schedule)
    external_qualification_verified: Truth = Truth.UNKNOWN
    evidence_document_ids: list[str] = field(default_factory=list)


@dataclass
class IntimationFacts:
    sent: Truth = Truth.UNKNOWN
    issued_on: date | None = None
    sent_on: date | None = None
    appointment_event_id: str | None = None
    recipient_auditor_id: str | None = None
    evidence_document_ids: list[str] = field(default_factory=list)


@dataclass
class OfficeTenure:
    start_date: date | None = None
    start_at_meeting_conclusion: Truth = Truth.UNKNOWN
    start_meeting_id: str | None = None
    end_condition: EndCondition = EndCondition.UNKNOWN
    end_agm_ordinal: int | None = None
    end_meeting_id: str | None = None
    declared_end_date: date | None = None
    legal_basis_declared: str | None = None
    order_id: str | None = None
    text: Fact[str] = field(default_factory=Fact)


@dataclass
class PriorTenure:
    auditor_id: str | None = None
    firm_frn: str | None = None
    membership_number: str | None = None
    account_period: Period = field(default_factory=Period)
    office_period: Period = field(default_factory=Period)
    network_or_partner_description: Fact[str] = field(default_factory=Fact)
    evidence_document_ids: list[str] = field(default_factory=list)


@dataclass
class AuditorAppointment:
    """Each joint auditor retains its own identity, tenure and evidence roles."""

    auditor: AuditorIdentity = field(default_factory=AuditorIdentity)
    office: OfficeTenure = field(default_factory=OfficeTenure)
    account_periods: Schedule[Period] = field(default_factory=Schedule)
    number_of_financial_years: Fact[int] = field(default_factory=Fact)
    within_twenty_company_limit_declared: Truth = Truth.UNKNOWN
    previously_audited_company: Truth = Truth.UNKNOWN
    prior_tenures: Schedule[PriorTenure] = field(default_factory=Schedule)
    consent: ConsentFacts = field(default_factory=ConsentFacts)
    eligibility: EligibilityFacts = field(default_factory=EligibilityFacts)
    intimation: IntimationFacts = field(default_factory=IntimationFacts)


@dataclass
class FilingEvidence:
    form_name: str | None = None
    srn: str | None = None
    filed_on: date | None = None
    accepted: Truth = Truth.UNKNOWN
    evidence_document_ids: list[str] = field(default_factory=list)


@dataclass
class OrderFacts:
    order_id: str | None = None
    authority: Authority = Authority.UNKNOWN
    dated: date | None = None
    received_on: date | None = None
    effective_on: date | None = None
    provision: str | None = None
    terms: Fact[str] = field(default_factory=Fact)
    inc28: FilingEvidence = field(default_factory=FilingEvidence)
    evidence_document_ids: list[str] = field(default_factory=list)


@dataclass
class PreviousAuditorTransition:
    previous_auditor: AuditorIdentity = field(default_factory=AuditorIdentity)
    successor_auditor_ids: list[str] = field(default_factory=list)
    cessation_date: date | None = None
    vacancy_date: date | None = None
    cause: VacancyCause = VacancyCause.UNKNOWN
    reason: Fact[str] = field(default_factory=Fact)
    resignation_letter_date: date | None = None
    resignation_received_date: date | None = None
    resignation_effective_date: date | None = None
    removal_date: date | None = None
    unwilling_to_be_reappointed: Truth = Truth.UNKNOWN
    board_recommendation: Resolution = field(default_factory=Resolution)
    member_approval: Resolution = field(default_factory=Resolution)
    removal_special_resolution: Resolution = field(default_factory=Resolution)
    hearing_opportunity_given: Truth = Truth.UNKNOWN
    special_notice_required_declared: Truth = Truth.UNKNOWN
    special_notice_received_date: date | None = None
    notice_sent_to_auditor_date: date | None = None
    representation_received: Truth = Truth.UNKNOWN
    representation_circulated: Truth = Truth.UNKNOWN
    approval_order_ids: list[str] = field(default_factory=list)
    previous_adt1: FilingEvidence = field(default_factory=FilingEvidence)
    resignation_adt3: FilingEvidence = field(default_factory=FilingEvidence)
    removal_adt2: FilingEvidence = field(default_factory=FilingEvidence)
    evidence_document_ids: list[str] = field(default_factory=list)


@dataclass
class AuditCommitteeFacts:
    required: Truth = Truth.UNKNOWN
    constituted: Truth = Truth.UNKNOWN
    recommendation_considered: Truth = Truth.UNKNOWN
    recommended_on: date | None = None
    board_disagreed: Truth = Truth.UNKNOWN
    disagreement_reasons: Fact[str] = field(default_factory=Fact)
    evidence_document_ids: list[str] = field(default_factory=list)


@dataclass
class AppointmentEvent:
    event_id: str | None = None
    appointment_type: AppointmentType = AppointmentType.UNKNOWN
    appointing_authority: Authority = Authority.UNKNOWN
    decision_date: date | None = None
    appointment_provision_declared: str | None = None
    other_appointment_description: Fact[str] = field(default_factory=Fact)
    board_failed_to_appoint: Truth = Truth.UNKNOWN
    members_informed_of_board_failure_on: date | None = None
    board_recommendation: Resolution = field(default_factory=Resolution)
    board_appointment_resolution: Resolution = field(default_factory=Resolution)
    member_resolution: Resolution = field(default_factory=Resolution)
    agm_resolution: Resolution = field(default_factory=Resolution)
    meetings: MeetingFacts = field(default_factory=MeetingFacts)
    joint_auditors: Truth = Truth.UNKNOWN
    number_of_auditors: Fact[int] = field(default_factory=Fact)
    auditors: Schedule[AuditorAppointment] = field(default_factory=Schedule)
    previous_auditors: Schedule[PreviousAuditorTransition] = field(default_factory=Schedule)
    audit_committee: AuditCommitteeFacts = field(default_factory=AuditCommitteeFacts)
    orders: Schedule[OrderFacts] = field(default_factory=Schedule)


@dataclass
class SignatoryFacts:
    name: str | None = None
    designation: str | None = None
    din: str | None = None
    pan: str | None = None
    membership_number: str | None = None
    authority_established: Truth = Truth.UNKNOWN
    authorisation_resolution: Resolution = field(default_factory=Resolution)


@dataclass
class ADT1Declarations:
    company: CompanyIdentity = field(default_factory=CompanyIdentity)
    classification: ClassificationFacts = field(default_factory=ClassificationFacts)
    government: GovernmentFacts = field(default_factory=GovernmentFacts)
    financial_year: Period = field(default_factory=Period)
    event: AppointmentEvent = field(default_factory=AppointmentEvent)
    signatory: SignatoryFacts = field(default_factory=SignatoryFacts)
    historical_filings: Schedule[FilingEvidence] = field(default_factory=Schedule)


@dataclass
class EvidenceObservation:
    document_id: str
    field_path: str
    extracted: ExtractedField
    event_id: str | None = None
    auditor_id: str | None = None


@dataclass
class ADT1Evidence:
    """Independent observations; duplicates/conflicts remain separate records."""

    observations: list[EvidenceObservation] = field(default_factory=list)
    completeness: Completeness = Completeness.UNKNOWN


@dataclass(frozen=True)
class LegalReviewGate:
    gate_id: LegalGateID
    relevance: Truth = Truth.UNKNOWN
    status: Literal["NEEDS_LEGAL_REVIEW"] = field(default="NEEDS_LEGAL_REVIEW", init=False)
    future_outcome_if_material: Literal["REVIEW"] = field(default="REVIEW", init=False)


@dataclass
class LegalProvenance:
    assessment_date: date = date(2026, 9, 7)
    source_manifest: str = "domains/mca/legal/adt1/source_manifest.json"
    clearance: Literal["PARTIAL"] = field(default="PARTIAL", init=False)
    gates: list[LegalReviewGate] = field(default_factory=lambda: [LegalReviewGate(g) for g in LegalGateID])


@dataclass
class FormVersion:
    identifier: str | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    source_ids: list[str] = field(default_factory=list)
    live_kit_verified: Truth = Truth.UNKNOWN


@dataclass
class ApplicabilityPlaceholder:
    status: ApplicabilityStatus = ApplicabilityStatus.UNRESOLVED
    triggering_event_id: str | None = None
    event_type: AppointmentType = AppointmentType.UNKNOWN
    appointing_authority: Authority = Authority.UNKNOWN
    appointment_provision: str | None = None
    filing_obligation_basis: str | None = None
    legal_regime_date: date | None = None
    form_version: str | None = None
    implementation_scope: ImplementationScope = ImplementationScope.UNRESOLVED
    facts_used: list[str] = field(default_factory=list)
    evidence_refs: list[str] = field(default_factory=list)
    unresolved_facts: list[str] = field(default_factory=list)
    source_ids: list[str] = field(default_factory=list)
    legal_review_gate_ids: list[LegalGateID] = field(default_factory=list)
    decision_reason: str | None = None
    implementation_status: Literal["NOT_IMPLEMENTED"] = field(default="NOT_IMPLEMENTED", init=False)


@dataclass
class DeadlinePlaceholder:
    anchor_event_id: str | None = None
    anchor_date: date | None = None
    anchor_basis: str | None = None
    statutory_period_days: int | None = None
    statutory_due_date: date | None = None
    effective_due_date: date | None = None
    evaluation_date: date | None = None
    days_remaining: int | None = None
    days_late: int | None = None
    late_flag: Truth = Truth.UNKNOWN
    filing_still_possible: FilingPossibility = FilingPossibility.UNKNOWN
    readiness_policy_effect: str | None = None
    relief_source_ids: list[str] = field(default_factory=list)
    source_ids: list[str] = field(default_factory=list)
    legal_review_gate_ids: list[LegalGateID] = field(default_factory=list)
    implementation_status: Literal["NOT_IMPLEMENTED"] = field(default="NOT_IMPLEMENTED", init=False)


@dataclass
class ADT1Context:
    evaluation_date: date | None = None
    requested_filing_date: date | None = None
    legal_regime_date: date | None = None
    form_version: FormVersion = field(default_factory=FormVersion)
    declared: ADT1Declarations = field(default_factory=ADT1Declarations)
    evidence: ADT1Evidence = field(default_factory=ADT1Evidence)
    documents: list[DocumentRecord] = field(default_factory=list)
    applicability: ApplicabilityPlaceholder = field(default_factory=ApplicabilityPlaceholder)
    deadline: DeadlinePlaceholder = field(default_factory=DeadlinePlaceholder)
    legal: LegalProvenance = field(default_factory=LegalProvenance)
