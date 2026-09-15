"""Optional live end-to-end test; never part of the default offline contract."""

import os
import json
from tempfile import TemporaryDirectory

import pytest


@pytest.mark.skipif(not os.getenv("GEMINI_API_KEY"), reason="GEMINI_API_KEY is not configured")
def test_live_gemini_assessment_and_grounded_legal_follow_up():
    pytest.importorskip("google.genai")
    from agents.conversational_agent import ConversationalAgent
    from llm.gemini_provider import GeminiProvider
    from scripts.run_orchestration_demo import build_demo_request

    with TemporaryDirectory(prefix="live_gemini_integration_") as directory:
        request = build_demo_request(directory)
        agent = ConversationalAgent(GeminiProvider(), max_tool_turns=4)
        session = agent.new_session(
            company_context=request.company_context,
            module_contexts=request.module_contexts,
            documents=request.documents,
            module_options=request.module_options,
            configuration=request.configuration,
        )
        assessment = agent.chat(
            "Run the existing deterministic MCA assessment for AOC-4 and MGT-7, "
            "then explain the returned readiness without changing it.", session)
        assert "assess_compliance" in assessment.tool_calls, assessment.error
        assert assessment.assessment_id
        assert assessment.error is None
        assert assessment.text.strip()

        legal = agent.chat(
            "What is the official legal basis for the highest-priority deterministic finding? "
            "Use the legal retrieval tool and cite only its retrieved source.", session)
        assert set(legal.tool_calls) & {
            "get_legal_basis", "explain_finding_with_sources", "get_rule_source"
        }, legal.error
        assert legal.error is None
        assert legal.text.strip()
        retrieved = [json.loads(message.content) for message in agent._histories[session.session_id]
                     if message.role == "tool" and message.name in {
                         "get_legal_basis", "explain_finding_with_sources", "get_rule_source"}]
        assert retrieved[-1]["ok"] is True
        assert retrieved[-1]["data"]["citations"]
