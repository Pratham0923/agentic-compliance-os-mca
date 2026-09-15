"""Inert typed storage for Articles of Association document readiness.

Dataclasses accept typed Python inputs; no JSON coercion, model selection,
extraction, legal validation, applicability or readiness decisions occur here.
Declarations, independent observations and unresolved review gates stay separate.
"""
import datetime as dt
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from typing import Generic, Literal, TypeVar


class Truth(str, Enum):
    YES = 'YES'
    NO = 'NO'
    UNKNOWN = 'UNKNOWN'
    NOT_APPLICABLE = 'NOT_APPLICABLE'


class DataState(str, Enum):
    PROVIDED = 'PROVIDED'
    MISSING = 'MISSING'
    UNKNOWN = 'UNKNOWN'
    UNRESOLVED = 'UNRESOLVED'
    NOT_APPLICABLE = 'NOT_APPLICABLE'


class Completeness(str, Enum):
    COMPLETE = 'COMPLETE'
    INCOMPLETE = 'INCOMPLETE'
    UNKNOWN = 'UNKNOWN'
    NOT_APPLICABLE = 'NOT_APPLICABLE'


class CompanyClass(str, Enum):
    PRIVATE = 'PRIVATE'
    PUBLIC = 'PUBLIC'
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


class AOAPurpose(str, Enum):
    INCORPORATION = 'INCORPORATION'
    EXISTING = 'EXISTING'
    ALTERATION = 'ALTERATION'
    UNKNOWN = 'UNKNOWN'


class AOARegime(str, Enum):
    COMPANIES_ACT_2013 = 'COMPANIES_ACT_2013'
    HISTORICAL_1956 = 'HISTORICAL_1956'
    OTHER_HISTORICAL = 'OTHER_HISTORICAL'
    SPECIAL_ACT = 'SPECIAL_ACT'
    UNKNOWN = 'UNKNOWN'


class ScheduleModel(str, Enum):
    TABLE_F = 'TABLE_F'
    TABLE_G = 'TABLE_G'
    TABLE_H = 'TABLE_H'
    TABLE_I = 'TABLE_I'
    TABLE_J = 'TABLE_J'
    OTHER = 'OTHER'
    UNKNOWN = 'UNKNOWN'


class ModelAdoption(str, Enum):
    WHOLLY = 'WHOLLY'
    PARTLY = 'PARTLY'
    NOT_ADOPTED = 'NOT_ADOPTED'
    UNKNOWN = 'UNKNOWN'


class DocumentForm(str, Enum):
    PHYSICAL = 'PHYSICAL'
    EAOA_INC34 = 'EAOA_INC34'
    SECTION8_EAOA_INC31 = 'SECTION8_EAOA_INC31'
    SCANNED_COPY = 'SCANNED_COPY'
    OTHER = 'OTHER'
    UNKNOWN = 'UNKNOWN'


class DocumentType(str, Enum):
    AOA = 'AOA'
    AMENDED_AOA = 'AMENDED_AOA'
    EAOA_INC34 = 'EAOA_INC34'
    SECTION8_EAOA_INC31 = 'SECTION8_EAOA_INC31'
    SPECIAL_RESOLUTION = 'SPECIAL_RESOLUTION'
    GOVERNMENT_ORDER = 'GOVERNMENT_ORDER'
    CONVERSION_EVIDENCE = 'CONVERSION_EVIDENCE'
    ENTRENCHMENT_EVIDENCE = 'ENTRENCHMENT_EVIDENCE'
    MOA = 'MOA'
    UNKNOWN = 'UNKNOWN'


