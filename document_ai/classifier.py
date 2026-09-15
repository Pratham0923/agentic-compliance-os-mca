"""Conservative, compliance-neutral document type classification."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

from .models import PageExtraction, Provenance


DOCUMENT_TYPES = (
    "AOC4", "FINANCIAL_STATEMENTS", "BOARD_REPORT", "AUDITOR_REPORT",
    "MGT7", "MGT7A", "ADT1", "AUDITOR_CONSENT",
    "AUDITOR_ELIGIBILITY_CERTIFICATE", "AGM_NOTICE", "AGM_MINUTES",
    "ATTENDANCE_REGISTER", "MOA", "AOA", "ALTERED_MOA", "ALTERED_AOA",
    "RESOLUTION", "GOVERNMENT_ORDER", "UNKNOWN",
)


@dataclass(frozen=True)
class ClassificationEvidence:
    signal: str
    page_number: int | None = None
    provenance: Provenance | None = None


@dataclass(frozen=True)
class ClassificationCandidate:
    document_type: str
    confidence: float
    supporting_evidence: tuple[ClassificationEvidence, ...] = ()


@dataclass(frozen=True)
class DocumentClassification:
    predicted_type: str
    confidence: float | None
    candidate_types: tuple[ClassificationCandidate, ...] = ()
    supporting_evidence: tuple[ClassificationEvidence, ...] = ()


_SIGNALS: tuple[tuple[str, tuple[str, ...], float], ...] = (
    ("AOC4", (r"\bAOC\s*[- ]?4\b", r"FORM\s+AOC4"), .95),
    ("MGT7A", (r"\bMGT\s*[- ]?7A\b",), .95),
    ("MGT7", (r"\bMGT\s*[- ]?7\b",), .95),
    ("ADT1", (r"\bADT\s*[- ]?1\b",), .95),
    ("FINANCIAL_STATEMENTS", (r"BALANCE SHEET", r"STATEMENT OF PROFIT AND LOSS"), .86),
    ("BOARD_REPORT", (r"BOARD(?:['’]?S)? REPORT", r"DIRECTORS['’]? REPORT"), .92),
    ("AUDITOR_REPORT", (r"INDEPENDENT AUDITOR(?:'S|’S)? REPORT", r"AUDITOR['’]?S REPORT"), .92),
    ("AUDITOR_CONSENT", (r"AUDITOR['’]?S? CONSENT", r"CONSENT TO ACT AS AUDITOR"), .88),
    ("AUDITOR_ELIGIBILITY_CERTIFICATE", (r"ELIGIBILITY CERTIFICATE",), .88),
    ("AGM_NOTICE", (r"NOTICE OF (?:THE )?ANNUAL GENERAL MEETING", r"AGM NOTICE"), .88),
    ("AGM_MINUTES", (r"MINUTES OF (?:THE )?ANNUAL GENERAL MEETING", r"AGM MINUTES"), .88),
    ("ATTENDANCE_REGISTER", (r"ATTENDANCE REGISTER", r"REGISTER OF ATTENDANCE"), .88),
    ("ALTERED_MOA", (r"ALTERED MEMORANDUM", r"ALTERATION OF MEMORANDUM"), .86),
    ("ALTERED_AOA", (r"ALTERED ARTICLES", r"ALTERATION OF ARTICLES"), .86),
    ("MOA", (r"MEMORANDUM OF ASSOCIATION", r"MEMORANDUM OF ASSOCIATION"), .84),
    ("AOA", (r"ARTICLES OF ASSOCIATION",), .84),
    ("GOVERNMENT_ORDER", (r"(?:CENTRAL|STATE) GOVERNMENT ORDER", r"NCLT ORDER", r"CAG ORDER"), .84),
    ("RESOLUTION", (r"BOARD RESOLUTION", r"SPECIAL RESOLUTION", r"ORDINARY RESOLUTION"), .80),
)


def classify_document(
    pages: tuple[PageExtraction, ...] | list[PageExtraction],
    *,
    file_name: str | None = None,
    minimum_confidence: float = .55,
) -> DocumentClassification:
    scores: dict[str, list[ClassificationEvidence]] = {}
    for page in pages:
        text = page.raw_text
        heading_text = "\n".join(
            block.text for block in page.text_blocks if "heading" in block.hints
        )
        for document_type, patterns, score in _SIGNALS:
            for pattern in patterns:
                match = re.search(pattern, text, re.I)
                if match:
                    heading_match = re.search(pattern, heading_text, re.I)
                    evidence = ClassificationEvidence(
                        signal=(
                            f"heading:{heading_match.group(0)}"
                            if heading_match
                            else match.group(0)
                        ),
                        page_number=page.page_number,
                        provenance=(page.text_blocks[0].provenance if page.text_blocks else None),
                    )
                    scores.setdefault(document_type, []).append(evidence)
                    break
    if not scores and file_name:
        name = Path(file_name).stem.upper()
        for document_type, patterns, score in _SIGNALS:
            if any(re.search(pattern, name, re.I) for pattern in patterns):
                scores.setdefault(document_type, []).append(
                    ClassificationEvidence(signal=f"filename:{file_name}")
                )
                break
    candidates = []
    for document_type, evidence in scores.items():
        base = next(score for kind, _, score in _SIGNALS if kind == document_type)
        filename_only = len(evidence) == 1 and evidence[0].signal.startswith("filename:")
        heading_bonus = .03 if any(item.signal.startswith("heading:") for item in evidence) else 0
        confidence = .35 if filename_only else min(0.99, base + heading_bonus + min(.04, .01 * (len(evidence) - 1)))
        candidates.append(ClassificationCandidate(document_type, confidence, tuple(evidence)))
    candidates.sort(key=lambda candidate: (-candidate.confidence, candidate.document_type))
    if not candidates:
        return DocumentClassification("UNKNOWN", None, ())
    top = candidates[0]
    ambiguous = len(candidates) > 1 and top.confidence - candidates[1].confidence < .08
    if top.confidence < minimum_confidence or ambiguous:
        return DocumentClassification(
            "UNKNOWN", top.confidence, tuple(candidates), top.supporting_evidence
        )
    return DocumentClassification(
        top.document_type, top.confidence, tuple(candidates), top.supporting_evidence
    )
