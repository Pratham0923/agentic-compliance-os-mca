"""Phase 2 annual-return contracts, based on domains/mca/legal/mgt7.

These dataclasses store facts, not legal conclusions. No applicability, deadline,
extraction or validation logic runs on construction. Generic facts/schedules are
local to this module; core evidence models remain unchanged.
"""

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
    MISSING = "MISSING"
    UNKNOWN = "UNKNOWN"
    PROVIDED = "PROVIDED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class Completeness(str, Enum):
    COMPLETE = "COMPLETE"
    INCOMPLETE = "INCOMPLETE"
    UNKNOWN = "UNKNOWN"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class AnnualReturnForm(str, Enum):
    MGT7 = "MGT7"
    MGT7A = "MGT7A"
    UNRESOLVED = "UNRESOLVED"


class Scope(str, Enum):
    SUPPORTED = "SUPPORTED"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"
    UNRESOLVED = "UNRESOLVED"


class FormComparison(str, Enum):
    MATCH = "MATCH"
    MISMATCH = "MISMATCH"
    UNRESOLVED = "UNRESOLVED"


class AGMState(str, Enum):
    HELD = "HELD"
    NOT_HELD = "NOT_HELD"
    NOT_REQUIRED = "NOT_REQUIRED"
    UNKNOWN = "UNKNOWN"


class CompanyClass(str, Enum):
    PRIVATE = "PRIVATE"
    PUBLIC = "PUBLIC"
    OPC = "OPC"
    UNKNOWN = "UNKNOWN"


class ListingStatus(str, Enum):
    LISTED = "LISTED"
    UNLISTED = "UNLISTED"
    UNKNOWN = "UNKNOWN"


class FilingType(str, Enum):
    ORIGINAL = "ORIGINAL"
    REVISED = "REVISED"
    UNKNOWN = "UNKNOWN"


class ShareKind(str, Enum):
    EQUITY = "EQUITY"
    PREFERENCE = "PREFERENCE"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


class MovementKind(str, Enum):
    ALLOTMENT = "ALLOTMENT"
    TRANSFER = "TRANSFER"
    TRANSMISSION = "TRANSMISSION"
    CANCELLATION = "CANCELLATION"
    BUYBACK = "BUYBACK"
    CONVERSION = "CONVERSION"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


class PersonnelRole(str, Enum):
    DIRECTOR = "DIRECTOR"
    MANAGING_DIRECTOR = "MANAGING_DIRECTOR"
    WHOLE_TIME_DIRECTOR = "WHOLE_TIME_DIRECTOR"
    MANAGER = "MANAGER"
    CEO = "CEO"
    CFO = "CFO"
    COMPANY_SECRETARY = "COMPANY_SECRETARY"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


class PersonnelChangeKind(str, Enum):
    APPOINTMENT = "APPOINTMENT"
    CESSATION = "CESSATION"
    DESIGNATION_CHANGE = "DESIGNATION_CHANGE"
    UNKNOWN = "UNKNOWN"


class MeetingType(str, Enum):
    AGM = "AGM"
    GENERAL = "GENERAL"
    CLASS = "CLASS"
    BOARD = "BOARD"
    COMMITTEE = "COMMITTEE"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


class LegalGateID(str, Enum):
    OPC_DEADLINE = "LR-01"
    THRESHOLD_TIMING = "LR-02"
    CERTIFICATION = "LR-03"
    CURRENT_KITS = "LR-04"
    SUBSEQUENT_AMENDMENTS = "LR-05"
    FILING_RELIEF = "LR-06"
    SPECIAL_EXEMPTIONS = "LR-07"
    AUTHORITY_AND_REVISION = "LR-08"
    EXCEPTIONAL_AGM = "LR-09"
    TIME_COMPUTATION = "LR-10"
    SECTION_92_3_FRESHNESS = "LR-11"
    DESIGNATED_PERSON_AND_LISTING = "LR-12"


T = TypeVar("T")


@dataclass
class Fact(Generic[T]):
    """PROVIDED zero is distinct from MISSING, UNKNOWN and NOT_APPLICABLE.

No coercion or legal validation occurs. Contradictory supplied facts can be
retained for later findings. evidence_refs refer to independent observations.
"""

    state: DataState = DataState.MISSING
    value: T | None = None
    evidence_refs: list[str] = field(default_factory=list)
    note: str | None = None


@dataclass
class Schedule(Generic[T]):
    """An empty list establishes nil only if explicitly provided and complete."""

    rows: list[T] = field(default_factory=list)
    state: DataState = DataState.MISSING
    completeness: Completeness = Completeness.UNKNOWN
    declared_count: int | None = None
    evidence_refs: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Money:
    amount: Decimal
    currency: str = "INR"
    unit: str = "RUPEES"

    def __post_init__(self):
        # Representation guard only: no amount, sign or legal-limit validation.
        if not isinstance(self.amount, Decimal):
            raise TypeError("Money.amount must be Decimal; no float coercion")


