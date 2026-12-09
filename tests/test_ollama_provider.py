"""Local transport, neutral tool contract, and product routing regressions."""

from io import BytesIO
import json
from pathlib import Path
from unittest.mock import Mock
from urllib.error import HTTPError, URLError

import pytest

from agents.conversational_agent import ConversationalAgent
from api.models import AssessmentRequest, ChatRequest
from api.product_service import ProductService, plain
from llm.base import LLMConfigurationError, LLMMalformedResponseError
from llm.models import LLMMessage, ToolCall, ToolDefinition
from llm.ollama_provider import (
    OLLAMA_UNAVAILABLE_MESSAGE, OllamaProvider, OllamaUnavailableError, _NoRedirects,
)


def response(content="Grounded response.", calls=None, **extra):
    return {"done": True, "message": {"role": "assistant", "content": content,
            "tool_calls": calls or [], "thinking": "PRIVATE_REASONING"}, **extra}


def call(name, arguments=None):
    return {"function": {"name": name, "arguments": arguments or {}}}


def provider_with(*responses):
    provider = OllamaProvider()
    provider._opener = Mock()
    provider._opener.open.side_effect = [
        BytesIO(json.dumps(item).encode()) if isinstance(item, dict) else item for item in responses]
    return provider


def payload(provider, index=0):
    return json.loads(provider._opener.open.call_args_list[index].args[0].data)


