"""Pure deterministic, context-independent evidence extraction for AOC-4."""

import re
from datetime import datetime
from typing import Dict, Iterable, List, Optional, Tuple

from core.models import ExtractedField


OPINION_UNMODIFIED = "UNMODIFIED"
OPINION_QUALIFIED = "QUALIFIED"
OPINION_ADVERSE = "ADVERSE"
OPINION_DISCLAIMER = "DISCLAIMER"
OPINION_UNKNOWN = "UNKNOWN"


def normalize_text(text: str) -> str:
    if not text:
        return ""
    replacements = {
        "\uFB01": "fi",
        "\uFB02": "fl",
        "\uFB00": "ff",
        "\uFB03": "ffi",
        "\uFB04": "ffl",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return " ".join(text.lower().split())


def _lines(page: dict) -> List[str]:
    return [
        line.strip()
        for line in page.get("text", "").splitlines()
        if line.strip()
    ]


def find_text_page(
    pages: Iterable[dict],
    search_value: str,
) -> Optional[int]:
    target = normalize_text(search_value)
    if not target:
        return None
    for page in pages:
        if target in normalize_text(page.get("text", "")):
            return page.get("page_number")
    return None


def detect_sections(
    text: str,
    known_sections: Iterable[str],
) -> List[str]:
    normalized = normalize_text(text)
    return [
        section
        for section in known_sections
        if normalize_text(section) in normalized
    ]


def find_section_pages(
    pages: Iterable[dict],
    sections: Iterable[str],
) -> Dict[str, Optional[int]]:
    return {
        section: find_text_page(pages, section)
        for section in sections
    }


_COMPANY_SUFFIX = re.compile(
    r"\b(?:private\s+limited|public\s+limited|limited|ltd\.?|llp|company)\b",
    re.IGNORECASE,
)
_COMPANY_EXCLUSIONS = (
    "financial statement",
    "balance sheet",
    "profit and loss",
    "auditor's report",
    "auditors report",
    "board's report",
    "directors' report",
    "chartered accountants",
)


def extract_company_name(
    pages: List[dict],
    source_document: str,
) -> ExtractedField:
    candidates = []
    for page_index, page in enumerate(pages):
        lines = _lines(page)
        for line_index, line in enumerate(lines):
            normalized = normalize_text(line)
            if (
                not _COMPANY_SUFFIX.search(line)
                or any(term in normalized for term in _COMPANY_EXCLUSIONS)
                or len(line) > 120
                or len(line.split()) < 2
            ):
                continue

            score = 0.72
            if page_index == 0:
                score += 0.12
            if line_index <= 8:
                score += 0.08
            nearby = " ".join(
                lines[max(0, line_index - 3):line_index + 4]
            )
            if any(
                term in normalize_text(nearby)
                for term in (
                    "financial statement",
                    "balance sheet",
                    "year ended",
                )
            ):
                score += 0.05
            candidates.append({
                "value": line.strip(" :-"),
                "page_number": page.get("page_number"),
                "raw_text": line,
                "confidence": min(score, 0.97),
            })

    candidates.sort(
        key=lambda item: item["confidence"],
        reverse=True,
    )
    if not candidates:
        return ExtractedField(
            field_name="company_name",
            value=None,
            source_document=source_document,
            confidence=0.0,
            extraction_method="title_region_company_candidate",
        )

    best = candidates[0]
    confidence = best["confidence"]
    distinct = {
        normalize_text(item["value"])
        for item in candidates
    }
    if len(distinct) > 1 and len(candidates) > 1:
        if best["confidence"] - candidates[1]["confidence"] < 0.10:
            confidence = min(confidence, 0.65)

    return ExtractedField(
        field_name="company_name",
        value=best["value"],
        source_document=source_document,
        confidence=confidence,
        page_number=best["page_number"],
        raw_text=best["raw_text"],
        extraction_method="title_region_company_candidate",
        candidate_values=candidates,
    )


_MONTHS = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}
_MONTH_PATTERN = "|".join(_MONTHS)
_DATE_PATTERNS = (
    re.compile(
        rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({_MONTH_PATTERN})"
        rf"\s*,?\s*(\d{{4}})\b",
        re.IGNORECASE,
    ),
    re.compile(
        rf"\b({_MONTH_PATTERN})\s+(\d{{1,2}})"
        rf"(?:st|nd|rd|th)?\s*,\s*(\d{{4}})\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b"),
)