@dataclass
class Period:
    start: date | None = None
    end: date | None = None


@dataclass(frozen=True)
class LegalReviewGate:
    gate_id: LegalGateID
    relevance: Truth = Truth.UNKNOWN
    status: Literal["NEEDS_LEGAL_REVIEW"] = field(default="NEEDS_LEGAL_REVIEW", init=False)
    future_outcome_if_material: Literal["REVIEW"] = field(default="REVIEW", init=False)
    provenance: str = "domains/mca/legal/mgt7/phase1_legal_verification.md#6-open-legal-review-register"


@dataclass
class LegalProvenance:
    assessment_date: date = date(2026, 9, 5)
    source_manifest: str = "domains/mca/legal/mgt7/source_manifest.json"
    clearance: Literal["PARTIAL"] = field(default="PARTIAL", init=False)
    gates: list[LegalReviewGate] = field(
        default_factory=lambda: [LegalReviewGate(gate) for gate in LegalGateID]
    )


@dataclass
class FormVersion:
    """Explicit selection, not an automatically selected current portal version."""

    identifier: str | None = None
    effective_from: date | None = None
    source_ids: list[str] = field(default_factory=list)
    live_kit_verified: Truth = Truth.UNKNOWN


@dataclass
class ApplicabilityPlaceholder:
    expected_form: AnnualReturnForm = AnnualReturnForm.UNRESOLVED
    scope: Scope = Scope.UNRESOLVED
    classification_date: date | None = None
    source_ids: list[str] = field(default_factory=list)
    review_gate_ids: list[LegalGateID] = field(default_factory=list)
    implementation_status: Literal["IMPLEMENTED", "NOT_IMPLEMENTED"] = field(default="NOT_IMPLEMENTED", init=False)


@dataclass
class DeadlinePlaceholder:
    """Future output storage only. No date, late flag or possibility is inferred."""

    reference_date: date | None = None
    reference_basis: str | None = None
    statutory_due_date: date | None = None
    effective_due_date: date | None = None
    evaluation_date: date | None = None
    days_remaining: int | None = None
    days_late: int | None = None
    late: Truth = Truth.UNKNOWN
    legal_filing_possibility: Literal["POSSIBLE", "NOT_POSSIBLE", "UNKNOWN"] = "UNKNOWN"
    readiness_policy_effect: str | None = None
    review_gate_ids: list[LegalGateID] = field(default_factory=list)
    source_ids: list[str] = field(default_factory=list)
    implementation_status: Literal["IMPLEMENTED", "NOT_IMPLEMENTED"] = field(default="NOT_IMPLEMENTED", init=False)


@dataclass
class Office:
    address: str | None = None
    postal_code: str | None = None
    country: str | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    photograph_document_ids: list[str] = field(default_factory=list)


@dataclass
class CompanyIdentity:
    cin: str | None = None
    name_at_fy_end: str | None = None
    name_at_filing: str | None = None
    office_at_fy_end: Office = field(default_factory=Office)
    office_at_filing: Office = field(default_factory=Office)
    pan: str | None = None
    email: str | None = None
    telephone: str | None = None
    website: str | None = None
    incorporation_date: date | None = None


@dataclass
class ClassificationFacts:
    company_class: CompanyClass = CompanyClass.UNKNOWN
    category: str | None = None
    subcategory: str | None = None
    opc: Truth = Truth.UNKNOWN
    declared_small_company: Truth = Truth.UNKNOWN
    listing_status: ListingStatus = ListingStatus.UNKNOWN
    listing_details: list[str] = field(default_factory=list)
    holding_company: Truth = Truth.UNKNOWN
    subsidiary_company: Truth = Truth.UNKNOWN
    section_8: Truth = Truth.UNKNOWN
    special_act: Truth = Truth.UNKNOWN
    special_regimes: list[str] = field(default_factory=list)
    special_regimes_completeness: Completeness = Completeness.UNKNOWN
    special_exemption_claimed: Truth = Truth.UNKNOWN
    classification_date: date | None = None
    paid_up_capital: Fact[Money] = field(default_factory=Fact)
    paid_up_capital_date: date | None = None
    turnover: Fact[Money] = field(default_factory=Fact)
    turnover_reference_period: Period = field(default_factory=Period)
    threshold_source_ids: list[str] = field(default_factory=list)


@dataclass
class FinancialYear:
    period: Period = field(default_factory=Period)
    first_financial_year: Truth = Truth.UNKNOWN
    exceptional_period: Truth = Truth.UNKNOWN
    authority_document_ids: list[str] = field(default_factory=list)


