"""Local-only Ollama adapter; compliance decisions stay in deterministic tools."""

from __future__ import annotations

import ipaddress
from http.client import HTTPException
import json
import math
import os
import re
from typing import Any, Mapping, Sequence
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from uuid import uuid4

from llm.base import LLMConfigurationError, LLMMalformedResponseError, LLMProvider, LLMProviderError
from llm.models import LLMMessage, LLMResponse, ToolCall, ToolDefinition


OLLAMA_UNAVAILABLE_MESSAGE = (
    "Ollama is unavailable. Please start Ollama and ensure qwen3:4b is installed.")


class OllamaUnavailableError(LLMProviderError):
    """Safe public error: never include server bodies or conversation contents."""

    def __init__(self):
        super().__init__(OLLAMA_UNAVAILABLE_MESSAGE)


class _NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # A local endpoint must never redirect conversation data off-device.
        return None


def _local_url(value: str) -> str:
    try:
        parsed = urlsplit(value)
        host = parsed.hostname
        if (parsed.scheme not in {"http", "https"} or not host
                or parsed.username is not None or parsed.password is not None
                or parsed.path not in {"", "/"} or parsed.query or parsed.fragment):
            raise ValueError
        # Resolve localhost ourselves: no DNS lookup/rebinding or proxy routing.
        address = ipaddress.ip_address("127.0.0.1" if host.lower() == "localhost" else host)
        if not address.is_loopback or "%" in host:
            raise ValueError
        port = parsed.port
        if port is not None and not 1 <= port <= 65535:
            raise ValueError
        host = f"[{address}]" if address.version == 6 else str(address)
        return f"{parsed.scheme}://{host}" + (f":{port}" if port is not None else "")
    except (ValueError, TypeError):
        raise LLMConfigurationError("OLLAMA_BASE_URL must be a loopback HTTP(S) origin") from None


def _visible_content(content: str) -> str:
    # Native thinking is discarded separately. Also handle older templates that
    # put tagged reasoning in content, including truncated/unclosed think blocks.
    content = re.sub(r"<think\b[^>]*>.*?</think\s*>", "", content, flags=re.I | re.S)
    content = re.sub(r"<think\b[^>]*>.*\Z", "", content, flags=re.I | re.S)
    if re.search(r"</think\s*>", content, flags=re.I):
        content = re.split(r"</think\s*>", content, flags=re.I)[-1]
    return content.strip()


def _tool_content(content: str) -> str:
    """Project verbose finding records for the small local context window.

    Full results remain in the agent history/store. Only the model-facing copy
    drops evidence metadata and successful checks when a collection is large.
    Statuses and messages are copied from tools, never inferred or recalculated.
    """
    try:
        payload = json.loads(content)
        data = payload.get("data", {})
        key = "items" if data.get("kind") == "findings" else "findings"
        rows = data.get(key)
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            return content
        fields = {"finding_id", "canonical_id", "compliance", "rule_id", "title",
                  "status", "severity", "message", "remediation"}
        compact = [{k: v for k, v in row.items() if k in fields} for row in rows]
        if len(json.dumps(compact)) > 10000:
            retained = [row for row in compact if row.get("status") not in {"PASS", "NOT_APPLICABLE"}]
            data["omitted_successful_checks"] = len(compact) - len(retained)
            compact = retained
        data[key] = compact
        data["presentation_note"] = (
            "Finding fields copied from deterministic results; evidence metadata omitted. "
            "Any omitted successful checks are counted separately; do not infer their details.")
        return json.dumps(payload, ensure_ascii=False)
    except (ValueError, TypeError, AttributeError):
        return content


