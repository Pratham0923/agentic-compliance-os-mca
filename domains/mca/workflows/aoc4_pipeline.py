"""Safe, ordered execution entry point for the deterministic AOC-4 MVP."""

from collections import Counter
from typing import Iterable, Tuple

from domains.mca.evidence.document_intake_agent import process_document_intake
from domains.mca.evidence.evidence_extraction_agent import extract_all_aoc4_documents
from domains.mca.compliance.aoc4.validators import validate_aoc4
from core.models import ComplianceResult, Finding
from core.readiness_engine import build_compliance_result
from services.document_ai_integration import attach_shared_extraction


_DEADLINE_RULE_IDS = frozenset({
    "AOC4-DATE-OPC-001",
    "AOC4-DATE-REVISION-001",
    "AOC4-DATE-ADJOURNED-002",
    "AOC4-DATE-AGM-001",
    "AOC4-DATE-NO-AGM-001",
    "AOC4-DATE-UNKNOWN",
})

_MANDATORY_RULE_SLOTS = (
    frozenset({"AOC4-DOC-FINANCIAL_STATEMENTS"}),
    frozenset({"AOC4-DOC-BOARD_REPORT"}),
    frozenset({"AOC4-DOC-AUDITORS_REPORT"}),
    frozenset({"AOC4-DOC-NO-AGM"}),
    frozenset({"AOC4-DOC-EXTENSION"}),
    frozenset({"AOC4-DOC-NON-ADOPTION"}),
    frozenset({"AOC4-DATE-ADJOURNED-001"}),
    _DEADLINE_RULE_IDS,
    frozenset({"AOC4-XVAL-FS-COMPANY-001"}),
    frozenset({"AOC4-XVAL-FS-FY-001"}),
    frozenset({"AOC4-XVAL-FS-SIGNATORY-001"}),
    frozenset({"AOC4-XVAL-BR-SIGNATORY-001"}),
    frozenset({"AOC4-XVAL-AUDITOR-001"}),
    frozenset({"AOC4-XVAL-AUD-FRN-001"}),
    frozenset({"AOC4-XVAL-AUD-MEMBERSHIP-001"}),
    frozenset({"AOC4-XVAL-AUD-QUAL-001"}),
    frozenset({"AOC4-XVAL-AUD-BR-001"}),
    frozenset({"AOC4-XVAL-AUD-BR-ISSUE-001"}),
    frozenset({"AOC4-APP-GROUP-001"}),
    frozenset({"AOC4-DOC-AOC1-001"}),
    frozenset({"AOC4-XVAL-AOC1-001"}),
    frozenset({"AOC4-XVAL-AOC1-PARENT-001"}),
    frozenset({"AOC4-XVAL-AOC1-FY-001"}),
    frozenset({"AOC4-XVAL-AOC1-RELATIONSHIP-001"}),
    frozenset({"AOC4-DOCSTRUCT-FS-001"}),
    frozenset({"AOC4-DOCSTRUCT-BR-001"}),
    frozenset({"AOC4-DOCSTRUCT-AUD-001"}),
)


def evaluate_mandatory_rule_completeness(
    findings: Iterable[Finding],
) -> Tuple[bool, list, list]:
    rule_ids = [
        finding.rule_id
        for finding in findings
    ]
    counts = Counter(rule_ids)
    duplicates = sorted(
        rule_id
        for rule_id, count in counts.items()
        if count > 1
    )
    observed = set(rule_ids)
    missing_slots = [
        sorted(slot)
        for slot in _MANDATORY_RULE_SLOTS
        if not observed.intersection(slot)
    ]
    return not missing_slots and not duplicates, missing_slots, duplicates


def run_aoc4_pipeline(context) -> ComplianceResult:
    """Run intake, extraction, validation, and readiness in that order."""
    process_document_intake(context)
    extract_all_aoc4_documents(context)
    findings = validate_aoc4(context)
    complete, missing_slots, duplicates = (
        evaluate_mandatory_rule_completeness(findings)
    )
    result = build_compliance_result(
        compliance="AOC-4",
        findings=findings,
        all_mandatory_rules_evaluated=complete,
    )
    attach_shared_extraction(
        result,
        [document.file_path for document in context.documents if document.file_path],
        document_ids={document.file_path: document.document_id for document in context.documents if document.file_path},
    )
    result.metadata.update({
        "pipeline_phases": [
            "DOCUMENT_INTAKE",
            "EVIDENCE_EXTRACTION",
            "COMPLIANCE_VALIDATION",
            "READINESS_AGGREGATION",
        ],
        "mandatory_rules_complete": complete,
        "missing_rule_slots": missing_slots,
        "duplicate_rule_ids": duplicates,
    })
    return result
