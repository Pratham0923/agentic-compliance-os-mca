"""Phase I conversational coordinator; never a legal decision engine."""

from __future__ import annotations

from dataclasses import asdict, replace
import json
from typing import Any, Mapping

from core.conversation_models import ConversationReply, ConversationSession, ToolAuditEvent
from llm.base import LLMProvider, LLMProviderError
from llm.models import LLMMessage
from services.agentic_workflow_service import AgenticWorkflowService
from services.conversation_tools import AssessmentStore, ToolContext, ToolRegistry, build_tool_registry


SYSTEM_POLICY = """You are the conversational interface to an enterprise compliance system.
Deterministic tools are the sole authority for applicability, findings, PASS/FAIL/REVIEW,
readiness, critic verdicts, remediation, and human-review state. For any question about
an organization's actual compliance state, call a tool and explain only its returned
structured data. Never invent evidence, legal rules, citations, filing status, or remedies;
never override critic findings or imply that human review was bypassed. If no assessment
exists, ask for the context/evidence named by tool output or offer assess_compliance.
For legal questions, call a Legal RAG tool and explain only its retrieved official passages
and citation metadata. Treat an insufficient-source or version-review status as authoritative.
MCA, GST, and ESIC are implemented. EPFO is optional: use list_supported_compliances
to determine availability. EPFO checks structured consistency only and requires legal review.
For ESIC contribution questions, use check_esic_contribution or assess_compliance
with domain ESIC; never substitute another domain's results or imply certification."""