def _parse_date_match(
    match: re.Match,
    pattern_index: int,
) -> Optional[str]:
    try:
        if pattern_index == 0:
            day, month_name, year = match.groups()
            month = _MONTHS[month_name.lower()]
        elif pattern_index == 1:
            month_name, day, year = match.groups()
            month = _MONTHS[month_name.lower()]
        else:
            day, month, year = match.groups()
        return datetime(
            int(year),
            int(month),
            int(day),
        ).date().isoformat()
    except (ValueError, KeyError):
        return None


def extract_financial_year_end(
    pages: List[dict],
    source_document: str,
) -> ExtractedField:
    candidates = []
    for page_index, page in enumerate(pages):
        lines = _lines(page)
        for line_index, line in enumerate(lines):
            window = " ".join(
                lines[max(0, line_index - 1):line_index + 2]
            )
            normalized_window = normalize_text(window)
            for pattern_index, pattern in enumerate(_DATE_PATTERNS):
                for match in pattern.finditer(line):
                    value = _parse_date_match(match, pattern_index)
                    if not value:
                        continue
                    score = 0.62
                    if any(
                        term in normalized_window
                        for term in (
                            "financial year ended",
                            "year ended",
                            "as at",
                        )
                    ):
                        score += 0.28
                    if page_index == 0:
                        score += 0.04
                    candidates.append({
                        "value": value,
                        "page_number": page.get("page_number"),
                        "raw_text": line,
                        "matched_text": match.group(0),
                        "confidence": min(score, 0.96),
                    })

    candidates.sort(
        key=lambda item: item["confidence"],
        reverse=True,
    )
    if not candidates:
        return ExtractedField(
            field_name="financial_year_end",
            value=None,
            source_document=source_document,
            confidence=0.0,
            extraction_method="financial_year_date_pattern",
        )

    best = candidates[0]
    top_values = {
        item["value"]
        for item in candidates
        if best["confidence"] - item["confidence"] < 0.10
    }
    confidence = (
        best["confidence"]
        if len(top_values) == 1
        else min(best["confidence"], 0.65)
    )
    return ExtractedField(
        field_name="financial_year_end",
        value=best["value"],
        source_document=source_document,
        confidence=confidence,
        page_number=best["page_number"],
        raw_text=best["raw_text"],
        extraction_method="financial_year_date_pattern",
        candidate_values=candidates,
    )


_DESIGNATION = re.compile(
    r"\b(?:whole[- ]time\s+director|managing\s+director|director|"
    r"chief\s+financial\s+officer|cfo|company\s+secretary)\b",
    re.IGNORECASE,
)
_PERSON_NAME = re.compile(
    r"^[A-Za-z][A-Za-z.'-]*(?:\s+[A-Za-z][A-Za-z.'-]*){1,5}$"
)


def extract_signatories(
    pages: List[dict],
    source_document: str,
) -> ExtractedField:
    candidates = []
    for page in pages:
        lines = _lines(page)
        for index, line in enumerate(lines):
            designation_match = _DESIGNATION.search(line)
            if not designation_match:
                continue
            for offset in (-1, -2, 1):
                candidate_index = index + offset
                if candidate_index < 0 or candidate_index >= len(lines):
                    continue
                name = lines[candidate_index].strip(" ,:-")
                if (
                    not _PERSON_NAME.fullmatch(name)
                    or _DESIGNATION.search(name)
                    or normalize_text(name).startswith((
                        "for and",
                        "chartered accountants",
                        "firm registration",
                    ))
                ):
                    continue
                score = 0.92 if offset == -1 else 0.78
                raw_span = "\n".join(
                    lines[
                        min(index, candidate_index):
                        max(index, candidate_index) + 1
                    ]
                )
                candidates.append({
                    "value": name,
                    "designation": designation_match.group(0),
                    "page_number": page.get("page_number"),
                    "raw_text": raw_span,
                    "confidence": score,
                })
                break

    unique = {}
    for candidate in candidates:
        key = normalize_text(candidate["value"])
        if (
            key not in unique
            or candidate["confidence"] > unique[key]["confidence"]
        ):
            unique[key] = candidate
    candidates = list(unique.values())
    confidence = min(
        (item["confidence"] for item in candidates),
        default=0.0,
    )
    return ExtractedField(
        field_name="signatory_names",
        value=[item["value"] for item in candidates],
        source_document=source_document,
        confidence=confidence,
        page_number=(
            candidates[0]["page_number"]
            if candidates
            else None
        ),
        raw_text=(
            candidates[0]["raw_text"]
            if candidates
            else None
        ),
        extraction_method="designation_proximity_name",
        candidate_values=candidates,
    )


