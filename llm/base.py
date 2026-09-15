"""Abstract provider contract and safe provider errors."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Mapping, Sequence

from llm.models import LLMMessage, LLMResponse, ToolDefinition


class LLMProviderError(RuntimeError):
    """A provider failure that must not affect deterministic assessment state."""


class LLMConfigurationError(LLMProviderError):
    pass


class LLMMalformedResponseError(LLMProviderError):
    pass


class LLMProvider(ABC):
    @abstractmethod
    def generate(
        self,
        messages: Sequence[LLMMessage],
        tools: Sequence[ToolDefinition] | None = None,
        config: Mapping[str, Any] | None = None,
    ) -> LLMResponse:
        raise NotImplementedError
