"""Meeting-event storage contracts; no legal calculations or validation.

Annotations describe Python inputs, as in the existing compliance foundations.
Dataclasses do not coerce JSON strings or enforce types at runtime. Fact(None)
means unknown unless its state explicitly says MISSING or NOT_APPLICABLE. Empty
schedules do not establish completeness. Declarations never populate assessments
or independent observations, even when called valid in a synthetic fixture.
"""
import datetime as dt
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from typing import Generic, Literal, TypeVar

from core.models import Finding


class Truth(str, Enum):
    YES = 'YES'
    NO = 'NO'
    UNKNOWN = 'UNKNOWN'
    NOT_APPLICABLE = 'NOT_APPLICABLE'


class DataState(str, Enum):
    PROVIDED = 'PROVIDED'
    UNKNOWN = 'UNKNOWN'
    MISSING = 'MISSING'
    NOT_APPLICABLE = 'NOT_APPLICABLE'


class Completeness(str, Enum):
    COMPLETE = 'COMPLETE'
    INCOMPLETE = 'INCOMPLETE'
    UNKNOWN = 'UNKNOWN'
    NOT_APPLICABLE = 'NOT_APPLICABLE'


class CompanyClass(str, Enum):
    PRIVATE = 'PRIVATE'
    PUBLIC = 'PUBLIC'
    OPC = 'OPC'
    OTHER = 'OTHER'
    UNKNOWN = 'UNKNOWN'


class ApplicabilityStatus(str, Enum):
    REQUIRED = 'REQUIRED'
    NOT_REQUIRED = 'NOT_REQUIRED'
    UNRESOLVED = 'UNRESOLVED'


class MeetingKind(str, Enum):
    FIRST_AGM = 'FIRST_AGM'
    SUBSEQUENT_AGM = 'SUBSEQUENT_AGM'
    OPC_MEMBER_ACTION = 'OPC_MEMBER_ACTION'
    TRIBUNAL_DIRECTED = 'TRIBUNAL_DIRECTED'
    UNKNOWN = 'UNKNOWN'


class MeetingState(str, Enum):
    PLANNED = 'PLANNED'
    HELD = 'HELD'
    ADJOURNED = 'ADJOURNED'
    NOT_HELD = 'NOT_HELD'
    NOT_REQUIRED = 'NOT_REQUIRED'
    UNKNOWN = 'UNKNOWN'


class MeetingMode(str, Enum):
    PHYSICAL = 'PHYSICAL'
    VC_OAVM = 'VC_OAVM'
    HYBRID = 'HYBRID'
    UNKNOWN = 'UNKNOWN'


class DispatchMode(str, Enum):
    HAND = 'HAND'
    POST = 'POST'
    COURIER = 'COURIER'
    ELECTRONIC = 'ELECTRONIC'
    MIXED = 'MIXED'
    UNKNOWN = 'UNKNOWN'


class RecipientCategory(str, Enum):
    MEMBER = 'MEMBER'
    DECEASED_MEMBER_REPRESENTATIVE = 'DECEASED_MEMBER_REPRESENTATIVE'
    INSOLVENT_MEMBER_ASSIGNEE = 'INSOLVENT_MEMBER_ASSIGNEE'
    DIRECTOR = 'DIRECTOR'
    AUDITOR = 'AUDITOR'
    SECRETARIAL_AUDITOR = 'SECRETARIAL_AUDITOR'
    OTHER = 'OTHER'
    UNKNOWN = 'UNKNOWN'


class BusinessKind(str, Enum):
    ORDINARY = 'ORDINARY'
    SPECIAL = 'SPECIAL'
    UNKNOWN = 'UNKNOWN'


class OrdinaryBusiness(str, Enum):
    FINANCIAL_STATEMENTS_AND_REPORTS = 'FINANCIAL_STATEMENTS_AND_REPORTS'
    DIVIDEND = 'DIVIDEND'
    REPLACING_RETIRING_DIRECTOR = 'REPLACING_RETIRING_DIRECTOR'
    AUDITOR_APPOINTMENT_REMUNERATION = 'AUDITOR_APPOINTMENT_REMUNERATION'
    NOT_APPLICABLE = 'NOT_APPLICABLE'
    UNKNOWN = 'UNKNOWN'