def _extract_labeled_identifier(
    pages: List[dict],
    labels: str,
    field_name: str,
    source_document: str,
) -> ExtractedField:
    pattern = re.compile(
        labels + r"\s*[:.-]?\s*([A-Za-z0-9/-]+)",
        re.IGNORECASE,
    )
    for page in pages:
        for line in _lines(page):
            match = pattern.search(line)
            if match:
                candidate = {
                    "value": match.group(1),
                    "page_number": page.get("page_number"),
                    "raw_text": line,
                }
                return ExtractedField(
                    field_name=field_name,
                    value=match.group(1),
                    source_document=source_document,
                    confidence=0.96,
                    page_number=page.get("page_number"),
                    raw_text=line,
                    extraction_method="labeled_identifier",
                    candidate_values=[candidate],
                )
    return ExtractedField(
        field_name=field_name,
        value=None,
        source_document=source_document,
        confidence=0.0,
        extraction_method="labeled_identifier",
    )


def extract_auditor_identity(
    pages: List[dict],
    source_document: str,
) -> Dict[str, ExtractedField]:
    candidates = []
    for page in pages:
        lines = _lines(page)
        for index, line in enumerate(lines):
            if "chartered accountant" not in normalize_text(line):
                continue
            for offset in (-1, -2):
                candidate_index = index + offset
                if candidate_index < 0:
                    continue
                candidate = re.sub(
                    r"^for\s+",
                    "",
                    lines[candidate_index],
                    flags=re.IGNORECASE,
                ).strip(" ,:-")
                if 2 <= len(candidate.split()) and len(candidate) <= 120:
                    candidates.append({
                        "value": candidate,
                        "page_number": page.get("page_number"),
                        "raw_text": "\n".join(
                            lines[candidate_index:index + 1]
                        ),
                        "confidence": (
                            0.95
                            if offset == -1
                            else 0.80
                        ),
                    })
                    break

    candidates.sort(
        key=lambda item: item["confidence"],
        reverse=True,
    )
    if candidates:
        best = candidates[0]
        auditor_name = ExtractedField(
            field_name="auditor_name",
            value=best["value"],
            source_document=source_document,
            confidence=best["confidence"],
            page_number=best["page_number"],
            raw_text=best["raw_text"],
            extraction_method="chartered_accountant_signature_block",
            candidate_values=candidates,
        )
    else:
        auditor_name = ExtractedField(
            field_name="auditor_name",
            value=None,
            source_document=source_document,
            confidence=0.0,
            extraction_method="chartered_accountant_signature_block",
        )

    return {
        "auditor_name": auditor_name,
        "firm_registration_number": _extract_labeled_identifier(
            pages,
            r"(?:firm\s+registration\s+(?:number|no\.?|#)|frn)",
            "firm_registration_number",
            source_document,
        ),
        "membership_number": _extract_labeled_identifier(
            pages,
            r"(?:membership\s+(?:number|no\.?)|m\.?\s*no\.?)",
            "membership_number",
            source_document,
        ),
    }


