from __future__ import annotations

from dataclasses import dataclass

import pytest

from agents.conversational_agent import ConversationalAgent
from core.compliance_domains import ComplianceDomain
from core.models import ComplianceResult, Finding
from core.orchestration_models import ApplicabilityStatus, OrchestrationRequest
from domains.esic.sample_cases import build_sample_case
from llm.base import LLMConfigurationError, LLMProviderError
from llm.mock_provider import MockProvider
from llm.models import LLMResponse, ToolCall
from services.agentic_workflow_service import AgenticWorkflowService
from domains.mca.registry import DEFAULT_REGISTRY
from services.compliance_registry import ComplianceModule, ComplianceRegistry, UnknownComplianceError
from services.conversation_tools import AssessmentStore, ToolContext, build_tool_registry
from services.orchestration_service import OrchestrationService
from services.platform_registry import DEFAULT_REGISTRY as PLATFORM_REGISTRY


@dataclass
class Context:
    readiness: str = "READY_FOR_FILING"


def _pipeline(context):
    readiness = context.readiness
    status = {"NOT_READY_FOR_FILING": "FAIL", "REVIEW_REQUIRED": "REVIEW"}.get(readiness, "PASS")
    severity = "ERROR" if status == "FAIL" else "REVIEW" if status == "REVIEW" else "INFO"
    finding = Finding("F-1", "AOC4", "IDENTITY-CIN", "TEST", status, severity,
                      "CIN mismatch" if status == "FAIL" else "Evidence needs review", "fixture")
    return ComplianceResult("AOC4", readiness, [finding], 1,
                            int(status == "PASS"), int(status == "FAIL"), int(status == "REVIEW"), 0)


def _applicability(context, **_):
    if context is None:
        return ApplicabilityStatus.UNRESOLVED, "Typed Context is required"
    return ApplicabilityStatus.REQUIRED, "fixture"


def _agent(responses, readiness="READY_FOR_FILING", *, max_turns=6):
    registry = ComplianceRegistry((ComplianceModule(
        "AOC4", "AOC-4", _pipeline, _applicability, ("AOC-4",), ("FINANCIAL_STATEMENTS",)),))
    service = AgenticWorkflowService(OrchestrationService(registry))
    provider = MockProvider(responses)
    agent = ConversationalAgent(provider, workflow_service=service, max_tool_turns=max_turns)
    session = agent.new_session(module_contexts={"AOC4": Context(readiness)})
    return agent, session, provider


def _call(name, arguments=None, call_id="1"):
    return LLMResponse(tool_calls=(ToolCall(call_id, name, arguments or {}),), finish_reason="TOOL_CALL")


def test_domain_registry_is_backward_compatible_and_canonical():
    assert DEFAULT_REGISTRY.get("AOC4").canonical_id == "MCA.AOC4"
    assert DEFAULT_REGISTRY.get("MCA.AOC4") is DEFAULT_REGISTRY.get("AOC4")
    assert DEFAULT_REGISTRY.get("MCA.AGM").canonical_id == "MCA.AGM"
    assert PLATFORM_REGISTRY.get("ESIC.CONTRIBUTION").domain == "ESIC"


@pytest.mark.parametrize("domain", ["EPFO"])
def test_future_domains_are_representable_but_have_no_pipeline(domain):
    assert ComplianceDomain.parse(domain).value == domain
    with pytest.raises(UnknownComplianceError, match="Unsupported compliance"):
        DEFAULT_REGISTRY.get(f"{domain}.ECR")
    with pytest.raises(ValueError, match="not yet implemented"):
        OrchestrationService().validate_request(
            OrchestrationRequest(domain=domain, requested_compliances=[f"{domain}.ECR"]))


def test_gst_domain_is_registered_without_changing_mca_defaults():
    service = OrchestrationService()
    assert len(service.registry.for_domain("MCA")) == 6
    assert len(service.registry.for_domain("GST")) == 5
    context = service.validate_request(OrchestrationRequest(
        domain="GST", requested_compliances=["GST.GSTR1"],
    ))
    assert context.requested_compliances == ("GSTR1",)


def test_mca_gst_and_esic_requests_remain_domain_isolated():
    service = OrchestrationService()
    cases = (
        ("MCA", "MCA.AOC4", "AOC4"),
        ("GST", "GST.GSTR1", "GSTR1"),
        ("ESIC", "ESIC.CONTRIBUTION", "CONTRIBUTION"),
    )
    for domain, requested, expected in cases:
        context = service.validate_request(OrchestrationRequest(
            domain=domain, requested_compliances=[requested]))
        assert context.domain.value == domain
        assert context.requested_compliances == (expected,)
        assert service.registry.get(expected).canonical_id == requested

    with pytest.raises(ValueError, match="belongs to GST, not requested domain MCA"):
        service.validate_request(OrchestrationRequest(
            domain="MCA", requested_compliances=["GST.GSTR1"]))