class ResolutionKind(str, Enum):
    ORDINARY = 'ORDINARY'
    SPECIAL = 'SPECIAL'
    UNKNOWN = 'UNKNOWN'


class VotingMode(str, Enum):
    SHOW_OF_HANDS = 'SHOW_OF_HANDS'
    POLL = 'POLL'
    ELECTRONIC = 'ELECTRONIC'
    MIXED = 'MIXED'
    UNKNOWN = 'UNKNOWN'


class ResolutionResult(str, Enum):
    PASSED = 'PASSED'
    NOT_PASSED = 'NOT_PASSED'
    DEFERRED = 'DEFERRED'
    UNKNOWN = 'UNKNOWN'


class PresenceRole(str, Enum):
    DIRECTOR = 'DIRECTOR'
    AUDITOR = 'AUDITOR'
    AUDITOR_REPRESENTATIVE = 'AUDITOR_REPRESENTATIVE'
    SECRETARIAL_AUDITOR = 'SECRETARIAL_AUDITOR'
    KMP = 'KMP'
    AUDIT_COMMITTEE_CHAIR = 'AUDIT_COMMITTEE_CHAIR'
    NOMINATION_REMUNERATION_COMMITTEE_CHAIR = 'NOMINATION_REMUNERATION_COMMITTEE_CHAIR'
    STAKEHOLDERS_COMMITTEE_CHAIR = 'STAKEHOLDERS_COMMITTEE_CHAIR'
    UNKNOWN = 'UNKNOWN'


class RepresentativeKind(str, Enum):
    CORPORATE = 'CORPORATE'
    PRESIDENT_GOVERNOR = 'PRESIDENT_GOVERNOR'
    OTHER = 'OTHER'
    UNKNOWN = 'UNKNOWN'


class DocumentType(str, Enum):
    AGM_NOTICE = 'AGM_NOTICE'
    NOTICE_DISPATCH_PROOF = 'NOTICE_DISPATCH_PROOF'
    SHORTER_NOTICE_CONSENT = 'SHORTER_NOTICE_CONSENT'
    AGM_MINUTES = 'AGM_MINUTES'
    ATTENDANCE_REGISTER = 'ATTENDANCE_REGISTER'
    PROXY_EVIDENCE = 'PROXY_EVIDENCE'
    BOARD_NOTICE_APPROVAL = 'BOARD_NOTICE_APPROVAL'
    EXTENSION_ORDER = 'EXTENSION_ORDER'
    VOTING_SCRUTINIZER_REPORT = 'VOTING_SCRUTINIZER_REPORT'
    UNKNOWN = 'UNKNOWN'


class LegalGateID(str, Enum):
    SPECIAL_CLASSES = 'AGM-LR-01'
    VIRTUAL_HYBRID = 'AGM-LR-02'
    HISTORICAL_RELIEF = 'AGM-LR-03'
    ADJOURNMENT = 'AGM-LR-04'
    SPECIAL_VENUE = 'AGM-LR-05'
    SS2 = 'AGM-LR-06'
    TIME_COMPUTATION = 'AGM-LR-07'
    CURRENT_LAW = 'AGM-LR-08'
    PRIVATE_ARTICLES = 'AGM-LR-09'
    DISPUTED_FACTS = 'AGM-LR-10'


@dataclass(frozen=True)
class EvidenceRef:
    document_id: str
    event_id: str
    page_number: int | None = None
    locator: str | None = None


T = TypeVar('T')


@dataclass
class Fact(Generic[T]):
    state: DataState = DataState.UNKNOWN
    value: T | None = None
    evidence_refs: list[EvidenceRef] = field(default_factory=list)