@dataclass
class ExtensionFacts:
    requested: Truth = Truth.UNKNOWN
    granted: Truth = Truth.UNKNOWN
    application_srn: str | None = None
    order_date: date | None = None
    extended_agm_due_date: date | None = None
    order_document_ids: list[str] = field(default_factory=list)
    order_scope: str | None = None


@dataclass
class AGMFacts:
    state: AGMState = AGMState.UNKNOWN
    actual_date: date | None = None
    declared_due_date: date | None = None
    due_date_basis: str | None = None
    first_agm: Truth = Truth.UNKNOWN
    previous_agm_date: date | None = None
    extension: ExtensionFacts = field(default_factory=ExtensionFacts)
    reasons_not_held: Fact[str] = field(default_factory=Fact)
    evidence_document_ids: list[str] = field(default_factory=list)
    adjourned_date: date | None = None
    disputed_or_order_directed: Truth = Truth.UNKNOWN


@dataclass
class CapitalBalance:
    as_of: date | None = None
    authorised: Fact[Money] = field(default_factory=Fact)
    issued: Fact[Money] = field(default_factory=Fact)
    subscribed: Fact[Money] = field(default_factory=Fact)
    paid_up: Fact[Money] = field(default_factory=Fact)
    issued_shares: int | None = None
    subscribed_shares: int | None = None
    paid_up_shares: int | None = None


@dataclass
class ShareClass:
    class_id: str
    kind: ShareKind = ShareKind.UNKNOWN
    label: str | None = None
    nominal_value_per_share: Fact[Money] = field(default_factory=Fact)
    opening: CapitalBalance = field(default_factory=CapitalBalance)
    closing: CapitalBalance = field(default_factory=CapitalBalance)


@dataclass
class SecurityMovement:
    movement_id: str
    class_id: str
    kind: MovementKind = MovementKind.UNKNOWN
    effective_date: date | None = None
    share_count: int | None = None
    from_holding_id: str | None = None
    to_holding_id: str | None = None
    nominal_amount: Fact[Money] = field(default_factory=Fact)
    paid_up_amount: Fact[Money] = field(default_factory=Fact)
    description: str | None = None
    # Deliberately no capital delta: transfers are not treated as allotments.


@dataclass
class CapitalDisclosures:
    has_share_capital: Truth = Truth.UNKNOWN
    opening: CapitalBalance = field(default_factory=CapitalBalance)
    closing: CapitalBalance = field(default_factory=CapitalBalance)
    classes: Schedule[ShareClass] = field(default_factory=Schedule)
    movements: Schedule[SecurityMovement] = field(default_factory=Schedule)


@dataclass
class Member:
    member_id: str
    name: str | None = None
    category: str | None = None
    joined_on: date | None = None
    ceased_on: date | None = None
    present_at_opening: Truth = Truth.UNKNOWN
    present_at_closing: Truth = Truth.UNKNOWN


@dataclass
class Holding:
    """One holding can have joint members and a distinct paid-up-per-share lot."""

    holding_id: str
    class_id: str
    member_ids: list[str] = field(default_factory=list)
    folio_or_depository_ref: str | None = None
    opening_shares: int | None = None
    closing_shares: int | None = None
    paid_up_per_share: Fact[Money] = field(default_factory=Fact)
    closing_paid_up: Fact[Money] = field(default_factory=Fact)
    declared_percentage: Fact[Decimal] = field(default_factory=Fact)
    percentage_denominator: str | None = None
    promoter: Truth = Truth.UNKNOWN


@dataclass
class Promoter:
    promoter_id: str
    name: str | None = None
    member_ids: list[str] = field(default_factory=list)
    holding_ids: list[str] = field(default_factory=list)
    classification: Truth = Truth.UNKNOWN


@dataclass
class Personnel:
    person_id: str
    name: str | None = None
    din: str | None = None
    pan: str | None = None
    roles: list[PersonnelRole] = field(default_factory=list)
    designation: str | None = None
    appointment_date: date | None = None
    cessation_date: date | None = None
    present_at_opening: Truth = Truth.UNKNOWN
    present_at_closing: Truth = Truth.UNKNOWN


@dataclass
class PersonnelChange:
    person_id: str
    kind: PersonnelChangeKind = PersonnelChangeKind.UNKNOWN
    effective_date: date | None = None
    previous_designation: str | None = None
    new_designation: str | None = None
    evidence_document_ids: list[str] = field(default_factory=list)


@dataclass
class Attendance:
    participant_id: str
    eligible: Truth = Truth.UNKNOWN
    attended: Truth = Truth.UNKNOWN
    represented_share_count: int | None = None


