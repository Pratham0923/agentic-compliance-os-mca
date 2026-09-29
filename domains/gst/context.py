"""
domains/gst/context.py

Shared typed facts and taxpayer profile context for GST compliance evaluation.
Contains typed representations of taxpayer declarations and common context without
making compliance determinations during instantiation.
"""

from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from typing import Any, Dict, List, Optional


class GSTTaxpayerType(str, Enum):
    """Classifies the taxpayer registration type under GST."""

    REGULAR = "REGULAR"
    COMPOSITION = "COMPOSITION"
    CASUAL = "CASUAL"
    NON_RESIDENT = "NON_RESIDENT"
    ISD = "ISD"
    TDS_DEDUCTOR = "TDS_DEDUCTOR"
    TCS_COLLECTOR = "TCS_COLLECTOR"
    SEZ_DEVELOPER = "SEZ_DEVELOPER"
    SEZ_UNIT = "SEZ_UNIT"
    SEZ = "SEZ_UNIT"
    UNREGISTERED = "UNREGISTERED"
    OTHER = "OTHER"


class GSTRegistrationStatus(str, Enum):
    """Status of GSTIN registration with the tax authority."""

    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    CANCELLED = "CANCELLED"
    INACTIVE = "INACTIVE"
    UNKNOWN = "UNKNOWN"


class GSTFilingFrequency(str, Enum):
    """Filing cadence for periodic GST returns (e.g., GSTR-1, GSTR-3B)."""

    MONTHLY = "MONTHLY"
    QUARTERLY = "QUARTERLY"
    ANNUAL = "ANNUAL"
    NOT_APPLICABLE = "NOT_APPLICABLE"


@dataclass(frozen=True)
class GSTPeriod:
    """
    Standard representation of a GST tax period.
    Format is typically MMYYYY (e.g., 042024 for April 2024) or QN-YYYY (e.g., Q1-2024).
    """

    period_code: str
    financial_year: str
    month: Optional[int] = None
    quarter: Optional[int] = None
    year: Optional[int] = None

    def __post_init__(self) -> None:
        if not self.period_code or not isinstance(self.period_code, str):
            raise ValueError("period_code must be a non-empty string.")


@dataclass
class GSTRegistrationProfile:
    """Taxpayer-level profile context extracted from certificates or declarations."""

    gstin: str
    legal_name: str
    trade_name: Optional[str] = None
    registration_status: GSTRegistrationStatus = GSTRegistrationStatus.UNKNOWN
    taxpayer_type: GSTTaxpayerType = GSTTaxpayerType.REGULAR
    filing_frequency: GSTFilingFrequency = GSTFilingFrequency.MONTHLY
    is_e_invoicing_applicable: bool = False
    state_code: Optional[str] = None
    state_name: Optional[str] = None
    registration_date: Optional[date] = None
    cancellation_date: Optional[date] = None
    principal_place_of_business: Optional[str] = None
    jurisdiction: Optional[str] = None

    def __post_init__(self) -> None:
        if self.gstin:
            self.gstin = self.gstin.strip().upper()
        if self.legal_name:
            self.legal_name = self.legal_name.strip()
        if self.trade_name:
            self.trade_name = self.trade_name.strip()


@dataclass
class GSTContext:
    """
    Consolidated context container for GST domain evaluations.
    Holds taxpayer profile, evaluation periods, and references to relevant evidence.
    """

    taxpayer_profile: GSTRegistrationProfile
    current_tax_period: GSTPeriod
    comparison_periods: List[GSTPeriod] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def gstin(self) -> str:
        return self.taxpayer_profile.gstin

    @property
    def legal_name(self) -> str:
        return self.taxpayer_profile.legal_name