@dataclass
class Schedule(Generic[T]):
    rows: list[T] = field(default_factory=list)
    state: DataState = DataState.UNKNOWN
    completeness: Completeness = Completeness.UNKNOWN
    declared_count: int | None = None


@dataclass
class OrderFacts:
    reference: Fact[str] = field(default_factory=Fact)
    authority: Fact[str] = field(default_factory=Fact)
    issued_date: Fact[dt.date] = field(default_factory=Fact)
    period_start: Fact[dt.date] = field(default_factory=Fact)
    period_end: Fact[dt.date] = field(default_factory=Fact)
    period_months: Fact[int] = field(default_factory=Fact)
    scope: Fact[str] = field(default_factory=Fact)
    company_cin: Fact[str] = field(default_factory=Fact)
    financial_year_end: Fact[dt.date] = field(default_factory=Fact)
    evidence_refs: list[EvidenceRef] = field(default_factory=list)


@dataclass
class CompanyFacts:
    cin: Fact[str] = field(default_factory=Fact)
    name: Fact[str] = field(default_factory=Fact)
    company_class: CompanyClass = CompanyClass.UNKNOWN
    company_type: Fact[str] = field(default_factory=Fact)
    incorporated_in_india: Truth = Truth.UNKNOWN
    opc: Truth = Truth.UNKNOWN
    private: Truth = Truth.UNKNOWN
    public: Truth = Truth.UNKNOWN
    deemed_public: Truth = Truth.UNKNOWN
    listed: Truth = Truth.UNKNOWN
    equity_listed: Truth = Truth.UNKNOWN
    has_share_capital: Truth = Truth.UNKNOWN
    incorporation_date: Fact[dt.date] = field(default_factory=Fact)
    member_count: Fact[int] = field(default_factory=Fact)
    member_count_as_of: Fact[dt.date] = field(default_factory=Fact)
    government_company: Truth = Truth.UNKNOWN
    government_ownership_percent: Fact[Decimal] = field(default_factory=Fact)
    section8: Truth = Truth.UNKNOWN
    producer_company: Truth = Truth.UNKNOWN
    nidhi: Truth = Truth.UNKNOWN
    ifsc: Truth = Truth.UNKNOWN
    special_act: Truth = Truth.UNKNOWN
    other_special_regime: Fact[str] = field(default_factory=Fact)
    s92_filing_default: Truth = Truth.UNKNOWN
    s137_filing_default: Truth = Truth.UNKNOWN
    default_history: Fact[str] = field(default_factory=Fact)
    articles_modify_meeting_rules: Truth = Truth.UNKNOWN
    articles_reference: Fact[str] = field(default_factory=Fact)
    articles_quorum: Fact[int] = field(default_factory=Fact)
    exemption_claimed: Truth = Truth.UNKNOWN
    exemption_order: OrderFacts = field(default_factory=OrderFacts)


@dataclass
class FinancialYear:
    start: Fact[dt.date] = field(default_factory=Fact)
    end: Fact[dt.date] = field(default_factory=Fact)
    first_financial_year: Truth = Truth.UNKNOWN
    nonstandard_approved: Truth = Truth.UNKNOWN
    approval: OrderFacts = field(default_factory=OrderFacts)


@dataclass
class ExtensionFacts:
    applied: Truth = Truth.UNKNOWN
    application_date: Fact[dt.date] = field(default_factory=Fact)
    application_reference: Fact[str] = field(default_factory=Fact)
    granted: Truth = Truth.UNKNOWN
    order: OrderFacts = field(default_factory=OrderFacts)
    declared_extended_due_date: Fact[dt.date] = field(default_factory=Fact)


@dataclass
class AGMRequirement:
    declared_status: ApplicabilityStatus = ApplicabilityStatus.UNRESOLVED
    first_agm: Truth = Truth.UNKNOWN
    prior_agm_date: Fact[dt.date] = field(default_factory=Fact)
    prior_event_id: Fact[str] = field(default_factory=Fact)
    declared_statutory_due_date: Fact[dt.date] = field(default_factory=Fact)
    extension: ExtensionFacts = field(default_factory=ExtensionFacts)
    historical_relief_claimed: Truth = Truth.UNKNOWN
    historical_relief_reference: Fact[str] = field(default_factory=Fact)


