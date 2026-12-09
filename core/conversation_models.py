"""Provider-neutral conversational state and privacy-safe audit contracts."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Mapping
from uuid import uuid4

from core.compliance_domains import ComplianceDomain


@dataclass
class ConversationSession:
    session_id: str = field(default_factory=lambda: uuid4().hex)
    selected_domain: ComplianceDomain = ComplianceDomain.MCA
    company_context: Any = None
    module_contexts: Mapping[str, Any] = field(default_factory=dict)
    documents: tuple[Any, ...] | list[Any] = ()
    module_options: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    configuration: Mapping[str, Any] = field(default_factory=dict)
    current_assessment_id: str | None = None
    requested_modules: tuple[str, ...] = ()
    recent_tool_results: list[Mapping[str, Any]] = field(default_factory=list)
    missing_input: tuple[str, ...] = ()
    document_audit_trail: tuple[Any, ...] = ()


@dataclass(frozen=True)
class ToolAuditEvent:
    sequence: int
    session_id: str
    event_type: str
    tool_name: str | None = None
    arguments_summary: Mapping[str, Any] = field(default_factory=dict)
    result_status: str | None = None
    error: str | None = None
    model_response: str | None = None
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass(frozen=True)
class ConversationReply:
    text: str
    session_id: str
    assessment_id: str | None
    tool_calls: tuple[str, ...] = ()
    error: str | None = None
