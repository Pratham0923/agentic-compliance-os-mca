"""Compatibility entry points for the auditable human approval service."""

from services.human_approval_service import (
    HumanApprovalService, record_human_action, request_human_review,
)

__all__ = ["HumanApprovalService", "record_human_action", "request_human_review"]
