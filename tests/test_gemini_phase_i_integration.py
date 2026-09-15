"""Optional live smoke test; never part of the default offline contract."""

import os

import pytest


@pytest.mark.skipif(not os.getenv("GEMINI_API_KEY"), reason="GEMINI_API_KEY is not configured")
def test_live_gemini_can_select_supported_compliances_tool():
    pytest.importorskip("google.genai")
    from agents.conversational_agent import ConversationalAgent
    from llm.gemini_provider import GeminiProvider

    reply = ConversationalAgent(GeminiProvider(), max_tool_turns=3).chat(
        "Which MCA compliances do you support?")
    assert "list_supported_compliances" in reply.tool_calls
    assert reply.error is None
