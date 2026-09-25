from dataclasses import dataclass, field
from typing import Any, Optional, List, Dict


@dataclass
class ExtractedField:
    """
    A value extracted from an uploaded document.
    Example:
    auditor_name = "ABC & Associates"
    """

    field_name: str
    value: Any
    source_document: str
    confidence: float = 1.0

    page_number: Optional[int] = None
    raw_text: Optional[str] = None
    extraction_method: Optional[str] = None
    candidate_values: List[Any] = field(default_factory=list)


@dataclass
class DocumentRecord:
    """
    Represents one logical document used for compliance validation.
    """

    document_id: str
    document_type: str = ""
    document_role: Optional[str] = None

    file_name: Optional[str] = None
    file_path: Optional[str] = None
    required: bool = False
    applicable: bool = True
    uploaded: bool = False

    identified: bool = False

    extracted_fields: Dict[str, ExtractedField] = field(
        default_factory=dict
    )

    metadata: Dict[str, Any] = field(
        default_factory=dict
    )

    def __post_init__(self) -> None:
        if not self.document_type and self.document_role:
            self.document_type = self.document_role

    @property
    def filename(self) -> Optional[str]:
        return self.file_name


@dataclass
class RuleResult:
    """
    Raw output produced when a compliance rule executes.
    """

    rule_id: str

    status: str
    # PASS
    # FAIL
    # REVIEW
    # NOT_APPLICABLE

    severity: str
    # ERROR
    # WARNING
    # REVIEW
    # INFO

    message: str

    evidence: Dict[str, Any] = field(
        default_factory=dict
    )

    confidence: float = 1.0


@dataclass
class Finding:
    """
    User-facing compliance issue generated from a rule result.
    """

    finding_id: str

    compliance: str = ""
    rule_id: str = ""
    rule_type: str = ""

    status: str = ""
    severity: str = "INFO"

    title: str = ""
    message: str = ""

    evidence: Dict[str, Any] = field(
        default_factory=dict
    )

    remediation: Optional[str] = None

    confidence: float = 1.0

    source: Dict[str, Any] = field(
        default_factory=dict
    )

    domain: str = ""
    compliance_id: str = ""
    outcome: str = ""
    remediation_hint: Optional[str] = None

    def __post_init__(self) -> None:
        if self.domain and not self.compliance:
            self.compliance = self.domain
        if self.compliance_id and not self.compliance:
            self.compliance = self.compliance_id
        if self.outcome and not self.status:
            self.status = self.outcome
        if self.status and not self.outcome:
            self.outcome = self.status
        if self.remediation_hint is None:
            self.remediation_hint = self.remediation


@dataclass
class ComplianceResult:
    """
    Final output of a compliance module.
    """

    compliance: str

    readiness: str
    # READY_FOR_FILING
    # NOT_READY_FOR_FILING
    # REVIEW_REQUIRED

    findings: List[Finding] = field(
        default_factory=list
    )

    rules_evaluated: int = 0

    rules_passed: int = 0
    rules_failed: int = 0
    rules_review: int = 0
    rules_not_applicable: int = 0

    metadata: Dict[str, Any] = field(
        default_factory=dict
    )
