"""Backward-compatible import surface for structured Phase H reports."""

from agents.report_agent import (
    DISCLAIMER, generate_report, report_to_dict, report_to_json, report_to_markdown,
)

__all__ = ["DISCLAIMER", "generate_report", "report_to_dict", "report_to_json", "report_to_markdown"]
