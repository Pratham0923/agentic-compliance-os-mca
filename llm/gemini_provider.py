"""Optional Gemini provider implemented behind the neutral LLM contract."""

from __future__ import annotations

import os
from typing import Any, Mapping, Sequence

from llm.base import LLMConfigurationError, LLMMalformedResponseError, LLMProvider, LLMProviderError
from llm.models import LLMMessage, LLMResponse, ToolCall, ToolDefinition


class GeminiProvider(LLMProvider):
    """Thin adapter for the optional ``google-genai`` package.

    Credentials and the Flash-class model name are always supplied by
    environment or constructor configuration.
    """

    def __init__(self, *, api_key: str | None = None, model: str | None = None, client=None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.model = model or os.getenv("GEMINI_MODEL") or "gemini-2.0-flash"
        if client is not None:
            self._client = client
            return
        if not self.api_key:
            raise LLMConfigurationError("GEMINI_API_KEY is not configured")
        try:
            from google import genai
        except ImportError:
            raise LLMConfigurationError(
                "Gemini provider requires the optional 'google-genai' package") from None
        self._client = genai.Client(api_key=self.api_key)

    @staticmethod
    def _contents(messages: Sequence[LLMMessage]):
        contents = []
        for message in messages:
            if message.role == "system":
                continue
            role = ("model" if message.role == "assistant" else
                    "tool" if message.role == "tool" else "user")
            if message.role == "tool":
                parts = [{"function_response": {
                    "name": message.name or "tool", "response": {"result": message.content}}}]
            elif message.tool_calls:
                parts = [{"function_call": {"name": call.name, "args": dict(call.arguments)}}
                         for call in message.tool_calls]
            else:
                parts = [{"text": message.content}]
            contents.append({"role": role, "parts": parts})
        return contents

    def generate(self, messages: Sequence[LLMMessage], tools: Sequence[ToolDefinition] | None = None,
                 config: Mapping[str, Any] | None = None) -> LLMResponse:
        system = "\n".join(message.content for message in messages if message.role == "system")
        declarations = [{"name": item.name, "description": item.description,
                         "parameters": dict(item.input_schema)} for item in (tools or ())]
        generation_config = dict(config or {})
        if system:
            generation_config["system_instruction"] = system
        if declarations:
            generation_config["tools"] = [{"function_declarations": declarations}]
        try:
            response = self._client.models.generate_content(
                model=self.model, contents=self._contents(messages), config=generation_config or None)
            parts = response.candidates[0].content.parts
            calls, text = [], []
            for index, part in enumerate(parts):
                function_call = getattr(part, "function_call", None)
                if function_call:
                    calls.append(ToolCall(
                        f"gemini-{index}", function_call.name, dict(function_call.args or {})))
                elif getattr(part, "text", None):
                    text.append(part.text)
            return LLMResponse("\n".join(text).strip(), tuple(calls),
                               str(getattr(response.candidates[0], "finish_reason", "STOP")))
        except (AttributeError, IndexError, TypeError) as exc:
            raise LLMMalformedResponseError(f"Malformed Gemini response: {type(exc).__name__}") from exc
        except LLMProviderError:
            raise
        except Exception as exc:
            raise LLMProviderError(f"Gemini request failed: {type(exc).__name__}: {exc}") from exc
