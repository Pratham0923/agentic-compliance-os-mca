"""Structural and extraction-evidence checks for MGT documents."""

from .validators import finding


def validate_mgt_documents(context):
    findings = []
    evidence_issues = []
    if not context.documents:
        return [finding("MGT7-STRUCT-FILE-001", "FAIL", "Core draft missing", "No MGT-7 or MGT-7A draft document was supplied.")]
    for document in context.documents:
        status = document.metadata.get("intake_status")
        if status == "ACCEPTED":
            findings.append(finding("MGT7-STRUCT-FILE-001", "PASS", "Document usable", f"{document.file_name or document.document_id} was accepted by MGT intake."))
        elif status in {"IDENTITY_REVIEW_REQUIRED", "DOCUMENT_TYPE_MISMATCH", "OCR_REQUIRED"}:
            findings.append(finding("MGT7-STRUCT-FORM-001", "REVIEW", "Document requires review", f"{document.file_name or document.document_id} has intake status {status}."))
        elif status in {"FILE_NOT_FOUND", "INVALID_FILE_TYPE", "PDF_READ_ERROR"}:
            findings.append(finding("MGT7-STRUCT-FILE-001", "FAIL", "Document unavailable", f"{document.file_name or document.document_id} cannot be used: {status}."))
        conflicts = document.metadata.get("extraction_conflicts", [])
        if conflicts:
            evidence_issues.append({"document_id": document.document_id,
                                    "message": "Conflicting extracted candidates require review.",
                                    "conflicts": conflicts})
        for schedule, details in document.metadata.get("table_profiles", {}).items():
            if details.get("completeness") in {"UNKNOWN", "PARTIAL"}:
                evidence_issues.append({"document_id": document.document_id,
                                        "message": f"{schedule} extraction is {details['completeness']}.",
                                        "schedule": schedule, "details": details})
    # MGT completeness uses rule IDs, not subject keys. Retain all subjects in
    # one rule evaluation, as disclosure completeness already does.
    if evidence_issues:
        findings.append(finding("MGT7-STRUCT-EVIDENCE-001", "REVIEW",
            "Evidence requires review",
            "; ".join(f"{issue['document_id']}: {issue['message']}" for issue in evidence_issues),
            {"issues": evidence_issues}, .6))
    return findings


def validate_document_evidence_conflicts(context):
    """A narrow public alias for callers that only want conflict/structure findings."""
    return validate_mgt_documents(context)


validate_mgt_document_structure = validate_mgt_documents
