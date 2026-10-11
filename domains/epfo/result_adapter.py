"""Map EPFO dictionaries to the existing ACOS finding/readiness contract."""
from hashlib import sha256
import json
from core.models import Finding
from core.readiness_engine import build_compliance_result
from .legal.sources import get_source
from .privacy import redact


def adapt_result(native):
    module = native["compliance_id"]
    findings = []
    for index, item in enumerate(native["findings"]):
        source_rows = [get_source(s).to_dict() for s in item.get("legal_sources", []) if get_source(s)]
        identity = json.dumps([module, item["rule_id"], item.get("evidence"), index], sort_keys=True)
        findings.append(Finding(
            finding_id="EPFO:" + sha256(identity.encode()).hexdigest()[:24],
            compliance="EPFO_" + module.split(".")[1], domain="EPFO", compliance_id=module,
            rule_id=item["rule_id"], rule_type="STRUCTURED_VALIDATION",
            status=item["outcome"], severity={"FAIL": "ERROR", "REVIEW": "REVIEW", "PASS": "INFO"}[item["outcome"]],
            title=item["rule_id"], message=item["message"], remediation=item.get("remediation"),
            evidence={"field_paths": item.get("evidence", []), "details": item.get("details", {}),
                      "evidence_refs": [r["document_id"] for r in native.get("evidence_references", [])],
                      "requires_provenance": True},
            source=redact({"source_ids": item.get("legal_sources", []), "sources": source_rows,
                           "rule_version": native["rule_version"], "verification_status": "UNVERIFIED",
                           "provenance": native.get("evidence_references", [])}),
        ))
    result = build_compliance_result("EPFO_" + module.split(".")[1], findings, False)
    result.metadata = {"mandatory_rules_complete": False, "rule_version": native["rule_version"],
                       "assessment_scope": native["assessment_scope"],
                       "evidence_references": native.get("evidence_references", [])}
    return result
