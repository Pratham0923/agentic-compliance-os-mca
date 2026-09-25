"""
domains/gst/compliance/registration/schema.py

Defines typed dataclasses for GST Registration compliance facts and evidence.
Represents taxpayer registration facts, certificates, and validation contexts
without determining compliance outcomes upon initialization.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Dict, List, Optional

from core.models import DocumentRecord, ExtractedField
from domains.gst.context import (
    GSTFilingFrequency,
    GSTPeriod,
    GSTRegistrationProfile,
    GSTRegistrationStatus,
    GSTTaxpayerType,
)


@dataclass
class GSTRegistrationFacts:
    """
    Normalized registration attributes extracted from evidence or profile declarations.
    """

    gstin: Optional[str] = None
    legal_name: Optional[str] = None
    trade_name: Optional[str] = None
    registration_status: GSTRegistrationStatus = GSTRegistrationStatus.UNKNOWN
    taxpayer_type: GSTTaxpayerType = GSTTaxpayerType.REGULAR
    filing_frequency: GSTFilingFrequency = GSTFilingFrequency.MONTHLY
    state_code: Optional[str] = None
    state_name: Optional[str] = None
    pan: Optional[str] = None
    registration_date: Optional[date] = None
    cancellation_date: Optional[date] = None
    constitution_of_business: Optional[str] = None
    principal_place_of_business: Optional[str] = None

    def __post_init__(self) -> None:
        if self.gstin:
            self.gstin = self.gstin.strip().upper()
        if self.legal_name:
            self.legal_name = self.legal_name.strip()
        if self.trade_name:
            self.trade_name = self.trade_name.strip()
        if self.pan:
            self.pan = self.pan.strip().upper()
        elif self.gstin and len(self.gstin) >= 12:
            # Standard GSTIN structure: 2 digits state code + 10 chars PAN + 3 chars
            self.pan = self.gstin[2:12]


@dataclass
class GSTRegistrationEvidence:
    """
    Evidence bundle ingested for GST registration verification.
    """

    documents: List[DocumentRecord] = field(default_factory=list)
    extracted_fields: Dict[str, ExtractedField] = field(default_factory=dict)
    certificate_record: Optional[DocumentRecord] = None
    raw_text_by_page: Dict[int, str] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class GSTRegistrationContext:
    """
    Complete context required to run the GST.REGISTRATION compliance module.
    Binds the declared profile, extracted facts, supporting evidence, and evaluation period.
    """

    profile: GSTRegistrationProfile
    facts: GSTRegistrationFacts
    evidence: GSTRegistrationEvidence = field(default_factory=GSTRegistrationEvidence)
    tax_period: Optional[GSTPeriod] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_profile(
        cls,
        profile: GSTRegistrationProfile,
        tax_period: Optional[GSTPeriod] = None,
        evidence: Optional[GSTRegistrationEvidence] = None,
    ) -> "GSTRegistrationContext":
        """
        Factory helper to initialize a context directly from a taxpayer profile.
        """
        facts = GSTRegistrationFacts(
            gstin=profile.gstin,
            legal_name=profile.legal_name,
            trade_name=profile.trade_name,
            registration_status=profile.registration_status,
            taxpayer_type=profile.taxpayer_type,
            filing_frequency=profile.filing_frequency,
            state_code=profile.state_code,
            state_name=profile.state_name,
            registration_date=profile.registration_date,
            cancellation_date=profile.cancellation_date,
            principal_place_of_business=profile.principal_place_of_business,
        )
        return cls(
            profile=profile,
            facts=facts,
            evidence=evidence or GSTRegistrationEvidence(),
            tax_period=tax_period,
        )