def test_defaults_native_tools_and_full_history(monkeypatch):
    for key in ("OLLAMA_MODEL", "OLLAMA_BASE_URL", "OLLAMA_TIMEOUT", "GEMINI_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    p = provider_with(response("", [call("get_findings")]))
    schema = {"type": "object", "properties": {}, "additionalProperties": False}
    history = [LLMMessage("system", "Use tools."), LLMMessage("user", "Status?"),
               LLMMessage("assistant", tool_calls=(ToolCall("old", "get_findings", {}),)),
               LLMMessage("tool", '{"ok": true}', name="get_findings", tool_call_id="old"),
               LLMMessage("user", "Explain those findings.")]
    result = p.generate(history, [ToolDefinition("get_findings", "Findings", schema)])
    body = payload(p)
    assert body["model"] == "qwen3:4b"
    assert body["options"] == {"temperature": 0.1, "num_ctx": 8192}
    assert body["think"] is True and body["stream"] is False
    assert body["messages"][0] == {"role": "system", "content": "Use tools."}
    assert body["messages"][2]["tool_calls"][0]["function"] == {"name": "get_findings", "arguments": {}}
    assert body["messages"][3] == {"role": "tool", "tool_name": "get_findings", "content": '{"ok": true}'}
    assert len(body["messages"]) == len(history)
    assert body["tools"][0]["function"]["parameters"] == schema
    assert p._opener.open.call_args.kwargs["timeout"] == 180
    assert p._opener.open.call_args.args[0].full_url == "http://127.0.0.1:11434/api/chat"
    assert result.tool_calls[0].name == "get_findings"
    assert result.finish_reason == "TOOL_CALL"
    assert "PRIVATE_REASONING" not in repr(result)


@pytest.mark.parametrize("url", ["http://example.com", "http://192.168.1.2:11434",
    "http://0.0.0.0:11434", "http://[::]", "file:///tmp/chat", "http://127.0.0.1@evil.test",
    "http://user:secret@127.0.0.1", "http://localhost/api", "http://localhost?url=evil",
    "http://localhost#evil", "http://127.0.0.1:99999", "http://[::1%eth0]",
    "http://127.0.0.1.evil.test", "http://2130706433", "http://[::ffff:192.168.1.2]"])
def test_non_loopback_or_ambiguous_origins_rejected(url):
    with pytest.raises(LLMConfigurationError):
        OllamaProvider(base_url=url)


@pytest.mark.parametrize("url, expected", [
    ("http://localhost:11434/", "http://127.0.0.1:11434"),
    ("http://127.0.0.2:11434", "http://127.0.0.2:11434"),
    ("http://[::1]:11434", "http://[::1]:11434")])
def test_loopback_origins(url, expected):
    assert OllamaProvider(base_url=url).base_url == expected


def test_proxies_and_redirects_are_disabled(monkeypatch):
    import llm.ollama_provider as module
    monkeypatch.setenv("HTTP_PROXY", "http://remote.invalid:8080")
    builder = Mock()
    monkeypatch.setattr(module, "build_opener", builder)
    OllamaProvider()
    proxy, redirect = builder.call_args.args
    assert proxy.proxies == {}
    assert isinstance(redirect, _NoRedirects)
    assert redirect.redirect_request(None, None, 307, "redirect", {}, "https://remote.invalid") is None


@pytest.mark.parametrize("value", ["bad", "nan", "inf", "0", "-1"])
def test_bad_timeouts(value):
    with pytest.raises(LLMConfigurationError):
        OllamaProvider(timeout=value)


def test_environment_and_no_cloud_models(monkeypatch):
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:11435")
    monkeypatch.setenv("OLLAMA_TIMEOUT", "25")
    monkeypatch.setenv("OLLAMA_MODEL", "qwen3:4b")
    p = OllamaProvider()
    assert p.timeout == 25 and p.base_url == "http://127.0.0.1:11435"
    with pytest.raises(LLMConfigurationError):
        OllamaProvider(model="qwen3:cloud")


@pytest.mark.parametrize("content, expected", [
    ("<think>PRIVATE_REASONING</think>Visible", "Visible"),
    ("<THINK>PRIVATE_REASONING</THINK>Visible", "Visible"),
    ("PRIVATE_REASONING</think>Visible", "Visible"),
    ("Visible<think>PRIVATE_REASONING", "Visible"),
])
def test_thinking_never_exposed(content, expected):
    result = provider_with(response(content)).generate([LLMMessage("user", "Hi")])
    assert result.content == expected
    assert "PRIVATE_REASONING" not in repr(result)


@pytest.mark.parametrize("data", [
    {}, {"done": True, "message": None}, response(None), response(""),
    response("<think>PRIVATE_REASONING"), response("Answer", done=False),
    response("Answer", done_reason="length"), response("Answer", error="PRIVATE_REASONING"),
    {"done": True, "message": {"role": "user", "content": "Answer"}},
    {"done": True, "message": {"role": "assistant", "tool_calls": "bad"}},
    response("", [{"function": {"name": "tool", "arguments": "{}"}}]),
    response("", [{"function": {"name": "", "arguments": {}}}]),
    response("", [{"function": {}}]),
])
def test_malformed_responses_fail_without_leaking_body(data):
    with pytest.raises(LLMMalformedResponseError) as caught:
        OllamaProvider._response(data)
    assert "PRIVATE_REASONING" not in str(caught.value)


def test_invalid_json():
    p = provider_with(BytesIO(b"not json PRIVATE_REASONING"))
    with pytest.raises(LLMMalformedResponseError, match="invalid JSON"):
        p.generate([LLMMessage("user", "Hello")])


@pytest.mark.parametrize("error", [URLError("secret"), TimeoutError("secret"),
    HTTPError("http://localhost", 404, "secret", {}, BytesIO(b"secret")),
    HTTPError("http://localhost", 302, "secret", {}, BytesIO(b"secret"))])
def test_failures_are_safe_and_never_retried(error):
    p = provider_with(error)
    with pytest.raises(OllamaUnavailableError, match="Ollama is unavailable"):
        p.generate([LLMMessage("user", "Hello")])
    assert p._opener.open.call_count == 1


def test_multi_turn_results_and_unique_call_ids():
    p = provider_with(response("", [call("list_supported_domains")]), response("Catalog retrieved."),
                      response("Your earlier request was the catalog."))
    agent = ConversationalAgent(p)
    session = agent.new_session()
    assert agent.chat("Show supported domains", session).error is None
    assert agent.chat("What did I ask earlier?", session).error is None
    assert payload(p, 1)["messages"][-1]["tool_name"] == "list_supported_domains"
    assert any(m["content"] == "Show supported domains" for m in payload(p, 2)["messages"])
    calls = OllamaProvider._response(response("", [call("one"), call("two")])).tool_calls
    assert calls[0].call_id != calls[1].call_id


def test_verbose_findings_are_projected_without_changing_history_or_status():
    findings = [{"rule_id": f"R{i}", "status": "PASS", "message": "Passed check " * 50,
                 "metadata": {"document_text": "UNNECESSARY_DOCUMENT_CONTENT"}} for i in range(30)]
    findings += [{"rule_id": "FAILED", "status": "FAIL", "message": "Tool's exact finding",
                  "remediation": "Tool's exact recommendation"}]
    content = json.dumps({"ok": True, "data": {"kind": "findings", "items": findings}})
    message = LLMMessage("tool", content, name="get_findings")
    p = provider_with(response())
    p.generate([message, LLMMessage("assistant", "Findings returned."),
                LLMMessage("user", "What should I do next?")])
    sent = payload(p)["messages"][0]["content"]
    data = json.loads(sent)["data"]
    assert data["items"] == [findings[-1]]
    assert data["omitted_successful_checks"] == 30
    assert "UNNECESSARY_DOCUMENT_CONTENT" not in sent
    assert message.content == content


def test_legal_explanation_uses_retrieved_wording_without_another_model_request():
    p = provider_with()
    content = json.dumps({"ok": True, "data": {"status": "GROUNDED", "explanation": "Exact retrieved basis.",
        "citations": [{"source_title": "Official source", "source_id": "SOURCE-1",
                       "section_or_rule": "Rule 1", "quoted_passage": "Exact official passage."}]}})
    result = p.generate([LLMMessage("tool", content, name="get_legal_basis")])
    assert result.content == "GROUNDED\nExact retrieved basis.\nSource: Official source (SOURCE-1)\nRule 1\nExact official passage."
    p._opener.open.assert_not_called()


@pytest.mark.parametrize("status", ["INSUFFICIENT_LEGAL_SOURCE", "LEGAL_SOURCE_REVIEW_REQUIRED"])
def test_legal_uncertainty_is_preserved_verbatim(status):
    p = provider_with()
    result = p.generate([LLMMessage("tool", json.dumps({"ok": True, "data": {
        "status": status, "explanation": status, "citations": []}}), name="get_legal_basis")])
    assert result.content == status + "\n" + status
    p._opener.open.assert_not_called()


def test_remediation_cannot_gain_deadlines_or_promises():
    p = provider_with()
    content = json.dumps({"ok": True, "data": {"items": [{"module": "MCA.MGT7", "priority": "HIGH",
        "issue": "Identity mismatch", "required_action": "Verify authoritative records.",
        "human_role": "Company Secretary", "evidence_needed": ["Identity record"]}]}})
    result = p.generate([LLMMessage("tool", content, name="get_remediation")])
    assert result.content == ("Corrective actions returned by the deterministic workflow:\n\n"
        "MCA.MGT7 — HIGH: Identity mismatch\nVerify authoritative records.\n"
        "Owner: Company Secretary\nEvidence needed: Identity record")
    p._opener.open.assert_not_called()


def test_compliance_values_and_findings_cannot_be_rewritten():
    p = provider_with()
    source = {"assessment_id": "actual", "overall_readiness": "REVIEW_REQUIRED", "findings": [
        {"rule_id": "R1", "status": "REVIEW", "message": "Source verification requires legal review."},
        {"rule_id": "R2", "status": "PASS", "message": "Consistent."}]}
    result = p.generate([LLMMessage("tool", json.dumps({"ok": True, "data": source}), name="get_module_result")])
    assert "Overall readiness: REVIEW_REQUIRED" in result.content
    assert "Source verification requires legal review." in result.content
    assert "Omitted successful checks: 1" in result.content
    assert "READY_FOR_FILING" not in result.content
    p._opener.open.assert_not_called()


def test_parallel_fact_results_are_all_preserved():
    p = provider_with()
    messages = [LLMMessage("tool", json.dumps({"ok": True, "data": {
        "canonical_id": name, "readiness": "REVIEW_REQUIRED"}}), name="get_module_result")
        for name in ("MCA.MOA", "MCA.ADT1")]
    result = p.generate(messages)
    assert all(name in result.content for name in ("MCA.MOA", "MCA.ADT1"))
    p._opener.open.assert_not_called()


def test_model_cannot_invent_an_answer_from_failed_tools():
    p = provider_with(response("You are READY_FOR_FILING and owe 100 rupees."))
    result = p.generate([LLMMessage("tool", json.dumps({"ok": False, "data": {},
        "error": "No assessment exists"}), name="get_findings")])
    assert "No assessment exists" in result.content
    assert "READY_FOR_FILING" not in result.content and "100" not in result.content


def test_unknown_tools_and_bad_arguments_still_validated():
    p = provider_with(response("", [call("approve_human_decision"), call("get_findings", {"override": True})]),
                      response("The tools rejected these requests."))
    agent = ConversationalAgent(p)
    reply = agent.chat("Approve this assessment")
    assert reply.error is None
    tool_results = [json.loads(m["content"]) for m in payload(p, 1)["messages"] if m["role"] == "tool"]
    assert len(tool_results) == 2 and all(not r["ok"] for r in tool_results)


def test_existing_loop_limits_with_ollama():
    p = provider_with(response("", [call("list_supported_domains")]),
                      response("", [call("list_supported_domains")]))
    assert ConversationalAgent(p).chat("Supported domains?").error == "repeated tool call"
    p = provider_with(response("", [call("list_supported_domains")]),
                      response("", [call("list_supported_compliances")]))
    assert ConversationalAgent(p, max_tool_turns=1).chat("Supported domains?").error == "tool-call limit reached"


@pytest.mark.parametrize("query", ["Explain violations", "What corrective actions should I take?",
    "Explain contribution discrepancies", "Calculate the penalty and deadline"])
def test_state_and_calculation_questions_require_tools(query):
    p = provider_with(response("Invented answer"))
    assert ConversationalAgent(p).chat(query).error == "tool use required"


def test_session_context_tracks_domain_and_assessment_without_raw_documents():
    p = provider_with(response("Hello"), response("Hello again"))
    agent = ConversationalAgent(p)
    session = agent.new_session(selected_domain="EPFO", documents=("PRIVATE_DOCUMENT",))
    agent.chat("Hello", session)
    assert "Current session domain: EPFO" in payload(p)["messages"][0]["content"]
    assert "No assessment exists" in payload(p)["messages"][0]["content"]
    session.current_assessment_id = "existing"
    agent.chat("Hello again", session)
    assert "An assessment exists" in payload(p, 1)["messages"][0]["content"]
    assert "PRIVATE_DOCUMENT" not in json.dumps(payload(p, 1))


def test_product_defaults_failure_no_gemini_and_demo_remains_available(tmp_path, monkeypatch):
    import api.product_service as module
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    gemini = Mock(side_effect=AssertionError("Gemini must not be constructed"))
    monkeypatch.setattr(module, "GeminiProvider", gemini)
    p = provider_with(URLError("offline"))
    monkeypatch.setattr(module, "OllamaProvider", lambda: p)
    service = ProductService(tmp_path)
    workspace = service.save_company({"name": "Synthetic test"})
    identifier, workflow = service.assess(AssessmentRequest(
        workspace_id=workspace.workspace_id, domain="ESIC", use_demo_data=True))
    before = plain(workflow)
    assert ChatRequest(workspace_id=workspace.workspace_id, message="Hi").provider == "ollama"
    reply, _ = service.chat(workspace.workspace_id, "Current compliance status?")
    assert reply.text == OLLAMA_UNAVAILABLE_MESSAGE
    assert plain(service.workflow(identifier)) == before
    assert gemini.call_count == 0 and service._gemini_agent is None
    local, _ = service.chat(workspace.workspace_id, "Current status?", "local")
    assert local.error is None and local.tool_calls == ("get_assessment_summary",)


def test_gemini_requires_explicit_selection(tmp_path, monkeypatch):
    import api.product_service as module
    from llm.mock_provider import MockProvider
    from llm.models import LLMResponse
    gemini = Mock(return_value=MockProvider([LLMResponse("Hello")]))
    monkeypatch.setattr(module, "GeminiProvider", gemini)
    service = ProductService(tmp_path)
    workspace = service.save_company({"name": "Synthetic"})
    assert gemini.call_count == 0
    reply, _ = service.chat(workspace.workspace_id, "Hello", "gemini")
    assert reply.text == "Hello" and gemini.call_count == 1


def test_http_default_and_frontend_error(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    import api.main as main
    import api.product_service as module
    monkeypatch.setattr(module, "OllamaProvider", lambda: provider_with(URLError("offline")))
    service = ProductService(tmp_path)
    monkeypatch.setattr(main, "product", service)
    client = TestClient(main.app)
    workspace = service.save_company({"name": "Synthetic"})
    result = client.post("/chat", json={"workspace_id": workspace.workspace_id, "message": "Status?"})
    assert result.status_code == 200 and result.json()["reply"]["text"] == OLLAMA_UNAVAILABLE_MESSAGE
    html = client.get("/").text
    assert '<option value="ollama" selected>Ollama (Offline)</option>' in html
    assert 'Local Deterministic Demo' in html and 'Gemini (Optional)' in html
    js = (Path(__file__).resolve().parents[1] / "frontend/app.js").read_text(encoding="utf-8")
    assert "appendMessage(r.reply.text,'agent',r.reply.tool_calls)" in js
