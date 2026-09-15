"""Mentor-friendly Phase I tool-calling demonstration."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agents.conversational_agent import ConversationalAgent
from llm.gemini_provider import GeminiProvider
from llm.mock_provider import DeterministicDemoProvider
from scripts.run_orchestration_demo import build_demo_request


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description="Phase I conversational compliance demo")
    parser.add_argument("--provider", choices=("mock", "gemini"), default="mock")
    args = parser.parse_args(argv)
    provider = GeminiProvider() if args.provider == "gemini" else DeterministicDemoProvider()
    agent = ConversationalAgent(provider)

    with TemporaryDirectory(prefix="conversational_demo_") as directory:
        request = build_demo_request(directory)
        session = agent.new_session(
            company_context=request.company_context,
            module_contexts=request.module_contexts,
            documents=request.documents,
            module_options=request.module_options,
            configuration=request.configuration,
        )
        for prompt in ("Check my MCA compliance.", "What should I fix first?",
                       "What is the legal basis for the blocking finding?"):
            print(f"USER:\n{prompt}\n")
            reply = agent.chat(prompt, session)
            if reply.tool_calls:
                print("TOOL:\n" + ", ".join(reply.tool_calls) + "\n")
            print(f"AGENT:\n{reply.text}\n")
        print(f"AUDIT:\n{len(agent.audit_trail(session))} privacy-safe conversational events recorded")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