def _authoritative_explanation(messages: Sequence[LLMMessage]) -> LLMResponse | None:
    """Render compliance facts without permitting invented model conclusions.

    Qwen reasons about intent and selects tools; tools supply authoritative wording.
    Reusing it also avoids a redundant inference request on the local GPU.
    """
    if not messages or messages[-1].role != "tool":
        return None
    message = messages[-1]
    legal_tools = {"get_legal_basis", "search_legal_sources", "explain_finding_with_sources", "get_rule_source"}
    fact_tools = {"get_assessment_summary", "assess_compliance", "check_esic_contribution",
                  "get_findings", "get_module_result", "get_critic_result", "get_workflow_status",
                  "get_missing_evidence", "get_report"}
    if message.name not in legal_tools | fact_tools | {"get_remediation"}:
        return None
    try:
        payload = json.loads(message.content)
        if not payload.get("ok"):
            return None
        data = payload["data"]
        if message.name in legal_tools:
            lines = [data["status"], data["explanation"]]
            for citation in data.get("citations", []):
                lines.append("Source: " + citation["source_title"] + " (" + citation["source_id"] + ")")
                location = citation.get("section_or_rule") or citation.get("location")
                if location:
                    lines.append(str(location))
                if citation.get("quoted_passage"):
                    lines.append(citation["quoted_passage"])
        elif message.name == "get_remediation":
            lines = ["Corrective actions returned by the deterministic workflow:"]
            for item in data["items"]:
                lines.append(f"\n{item['module']} — {item['priority']}: {item['issue']}")
                lines.append(item["required_action"])
                lines.append("Owner: " + item["human_role"])
                if item.get("evidence_needed"):
                    lines.append("Evidence needed: " + "; ".join(item["evidence_needed"]))
            if not data["items"]:
                lines.append("No corrective actions were returned.")
        else:
            # Presentation only: no statutory decisions, arithmetic or extraction.
            # Preserve every returned value; suppress verbose evidence metadata.
            data = json.loads(_tool_content(message.content))["data"]
            rows_key = "items" if data.get("kind") == "findings" else "findings"
            if isinstance(data.get(rows_key), list):
                rows = data[rows_key]
                actionable = [r for r in rows if r.get("status") not in {"PASS", "NOT_APPLICABLE"}]
                data[rows_key] = actionable
                data["omitted_successful_checks"] = data.get("omitted_successful_checks", 0) + len(rows) - len(actionable)
            lines = ["The deterministic tools returned:"] + _fact_lines(data)
        return LLMResponse("\n".join(lines), metadata={"provider": "ollama", "source": "authoritative_tool"})
    except (KeyError, TypeError, ValueError, AttributeError):
        raise LLMMalformedResponseError("The tool returned an invalid authoritative explanation") from None


def _fact_lines(value: Any, depth: int = 0) -> list[str]:
    """Readable labels and verbatim values, without a model's added assertions."""
    indent = "  " * depth
    if isinstance(value, dict):
        lines = []
        for key, item in value.items():
            if key in {"presentation_note", "authoritative", "kind"}:
                continue
            label = key.replace("_", " ").capitalize()
            if isinstance(item, (dict, list)):
                lines.append(f"{indent}{label}:")
                lines.extend(_fact_lines(item, depth + 1))
            else:
                lines.append(f"{indent}{label}: {item if item is not None else 'Not supplied'}")
        return lines
    if isinstance(value, list):
        lines = []
        for item in value:
            lines.extend(_fact_lines(item, depth))
            lines.append("")
        return lines or [indent + "None returned."]
    return [indent + str(value)]