class ArticleGroup(str, Enum):
    DEFINITIONS = 'DEFINITIONS'
    MEMBERS = 'MEMBERS'
    SHARE_CAPITAL_CLASSES = 'SHARE_CAPITAL_CLASSES'
    TRANSFER_TRANSMISSION = 'TRANSFER_TRANSMISSION'
    LIEN_CALLS_FORFEITURE = 'LIEN_CALLS_FORFEITURE'
    CAPITAL_ALTERATION = 'CAPITAL_ALTERATION'
    MEETINGS = 'MEETINGS'
    VOTING = 'VOTING'
    DIRECTORS_BOARD = 'DIRECTORS_BOARD'
    BOARD_PROCEEDINGS = 'BOARD_PROCEEDINGS'
    DIVIDENDS_RESERVES = 'DIVIDENDS_RESERVES'
    ACCOUNTS = 'ACCOUNTS'
    WINDING_UP_INDEMNITY = 'WINDING_UP_INDEMNITY'
    ENTRENCHMENT = 'ENTRENCHMENT'
    CUSTOM = 'CUSTOM'
    UNKNOWN = 'UNKNOWN'


class ProvisionBasis(str, Enum):
    STATUTORY = 'STATUTORY'
    ADOPTED_MODEL = 'ADOPTED_MODEL'
    OPTIONAL = 'OPTIONAL'
    COMPANY_SPECIFIC = 'COMPANY_SPECIFIC'
    UNKNOWN = 'UNKNOWN'


class EntrenchmentStage(str, Enum):
    INCORPORATION = 'INCORPORATION'
    LATER_INSERTION = 'LATER_INSERTION'
    UNKNOWN = 'UNKNOWN'


class AlterationType(str, Enum):
    GENERAL = 'GENERAL'
    CAPITAL_OR_SHARE_RIGHTS = 'CAPITAL_OR_SHARE_RIGHTS'
    ENTRENCHMENT = 'ENTRENCHMENT'
    PRIVATE_TO_PUBLIC = 'PRIVATE_TO_PUBLIC'
    PUBLIC_TO_PRIVATE = 'PUBLIC_TO_PRIVATE'
    OPC_CONVERSION = 'OPC_CONVERSION'
    SECTION8 = 'SECTION8'
    LIABILITY_CONVERSION = 'LIABILITY_CONVERSION'
    OTHER = 'OTHER'
    UNKNOWN = 'UNKNOWN'


class LegalGateID(str, Enum):
    CURRENT_LAW = 'AOA-LR-01'
    SECTION8 = 'AOA-LR-02'
    OPC = 'AOA-LR-03'
    ENTRENCHMENT = 'AOA-LR-04'
    CONVERSION = 'AOA-LR-05'
    HISTORICAL = 'AOA-LR-06'
    EAOA_PORTAL = 'AOA-LR-07'
    SPECIAL_CLASSES = 'AOA-LR-08'
    ALTERATION_EFFECTIVENESS = 'AOA-LR-09'
    MODEL_AMBIGUITY = 'AOA-LR-10'
    MOA_INTERPRETATION = 'AOA-LR-11'
    AUTHENTICATION = 'AOA-LR-12'
    COMPANY_CLASS_EXEMPTIONS = 'AOA-LR-13'


@dataclass(frozen=True)
class EvidenceRef:
    document_id: str
    articles_id: str = ''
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
class Company:
    cin: Fact[str] = field(default_factory=Fact)
    name: Fact[str] = field(default_factory=Fact)
    company_class: CompanyClass = CompanyClass.UNKNOWN
    opc: Truth = Truth.UNKNOWN
    section8: Truth = Truth.UNKNOWN
    legal_structure: LegalStructure = LegalStructure.UNKNOWN
    has_share_capital: Truth = Truth.UNKNOWN
    incorporation_date: Fact[dt.date] = field(default_factory=Fact)
    member_count: Fact[int] = field(default_factory=Fact)
    section268_count: Fact[int] = field(default_factory=Fact)
    member_count_as_of: Fact[dt.date] = field(default_factory=Fact)
    joint_holder_adjustment: Fact[int] = field(default_factory=Fact)
    employee_member_exclusions: Fact[int] = field(default_factory=Fact)
    former_employee_member_exclusions: Fact[int] = field(default_factory=Fact)
    member_count_basis: Fact[str] = field(default_factory=Fact)
    subsidiary_of_nonprivate_company: Truth = Truth.UNKNOWN
    special_act_or_exemption: Truth = Truth.UNKNOWN
    section8_licence_reference: Fact[str] = field(default_factory=Fact)