@dataclass
class Venue:
    address: Fact[str] = field(default_factory=Fact)
    city_town_village: Fact[str] = field(default_factory=Fact)
    country: Fact[str] = field(default_factory=Fact)
    registered_office_address: Fact[str] = field(default_factory=Fact)
    registered_office_city_town_village: Fact[str] = field(default_factory=Fact)
    at_registered_office: Truth = Truth.UNKNOWN
    same_city_town_village: Truth = Truth.UNKNOWN
    all_members_advance_consent: Truth = Truth.UNKNOWN
    consent_date: Fact[dt.date] = field(default_factory=Fact)
    consent_evidence: list[EvidenceRef] = field(default_factory=list)
    special_order: OrderFacts = field(default_factory=OrderFacts)


@dataclass
class MeetingEvent:
    event_id: str = ''
    parent_event_id: Fact[str] = field(default_factory=Fact)
    kind: MeetingKind = MeetingKind.UNKNOWN
    state: MeetingState = MeetingState.UNKNOWN
    mode: MeetingMode = MeetingMode.UNKNOWN
    scheduled_date: Fact[dt.date] = field(default_factory=Fact)
    actual_date: Fact[dt.date] = field(default_factory=Fact)
    conclusion_date: Fact[dt.date] = field(default_factory=Fact)
    start_time: Fact[dt.time] = field(default_factory=Fact)
    end_time: Fact[dt.time] = field(default_factory=Fact)
    timezone: Fact[str] = field(default_factory=Fact)
    national_holiday: Truth = Truth.UNKNOWN
    venue: Venue = field(default_factory=Venue)
    adjourned: Truth = Truth.UNKNOWN
    original_meeting_date: Fact[dt.date] = field(default_factory=Fact)
    adjourned_date: Fact[dt.date] = field(default_factory=Fact)
    adjournment_reason: Fact[str] = field(default_factory=Fact)
    adjournment_notice_date: Fact[dt.date] = field(default_factory=Fact)
    deemed_exceptional_date: Fact[dt.date] = field(default_factory=Fact)
    tribunal_order: OrderFacts = field(default_factory=OrderFacts)


@dataclass
class NoticeRecipient:
    category: RecipientCategory = RecipientCategory.UNKNOWN
    expected_count: Fact[int] = field(default_factory=Fact)
    dispatched_count: Fact[int] = field(default_factory=Fact)
    received_count: Fact[int] = field(default_factory=Fact)
    evidence_refs: list[EvidenceRef] = field(default_factory=list)


@dataclass
class ShorterNoticeConsent:
    sought: Truth = Truth.UNKNOWN
    eligible_members: Fact[int] = field(default_factory=Fact)
    consenting_members: Fact[int] = field(default_factory=Fact)
    declared_percent: Fact[Decimal] = field(default_factory=Fact)
    consent_date: Fact[dt.date] = field(default_factory=Fact)
    written_or_electronic: Truth = Truth.UNKNOWN
    resolution_ids: list[str] = field(default_factory=list)
    evidence_refs: list[EvidenceRef] = field(default_factory=list)


@dataclass
class Notice:
    notice_date: Fact[dt.date] = field(default_factory=Fact)
    dispatch_date: Fact[dt.date] = field(default_factory=Fact)
    service_date: Fact[dt.date] = field(default_factory=Fact)
    declared_clear_days: Fact[int] = field(default_factory=Fact)
    mode: DispatchMode = DispatchMode.UNKNOWN
    shorter_notice: Truth = Truth.UNKNOWN
    consent: ShorterNoticeConsent = field(default_factory=ShorterNoticeConsent)
    recipients: Schedule[NoticeRecipient] = field(default_factory=Schedule)
    accidental_omission: Truth = Truth.UNKNOWN
    non_receipt: Truth = Truth.UNKNOWN
    board_approved: Truth = Truth.UNKNOWN
    evidence_refs: list[EvidenceRef] = field(default_factory=list)