class OllamaProvider(LLMProvider):
    def __init__(self, *, model: str | None = None, base_url: str | None = None,
                 timeout: float | None = None):
        self.model = model or os.getenv("OLLAMA_MODEL") or "qwen3:4b"
        if self.model.lower().endswith((":cloud", "-cloud")):
            raise LLMConfigurationError("Ollama requires an installed local model, not a cloud model")
        self.base_url = _local_url(base_url or os.getenv("OLLAMA_BASE_URL") or "http://127.0.0.1:11434")
        try:
            self.timeout = float(timeout if timeout is not None else os.getenv("OLLAMA_TIMEOUT", "180"))
            if not math.isfinite(self.timeout) or self.timeout <= 0:
                raise ValueError
        except (ValueError, TypeError):
            raise LLMConfigurationError("OLLAMA_TIMEOUT must be a positive finite number of seconds") from None
        self._opener = build_opener(ProxyHandler({}), _NoRedirects())

    @staticmethod
    def _messages(messages: Sequence[LLMMessage]) -> list[dict[str, Any]]:
        result = []
        for message in messages:
            item = {"role": message.role, "content": (
                _tool_content(message.content) if message.role == "tool" else message.content)}
            if message.tool_calls:
                item["tool_calls"] = [{"type": "function", "function": {
                    "name": call.name, "arguments": dict(call.arguments)}} for call in message.tool_calls]
            if message.role == "tool":
                item["tool_name"] = message.name or "tool"
            result.append(item)
        return result

    def generate(self, messages: Sequence[LLMMessage], tools: Sequence[ToolDefinition] | None = None,
                 config: Mapping[str, Any] | None = None) -> LLMResponse:
        # Include every successful parallel tool result, not just the last one.
        tool_tail = []
        for message in reversed(messages):
            if message.role != "tool":
                break
            tool_tail.append(message)
        explanations = [_authoritative_explanation([m]) for m in reversed(tool_tail)]
        if explanations and all(explanations):
            return LLMResponse("\n\n".join(r.content for r in explanations),
                               metadata={"provider": "ollama", "source": "authoritative_tool"})
        config = dict(config or {})
        payload = {
            "model": self.model, "messages": self._messages(messages), "stream": False,
            "think": config.get("think", True), "keep_alive": "5m",
            "options": {"temperature": 0.1, "num_ctx": 8192},
        }
        if tools:
            payload["tools"] = [{"type": "function", "function": {
                "name": tool.name, "description": tool.description,
                "parameters": dict(tool.input_schema)}} for tool in tools]
        request = Request(self.base_url + "/api/chat", data=json.dumps(payload).encode("utf-8"),
                          headers={"Content-Type": "application/json"}, method="POST")
        try:
            with self._opener.open(request, timeout=self.timeout) as response:
                data = json.load(response)
        except HTTPError as exc:
            exc.close()
            raise OllamaUnavailableError() from None
        except (URLError, OSError, TimeoutError, HTTPException):
            raise OllamaUnavailableError() from None
        except (ValueError, UnicodeError):
            raise LLMMalformedResponseError("Ollama returned invalid JSON") from None
        result = self._response(data)
        if tool_tail and not result.tool_calls:
            # The model may recover from tool errors or inspect a catalog, but it
            # must not invent a compliance answer from an error/catalog response.
            return LLMResponse("\n\n".join(
                explanation.content if explanation else "Tool result:\n" + _tool_content(message.content)
                for message, explanation in zip(reversed(tool_tail), explanations)),
                metadata={"provider": "ollama", "source": "authoritative_tool"})
        return result

    @staticmethod
    def _response(data: Any) -> LLMResponse:
        try:
            if not isinstance(data, dict) or data.get("error") or data.get("done") is not True:
                raise ValueError
            message = data["message"]
            if not isinstance(message, dict) or message.get("role") != "assistant":
                raise ValueError
            content = message.get("content", "")
            if not isinstance(content, str):
                raise ValueError
            content = _visible_content(content)
            native_calls = message.get("tool_calls", [])
            if not isinstance(native_calls, list):
                raise ValueError
            calls = []
            for native in native_calls:
                function = native["function"]
                name, arguments = function["name"], function["arguments"]
                if not isinstance(name, str) or not name.strip() or not isinstance(arguments, dict):
                    raise ValueError
                # Ollama identifies tool results by name; neutral history still
                # needs unique call IDs for auditing and provider interoperability.
                calls.append(ToolCall(f"ollama-{uuid4().hex}", name, arguments))
            if not content and not calls:
                raise ValueError
            if data.get("done_reason") == "length":
                raise ValueError  # Do not present an incomplete explanation/tool call.
            return LLMResponse(content, tuple(calls), "TOOL_CALL" if calls else "STOP",
                               {"provider": "ollama"})
        except (KeyError, TypeError, ValueError):
            raise LLMMalformedResponseError("Ollama returned an invalid or incomplete chat response") from None