_OPINION_PATTERNS: Tuple[
    Tuple[str, Tuple[str, ...]],
    ...,
] = (
    (
        OPINION_DISCLAIMER,
        (
            "disclaimer of opinion",
            "we do not express an opinion",
        ),
    ),
    (
        OPINION_ADVERSE,
        (
            "adverse opinion",
            "do not give a true and fair view",
        ),
    ),
    (
        OPINION_QUALIFIED,
        (
            "qualified opinion",
            "basis for qualified opinion",
            "except for the effects of",
        ),
    ),
    (
        OPINION_UNMODIFIED,
        (
            "unmodified opinion",
            "unqualified opinion",
            "give a true and fair view",
        ),
    ),
)


def classify_auditor_opinion(
    pages: List[dict],
    source_document: str,
) -> ExtractedField:
    matches = []
    for page in pages:
        for line in _lines(page):
            normalized = normalize_text(line)
            for opinion, phrases in _OPINION_PATTERNS:
                for phrase in phrases:
                    if phrase in normalized:
                        if (
                            phrase == "qualified opinion"
                            and "unqualified opinion" in normalized
                        ):
                            continue
                        if (
                            phrase == "give a true and fair view"
                            and "do not give a true and fair view" in normalized
                        ):
                            continue
                        matches.append({
                            "value": opinion,
                            "matched_phrase": phrase,
                            "page_number": page.get("page_number"),
                            "raw_text": line,
                            "confidence": (
                                0.96
                                if phrase in (
                                    "qualified opinion",
                                    "adverse opinion",
                                    "disclaimer of opinion",
                                    "unmodified opinion",
                                )
                                else 0.88
                            ),
                        })
                        break

    opinions = {
        match["value"]
        for match in matches
    }
    if len(opinions) != 1:
        return ExtractedField(
            field_name="auditor_opinion",
            value=OPINION_UNKNOWN,
            source_document=source_document,
            confidence=0.45 if matches else 0.0,
            page_number=(
                matches[0]["page_number"]
                if matches
                else None
            ),
            raw_text=(
                matches[0]["raw_text"]
                if matches
                else None
            ),
            extraction_method="positive_opinion_phrase",
            candidate_values=matches,
        )

    best = max(
        matches,
        key=lambda item: item["confidence"],
    )
    return ExtractedField(
        field_name="auditor_opinion",
        value=best["value"],
        source_document=source_document,
        confidence=best["confidence"],
        page_number=best["page_number"],
        raw_text=best["raw_text"],
        extraction_method="positive_opinion_phrase",
        candidate_values=matches,
    )


_MODIFIED_AUDIT_TERMS = (
    "qualification",
    "qualified opinion",
    "adverse opinion",
    "disclaimer of opinion",
    "reservation",
    "adverse remark",
    "auditor's remark",
    "auditors' remark",
)
_BOARD_RESPONSE_TERMS = (
    "board's response",
    "boards response",
    "board response",
    "directors' response",
    "directors response",
    "board's explanation",
    "boards explanation",
    "board explanation",
    "management response",
    "management explanation",
    "the board explains",
    "the directors explain",
)
_EXPLICIT_MISSING_RESPONSE_TERMS = (
    "no response has been provided",
    "no explanation has been provided",
    "board has not provided an explanation",
    "board has not provided a response",
    "without any board response",
    "without any explanation from the board",
)

_ISSUE_HEADING_TERMS = (
    "basis for qualified opinion",
    "basis for adverse opinion",
    "basis for disclaimer of opinion",
    "audit issue",
    "auditor observation",
    "auditor's observation",
)
_SECTION_END_TERMS = (
    "responsibilities of management",
    "auditor's responsibilities",
    "auditors responsibilities",
    "other information",
    "report on other legal",
)


def extract_modified_opinion_issues(
    pages: List[dict],
    source_document: str,
) -> ExtractedField:
    candidates = []
    for page in pages:
        lines = _lines(page)
        active = False
        for line in lines:
            normalized = normalize_text(line)
            if any(term in normalized for term in _ISSUE_HEADING_TERMS):
                active = True
                continue
            if active and any(
                term in normalized
                for term in _SECTION_END_TERMS
            ):
                active = False
                continue
            if active and len(line.split()) >= 4:
                candidates.append({
                    "value": line,
                    "page_number": page.get("page_number"),
                    "raw_text": line,
                    "confidence": 0.90,
                })

    return ExtractedField(
        field_name="modified_opinion_issues",
        value=[
            candidate["value"]
            for candidate in candidates
        ],
        source_document=source_document,
        confidence=min(
            (
                candidate["confidence"]
                for candidate in candidates
            ),
            default=0.0,
        ),
        page_number=(
            candidates[0]["page_number"]
            if candidates
            else None
        ),
        raw_text=(
            candidates[0]["raw_text"]
            if candidates
            else None
        ),
        extraction_method="modified_opinion_issue_section",
        candidate_values=candidates,
    )


