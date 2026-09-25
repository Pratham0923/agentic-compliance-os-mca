"""Optional Gemini provider implemented behind the neutral LLM contract."""

from __future__ import annotations

import base64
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
            # Gemini represents function responses as user-role content rather
            # than accepting the provider-neutral ``tool`` role directly.
            role = "model" if message.role == "assistant" else "user"
            if message.role == "tool":
                parts = [{"function_response": {
                    "name": message.name or "tool", "response": {"result": message.content}}}]
            elif message.tool_calls:
                parts = []
                for call in message.tool_calls:
                    part = {"function_call": {"name": call.name, "args": dict(call.arguments)}}
                    prefix = "gemini-thought:"
                    if call.call_id.startswith(prefix):
                        part["thought_signature"] = base64.urlsafe_b64decode(
                            call.call_id[len(prefix):].encode("ascii"))
                    parts.append(part)
            else:
                parts = [{"text": message.content}]
            contents.append({"role": role, "parts": parts})
        return contents

    @staticmethod
    def _tool_schema(schema: Mapping[str, Any]) -> dict[str, Any]:
        """Project neutral JSON Schema onto Gemini's function-schema subset.

        The Gemini Developer API currently rejects ``additionalProperties`` in
        function declarations even though the SDK's general Schema model can
        represent it. Tool validation remains authoritative in ToolRegistry;
        dropping that annotation here does not relax local argument handling.
        """
        supported = {
            "type", "format", "title", "description", "nullable", "enum",
            "items", "properties", "required", "minimum", "maximum",
            "minItems", "maxItems", "minLength", "maxLength",
            "minProperties", "maxProperties", "pattern", "anyOf", "default",
            "example", "propertyOrdering",
        }
        projected: dict[str, Any] = {}
        for key, value in schema.items():
            if key not in supported:
                continue
            if key == "properties" and isinstance(value, Mapping):
                projected[key] = {
                    str(name): GeminiProvider._tool_schema(definition)
                    for name, definition in value.items()
                    if isinstance(definition, Mapping)
                }
            elif key == "items" and isinstance(value, Mapping):
                projected[key] = GeminiProvider._tool_schema(value)
            elif key == "anyOf" and isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
                projected[key] = [GeminiProvider._tool_schema(item) for item in value
                                  if isinstance(item, Mapping)]
            else:
                projected[key] = value
        return projected

    def generate(self, messages: Sequence[LLMMessage], tools: Sequence[ToolDefinition] | None = None,
                 config: Mapping[str, Any] | None = None) -> LLMResponse:
        system = "\n".join(message.content for message in messages if message.role == "system")
        declarations = [{"name": item.name, "description": item.description,
                         "parameters": self._tool_schema(item.input_schema)}
                        for item in (tools or ())]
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
                    signature = getattr(part, "thought_signature", None)
                    call_id = ("gemini-thought:" + base64.urlsafe_b64encode(signature).decode("ascii")
                               if signature else f"gemini-{index}")
                    calls.append(ToolCall(
                        call_id, function_call.name, dict(function_call.args or {})))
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