@dataclass
class Article:
    article_id: str = ''
    group: ArticleGroup = ArticleGroup.UNKNOWN
    number: Fact[str] = field(default_factory=Fact)
    heading: Fact[str] = field(default_factory=Fact)
    text: Fact[str] = field(default_factory=Fact)
    present: Truth = Truth.UNKNOWN
    declared_basis: ProvisionBasis = ProvisionBasis.UNKNOWN
    model_regulation_reference: Fact[str] = field(default_factory=Fact)
    expressly_excluded: Truth = Truth.UNKNOWN
    modified: Truth = Truth.UNKNOWN
    evidence_refs: list[EvidenceRef] = field(default_factory=list)


@dataclass
class RestrictionClause:
    present: Truth = Truth.UNKNOWN
    text: Fact[str] = field(default_factory=Fact)
    article_ids: list[str] = field(default_factory=list)
    evidence_refs: list[EvidenceRef] = field(default_factory=list)


@dataclass
class PrivateCompanyRestrictions:
    transfer_of_shares: RestrictionClause = field(default_factory=RestrictionClause)
    member_limit: RestrictionClause = field(default_factory=RestrictionClause)
    public_invitation_securities: RestrictionClause = field(default_factory=RestrictionClause)
    stated_member_limit: Fact[int] = field(default_factory=Fact)
    opc_exception_text: Fact[str] = field(default_factory=Fact)
    joint_holder_text: Fact[str] = field(default_factory=Fact)
    employee_exclusion_text: Fact[str] = field(default_factory=Fact)


@dataclass
class ApprovalRecord:
    record_id: str = ''
    authority: Fact[str] = field(default_factory=Fact)
    order_reference: Fact[str] = field(default_factory=Fact)
    granted: Truth = Truth.UNKNOWN
    issued_on: Fact[dt.date] = field(default_factory=Fact)
    received_on: Fact[dt.date] = field(default_factory=Fact)
    scope: Fact[str] = field(default_factory=Fact)
    conditions: Schedule[str] = field(default_factory=Schedule)
    evidence_refs: list[EvidenceRef] = field(default_factory=list)


@dataclass
class FilingRecord:
    form_name: Fact[str] = field(default_factory=Fact)
    form_version: Fact[str] = field(default_factory=Fact)
    srn: Fact[str] = field(default_factory=Fact)
    submitted_on: Fact[dt.date] = field(default_factory=Fact)
    acknowledged: Truth = Truth.UNKNOWN
    registered: Truth = Truth.UNKNOWN
    registered_on: Fact[dt.date] = field(default_factory=Fact)
    registration_reference: Fact[str] = field(default_factory=Fact)
    evidence_refs: list[EvidenceRef] = field(default_factory=list)


@dataclass
class Entrenchment:
    present: Truth = Truth.UNKNOWN
    stage: EntrenchmentStage = EntrenchmentStage.UNKNOWN
    article_ids: list[str] = field(default_factory=list)
    restrictive_conditions_text: Fact[str] = field(default_factory=Fact)
    inserted_on: Fact[dt.date] = field(default_factory=Fact)
    all_members_agreed: Truth = Truth.UNKNOWN
    special_resolution_passed: Truth = Truth.UNKNOWN
    approval_date: Fact[dt.date] = field(default_factory=Fact)
    approval_evidence: list[EvidenceRef] = field(default_factory=list)
    registrar_notice: FilingRecord = field(default_factory=FilingRecord)