def extract_board_issue_responses(
    pages: List[dict],
    source_document: str,
) -> ExtractedField:
    candidates = []
    explicitly_missing = None
    for page in pages:
        lines = _lines(page)
        active = False
        for line in lines:
            normalized = normalize_text(line)
            if any(
                term in normalized
                for term in _EXPLICIT_MISSING_RESPONSE_TERMS
            ):
                explicitly_missing = {
                    "value": None,
                    "page_number": page.get("page_number"),
                    "raw_text": line,
                    "confidence": 0.94,
                    "explicitly_missing": True,
                }
                continue
            if any(
                term in normalized
                for term in _BOARD_RESPONSE_TERMS
            ):
                active = True
                continue
            if active and any(
                term in normalized
                for term in _SECTION_END_TERMS
            ):
                active = False
                continue
            if active and len(line.split()) >= 4:
                candidates.append({
                    "value": line,
                    "page_number": page.get("page_number"),
                    "raw_text": line,
                    "confidence": 0.90,
                })

    if explicitly_missing and not candidates:
        return ExtractedField(
            field_name="board_issue_responses",
            value=[],
            source_document=source_document,
            confidence=0.94,
            page_number=explicitly_missing["page_number"],
            raw_text=explicitly_missing["raw_text"],
            extraction_method="explicit_missing_board_issue_response",
            candidate_values=[explicitly_missing],
        )

    return ExtractedField(
        field_name="board_issue_responses",
        value=[
            candidate["value"]
            for candidate in candidates
        ],
        source_document=source_document,
        confidence=min(
            (
                candidate["confidence"]
                for candidate in candidates
            ),
            default=0.0,
        ),
        page_number=(
            candidates[0]["page_number"]
            if candidates
            else None
        ),
        raw_text=(
            candidates[0]["raw_text"]
            if candidates
            else None
        ),
        extraction_method="board_response_section",
        candidate_values=candidates,
    )


def extract_board_response(
    pages: List[dict],
    source_document: str,
) -> ExtractedField:
    """Detect an independently stated Board response to audit remarks."""
    mentions = []
    for page in pages:
        lines = _lines(page)
        for index, line in enumerate(lines):
            window = "\n".join(
                lines[max(0, index - 2):index + 4]
            )
            normalized_window = normalize_text(window)
            if any(
                term in normalized_window
                for term in _EXPLICIT_MISSING_RESPONSE_TERMS
            ):
                candidate = {
                    "value": False,
                    "page_number": page.get("page_number"),
                    "raw_text": window,
                    "confidence": 0.94,
                }
                return ExtractedField(
                    field_name="auditor_qualification_response_present",
                    value=False,
                    source_document=source_document,
                    confidence=0.94,
                    page_number=page.get("page_number"),
                    raw_text=window,
                    extraction_method="explicit_missing_board_response",
                    candidate_values=[candidate],
                )

            has_audit_issue = any(
                term in normalized_window
                for term in _MODIFIED_AUDIT_TERMS
            )
            has_response = any(
                term in normalized_window
                for term in _BOARD_RESPONSE_TERMS
            )
            if has_audit_issue and has_response:
                mentions.append({
                    "value": True,
                    "page_number": page.get("page_number"),
                    "raw_text": window,
                    "confidence": 0.92,
                })
            elif has_audit_issue:
                mentions.append({
                    "value": None,
                    "page_number": page.get("page_number"),
                    "raw_text": window,
                    "confidence": 0.55,
                })

    positive = next(
        (
            candidate
            for candidate in mentions
            if candidate["value"] is True
        ),
        None,
    )
    if positive:
        return ExtractedField(
            field_name="auditor_qualification_response_present",
            value=True,
            source_document=source_document,
            confidence=positive["confidence"],
            page_number=positive["page_number"],
            raw_text=positive["raw_text"],
            extraction_method="audit_issue_board_response_window",
            candidate_values=mentions,
        )

    ambiguous = mentions[0] if mentions else None
    return ExtractedField(
        field_name="auditor_qualification_response_present",
        value=None,
        source_document=source_document,
        confidence=ambiguous["confidence"] if ambiguous else 0.0,
        page_number=ambiguous["page_number"] if ambiguous else None,
        raw_text=ambiguous["raw_text"] if ambiguous else None,
        extraction_method="audit_issue_board_response_window",
        candidate_values=mentions,
    )


