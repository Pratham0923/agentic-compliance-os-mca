"""One safety/evidence boundary shared by imported assessors and ACOS pipelines."""
from copy import deepcopy
from functools import wraps
import re
from .evidence.normalizer import normalize_evidence
from .evidence.processor import process_evidence
from .evidence.evidence_requirements import get_required_evidence
from .privacy import redact_known, public_document_id
from .validation import validate_inputs, issue
from .reconciliation import reconcile
from .rules.common import readiness

VERSION = "acos-epfo-1"
LIMITATION = (
    "Structured consistency checks only. Statutory applicability, contribution rates, "
    "ceilings, deadlines and source authenticity are not verified; professional review is required.")


def evidence_findings(module, raw):
    processed = process_evidence(raw, module)
    findings = [issue(module, "DOCUMENT_MISSING", "Required evidence is missing: " + role,
                      outcome="REVIEW") for role in processed.missing]
    documents = raw.get("_documents", [])
    provenance = raw.get("_provenance", [])
    if not isinstance(documents, list) or not isinstance(provenance, list):
        return findings + [issue(module, "PROVENANCE_INVALID", "Evidence metadata must be arrays.")], []
    references = []
    for role in (item["evidence_type"] for item in get_required_evidence(module)):
        candidates = [d for d in documents if isinstance(d, dict) and
                      str(d.get("document_type", "")).upper().removeprefix("EPFO_") == role]
        linked = False
        for doc in candidates:
            identifier = doc.get("document_id")
            digest = doc.get("sha256")
            if not isinstance(identifier, str) or not identifier or not isinstance(digest, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", digest):
                continue
            locations = [p for p in provenance if isinstance(p, dict)
                         and p.get("document_id") == identifier
                         and (isinstance(p.get("page"), int) and not isinstance(p.get("page"), bool) and p["page"] > 0
                              or isinstance(p.get("row"), int) and not isinstance(p.get("row"), bool) and p["row"] > 0)]
            if locations:
                linked = True
                references.append({"document_id": public_document_id(identifier), "document_type": "EPFO_" + role,
                                   "sha256": digest.lower(), "locations": [
                                       {k: p[k] for k in ("page", "row") if k in p} for p in locations],
                                   "verification": "USER_SUPPLIED_NOT_VERIFIED"})
        if not linked:
            findings.append(issue(module, "PROVENANCE_MISSING", "Traceable document hash and page/row are required for " + role,
                                  outcome="REVIEW"))
    return findings, references


def safe_assessor(module):
    def decorate(function):
        @wraps(function)
        def assess(context=None, evidence=None):
            raw_context = {} if context is None else deepcopy(context)
            raw_evidence = {} if evidence is None else deepcopy(evidence)
            base = {"compliance_id": module, "name": module, "findings": []}
            try:
                context = normalize_evidence(raw_context)
                evidence = normalize_evidence(raw_evidence)
                problems = validate_inputs(module, context, evidence)
                if problems:
                    base["findings"] = problems
                else:
                    base = function(context, evidence)
                    base["findings"].extend(reconcile(module, context, evidence))
                    gaps, references = evidence_findings(module, raw_evidence)
                    base["findings"].extend(gaps)
                    base["evidence_references"] = references
            except Exception:
                # Domain isolation: never copy exception text or raw values to outputs.
                base = {"compliance_id": module, "name": module, "findings": [
                    issue(module, "ASSESSMENT_ERROR", "EPFO assessment could not safely process the input.", outcome="REVIEW")]}
            base["findings"].append(issue(module, "LEGAL_SCOPE_REVIEW", LIMITATION, outcome="REVIEW"))
            base["readiness"] = readiness(base["findings"])
            base["rule_version"] = VERSION
            base["mandatory_rules_complete"] = False
            base["assessment_scope"] = "STRUCTURED_CONSISTENCY_ONLY"
            return redact_known(base, raw_context, raw_evidence)
        return assess
    return decorate