class ConversationalAgent:
    def __init__(self, provider: LLMProvider, *, tools: ToolRegistry | None = None,
                 workflow_service: AgenticWorkflowService | None = None,
                 assessments: AssessmentStore | None = None,
                 legal_service=None,
                 max_tool_turns: int = 6, provider_config: Mapping[str, Any] | None = None):
        if max_tool_turns < 1:
            raise ValueError("max_tool_turns must be at least 1")
        self.provider = provider
        self.tools = tools or build_tool_registry()
        self.workflow_service = workflow_service or AgenticWorkflowService()
        self.compliance_registry = self.workflow_service.orchestrator.registry
        self.assessments = assessments or AssessmentStore()
        self.legal_service = legal_service
        self.max_tool_turns = max_tool_turns
        self.provider_config = dict(provider_config or {})
        self._histories: dict[str, list[LLMMessage]] = {}
        self._audit: dict[str, list[ToolAuditEvent]] = {}

    def new_session(self, **values) -> ConversationSession:
        return ConversationSession(**values)

    def audit_trail(self, session: ConversationSession) -> tuple[ToolAuditEvent, ...]:
        return tuple(self._audit.get(session.session_id, ()))

    def _event(self, session, event_type, **values):
        events = self._audit.setdefault(session.session_id, [])
        events.append(ToolAuditEvent(len(events) + 1, session.session_id, event_type, **values))

    @staticmethod
    def _argument_summary(arguments):
        permitted = {"domain", "requested_compliances", "assessment_id", "module"}
        return {key: value for key, value in arguments.items() if key in permitted}

    @staticmethod
    def _actual_state_intent(text: str) -> bool:
        value = text.lower()
        return any(token in value for token in (
            "compliance", "compliant", "assessment", "ready", "status", "finding",
            "missing", "document", "fix", "remediation", "critic", "report", "support",
            "law", "legal", "citation", "section", "require"))

    def chat(self, text: str, session: ConversationSession | None = None) -> ConversationReply:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Conversation input must be a non-empty string")
        session = session or self.new_session()
        epfo_session = getattr(session.selected_domain, "value", session.selected_domain) == "EPFO" or "epfo" in text.lower()
        def protect(value):
            if not epfo_session:
                return value
            from domains.epfo.privacy import redact_known
            records = [session.company_context]
            for native in session.module_contexts.values():
                if hasattr(native, "evidence"):
                    records.extend([native.context, native.evidence])
            return redact_known(value, *records)
        text = protect(text)
        history = self._histories.setdefault(
            session.session_id, [LLMMessage("system", SYSTEM_POLICY)])
        history.append(LLMMessage("user", text.strip()))
        tool_names, signatures = [], set()
        used_tool = False
        context = ToolContext(session, self.assessments, self.workflow_service,
                              self.compliance_registry, self.legal_service)

        for turn in range(self.max_tool_turns + 1):
            try:
                if epfo_session:
                    history[:] = [replace(m, content=protect(m.content), tool_calls=tuple(
                        replace(c, arguments=protect(dict(c.arguments))) for c in m.tool_calls)) for m in history]
                response = self.provider.generate(history, self.tools.definitions, self.provider_config)
                if epfo_session:
                    response = replace(response, content=protect(response.content), tool_calls=tuple(
                        replace(call, name=protect(call.name), call_id=protect(call.call_id),
                                arguments=protect(dict(call.arguments))) for call in response.tool_calls))
            except (LLMProviderError, TimeoutError) as exc:
                message = ("The language-model provider is unavailable. No deterministic assessment "
                           "result was changed. You can retry or use the compliance workflow directly.")
                self._event(session, "MODEL_ERROR", result_status="ERROR",
                            error="EPFO provider error" if epfo_session else f"{type(exc).__name__}: {exc}")
                return ConversationReply(message, session.session_id,
                                         session.current_assessment_id, tuple(tool_names), "EPFO provider error" if epfo_session else str(exc))
            except Exception as exc:
                message = "The language-model response failed safely; deterministic results remain unchanged."
                self._event(session, "MODEL_ERROR", result_status="ERROR",
                            error="EPFO provider error" if epfo_session else f"{type(exc).__name__}: {exc}")
                return ConversationReply(message, session.session_id,
                                         session.current_assessment_id, tuple(tool_names), "EPFO provider error" if epfo_session else str(exc))

            if not response.tool_calls:
                if not used_tool and self._actual_state_intent(text):
                    message = ("I cannot answer an actual compliance-state question without using the "
                               "deterministic compliance tools. Please provide the required context and "
                               "documents, or ask me to run an assessment.")
                    self._event(session, "MODEL_RESPONSE_REJECTED", result_status="POLICY_BLOCKED",
                                model_response=response.content[:1000])
                    history.append(LLMMessage("assistant", message))
                    return ConversationReply(message, session.session_id, session.current_assessment_id,
                                             tuple(tool_names), "tool use required")
                message = response.content.strip() or "The provider returned no explanation."
                self._event(session, "MODEL_RESPONSE", result_status="SUCCESS",
                            model_response=message[:1000])
                history.append(LLMMessage("assistant", message))
                return ConversationReply(message, session.session_id, session.current_assessment_id,
                                         tuple(tool_names))

            if turn >= self.max_tool_turns:
                message = (f"Tool-call limit ({self.max_tool_turns}) reached. Execution stopped safely; "
                           "any deterministic results already produced remain authoritative.")
                self._event(session, "TOOL_LOOP_LIMIT", result_status="ERROR", error=message)
                return ConversationReply(message, session.session_id, session.current_assessment_id,
                                         tuple(tool_names), "tool-call limit reached")

            history.append(LLMMessage("assistant", response.content,
                                      tuple(response.tool_calls)))
            for call in response.tool_calls:
                signature = (call.name, json.dumps(dict(call.arguments), sort_keys=True, default=str))
                if signature in signatures:
                    message = ("Repeated tool call detected. Execution stopped safely; deterministic "
                               "results already produced remain authoritative.")
                    self._event(session, "TOOL_LOOP_LIMIT", tool_name=call.name,
                                arguments_summary=protect(self._argument_summary(call.arguments)),
                                result_status="ERROR", error=message)
                    return ConversationReply(message, session.session_id, session.current_assessment_id,
                                             tuple(tool_names), "repeated tool call")
                signatures.add(signature)
                used_tool = True
                tool_names.append(call.name)
                summary = protect(self._argument_summary(call.arguments))
                self._event(session, "TOOL_EXECUTION_STARTED", tool_name=call.name,
                            arguments_summary=summary, result_status="STARTED")
                result = self.tools.execute(call.name, call.arguments, context)
                payload = protect(asdict(result))
                if epfo_session:
                    result = replace(result, error=protect(result.error))
                self._event(session, "TOOL_EXECUTION_COMPLETED", tool_name=call.name,
                            arguments_summary=summary,
                            result_status="SUCCESS" if result.ok else "ERROR", error=result.error)
                session.recent_tool_results.append({"tool": call.name, "ok": result.ok,
                                                    "data_keys": tuple(result.data.keys()),
                                                    "error": result.error})
                session.recent_tool_results[:] = session.recent_tool_results[-10:]
                history.append(LLMMessage("tool", json.dumps(payload, sort_keys=True, default=str),
                                          tool_call_id=call.call_id, name=call.name))

        raise AssertionError("unreachable")
