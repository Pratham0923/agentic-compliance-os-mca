"""Mentor-friendly in-process smoke test for the Phase K product flow."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient
from api.main import app


def main():
    client = TestClient(app)
    company = client.post("/company", json={
        "name": "Synthetic Phase K Demonstration Company",
        "cin": "U62000MH2018PLC123456",
    }).json()
    workspace_id = company["workspace_id"]
    assessment_response = client.post("/assessment", json={
        "workspace_id": workspace_id, "domain": "MCA", "use_demo_data": True,
    })
    assessment_response.raise_for_status()
    assessment = assessment_response.json()
    assessment_id = assessment["assessment_id"]
    chat_response = client.post("/chat", json={
        "workspace_id": workspace_id,
        "message": "Show my current assessment status",
        "provider": "local",
    })
    chat_response.raise_for_status()
    legal_response = client.post("/legal-search", json={
        "question": "What is the legal basis for AOC-4 filing timing?", "module": "AOC4",
    })
    legal_response.raise_for_status()
    report_response = client.post(f"/report/{assessment_id}")
    report_response.raise_for_status()

    print("PHASE K API + FRONTEND SMOKE")
    print(f"Health: {client.get('/health').json()['status']}")
    print(f"Workspace: {workspace_id[:12]}...")
    print(f"Assessment: {assessment_id}")
    print(f"Overall readiness: {assessment['overall_readiness']}")
    print("Modules: " + ", ".join(
        f"{item['canonical_id']}={item['outcome']}" for item in assessment["modules"]))
    print("Chat tools: " + ", ".join(chat_response.json()["reply"]["tool_calls"]))
    print(f"Legal retrieval: {legal_response.json()['status']} "
          f"({len(legal_response.json()['citations'])} citation(s))")
    print(f"Report: {report_response.json()['status']}")
    print("Frontend: GET / (serve with: uvicorn api.main:app --reload)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