@dataclass
class ExplanatoryStatement:
    annexed: Truth = Truth.UNKNOWN
    material_facts_disclosed: Truth = Truth.UNKNOWN
    director_manager_kmp_interests: Truth = Truth.UNKNOWN
    relative_interests: Truth = Truth.UNKNOWN
    other_company_interest_percent: Fact[Decimal] = field(default_factory=Fact)
    inspection_particulars: Fact[str] = field(default_factory=Fact)
    evidence_refs: list[EvidenceRef] = field(default_factory=list)


@dataclass
class BusinessItem:
    item_id: str = ''
    title: Fact[str] = field(default_factory=Fact)
    kind: BusinessKind = BusinessKind.UNKNOWN
    ordinary_category: OrdinaryBusiness = OrdinaryBusiness.UNKNOWN
    explanatory_statement: ExplanatoryStatement = field(default_factory=ExplanatoryStatement)
    resolution_ids: list[str] = field(default_factory=list)


@dataclass
class Resolution:
    resolution_id: str = ''
    event_id: str = ''
    kind: ResolutionKind = ResolutionKind.UNKNOWN
    proposed_text: Fact[str] = field(default_factory=Fact)
    special_intention_in_notice: Truth = Truth.UNKNOWN
    special_notice_required: Truth = Truth.UNKNOWN
    special_notice_received_date: Fact[dt.date] = field(default_factory=Fact)
    special_notice_dispatched_date: Fact[dt.date] = field(default_factory=Fact)
    voting_mode: VotingMode = VotingMode.UNKNOWN
    votes_for: Fact[int] = field(default_factory=Fact)
    votes_against: Fact[int] = field(default_factory=Fact)
    abstentions: Fact[int] = field(default_factory=Fact)
    invalid_votes: Fact[int] = field(default_factory=Fact)
    result: ResolutionResult = ResolutionResult.UNKNOWN
    passed_date: Fact[dt.date] = field(default_factory=Fact)
    evidence_refs: list[EvidenceRef] = field(default_factory=list)


@dataclass
class Representative:
    person_id: str = ''
    represented_member_id: str = ''
    kind: RepresentativeKind = RepresentativeKind.UNKNOWN
    authority_evidenced: Truth = Truth.UNKNOWN
    personally_present: Truth = Truth.UNKNOWN
    evidence_refs: list[EvidenceRef] = field(default_factory=list)


@dataclass
class Proxy:
    person_id: str = ''
    member_ids: list[str] = field(default_factory=list)
    voting_capital_percent: Fact[Decimal] = field(default_factory=Fact)
    deposited_at: Fact[dt.datetime] = field(default_factory=Fact)
    signed: Truth = Truth.UNKNOWN
    evidence_refs: list[EvidenceRef] = field(default_factory=list)


@dataclass
class Attendance:
    members_personally_present: Fact[int] = field(default_factory=Fact)
    personally_present_member_ids: Schedule[str] = field(default_factory=Schedule)
    proxy_count: Fact[int] = field(default_factory=Fact)
    proxies: Schedule[Proxy] = field(default_factory=Schedule)
    corporate_representative_count: Fact[int] = field(default_factory=Fact)
    representatives: Schedule[Representative] = field(default_factory=Schedule)
    declared_quorum_threshold: Fact[int] = field(default_factory=Fact)
    declared_quorum_achieved: Truth = Truth.UNKNOWN
    checked_at: Fact[dt.time] = field(default_factory=Fact)
    quorum_present_after_half_hour: Truth = Truth.UNKNOWN
    chairman_id: Fact[str] = field(default_factory=Fact)
    chairman_selection: Fact[str] = field(default_factory=Fact)
    evidence_refs: list[EvidenceRef] = field(default_factory=list)