@dataclass
class ConversionFacts:
    present: Truth = Truth.UNKNOWN
    from_class: CompanyClass = CompanyClass.UNKNOWN
    to_class: CompanyClass = CompanyClass.UNKNOWN
    restrictions_added: Truth = Truth.UNKNOWN
    restrictions_removed: Truth = Truth.UNKNOWN
    application_date: Fact[dt.date] = field(default_factory=Fact)
    pending_tribunal_case: Truth = Truth.UNKNOWN
    fresh_certificate_reference: Fact[str] = field(default_factory=Fact)
    fresh_certificate_date: Fact[dt.date] = field(default_factory=Fact)
    evidence_refs: list[EvidenceRef] = field(default_factory=list)


@dataclass
class Alteration:
    alteration_id: str = ''
    kind: AlterationType = AlterationType.UNKNOWN
    previous_articles_id: str = ''
    amended_articles_id: str = ''
    article_ids: list[str] = field(default_factory=list)
    previous_text: Fact[str] = field(default_factory=Fact)
    altered_text: Fact[str] = field(default_factory=Fact)
    special_resolution_passed: Truth = Truth.UNKNOWN
    special_resolution_date: Fact[dt.date] = field(default_factory=Fact)
    resolution_evidence: list[EvidenceRef] = field(default_factory=list)
    conversion: ConversionFacts = field(default_factory=ConversionFacts)
    approvals: Schedule[ApprovalRecord] = field(default_factory=Schedule)
    filings: Schedule[FilingRecord] = field(default_factory=Schedule)
    claimed_effective_date: Fact[dt.date] = field(default_factory=Fact)
    noted_in_every_copy: Truth = Truth.UNKNOWN
    evidence_refs: list[EvidenceRef] = field(default_factory=list)


@dataclass
class ShareClassReference:
    class_id: str = ''
    name: Fact[str] = field(default_factory=Fact)
    share_count: Fact[int] = field(default_factory=Fact)
    nominal_value: Fact[Money] = field(default_factory=Fact)
    rights_text: Fact[str] = field(default_factory=Fact)


@dataclass
class ComparableLegalFacts:
    """Comparable snapshot only; no MOA engine or inference about objects."""
    document_id: str = ''
    document_version: Fact[str] = field(default_factory=Fact)
    as_of: Fact[dt.date] = field(default_factory=Fact)
    cin: Fact[str] = field(default_factory=Fact)
    name: Fact[str] = field(default_factory=Fact)
    company_class: CompanyClass = CompanyClass.UNKNOWN
    legal_structure: LegalStructure = LegalStructure.UNKNOWN
    has_share_capital: Truth = Truth.UNKNOWN
    authorised_capital: Fact[Money] = field(default_factory=Fact)
    share_classes: Schedule[ShareClassReference] = field(default_factory=Schedule)
    objects_reference: Fact[str] = field(default_factory=Fact)
    objects_text: Fact[str] = field(default_factory=Fact)
    relevant_conditions: Schedule[str] = field(default_factory=Schedule)
    evidence_refs: list[EvidenceRef] = field(default_factory=list)


@dataclass
class MOAConsistency:
    moa_reference: Fact[str] = field(default_factory=Fact)
    moa: ComparableLegalFacts = field(default_factory=ComparableLegalFacts)
    aoa: ComparableLegalFacts = field(default_factory=ComparableLegalFacts)
    comparison_scope: Fact[str] = field(default_factory=Fact)
    comparability: Literal['UNRESOLVED'] = field(default='UNRESOLVED', init=False)


@dataclass
class ExecutionEvidence:
    subscriber_id: str = ''
    name: Fact[str] = field(default_factory=Fact)
    address: Fact[str] = field(default_factory=Fact)
    description: Fact[str] = field(default_factory=Fact)
    occupation: Fact[str] = field(default_factory=Fact)
    signature_present: Truth = Truth.UNKNOWN
    witness_attestation_present: Truth = Truth.UNKNOWN
    witness_particulars: Fact[str] = field(default_factory=Fact)
    executed_on: Fact[dt.date] = field(default_factory=Fact)
    place: Fact[str] = field(default_factory=Fact)
    method: Fact[str] = field(default_factory=Fact)
    foreign_execution: Truth = Truth.UNKNOWN
    representative_authority: Fact[str] = field(default_factory=Fact)
    evidence_refs: list[EvidenceRef] = field(default_factory=list)


