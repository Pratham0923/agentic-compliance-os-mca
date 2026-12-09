"""Reproducible synthetic HTTP probes; writes observations, never files externally.

Start a dedicated local server with an isolated COMPLIANCE_DATA_DIR first.
Usage: python scripts/verify_project_workflows.py --output .tmp/verification/live.json
These probes record failures as evidence; exit 0 means the probe completed, not PASS.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from io import BytesIO
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import httpx
import fitz
from pypdf import PdfReader
from api.product_service import plain
from domains.esic.sample_cases import build_sample_case


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8765")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not args.url.startswith(("http://127.0.0.1:", "http://localhost:")):
        parser.error("Use an isolated loopback server only")
    client = httpx.Client(base_url=args.url, timeout=120)
    observations = {}

    def request(label, method, path, **kwargs):
        response = client.request(method, path, **kwargs)
        try:
            body = response.json()
        except ValueError:
            body = response.text[:300]
        observations[label] = {"http": response.status_code, "body": body}
        return body

    request("health", "GET", "/health")
    for domain in ("MCA", "GST", "ESIC", "EPFO"):
        request(f"catalog_{domain}", "GET", f"/compliances?domain={domain}")
    company = {"name": "Verification Entity A", "cin": "U62000MH2018PLC123456",
               "financial_year_start": "2024-04-01", "financial_year_end": "2025-03-31"}
    workspace = request("company_a", "POST", "/company", json=company)["workspace_id"]
    other = request("company_b", "POST", "/company", json={"name": "Verification Entity B"})["workspace_id"]
    request("invalid_company_dates", "POST", "/company",
            json={"name": "Invalid synthetic date", "financial_year_start": "not-a-date",
                  "financial_year_end": "2024-02-30"})
    pdf = fitz.open()
    pdf.new_page().insert_text((72, 72), "Synthetic verification evidence. No legal certification.")
    content = pdf.tobytes()
    for label in ("upload_valid", "upload_duplicate"):
        request(label, "POST", "/documents", data={"workspace_id": workspace, "document_type": "SUPPORTING_DOCUMENT"},
                files={"file": ("synthetic.pdf", content, "application/pdf")})
    request("upload_invalid_pdf", "POST", "/documents",
            data={"workspace_id": workspace, "document_type": "SUPPORTING_DOCUMENT"},
            files={"file": ("invalid.pdf", b"not a PDF", "application/pdf")})
    request("entity_b_documents", "GET", f"/documents/{other}")
    assessment_ids = {}
    for domain in ("MCA", "GST", "ESIC", "EPFO"):
        base = {"workspace_id": workspace, "domain": domain}
        request(f"empty_{domain}", "POST", "/assessment", json=base)
        empty_scope = request(f"empty_scope_{domain}", "POST", "/assessment",
                              json={**base, "requested_compliances": []})
        if isinstance(empty_scope, dict) and empty_scope.get("overall_readiness") == "READY_FOR_FILING":
            request(f"empty_scope_approval_{domain}", "POST", f"/approval/{empty_scope['assessment_id']}",
                    json={"action": "APPROVE_REPORT", "reviewer_id": "synthetic-reviewer",
                          "recorded_at": datetime.now(timezone.utc).isoformat(), "reason": "Empty scope probe"})
        request(f"unsupported_{domain}", "POST", "/assessment",
                json={**base, "requested_compliances": [f"{domain}.DOES_NOT_EXIST"]})
        demo = request(f"demo_{domain}", "POST", "/assessment", json={**base, "use_demo_data": True})
        if "assessment_id" not in demo:
            continue
        identifier = demo["assessment_id"]
        assessment_ids[domain] = identifier
        for endpoint in ("findings", "remediation", "critic"):
            request(f"{endpoint}_{domain}", "GET", f"/{endpoint}/{identifier}")
        action = {"action": "APPROVE_REPORT", "reviewer_id": "synthetic-reviewer",
                  "recorded_at": datetime.now(timezone.utc).isoformat(), "reason": "Synthetic review"}
        request(f"approve_{domain}", "POST", f"/approval/{identifier}", json=action)
        report = request(f"report_{domain}", "POST", f"/report/{identifier}")
        export = client.get(f"/report/{identifier}/export/pdf")
        text = "\n".join(page.extract_text() for page in PdfReader(BytesIO(export.content)).pages)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        (args.output.parent / f"{args.output.stem}-{domain}.pdf").write_bytes(export.content)
        docx = client.get(f"/report/{identifier}/export/docx")
        (args.output.parent / f"{args.output.stem}-{domain}.docx").write_bytes(docx.content)
        observations[f"export_{domain}"] = {
            "pdf_http": export.status_code, "docx_http": docx.status_code,
            "filename": export.headers.get("content-disposition"),
            "text": text, "evidence_ids_in_pdf": {
                ref["document_id"]: ref["document_id"] in text
                for ref in report["report"]["evidence_summary"]}}
        review = {**action, "action": "ESCALATE_LEGAL_REVIEW", "reason": "Synthetic subsequent review"}
        request(f"subsequent_review_{domain}", "POST", f"/approval/{identifier}", json=review)
        request(f"retry_review_{domain}", "POST", f"/approval/{identifier}", json=review)
        request(f"report_after_review_{domain}", "GET", f"/report/{identifier}")
        request(f"chat_{domain}", "POST", "/chat",
                json={"workspace_id": workspace, "message": "Show my current assessment status", "provider": "local"})
    for domain, identifier in assessment_ids.items():
        request(f"historical_report_{domain}", "POST", f"/report/{identifier}")
    esic = plain(build_sample_case("contribution_mismatch"))
    esic.pop("documents", None)
    for case in ("contribution_mismatch", "compliant", "payment_challan_mismatch"):
        ctx = plain(build_sample_case(case))
        ctx.pop("documents", None)
        request(f"esic_structured_{case}", "POST", "/assessment",
                json={"workspace_id": other, "domain": "ESIC",
                      "module_contexts": {"ESIC.CONTRIBUTION": ctx}})
    esic["payment_date"] = "not-a-date"
    request("esic_invalid_date", "POST", "/assessment",
            json={"workspace_id": other, "domain": "ESIC",
                  "module_contexts": {"ESIC.CONTRIBUTION": esic}})
    for label, value in (("one", {"profile": {"gstin": "29ABCDE1234F1Z5"}}),
                         ("two", {"profile": {"gstin": "INVALID"}})):
        request(f"gst_context_{label}", "POST", "/assessment",
                json={"workspace_id": workspace, "domain": "GST",
                      "requested_compliances": ["GST.REGISTRATION"],
                      "module_contexts": {"GST.REGISTRATION": value}})
    request("cross_domain_scope", "POST", "/assessment",
            json={"workspace_id": workspace, "domain": "ESIC", "requested_compliances": ["MCA.AOC4"]})
    request("chat_missing_provider", "POST", "/chat",
            json={"workspace_id": workspace, "message": "status", "provider": "gemini"})
    observations["assessment_ids"] = assessment_ids
    observations["workspace_id"] = workspace
    args.output.write_text(json.dumps(observations, indent=2), encoding="utf-8")
    print(json.dumps({key: {"http": value.get("http"),
                           "readiness": value.get("body", {}).get("overall_readiness")
                           if isinstance(value.get("body"), dict) else None}
                      for key, value in observations.items() if isinstance(value, dict)}, indent=2))
    print(f"Observations saved to {args.output}; evaluate contents for verdicts.")


if __name__ == "__main__":
    main()