@dataclass
class GovernancePresence:
    person_id: str = ''
    role: PresenceRole = PresenceRole.UNKNOWN
    present: Truth = Truth.UNKNOWN
    exempted: Truth = Truth.UNKNOWN
    representative_qualified: Truth = Truth.UNKNOWN
    evidence_refs: list[EvidenceRef] = field(default_factory=list)


@dataclass
class Voting:
    mode: VotingMode = VotingMode.UNKNOWN
    e_voting_required_declared: Truth = Truth.UNKNOWN
    e_voting_provided: Truth = Truth.UNKNOWN
    remote_open: Fact[dt.datetime] = field(default_factory=Fact)
    remote_close: Fact[dt.datetime] = field(default_factory=Fact)
    cutoff_date: Fact[dt.date] = field(default_factory=Fact)
    poll_demanded: Truth = Truth.UNKNOWN
    show_of_hands: Truth = Truth.UNKNOWN
    scrutinizer_id: Fact[str] = field(default_factory=Fact)
    resolutions: Schedule[Resolution] = field(default_factory=Schedule)
    evidence_refs: list[EvidenceRef] = field(default_factory=list)


@dataclass
class Minutes:
    prepared: Truth = Truth.UNKNOWN
    minutes_date: Fact[dt.date] = field(default_factory=Fact)
    entered_date: Fact[dt.date] = field(default_factory=Fact)
    signed_date: Fact[dt.date] = field(default_factory=Fact)
    signatory_id: Fact[str] = field(default_factory=Fact)
    signatory_role: Fact[str] = field(default_factory=Fact)
    signatory_authorisation: Fact[str] = field(default_factory=Fact)
    minutes_book_reference: Fact[str] = field(default_factory=Fact)
    consecutively_numbered: Truth = Truth.UNKNOWN
    pages_initialled_signed: Truth = Truth.UNKNOWN
    preserved_permanently: Truth = Truth.UNKNOWN
    custody: Fact[str] = field(default_factory=Fact)
    storage_place: Fact[str] = field(default_factory=Fact)
    evidence_refs: list[EvidenceRef] = field(default_factory=list)


@dataclass
class DeclaredMeeting:
    event: MeetingEvent = field(default_factory=MeetingEvent)
    notice: Notice = field(default_factory=Notice)
    business: Schedule[BusinessItem] = field(default_factory=Schedule)
    attendance: Attendance = field(default_factory=Attendance)
    governance_presence: Schedule[GovernancePresence] = field(default_factory=Schedule)
    voting: Voting = field(default_factory=Voting)
    minutes: Minutes = field(default_factory=Minutes)


@dataclass
class DeclaredFacts:
    company: CompanyFacts = field(default_factory=CompanyFacts)
    financial_year: FinancialYear = field(default_factory=FinancialYear)
    requirement: AGMRequirement = field(default_factory=AGMRequirement)
    meeting: DeclaredMeeting = field(default_factory=DeclaredMeeting)
    related_meetings: Schedule[DeclaredMeeting] = field(default_factory=Schedule)


@dataclass
class EvidenceDocument:
    document_id: str = ''
    event_ids: list[str] = field(default_factory=list)
    document_type: DocumentType = DocumentType.UNKNOWN
    file_path: Fact[str] = field(default_factory=Fact)
    sha256: Fact[str] = field(default_factory=Fact)
    supplied: Truth = Truth.UNKNOWN
    # A supplied file or declared role is not a successful intake result.
    identified: Truth = Truth.UNKNOWN


@dataclass
class EvidenceObservation(Generic[T]):
    field_path: str = ''
    value: Fact[T] = field(default_factory=Fact)
    reference: EvidenceRef | None = None
    raw_text: str | None = None
    extraction_method: str | None = None
    candidate_values: list[T] = field(default_factory=list)
    confidence: float = 0.0


EvidenceValue = str | int | Decimal | dt.date | dt.time | dt.datetime | Truth


