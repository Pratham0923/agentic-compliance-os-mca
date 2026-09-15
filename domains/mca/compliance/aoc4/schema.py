from dataclasses import dataclass, field
from typing import Optional, List

from core.models import DocumentRecord


# ---------------------------------------------------
# COMPANY / FINANCIAL YEAR
# ---------------------------------------------------

@dataclass
class FinancialYear:
    start_date: str
    end_date: str


@dataclass
class CompanyDetails:
    cin: str
    company_name: str
    company_type: str
    # Example:
    # "PRIVATE"
    # "PUBLIC"
    # "OPC"

    registered_office: Optional[str] = None
    email: Optional[str] = None

    industry_type: Optional[str] = None

    financial_year: Optional[FinancialYear] = None

    # Explicit governance facts used for section 134 signing checks.
    # None means the statutory configuration cannot be resolved safely.
    number_of_directors: Optional[int] = None
    managing_director_appointed: Optional[bool] = None
    chief_executive_officer_appointed: Optional[bool] = None
    chief_financial_officer_appointed: Optional[bool] = None
    company_secretary_appointed: Optional[bool] = None


# ---------------------------------------------------
# FILING DETAILS
# ---------------------------------------------------

@dataclass
class FilingDetails:
    statement_nature: str
    # ADOPTED
    # PROVISIONAL_UNADOPTED
    # REVISED_130
    # REVISED_131

    revision_type: Optional[str] = None
    # FINANCIAL_STATEMENTS
    # BOARD_REPORT
    # BOTH

    previous_aoc4_srn: Optional[str] = None
    inc28_srn: Optional[str] = None

    competent_authority_order_date: Optional[str] = None


# ---------------------------------------------------
# AGM DETAILS
# ---------------------------------------------------

@dataclass
class AGMDetails:
    held: bool

    actual_date: Optional[str] = None

    statutory_due_date: Optional[str] = None

    extension_granted: bool = False

    extended_due_date: Optional[str] = None

    adopted_at_adjourned_agm: bool = False

    adjourned_agm_date: Optional[str] = None


# ---------------------------------------------------
# SIGNATORIES
# ---------------------------------------------------

@dataclass
class Signatory:
    name: str
    designation: str

    din: Optional[str] = None
    pan: Optional[str] = None

    signing_date: Optional[str] = None

    # Authority must be supplied explicitly; it is never inferred from name.
    authorized_by_board_as_chairperson: Optional[bool] = None


# ---------------------------------------------------
# AUDITOR
# ---------------------------------------------------

@dataclass
class AuditorDetails:
    auditor_type: str
    # INDIVIDUAL
    # FIRM

    name: str

    pan: Optional[str] = None

    membership_number: Optional[str] = None

    firm_registration_number: Optional[str] = None

    adt1_srn: Optional[str] = None

    address: Optional[str] = None

    signing_member_name: Optional[str] = None

    signing_member_membership_number: Optional[str] = None

    audit_report_signing_date: Optional[str] = None


# ---------------------------------------------------
# GROUP STRUCTURE
# ---------------------------------------------------

@dataclass
class SubsidiaryDetails:
    cin: Optional[str] = None
    name: Optional[str] = None

    relationship_type: Optional[str] = None
    # SUBSIDIARY
    # ASSOCIATE
    # JOINT_VENTURE

    relationship_basis: Optional[str] = None
    # SECTION_2_87_I
    # SECTION_2_87_II
    # OTHER

@dataclass
class GroupStructure:
    is_subsidiary_company: bool = False

    holding_company_cin: Optional[str] = None
    holding_company_name: Optional[str] = None

    has_subsidiaries: bool = False

    has_associates: bool = False

    has_joint_ventures: bool = False

    subsidiaries: List[SubsidiaryDetails] = field(
        default_factory=list
    )

    associates: List[SubsidiaryDetails] = field(
        default_factory=list
    )

    joint_ventures: List[SubsidiaryDetails] = field(
        default_factory=list
    )

    cfs_required: Optional[bool] = None

    aoc1_required: Optional[bool] = None

    # Facts required by the verified Rule 6 CFS exemption.
    rule6_exemption_claimed: bool = False
    rule6_wholly_owned_or_member_consent: Optional[bool] = None
    rule6_securities_unlisted_and_not_listing: Optional[bool] = None
    rule6_parent_files_compliant_cfs: Optional[bool] = None

# ---------------------------------------------------
# REPORTING / CONDITIONAL AREAS
# ---------------------------------------------------

@dataclass
class ReportingDetails:
    schedule_iii_applicable: Optional[bool] = None

    csr_applicable: Optional[bool] = None

    csr_spent_through_other_entity: Optional[bool] = None

    secretarial_audit_applicable: Optional[bool] = None

    caro_applicable: Optional[bool] = None

    auditor_has_qualification: Optional[bool] = None

    related_party_transactions_exist: Optional[bool] = None

    # Entity/accounting-framework applicability inputs for the minimum
    # financial-statement structure control.
    cash_flow_statement_required: Optional[bool] = None
    statement_of_changes_in_equity_required: Optional[bool] = None


# ---------------------------------------------------
# AOC-4 COMPLETE CONTEXT
# ---------------------------------------------------

@dataclass
class AOC4Context:
    company: CompanyDetails

    filing: FilingDetails

    agm: AGMDetails

    financial_statement_signatories: List[Signatory] = field(
        default_factory=list
    )

    board_report_signatories: List[Signatory] = field(
        default_factory=list
    )

    auditor: Optional[AuditorDetails] = None

    group_structure: GroupStructure = field(
        default_factory=GroupStructure
    )

    reporting: ReportingDetails = field(
        default_factory=ReportingDetails
    )

    documents: List[DocumentRecord] = field(
        default_factory=list
    )

    evaluation_date: Optional[str] = None