@dataclass
class Articles:
    articles_id: str = ''
    purpose: AOAPurpose = AOAPurpose.UNKNOWN
    regime: AOARegime = AOARegime.UNKNOWN
    legal_regime_date: Fact[dt.date] = field(default_factory=Fact)
    declared_model: ScheduleModel = ScheduleModel.UNKNOWN
    adoption: ModelAdoption = ModelAdoption.UNKNOWN
    adoption_text: Fact[str] = field(default_factory=Fact)
    model_exclusions: Schedule[str] = field(default_factory=Schedule)
    model_modifications: Schedule[str] = field(default_factory=Schedule)
    document_form: DocumentForm = DocumentForm.UNKNOWN
    form_version: Fact[str] = field(default_factory=Fact)
    registered: Truth = Truth.UNKNOWN
    registered_on: Fact[dt.date] = field(default_factory=Fact)
    groups: Schedule[Article] = field(default_factory=Schedule)
    private_restrictions: PrivateCompanyRestrictions = field(default_factory=PrivateCompanyRestrictions)
    entrenchment: Entrenchment = field(default_factory=Entrenchment)
    execution: Schedule[ExecutionEvidence] = field(default_factory=Schedule)


@dataclass
class Declaration:
    company: Company = field(default_factory=Company)
    articles: Articles = field(default_factory=Articles)
    related_articles: Schedule[Articles] = field(default_factory=Schedule)
    alterations: Schedule[Alteration] = field(default_factory=Schedule)
    moa_consistency: MOAConsistency = field(default_factory=MOAConsistency)


@dataclass
class EvidenceDocument:
    document_id: str = ''
    declared_type: DocumentType = DocumentType.UNKNOWN
    identified_type: DocumentType = DocumentType.UNKNOWN
    identified: Truth = Truth.UNKNOWN
    supplied: Truth = Truth.UNKNOWN
    articles_ids: list[str] = field(default_factory=list)
    alteration_ids: list[str] = field(default_factory=list)
    file_path: Fact[str] = field(default_factory=Fact)
    sha256: str | None = None
    page_count: Fact[int] = field(default_factory=Fact)
    completeness: Completeness = Completeness.UNKNOWN


EvidenceValue = str | int | bool | Decimal | dt.date | Money


@dataclass
class EvidenceObservation:
    observation_id: str = ''
    field_path: str = ''
    value: Fact[EvidenceValue] = field(default_factory=Fact)
    reference: EvidenceRef | None = None
    raw_text: str | None = None
    extraction_method: str | None = None
    confidence: float | None = None
    candidate_values: list[EvidenceValue] = field(default_factory=list)


@dataclass
class EvidenceConflict:
    field_path: str = ''
    articles_id: str = ''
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
    source_ids: list[str] = field(default_factory=list)
    note: str = ''
    status: Literal['NEEDS_LEGAL_REVIEW'] = field(default='NEEDS_LEGAL_REVIEW', init=False)
    future_outcome_if_material: Literal['REVIEW'] = field(default='REVIEW', init=False)


@dataclass
class AOACase:
    case_id: str = ''
    declared: Declaration = field(default_factory=Declaration)
    documents: Schedule[EvidenceDocument] = field(default_factory=Schedule)
    evidence: IndependentEvidence = field(default_factory=IndependentEvidence)
    legal_gates: list[LegalReviewGate] = field(default_factory=lambda: [LegalReviewGate(g) for g in LegalGateID])
    implementation_status: Literal['NOT_IMPLEMENTED'] = field(default='NOT_IMPLEMENTED', init=False)