def test_domain_aware_orchestration_accepts_local_and_canonical_ids():
    from tests.aoc4_fixtures import valid_context
    service = OrchestrationService()
    local = service.orchestrate(OrchestrationRequest(module_contexts={"AOC4": valid_context()},
                                                     requested_compliances=["AOC4"]))
    qualified = service.orchestrate(OrchestrationRequest(module_contexts={"MCA.AOC4": valid_context()},
                                                         requested_compliances=["MCA.AOC4"], domain="MCA"))
    assert local.module_results[0].module_id == qualified.module_results[0].module_id == "AOC4"


def test_intent_calls_assessment_tool_and_single_module():
    agent, session, provider = _agent([_call("assess_compliance", {"domain": "MCA", "requested_compliances": ["MCA.AOC4"]}),
                                      LLMResponse("AOC-4 is ready according to the deterministic result.")])
    reply = agent.chat("Check AOC-4 compliance", session)
    assert reply.tool_calls == ("assess_compliance",)
    assert session.requested_modules == ("MCA.AOC4",)
    assert provider.requests[0][-1].content == "Check AOC-4 compliance"


def test_multi_module_assessment_uses_requested_scope():
    registry = ComplianceRegistry((
        ComplianceModule("AOC4", "AOC-4", _pipeline, _applicability, (), ()),
        ComplianceModule("AGM", "AGM", _pipeline, _applicability, (), ()),
    ))
    service = AgenticWorkflowService(OrchestrationService(registry))
    agent = ConversationalAgent(MockProvider([
        _call("assess_compliance", {"domain": "MCA", "requested_compliances": ["AOC4", "AGM"]}),
        LLMResponse("The two deterministic module results are ready.")]), workflow_service=service)
    session = agent.new_session(module_contexts={"AOC4": Context(), "AGM": Context()})
    reply = agent.chat("Run AOC-4 and AGM", session)
    assert reply.error is None
    assert session.requested_modules == ("MCA.AOC4", "MCA.AGM")


@pytest.mark.parametrize("readiness, wording", [
    ("NOT_READY_FOR_FILING", "not ready because the deterministic CIN finding failed"),
    ("REVIEW_REQUIRED", "review is required by the deterministic finding"),
])
def test_explanation_preserves_not_ready_and_review(readiness, wording):
    agent, session, _ = _agent([_call("assess_compliance", {"requested_compliances": ["AOC4"]}),
                                LLMResponse(wording)], readiness)
    reply = agent.chat("Why is AOC-4 not ready?", session)
    assert agent.assessments.get(reply.assessment_id).assessment.overall_readiness == readiness
    assert reply.text == wording


def test_missing_evidence_and_remediation_questions_use_tools():
    responses = [_call("assess_compliance", {"requested_compliances": ["AOC4"]}), LLMResponse("Assessed."),
                 _call("get_missing_evidence"), LLMResponse("The tool reports missing evidence."),
                 _call("get_remediation"), LLMResponse("Resolve the preserved CIN mismatch.")]
    agent, session, _ = _agent(responses, "NOT_READY_FOR_FILING")
    agent.chat("Check compliance", session)
    assert agent.chat("What documents are missing?", session).tool_calls == ("get_missing_evidence",)
    assert agent.chat("What should I fix first?", session).tool_calls == ("get_remediation",)


def test_missing_context_is_derived_from_orchestrator_plan():
    agent, session, _ = _agent([_call("assess_compliance", {"requested_compliances": ["AOC4"]}),
                                LLMResponse("I need module_contexts.AOC4.")])
    session.module_contexts = {}
    reply = agent.chat("Check AOC-4 compliance", session)
    assert agent.assessments.get(reply.assessment_id).assessment.overall_readiness == "REVIEW_REQUIRED"
    assert session.missing_input == ("module_contexts.AOC4",)


def test_unsupported_and_invalid_tool_calls_fail_safely():
    tools = build_tool_registry()
    context = ToolContext(ConversationalAgent(MockProvider([])).new_session(), AssessmentStore(),
                          AgenticWorkflowService())
    assert not tools.execute("assess_compliance", {"domain": "EPFO", "requested_compliances": ["EPFO.ECR"]}, context).ok
    assert not tools.execute("assess_compliance", {"requested_compliances": ["NOPE"]}, context).ok
    assert not tools.execute("delete_everything", {}, context).ok
    assert not tools.execute("get_findings", {"unexpected": "value"}, context).ok
    assert not tools.execute("assess_compliance", {"domain": 42}, context).ok