@dataclass
class IndependentEvidence:
    observations: list[EvidenceObservation[EvidenceValue]] = field(default_factory=list)
    completeness: Completeness = Completeness.UNKNOWN


@dataclass
class LegalGate:
    gate_id: LegalGateID
    relevance: Truth = Truth.UNKNOWN
    status: Literal['NEEDS_LEGAL_REVIEW'] = 'NEEDS_LEGAL_REVIEW'
    future_outcome_if_material: Literal['REVIEW'] = 'REVIEW'


@dataclass
class ApplicabilityAssessment:
    status: ApplicabilityStatus = ApplicabilityStatus.UNRESOLVED
    implementation_status: Literal['NOT_IMPLEMENTED', 'IMPLEMENTED'] = 'NOT_IMPLEMENTED'
    event_id: str | None = None
    source_ids: list[str] = field(default_factory=list)
    review_gate_ids: list[LegalGateID] = field(default_factory=list)
    reason: str = ''
    input_snapshot: DeclaredFacts | None = None
    evaluation_date: dt.date | None = None
    legal_regime_date: dt.date | None = None
    review_required: bool = True
    future_outcome_if_material: Literal['REVIEW'] = 'REVIEW'


@dataclass
class DeadlineAssessment:
    status: Literal['UNRESOLVED', 'BASELINE_CALCULATED', 'REVIEW', 'NOT_APPLICABLE'] = 'UNRESOLVED'
    implementation_status: Literal['NOT_IMPLEMENTED', 'IMPLEMENTED'] = 'NOT_IMPLEMENTED'
    event_id: str | None = None
    financial_year_limit: dt.date | None = None
    gap_limit: dt.date | None = None
    annual_year_limit: dt.date | None = None
    statutory_due_date: dt.date | None = None
    extended_due_date: dt.date | None = None
    actual_meeting_date: dt.date | None = None
    notice_latest_dispatch_date: dt.date | None = None
    minutes_entry_due_date: dt.date | None = None
    minutes_signing_due_date: dt.date | None = None
    historical_breach: Truth = Truth.UNKNOWN
    meeting_still_possible: Truth = Truth.UNKNOWN
    source_ids: list[str] = field(default_factory=list)
    review_gate_ids: list[LegalGateID] = field(default_factory=list)
    reason: str = ''
    input_snapshot: DeclaredFacts | None = None
    evaluation_date: dt.date | None = None
    legal_regime_date: dt.date | None = None
    financial_year_end: dt.date | None = None
    incorporation_date: dt.date | None = None
    first_agm_due_date: dt.date | None = None
    prior_agm_date: dt.date | None = None
    effective_due_date: dt.date | None = None
    controlling_basis: list[str] = field(default_factory=list)
    extension_status: str = 'UNRESOLVED'
    extension_available: Truth = Truth.UNKNOWN
    extension_months: int | None = None
    extension_order: OrderFacts = field(default_factory=OrderFacts)
    days_remaining: int | None = None
    days_late: int | None = None
    late_flag: Truth = Truth.UNKNOWN
    fifteen_month_gap_status: str = 'UNRESOLVED'
    legal_cure_status: str = 'NOT_ASSESSED'
    review_required: bool = True
    future_outcome_if_material: Literal['REVIEW'] = 'REVIEW'


@dataclass
class AGMContext:
    context_id: str = ''
    evaluation_date: dt.date | None = None
    legal_regime_date: dt.date | None = None
    declared: DeclaredFacts = field(default_factory=DeclaredFacts)
    documents: Schedule[EvidenceDocument] = field(default_factory=Schedule)
    evidence: IndependentEvidence = field(default_factory=IndependentEvidence)
    applicability: ApplicabilityAssessment = field(default_factory=ApplicabilityAssessment)
    deadline: DeadlineAssessment = field(default_factory=DeadlineAssessment)
    legal_gates: list[LegalGate] = field(default_factory=lambda: [LegalGate(g) for g in LegalGateID])
    findings: list[Finding] = field(default_factory=list)