_AOC1_PARENT_PATTERN = re.compile(
    r"(?:name\s+of\s+(?:the\s+)?parent\s+company|parent\s+company)"
    r"\s*[:.-]\s*(.+)$",
    re.IGNORECASE,
)
_AOC1_ENTITY_PATTERN = re.compile(
    r"(?:name\s+of\s+(?:the\s+)?)?"
    r"(subsidiary|associate|joint\s+venture)"
    r"(?:\s+(?:company|entity))?\s*[:.-]\s*(.+)$",
    re.IGNORECASE,
)


def extract_aoc1_evidence(
    pages: List[dict],
    source_document: str,
) -> Dict[str, ExtractedField]:
    parent_candidates = []
    entity_candidates = []
    for page in pages:
        for line in _lines(page):
            parent_match = _AOC1_PARENT_PATTERN.search(line)
            if parent_match:
                value = parent_match.group(1).strip(" .,:;-")
                if value:
                    parent_candidates.append({
                        "value": value,
                        "page_number": page.get("page_number"),
                        "raw_text": line,
                        "confidence": 0.94,
                    })

            entity_match = _AOC1_ENTITY_PATTERN.search(line)
            if entity_match:
                value = entity_match.group(2).strip(" .,:;-")
                if value:
                    entity_candidates.append({
                        "value": value,
                        "relationship_type": (
                            entity_match.group(1)
                            .upper()
                            .replace(" ", "_")
                        ),
                        "page_number": page.get("page_number"),
                        "raw_text": line,
                        "confidence": 0.94,
                    })

    unique_entities = {}
    for candidate in entity_candidates:
        key = normalize_text(candidate["value"])
        if key not in unique_entities:
            unique_entities[key] = candidate
    entity_candidates = list(unique_entities.values())

    if parent_candidates:
        parent = parent_candidates[0]
        parent_field = ExtractedField(
            field_name="parent_company_name",
            value=parent["value"],
            source_document=source_document,
            confidence=parent["confidence"],
            page_number=parent["page_number"],
            raw_text=parent["raw_text"],
            extraction_method="aoc1_labeled_parent_company",
            candidate_values=parent_candidates,
        )
    else:
        parent_field = extract_company_name(
            pages,
            source_document,
        )
        parent_field.field_name = "parent_company_name"
        parent_field.extraction_method = "aoc1_title_company_candidate"

    financial_year = extract_financial_year_end(
        pages,
        source_document,
    )
    financial_year.field_name = "financial_year_end"

    entity_confidence = min(
        (
            candidate["confidence"]
            for candidate in entity_candidates
        ),
        default=0.0,
    )
    entities_field = ExtractedField(
        field_name="group_entity_names",
        value=[
            candidate["value"]
            for candidate in entity_candidates
        ],
        source_document=source_document,
        confidence=entity_confidence,
        page_number=(
            entity_candidates[0]["page_number"]
            if entity_candidates
            else None
        ),
        raw_text=(
            entity_candidates[0]["raw_text"]
            if entity_candidates
            else None
        ),
        extraction_method="aoc1_labeled_group_entities",
        candidate_values=entity_candidates,
    )
    return {
        "parent_company_name": parent_field,
        "financial_year_end": financial_year,
        "group_entity_names": entities_field,
    }
