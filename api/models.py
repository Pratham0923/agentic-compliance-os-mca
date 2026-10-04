"""Typed HTTP request contracts. Legal decisions remain in existing services."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class CompanyRequest(BaseModel):
    workspace_id: str | None = None
    name: str = Field(min_length=1, max_length=200)
    cin: str | None = Field(default=None, max_length=32)
    financial_year_start: str | None = None
    financial_year_end: str | None = None
    context: dict[str, Any] = Field(default_factory=dict)


class AssessmentRequest(BaseModel):
    workspace_id: str
    domain: str = "MCA"
    requested_compliances: list[str] | None = None
    module_contexts: dict[str, dict[str, Any]] = Field(default_factory=dict)
    use_demo_data: bool = False
    demo_case: str = "compliant"


class ApprovalRequest(BaseModel):
    action: str
    reviewer_id: str = Field(min_length=1)
    recorded_at: datetime
    reason: str = Field(min_length=1)
    affected_modules: list[str] = Field(default_factory=list)
    requested_evidence: list[str] = Field(default_factory=list)


class ChatRequest(BaseModel):
    workspace_id: str
    message: str = Field(min_length=1)
    provider: str = "local"


class LegalSearchRequest(BaseModel):
    question: str = Field(min_length=1)
    module: str | None = None
    rule_id: str | None = None
    source_ids: list[str] = Field(default_factory=list)
    top_k: int = Field(default=5, ge=1, le=10)

