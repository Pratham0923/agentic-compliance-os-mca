"""MGT-7/MGT-7A findings-based validation (Phase 5).

These validators are intentionally independent of the final readiness engine.
They return ``Finding`` objects and never convert uncertainty into a failure.
"""

from datetime import date
from decimal import Decimal
from core.models import Finding
from .applicability import compare_requested_form, determine_applicability
from .schema import AnnualReturnContext, AnnualReturnForm, FormComparison, Scope, Truth, DataState, Completeness, PersonnelRole


def finding(rule_id, status, title, message, evidence=None, confidence=1.0):
    return Finding(f"{rule_id}-{status}", "MGT7", rule_id, "VALIDATION", status, "ERROR" if status == "FAIL" else "REVIEW" if status == "REVIEW" else "INFO", title, message, evidence or {}, confidence=confidence)


def validate_applicability(context: AnnualReturnContext):
    decision = determine_applicability(context)
    findings = []
    if decision.scope is Scope.OUT_OF_SCOPE:
        findings.append(finding("MGT7-APP-SCOPE-001", "NOT_APPLICABLE", "Unsupported regime", "The company is outside the supported MGT MVP scope."))
    elif decision.scope is Scope.UNRESOLVED or decision.expected_form is AnnualReturnForm.UNRESOLVED:
        findings.append(finding("MGT7-APP-SCOPE-001", "REVIEW", "Applicability unresolved", "Material classification facts or legal timing remain unresolved.", {"unresolved_facts": decision.unresolved_facts}, .6))
    else:
        findings.append(finding("MGT7-APP-SCOPE-001", "PASS", "Applicability resolved", "Supported annual-return scope was determined.", {"form": decision.expected_form.value}))
    comparison = compare_requested_form(context, decision)
    if comparison is FormComparison.MATCH:
        findings.append(finding("MGT7-APP-FORM-001", "PASS", "Form matches applicability", f"Requested {context.requested_form.value} matches expected {decision.expected_form.value}."))
    elif comparison is FormComparison.MISMATCH:
        findings.append(finding("MGT7-APP-FORM-001", "FAIL", "Wrong annual-return form", f"Requested {context.requested_form.value}; expected {decision.expected_form.value}.", {"requested": context.requested_form.value, "expected": decision.expected_form.value}))
    else:
        findings.append(finding("MGT7-APP-FORM-001", "REVIEW", "Form comparison unresolved", "Applicability or requested form is unresolved."))
    return findings


def validate_deadline(context: AnnualReturnContext):
    d = context.deadline
    if d.statutory_due_date is None or d.evaluation_date is None:
        return [finding("MGT7-DATE-FILING-001", "REVIEW", "Deadline unresolved", d.reference_basis or "No verified statutory deadline is available.", {"review_gate_ids": [g.value for g in d.review_gate_ids]})]
    if d.late is Truth.YES:
        return [finding("MGT7-DATE-FILING-001", "FAIL", "Annual return is late", "The statutory due date has passed; delayed filing may still be legally possible and lateness is separate from filing impossibility.", {"due_date": d.effective_due_date, "days_late": d.days_late, "legal_filing_possibility": d.legal_filing_possibility})]
    return [finding("MGT7-DATE-FILING-001", "PASS", "Annual return deadline met", "The annual return is due today or remains within the filing period.", {"due_date": d.effective_due_date, "days_remaining": d.days_remaining})]


def _field_for(context, name):
    values = []
    for candidates in context.evidence.observations.values():
        values.extend(f for f in candidates if f.field_name == name)
    for document in context.documents:
        field = document.extracted_fields.get(name)
        if field: values.append(field)
    return values


def validate_document_structure(context):
    findings = []
    for document in context.documents:
        status = document.metadata.get("intake_status")
        if status in {"FILE_NOT_FOUND", "INVALID_FILE_TYPE", "PDF_READ_ERROR", "OCR_REQUIRED", "DOCUMENT_TYPE_MISMATCH"}:
            findings.append(finding("MGT7-STRUCT-FILE-001", "REVIEW", "Document is not usable", f"{document.file_name or document.document_id}: {status}.", {"document_id": document.document_id}))
        elif status == "IDENTITY_REVIEW_REQUIRED":
            findings.append(finding("MGT7-STRUCT-FORM-001", "REVIEW", "Document identity unresolved", f"{document.file_name or document.document_id} could not be identified confidently."))
        elif status == "ACCEPTED":
            findings.append(finding("MGT7-STRUCT-FILE-001", "PASS", "Document accepted", f"{document.file_name or document.document_id} passed intake."))
    if not context.documents:
        return [finding("MGT7-STRUCT-FILE-001", "REVIEW", "No evidence documents", "No MGT evidence document is available.")]
    return findings


def validate_mgt7(context: AnnualReturnContext):
    """Run only Phase 5 validators; no readiness aggregation is performed."""
    findings = validate_applicability(context) + validate_deadline(context)
    findings.extend(validate_document_structure(context))
    return findings


# Stable descriptive entry points for the Phase 5 callers.
validate_form_applicability = validate_applicability
validate_deadline_findings = validate_deadline
