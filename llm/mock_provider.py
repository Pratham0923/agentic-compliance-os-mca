"""Deterministic providers for tests and the offline conversational demo."""

from __future__ import annotations

import json
import re
from collections import deque
from typing import Mapping, Sequence

from llm.base import LLMProvider, LLMProviderError
from llm.models import LLMMessage, LLMResponse, ToolCall, ToolDefinition


class MockProvider(LLMProvider):
    """Return a scripted response sequence and record every request."""

    def __init__(self, responses: Sequence[LLMResponse | Exception]):
        self.responses = deque(responses)
        self.requests: list[tuple[LLMMessage, ...]] = []

    def generate(self, messages, tools=None, config=None):
        self.requests.append(tuple(messages))
        if not self.responses:
            raise LLMProviderError("Mock response sequence exhausted")
        response = self.responses.popleft()
        if isinstance(response, Exception):
            raise response
        return response


class DeterministicDemoProvider(LLMProvider):
    """Small offline intent fixture; it contains no compliance decisions."""

    MODULES = ("AOC4", "MGT7", "ADT1", "AGM", "MOA", "AOA")

    def generate(self, messages, tools=None, config=None):
        last = messages[-1]
        if last.role == "tool":
            payload = json.loads(last.content)
            data = payload.get("data", {})
            if last.name == "assess_compliance":
                missing = data.get("missing_input", [])
                if missing:
                    return LLMResponse(
                        f"The deterministic assessment is {data.get('overall_readiness')}. "
                        f"I still need: {', '.join(missing)}. Assessment reference: {data.get('assessment_id')}.")
                blockers = data.get("blocking_findings", [])
                detail = ""
                if blockers:
                    first = blockers[0]
                    detail = f" {first.get('canonical_id')} is blocking readiness: {first.get('message')}"
                return LLMResponse(
                    f"Your deterministic assessment is {data.get('overall_readiness')}.{detail} "
                    f"Assessment reference: {data.get('assessment_id')}.")
            if last.name == "get_remediation":
                actions = data.get("items", [])
                selected = next((item for item in actions if item.get("blocking")), None)
                selected = selected or (actions[0] if actions else None)
                explanation = selected.get("required_action") if selected else "No remediation actions were returned."
                return LLMResponse(explanation)
            if last.name == "get_missing_evidence":
                missing = [item.get("requirement") for item in data.get("items", [])]
                return LLMResponse("Missing evidence: " + (", ".join(map(str, missing)) if missing else "none identified."))
            if last.name in {"get_legal_basis", "search_legal_sources", "explain_finding_with_sources", "get_rule_source"}:
                citations = data.get("citations", [])
                if data.get("status") == "INSUFFICIENT_LEGAL_SOURCE":
                    return LLMResponse("INSUFFICIENT_LEGAL_SOURCE")
                if citations:
                    first = citations[0]
                    return LLMResponse(
                        f"{data.get('explanation')}\nSource: {first.get('source_title')} "
                        f"({first.get('source_id')}), {first.get('section_or_rule') or first.get('location')}.")
                return LLMResponse(data.get("explanation", "No authoritative citation was retrieved."))
            return LLMResponse(json.dumps(data, sort_keys=True))
        text = last.content.upper()
        call = None
        if any(token in text for token in ("LEGAL BASIS", "STATUTORY", "LEGAL SOURCE", "WHAT RULE")):
            call = ("get_legal_basis", {})
        elif "WHICH" in text or "SUPPORT" in text:
            call = ("list_supported_compliances", {"domain": "MCA"})
        elif "FIX" in text or "REMEDIATION" in text:
            call = ("get_remediation", {})
        elif "MISSING" in text or "DOCUMENT" in text:
            call = ("get_missing_evidence", {})
        elif "CURRENT" in text or "SHOW" in text or "STATUS" in text:
            call = ("get_assessment_summary", {})
        else:
            requested = [module for module in self.MODULES
                         if re.search(rf"\b{module.replace('7', '[- ]?7')}\b", text)]
            call = ("assess_compliance", {"domain": "MCA", "requested_compliances": requested or None})
        return LLMResponse(tool_calls=(ToolCall("demo-1", call[0], call[1]),), finish_reason="TOOL_CALL")
