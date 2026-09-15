"""Typed, immutable Legal RAG contracts."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Mapping

from core.compliance_domains import ComplianceDomain


class SourceAuthorityClass(str, Enum):
    AUTHORITATIVE = "AUTHORITATIVE"
    EXPLANATORY = "EXPLANATORY"
    UNAVAILABLE_UNVERIFIED = "UNAVAILABLE_UNVERIFIED"


class RetrievalStatus(str, Enum):
    GROUNDED = "GROUNDED"
    INSUFFICIENT_LEGAL_SOURCE = "INSUFFICIENT_LEGAL_SOURCE"
    LEGAL_SOURCE_REVIEW_REQUIRED = "LEGAL_SOURCE_REVIEW_REQUIRED"


@dataclass(frozen=True)
class LegalSource:
    source_id: str
    title: str
    source_type: str
    issuing_authority: str
    authority_class: SourceAuthorityClass
    source_path: str | None = None
    source_url: str | None = None
    source_aliases: tuple[str, ...] = ()
    modules: tuple[str, ...] = ()
    version: str | None = None
    source_date: str | None = None
    effective_from: str | None = None
    effective_to: str | None = None
    sha256: str | None = None
    status: str | None = None
    limits: str | None = None
    metadata: Mapping[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class LegalChunk:
    chunk_id: str
    source_id: str
    title: str
    source_type: str
    issuing_authority: str
    authority_class: SourceAuthorityClass
    exact_text: str
    section_or_rule: str | None = None
    page: int | None = None
    location: str | None = None
    source_path: str | None = None
    source_date: str | None = None
    version: str | None = None
    effective_from: str | None = None
    effective_to: str | None = None
    modules: tuple[str, ...] = ()
    source_aliases: tuple[str, ...] = ()


@dataclass(frozen=True)
class LegalCitation:
    source_id: str
    source_title: str
    authority: str
    authority_class: SourceAuthorityClass
    section_or_rule: str | None
    page: int | None
    location: str | None
    quoted_passage: str
    source_path: str | None
    source_date: str | None = None
    effective_from: str | None = None
    effective_to: str | None = None


@dataclass(frozen=True)
class RetrievalQuery:
    text: str
    domain: ComplianceDomain | str = ComplianceDomain.MCA
    compliance_id: str | None = None
    rule_id: str | None = None
    source_ids: tuple[str, ...] = ()
    top_k: int = 5
    authoritative_only: bool = True


@dataclass(frozen=True)
class ScoredChunk:
    chunk: LegalChunk
    score: float
    signals: tuple[str, ...] = ()


@dataclass(frozen=True)
class RetrievalResult:
    query: RetrievalQuery
    status: RetrievalStatus
    chunks: tuple[ScoredChunk, ...] = ()
    citations: tuple[LegalCitation, ...] = ()
    message: str = ""
    version_conflicts: tuple[str, ...] = ()


@dataclass(frozen=True)
class GroundedExplanation:
    status: RetrievalStatus
    explanation: str
    citations: tuple[LegalCitation, ...] = ()
    retrieval: RetrievalResult | None = None
    mode: str = "DETERMINISTIC_TEMPLATE"
    deterministic_result_unchanged: bool = True


@dataclass(frozen=True)
class IngestionIssue:
    code: str
    message: str
    source_id: str | None = None
    path: str | None = None