@dataclass
class Meeting:
    meeting_id: str
    kind: MeetingType = MeetingType.UNKNOWN
    held_on: date | None = None
    eligible_participant_ids: Schedule[str] = field(default_factory=Schedule)
    attendance: Schedule[Attendance] = field(default_factory=Schedule)
    declared_eligible_count: int | None = None
    declared_attendance_count: int | None = None
    declared_attendance_percentage: Fact[Decimal] = field(default_factory=Fact)


@dataclass
class Remuneration:
    person_id: str
    period: Period = field(default_factory=Period)
    gross_salary: Fact[Money] = field(default_factory=Fact)
    commission: Fact[Money] = field(default_factory=Fact)
    stock_options_or_sweat_equity: Fact[Money] = field(default_factory=Fact)
    other: Fact[Money] = field(default_factory=Fact)
    declared_total: Fact[Money] = field(default_factory=Fact)


@dataclass
class OrderDisclosure:
    order_id: str
    subject_ids: list[str] = field(default_factory=list)
    kind: str | None = None
    authority: str | None = None
    order_date: date | None = None
    provision: str | None = None
    description: str | None = None
    amount: Fact[Money] = field(default_factory=Fact)
    appeal_details: Fact[str] = field(default_factory=Fact)
    evidence_document_ids: list[str] = field(default_factory=list)


@dataclass
class Signatory:
    person_id: str
    name: str | None = None
    role: str | None = None
    din: str | None = None
    pan: str | None = None
    membership_number: str | None = None
    practice_number: str | None = None
    signed_on: date | None = None
    authority_established: Truth = Truth.UNKNOWN
    resolution_number: str | None = None
    resolution_date: date | None = None


@dataclass
class SigningFacts:
    company_secretary_appointed: Truth = Truth.UNKNOWN
    signatories: Schedule[Signatory] = field(default_factory=Schedule)
    certification_required: Truth = Truth.UNKNOWN
    certification_route: str | None = None
    certifiers: Schedule[Signatory] = field(default_factory=Schedule)
    certification_period: Period = field(default_factory=Period)
    certification_document_ids: list[str] = field(default_factory=list)
    authority_document_ids: list[str] = field(default_factory=list)


@dataclass
class AnnualReturnDeclarations:
    """User/draft facts only. Extraction must never overwrite these objects."""

    company: CompanyIdentity = field(default_factory=CompanyIdentity)
    classification: ClassificationFacts = field(default_factory=ClassificationFacts)
    financial_year: FinancialYear = field(default_factory=FinancialYear)
    agm: AGMFacts = field(default_factory=AGMFacts)
    capital: CapitalDisclosures = field(default_factory=CapitalDisclosures)
    members: Schedule[Member] = field(default_factory=Schedule)
    holdings: Schedule[Holding] = field(default_factory=Schedule)
    promoters: Schedule[Promoter] = field(default_factory=Schedule)
    directors: Schedule[Personnel] = field(default_factory=Schedule)
    kmp: Schedule[Personnel] = field(default_factory=Schedule)
    personnel_changes: Schedule[PersonnelChange] = field(default_factory=Schedule)
    meetings: Schedule[Meeting] = field(default_factory=Schedule)
    declared_meeting_counts: dict[MeetingType, int] = field(default_factory=dict)
    remuneration: Schedule[Remuneration] = field(default_factory=Schedule)
    penalties_and_orders: Schedule[OrderDisclosure] = field(default_factory=Schedule)
    reporting_turnover: Fact[Money] = field(default_factory=Fact)
    net_worth: Fact[Money] = field(default_factory=Fact)
    signing: SigningFacts = field(default_factory=SigningFacts)


@dataclass
class EvidenceSchedule:
    """Independent observed rows; conflicting candidates retain their own provenance."""

    document_id: str
    schedule_name: str
    rows: Schedule[dict[str, ExtractedField]] = field(default_factory=Schedule)


@dataclass
class AnnualReturnEvidence:
    observations: dict[str, list[ExtractedField]] = field(default_factory=dict)
    schedules: list[EvidenceSchedule] = field(default_factory=list)


@dataclass
class AnnualReturnContext:
    requested_form: AnnualReturnForm = AnnualReturnForm.UNRESOLVED
    form_version: FormVersion = field(default_factory=FormVersion)
    evaluation_date: date | None = None
    filing_type: FilingType = FilingType.UNKNOWN
    previous_return_srn: str | None = None
    declared: AnnualReturnDeclarations = field(default_factory=AnnualReturnDeclarations)
    evidence: AnnualReturnEvidence = field(default_factory=AnnualReturnEvidence)
    documents: list[DocumentRecord] = field(default_factory=list)
    applicability: ApplicabilityPlaceholder = field(default_factory=ApplicabilityPlaceholder)
    deadline: DeadlinePlaceholder = field(default_factory=DeadlinePlaceholder)
    legal: LegalProvenance = field(default_factory=LegalProvenance)