def test_gst_domain_catalog_is_implemented():
    tools = build_tool_registry()
    context = ToolContext(ConversationalAgent(MockProvider([])).new_session(), AssessmentStore(),
                          AgenticWorkflowService())
    result = tools.execute("list_supported_compliances", {"domain": "GST"}, context)
    assert result.ok
    assert result.data["implementation_status"] == "IMPLEMENTED"
    assert {entry["canonical_id"] for entry in result.data["entries"]} == {
        "GST.REGISTRATION", "GST.GSTR1", "GST.GSTR3B",
        "GST.GSTR2BRECON", "GST.GSTR13BRECON",
    }


def test_esic_conversation_tool_uses_deterministic_pipeline():
    session = ConversationalAgent(MockProvider([])).new_session(
        module_contexts={"ESIC.CONTRIBUTION": build_sample_case()})
    context = ToolContext(
        session, AssessmentStore(), AgenticWorkflowService(), PLATFORM_REGISTRY)
    result = build_tool_registry().execute(
        "check_esic_contribution",
        {"employer_id": "EMP-SYNTH-001", "contribution_period": "2024-03"},
        context,
    )
    assert result.ok
    assert result.data["domain"] == "ESIC"
    assert result.data["overall_readiness"] == "READY_FOR_FILING"
    assert result.data["modules"][0]["canonical_id"] == "ESIC.CONTRIBUTION"


def test_esic_conversation_tool_rejects_invalid_contribution_period():
    context = ToolContext(
        ConversationalAgent(MockProvider([])).new_session(),
        AssessmentStore(), AgenticWorkflowService(), PLATFORM_REGISTRY)
    result = build_tool_registry().execute(
        "check_esic_contribution", {"contribution_period": "2024-13"}, context)
    assert not result.ok
    assert "YYYY-MM" in result.error


def test_gemini_provider_requires_key_without_importing_optional_sdk(monkeypatch):
    from llm.gemini_provider import GeminiProvider
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(LLMConfigurationError, match="GEMINI_API_KEY"):
        GeminiProvider()


def test_provider_failure_preserves_existing_assessment_reference():
    agent, session, _ = _agent([LLMProviderError("offline")])
    session.current_assessment_id = "existing"
    reply = agent.chat("Show my compliance status", session)
    assert reply.error == "offline" and reply.assessment_id == "existing"


def test_tool_failure_is_returned_to_model_and_audited():
    agent, session, _ = _agent([_call("get_assessment_summary"),
                                LLMResponse("No assessment exists; run one first.")])
    reply = agent.chat("Show my current assessment", session)
    assert "No assessment" in reply.text
    assert any(event.result_status == "ERROR" for event in agent.audit_trail(session))


def test_repeated_tool_call_and_depth_limit_stop_safely():
    first, session, _ = _agent([_call("list_supported_domains"), _call("list_supported_domains", call_id="2")])
    assert first.chat("Which compliance domains do you support?", session).error == "repeated tool call"
    second, session2, _ = _agent([_call("list_supported_domains"),
                                  _call("list_supported_compliances", {"domain": "MCA"})], max_turns=1)
    assert second.chat("Which compliances do you support?", session2).error == "tool-call limit reached"


def test_model_cannot_answer_actual_state_without_a_tool():
    agent, session, _ = _agent([LLMResponse("You are compliant.")])
    reply = agent.chat("Am I compliant?", session)
    assert reply.error == "tool use required" and "cannot answer" in reply.text


def test_repeated_mock_conversation_is_deterministic():
    responses = []
    for _ in range(2):
        responses.extend([_call("assess_compliance", {"requested_compliances": ["AOC4"]}),
                          LLMResponse("Grounded explanation.")])
    agent, one, _ = _agent(responses)
    two = agent.new_session(module_contexts={"AOC4": Context()})
    reply_one = agent.chat("Check compliance", one)
    reply_two = agent.chat("Check compliance", two)
    assert reply_one.text == reply_two.text
    assert reply_one.assessment_id == reply_two.assessment_id


def test_audit_omits_document_content_and_secrets():
    agent, session, _ = _agent([_call("assess_compliance", {"domain": "MCA", "requested_compliances": ["AOC4"]}),
                                LLMResponse("Done")])
    session.documents = ("sensitive full document text",)
    agent.chat("Check compliance", session)
    rendered = repr(agent.audit_trail(session))
    assert "sensitive full document text" not in rendered
    assert set(agent.audit_trail(session)[0].arguments_summary) <= {"domain", "requested_compliances"}
