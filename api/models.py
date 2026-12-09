"""Typed HTTP request contracts. Legal decisions remain in existing services."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator


class CompanyRequest(BaseModel):
    workspace_id: str | None = None
    name: str = Field(min_length=1, max_length=200)
    cin: str | None = Field(default=None, max_length=32)
    financial_year_start: str | None = None
    financial_year_end: str | None = None
    context: dict[str, Any] = Field(default_factory=dict)

    @field_validator("financial_year_start", "financial_year_end")
    @classmethod
    def valid_date(cls, value):
        if value is not None and date.fromisoformat(value).isoformat() != value:
            raise ValueError("Dates must use YYYY-MM-DD")
        return value

    @model_validator(mode="after")
    def chronological_period(self):
        if (self.financial_year_start and self.financial_year_end
                and self.financial_year_start > self.financial_year_end):
            raise ValueError("Financial year end must not precede start")
        return self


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
    provider: str = "ollama"


class LegalSearchRequest(BaseModel):
    question: str = Field(min_length=1)
    module: str | None = None
    rule_id: str | None = None
    source_ids: list[str] = Field(default_factory=list)
    top_k: int = Field(default=5, ge=1, le=10)

