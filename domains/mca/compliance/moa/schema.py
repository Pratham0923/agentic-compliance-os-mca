"""Memorandum and company-structure contracts, without legal outcome logic.

Dataclasses store typed Python inputs; they do not parse JSON, select a Schedule
table, compute capital, authenticate signatures, assess applicability or decide
readiness. A declared value, evidence observation and assessment are independent.
Empty schedules are unknown until their completeness is explicitly supplied.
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


class LegalStructure(str, Enum):
    LIMITED_BY_SHARES = 'LIMITED_BY_SHARES'
    GUARANTEE_WITH_SHARE_CAPITAL = 'GUARANTEE_WITH_SHARE_CAPITAL'
    GUARANTEE_WITHOUT_SHARE_CAPITAL = 'GUARANTEE_WITHOUT_SHARE_CAPITAL'
    UNLIMITED_WITH_SHARE_CAPITAL = 'UNLIMITED_WITH_SHARE_CAPITAL'
    UNLIMITED_WITHOUT_SHARE_CAPITAL = 'UNLIMITED_WITHOUT_SHARE_CAPITAL'
    OTHER = 'OTHER'
    UNKNOWN = 'UNKNOWN'


class LiabilityType(str, Enum):
    LIMITED_BY_SHARES = 'LIMITED_BY_SHARES'
    LIMITED_BY_GUARANTEE = 'LIMITED_BY_GUARANTEE'
    UNLIMITED = 'UNLIMITED'
    UNKNOWN = 'UNKNOWN'


class CompanyStage(str, Enum):
    PROPOSED = 'PROPOSED'
    EXISTING = 'EXISTING'
    UNKNOWN = 'UNKNOWN'


class MemorandumPurpose(str, Enum):
    INCORPORATION = 'INCORPORATION'
    ALTERATION = 'ALTERATION'
    EXISTING_CONSOLIDATED_COPY = 'EXISTING_CONSOLIDATED_COPY'
    CONVERSION = 'CONVERSION'
    UNKNOWN = 'UNKNOWN'


class MOARegime(str, Enum):
    COMPANIES_ACT_2013 = 'COMPANIES_ACT_2013'
    HISTORICAL_1956 = 'HISTORICAL_1956'
    OTHER_HISTORICAL = 'OTHER_HISTORICAL'
    SPECIAL_ACT = 'SPECIAL_ACT'
    UNKNOWN = 'UNKNOWN'


class ScheduleModel(str, Enum):
    TABLE_A = 'TABLE_A'
    TABLE_B = 'TABLE_B'
    TABLE_C = 'TABLE_C'
    TABLE_D = 'TABLE_D'
    TABLE_E = 'TABLE_E'
    OTHER = 'OTHER'
    UNKNOWN = 'UNKNOWN'


class DocumentForm(str, Enum):
    PHYSICAL = 'PHYSICAL'
    ELECTRONIC_INC33 = 'ELECTRONIC_INC33'
    SECTION8_INC13 = 'SECTION8_INC13'
    SCANNED_EXECUTED_COPY = 'SCANNED_EXECUTED_COPY'
    OTHER = 'OTHER'
    UNKNOWN = 'UNKNOWN'


class ShareKind(str, Enum):
    EQUITY = 'EQUITY'
    PREFERENCE = 'PREFERENCE'
    OTHER = 'OTHER'
    UNKNOWN = 'UNKNOWN'


class PersonKind(str, Enum):
    NATURAL_PERSON = 'NATURAL_PERSON'
    BODY_CORPORATE = 'BODY_CORPORATE'
    LLP = 'LLP'
    OTHER = 'OTHER'
    UNKNOWN = 'UNKNOWN'


class AuthenticationMode(str, Enum):
    WET_SIGNATURE = 'WET_SIGNATURE'
    THUMB_IMPRESSION = 'THUMB_IMPRESSION'
    DIGITAL_SIGNATURE = 'DIGITAL_SIGNATURE'
    ELECTRONIC_DECLARATION = 'ELECTRONIC_DECLARATION'
    OTHER = 'OTHER'
    UNKNOWN = 'UNKNOWN'


class AlterationType(str, Enum):
    NAME = 'NAME'
    NAME_RECTIFICATION = 'NAME_RECTIFICATION'
    INTERSTATE_OFFICE = 'INTERSTATE_OFFICE'
    INTRASTATE_OFFICE = 'INTRASTATE_OFFICE'
    OBJECTS = 'OBJECTS'
    CAPITAL = 'CAPITAL'
    LIABILITY_OR_CONVERSION = 'LIABILITY_OR_CONVERSION'
    OTHER = 'OTHER'
    UNKNOWN = 'UNKNOWN'


class ResolutionKind(str, Enum):
    SPECIAL = 'SPECIAL'
    ORDINARY = 'ORDINARY'
    OPC_MEMBER_RECORD = 'OPC_MEMBER_RECORD'
    OTHER = 'OTHER'
    UNKNOWN = 'UNKNOWN'


class DocumentType(str, Enum):
    MOA = 'MOA'
    AMENDED_MOA = 'AMENDED_MOA'
    EMOA_INC33 = 'EMOA_INC33'
    SECTION8_INC13 = 'SECTION8_INC13'
    SPECIAL_RESOLUTION = 'SPECIAL_RESOLUTION'
    GOVERNMENT_ORDER = 'GOVERNMENT_ORDER'
    NAME_APPROVAL = 'NAME_APPROVAL'
    SUBSCRIBER_EVIDENCE = 'SUBSCRIBER_EVIDENCE'
    CAPITAL_ALTERATION_SUPPORT = 'CAPITAL_ALTERATION_SUPPORT'
    REGISTRATION_CERTIFICATE = 'REGISTRATION_CERTIFICATE'
    UNKNOWN = 'UNKNOWN'


class ApplicabilityStatus(str, Enum):
    UNRESOLVED = 'UNRESOLVED'
    SUPPORTED = 'SUPPORTED'
    NOT_APPLICABLE = 'NOT_APPLICABLE'
    REVIEW_REQUIRED = 'REVIEW_REQUIRED'


class LegalGateID(str, Enum):
    CURRENT_LAW = 'MOA-LR-01'
    HISTORICAL_REGIME = 'MOA-LR-02'
    SECTION8 = 'MOA-LR-03'
    OPC = 'MOA-LR-04'
    CAPITAL_CLASSES = 'MOA-LR-05'
    ALTERATION_EFFECTIVENESS = 'MOA-LR-06'
    INTERSTATE_OFFICE = 'MOA-LR-07'
    EMOA_PORTAL = 'MOA-LR-08'
    SPECIAL_CLASSES = 'MOA-LR-09'
    NAME_AUTHORITY = 'MOA-LR-10'
    OBJECTS_PUBLIC_MONEY = 'MOA-LR-11'
    AUTHENTICATION = 'MOA-LR-12'
    LIABILITY_CONVERSION = 'MOA-LR-13'


@dataclass(frozen=True)
class EvidenceRef:
    document_id: str
    memorandum_id: str
    page_number: int | None = None
    locator: str | None = None
    subject_id: str | None = None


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
class Money:
    amount: Decimal | None = None
    currency: str | None = None


@dataclass
class Address:
    text: Fact[str] = field(default_factory=Fact)
    state: Fact[str] = field(default_factory=Fact)
    country: Fact[str] = field(default_factory=Fact)
    postal_code: Fact[str] = field(default_factory=Fact)


@dataclass
class AuthorityRecord:
    record_id: str = ''
    authority: Fact[str] = field(default_factory=Fact)
    reference: Fact[str] = field(default_factory=Fact)
    issued_on: Fact[dt.date] = field(default_factory=Fact)
    expires_on: Fact[dt.date] = field(default_factory=Fact)
    granted: Truth = Truth.UNKNOWN
    scope: Fact[str] = field(default_factory=Fact)
    conditions: Schedule[str] = field(default_factory=Schedule)
    evidence_refs: list[EvidenceRef] = field(default_factory=list)


@dataclass
class Company:
    company_class: CompanyClass = CompanyClass.UNKNOWN
    legal_structure: LegalStructure = LegalStructure.UNKNOWN
    liability_type: LiabilityType = LiabilityType.UNKNOWN
    has_share_capital: Truth = Truth.UNKNOWN
    opc: Truth = Truth.UNKNOWN
    section8: Truth = Truth.UNKNOWN
    domestic: Truth = Truth.UNKNOWN
    special_act_or_exemption: Truth = Truth.UNKNOWN
    stage: CompanyStage = CompanyStage.UNKNOWN
    cin: Fact[str] = field(default_factory=Fact)
    proposed_name: Fact[str] = field(default_factory=Fact)
    existing_name: Fact[str] = field(default_factory=Fact)
    incorporation_date: Fact[dt.date] = field(default_factory=Fact)
    section8_licence: AuthorityRecord = field(default_factory=AuthorityRecord)


@dataclass
class NameClause:
    present: Truth = Truth.UNKNOWN
    stated_name: Fact[str] = field(default_factory=Fact)
    stated_suffix: Fact[str] = field(default_factory=Fact)
    opc_marker: Fact[str] = field(default_factory=Fact)
    approved_name: Fact[str] = field(default_factory=Fact)
    current_name: Fact[str] = field(default_factory=Fact)
    alteration_claimed: Truth = Truth.UNKNOWN
    approval: AuthorityRecord = field(default_factory=AuthorityRecord)


@dataclass
class OfficeClause:
    present: Truth = Truth.UNKNOWN
    stated_state: Fact[str] = field(default_factory=Fact)
    current_state: Fact[str] = field(default_factory=Fact)
    proposed_state: Fact[str] = field(default_factory=Fact)
    full_office_address: Address = field(default_factory=Address)
    alteration_claimed: Truth = Truth.UNKNOWN
    interstate: Truth = Truth.UNKNOWN
    changed_registrar_within_state: Truth = Truth.UNKNOWN


@dataclass
class ObjectsClause:
    present: Truth = Truth.UNKNOWN
    objects_text: Fact[str] = field(default_factory=Fact)
    furtherance_text: Fact[str] = field(default_factory=Fact)
    alteration_claimed: Truth = Truth.UNKNOWN
    raised_public_money_by_prospectus: Truth = Truth.UNKNOWN
    unutilised_proceeds: Truth = Truth.UNKNOWN
    unutilised_amount: Fact[Money] = field(default_factory=Fact)
    original_prospectus_objects: Fact[str] = field(default_factory=Fact)
    publications: Schedule[EvidenceRef] = field(default_factory=Schedule)
    dissenting_shareholder_exit_evidence: Schedule[EvidenceRef] = field(default_factory=Schedule)
    income_applied_to_objects: Truth = Truth.UNKNOWN
    dividend_prohibited: Truth = Truth.UNKNOWN
    section8_special_wording: Fact[str] = field(default_factory=Fact)


@dataclass
class GuaranteeUndertaking:
    maximum_contribution: Fact[Money] = field(default_factory=Fact)
    applies_while_member: Truth = Truth.UNKNOWN
    former_member_period_text: Fact[str] = field(default_factory=Fact)
    prior_debts_covered: Truth = Truth.UNKNOWN
    winding_up_costs_covered: Truth = Truth.UNKNOWN
    contributory_adjustment_covered: Truth = Truth.UNKNOWN
    full_text: Fact[str] = field(default_factory=Fact)


@dataclass
class LiabilityClause:
    present: Truth = Truth.UNKNOWN
    liability_type: LiabilityType = LiabilityType.UNKNOWN
    wording: Fact[str] = field(default_factory=Fact)
    unpaid_share_amount_limitation: Truth = Truth.UNKNOWN
    guarantee: GuaranteeUndertaking = field(default_factory=GuaranteeUndertaking)


@dataclass
class ShareClass:
    class_id: str = ''
    name: Fact[str] = field(default_factory=Fact)
    kind: ShareKind = ShareKind.UNKNOWN
    number_of_shares: Fact[int] = field(default_factory=Fact)
    face_value: Fact[Money] = field(default_factory=Fact)
    stated_class_capital: Fact[Money] = field(default_factory=Fact)
    rights_description: Fact[str] = field(default_factory=Fact)


@dataclass
class CapitalClause:
    present: Truth = Truth.UNKNOWN
    authorised_capital: Fact[Money] = field(default_factory=Fact)
    share_classes: Schedule[ShareClass] = field(default_factory=Schedule)
    stated_total_shares: Fact[int] = field(default_factory=Fact)
    stated_total_class_capital: Fact[Money] = field(default_factory=Fact)
    declared_arithmetic_consistent: Truth = Truth.UNKNOWN
    alteration_claimed: Truth = Truth.UNKNOWN


@dataclass
class Authentication:
    mode: AuthenticationMode = AuthenticationMode.UNKNOWN
    present: Truth = Truth.UNKNOWN
    signed_on: Fact[dt.date] = field(default_factory=Fact)
    place: Fact[str] = field(default_factory=Fact)
    signatory_name: Fact[str] = field(default_factory=Fact)
    capacity: Fact[str] = field(default_factory=Fact)
    identity_reference: Fact[str] = field(default_factory=Fact)
    foreign_execution: Truth = Truth.UNKNOWN
    notarisation_or_apostille: Fact[str] = field(default_factory=Fact)
    contents_explained_endorsement: Truth = Truth.UNKNOWN
    evidence_refs: list[EvidenceRef] = field(default_factory=list)


@dataclass
class ShareCommitment:
    class_id: str = ''
    number_of_shares: Fact[int] = field(default_factory=Fact)
    stated_amount: Fact[Money] = field(default_factory=Fact)


@dataclass
class Subscriber:
    subscriber_id: str = ''
    kind: PersonKind = PersonKind.UNKNOWN
    name: Fact[str] = field(default_factory=Fact)
    address: Address = field(default_factory=Address)
    occupation: Fact[str] = field(default_factory=Fact)
    description: Fact[str] = field(default_factory=Fact)
    nationality: Fact[str] = field(default_factory=Fact)
    resident_in_india: Truth = Truth.UNKNOWN
    date_of_birth: Fact[dt.date] = field(default_factory=Fact)
    parent_or_spouse_name: Fact[str] = field(default_factory=Fact)
    din: Fact[str] = field(default_factory=Fact)
    pan: Fact[str] = field(default_factory=Fact)
    passport_number: Fact[str] = field(default_factory=Fact)
    body_registration_number: Fact[str] = field(default_factory=Fact)
    business_visa: Fact[str] = field(default_factory=Fact)
    foreign_investment_approval: AuthorityRecord = field(default_factory=AuthorityRecord)
    shares: Schedule[ShareCommitment] = field(default_factory=Schedule)
    stated_total_shares: Fact[int] = field(default_factory=Fact)
    authentication: Authentication = field(default_factory=Authentication)
    representative_authority: AuthorityRecord = field(default_factory=AuthorityRecord)


@dataclass
class Witness:
    witness_id: str = ''
    name: Fact[str] = field(default_factory=Fact)
    address: Address = field(default_factory=Address)
    occupation: Fact[str] = field(default_factory=Fact)
    description: Fact[str] = field(default_factory=Fact)
    subscriber_ids: list[str] = field(default_factory=list)
    attestation_text: Fact[str] = field(default_factory=Fact)
    authentication: Authentication = field(default_factory=Authentication)


@dataclass
class OPCNominee:
    name: Fact[str] = field(default_factory=Fact)
    address: Address = field(default_factory=Address)
    nationality: Fact[str] = field(default_factory=Fact)
    date_of_birth: Fact[dt.date] = field(default_factory=Fact)
    consent_given: Truth = Truth.UNKNOWN
    consent_date: Fact[dt.date] = field(default_factory=Fact)
    consent_form: Fact[str] = field(default_factory=Fact)
    subscriber_id: str = ''
    nomination_change: Truth = Truth.UNKNOWN
    evidence_refs: list[EvidenceRef] = field(default_factory=list)


@dataclass
class SubscriptionClause:
    present: Truth = Truth.UNKNOWN
    association_text: Fact[str] = field(default_factory=Fact)
    subscribers: Schedule[Subscriber] = field(default_factory=Schedule)
    witnesses: Schedule[Witness] = field(default_factory=Schedule)
    stated_total_shares_subscribed: Fact[int] = field(default_factory=Fact)
    opc_nominee: OPCNominee = field(default_factory=OPCNominee)


@dataclass
class Alteration:
    alteration_id: str = ''
    kind: AlterationType = AlterationType.UNKNOWN
    clause_paths: list[str] = field(default_factory=list)
    previous_memorandum_id: str = ''
    amended_memorandum_id: str = ''
    previous_text: Fact[str] = field(default_factory=Fact)
    proposed_text: Fact[str] = field(default_factory=Fact)
    resolution_kind: ResolutionKind = ResolutionKind.UNKNOWN
    resolution_date: Fact[dt.date] = field(default_factory=Fact)
    special_resolution_date: Fact[dt.date] = field(default_factory=Fact)
    approvals: Schedule[AuthorityRecord] = field(default_factory=Schedule)
    filing_reference: Fact[str] = field(default_factory=Fact)
    filed_on: Fact[dt.date] = field(default_factory=Fact)
    registration_reference: Fact[str] = field(default_factory=Fact)
    registered_on: Fact[dt.date] = field(default_factory=Fact)
    fresh_certificate_date: Fact[dt.date] = field(default_factory=Fact)
    claimed_effective_date: Fact[dt.date] = field(default_factory=Fact)
    registered: Truth = Truth.UNKNOWN
    noted_in_every_copy: Truth = Truth.UNKNOWN
    articles_authorise_capital_change: Truth = Truth.UNKNOWN
    evidence_refs: list[EvidenceRef] = field(default_factory=list)


@dataclass
class Memorandum:
    memorandum_id: str = ''
    purpose: MemorandumPurpose = MemorandumPurpose.UNKNOWN
    regime: MOARegime = MOARegime.UNKNOWN
    declared_model: ScheduleModel = ScheduleModel.UNKNOWN
    document_form: DocumentForm = DocumentForm.UNKNOWN
    form_version: Fact[str] = field(default_factory=Fact)
    executed_on: Fact[dt.date] = field(default_factory=Fact)
    name: NameClause = field(default_factory=NameClause)
    office: OfficeClause = field(default_factory=OfficeClause)
    objects: ObjectsClause = field(default_factory=ObjectsClause)
    liability: LiabilityClause = field(default_factory=LiabilityClause)
    capital: CapitalClause = field(default_factory=CapitalClause)
    subscription: SubscriptionClause = field(default_factory=SubscriptionClause)


@dataclass
class Declaration:
    company: Company = field(default_factory=Company)
    memorandum: Memorandum = field(default_factory=Memorandum)
    related_memoranda: Schedule[Memorandum] = field(default_factory=Schedule)
    alterations: Schedule[Alteration] = field(default_factory=Schedule)


@dataclass
class EvidenceDocument:
    document_id: str = ''
    declared_type: DocumentType = DocumentType.UNKNOWN
    memorandum_ids: list[str] = field(default_factory=list)
    alteration_ids: list[str] = field(default_factory=list)
    file_path: Fact[str] = field(default_factory=Fact)
    supplied: Truth = Truth.UNKNOWN
    identified_type: DocumentType = DocumentType.UNKNOWN
    identified: Truth = Truth.UNKNOWN
    sha256: str | None = None


EvidenceValue = str | int | Decimal | bool | dt.date | Money


@dataclass
class EvidenceObservation:
    observation_id: str = ''
    field_path: str = ''
    value: Fact[EvidenceValue] = field(default_factory=Fact)
    reference: EvidenceRef | None = None
    raw_text: str | None = None
    confidence: float | None = None
    extraction_method: str | None = None
    candidate_values: list[EvidenceValue] = field(default_factory=list)


@dataclass
class EvidenceConflict:
    field_path: str = ''
    memorandum_id: str = ''
    subject_id: str | None = None
    observation_ids: list[str] = field(default_factory=list)
    reason: str = ''
    status: Literal['UNRESOLVED'] = field(default='UNRESOLVED', init=False)


@dataclass
class IndependentEvidence:
    observations: list[EvidenceObservation] = field(default_factory=list)
    conflicts: list[EvidenceConflict] = field(default_factory=list)


@dataclass
class LegalReviewGate:
    gate_id: LegalGateID
    relevance: Truth = Truth.UNKNOWN
    status: Literal['NEEDS_LEGAL_REVIEW'] = field(default='NEEDS_LEGAL_REVIEW', init=False)
    future_outcome_if_material: Literal['REVIEW'] = field(default='REVIEW', init=False)
    source_ids: list[str] = field(default_factory=list)
    note: str = ''


@dataclass
class ApplicabilityAssessment:
    implementation_status: Literal['NOT_IMPLEMENTED'] = field(default='NOT_IMPLEMENTED', init=False)
    status: ApplicabilityStatus = ApplicabilityStatus.UNRESOLVED
    assessed_model: ScheduleModel = ScheduleModel.UNKNOWN
    scope: str | None = None
    reason: str | None = None
    source_ids: list[str] = field(default_factory=list)


@dataclass
class AlterationAssessment:
    implementation_status: Literal['NOT_IMPLEMENTED'] = field(default='NOT_IMPLEMENTED', init=False)
    status: Literal['UNRESOLVED'] = field(default='UNRESOLVED', init=False)
    effective_date: dt.date | None = None


@dataclass
class MOAContext:
    context_id: str = ''
    declared: Declaration = field(default_factory=Declaration)
    evaluation_date: dt.date | None = None
    legal_regime_date: dt.date | None = None
    documents: Schedule[EvidenceDocument] = field(default_factory=Schedule)
    evidence: IndependentEvidence = field(default_factory=IndependentEvidence)
    applicability: ApplicabilityAssessment = field(default_factory=ApplicabilityAssessment)
    alteration_assessment: AlterationAssessment = field(default_factory=AlterationAssessment)
    findings: list[Finding] = field(default_factory=list)
    legal_gates: list[LegalReviewGate] = field(default_factory=lambda: [LegalReviewGate(g) for g in LegalGateID])
