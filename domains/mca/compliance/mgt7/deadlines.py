"""Ordinary MGT-7 deadline assessment; OPC and relief remain review-gated."""

from dataclasses import replace
from datetime import date, timedelta

from .schema import AGMState, AnnualReturnContext, CompanyClass, LegalGateID, Truth


FILING_PERIOD_DAYS = 60


def assess_deadline(context: AnnualReturnContext, evaluation_date: date | None = None):
    evaluation_date = evaluation_date or context.evaluation_date
    d = context.deadline
    d.evaluation_date = evaluation_date
    c = context.declared.classification
    # The form route is known for OPC, but Phase 1 expressly leaves its date open.
    if c.opc is Truth.YES or c.company_class is CompanyClass.OPC:
        d.reference_basis = "OPC annual-return deadline unresolved under LR-01"
        d.legal_filing_possibility = "UNKNOWN"
        d.late = Truth.UNKNOWN
        d.review_gate_ids = [LegalGateID.OPC_DEADLINE]
        d.source_ids = ["SRC-ACT", "SRC-2025-358"]
        d.readiness_policy_effect = "REVIEW: resolve OPC deadline before readiness"
        d.implementation_status = "IMPLEMENTED"
        return d
    agm = context.declared.agm
    if agm.state is AGMState.HELD:
        if agm.actual_date is None:
            return _unresolved(d, "AGM actual date missing", LegalGateID.EXCEPTIONAL_AGM)
        d.reference_date = agm.actual_date
        d.reference_basis = "section 92(4): 60 days from evidenced AGM"
    elif agm.state is AGMState.NOT_HELD:
        if agm.declared_due_date is None:
            return _unresolved(d, "date on which AGM should have been held missing", LegalGateID.EXCEPTIONAL_AGM)
        d.reference_date = agm.declared_due_date
        d.reference_basis = "section 92(4): 60 days from declared AGM due date; basis requires later evidence"
        if not agm.due_date_basis:
            d.review_gate_ids = [LegalGateID.EXCEPTIONAL_AGM]
    else:
        return _unresolved(d, "AGM state unresolved", LegalGateID.EXCEPTIONAL_AGM)
    d.statutory_due_date = d.reference_date + timedelta(days=FILING_PERIOD_DAYS)
    d.effective_due_date = d.statutory_due_date
    d.source_ids = ["SRC-ACT"]
    d.legal_filing_possibility = "POSSIBLE"
    if agm.extension.granted is Truth.YES:
        if agm.extension.extended_agm_due_date and agm.extension.order_document_ids:
            d.effective_due_date = agm.extension.extended_agm_due_date
            d.review_gate_ids = [LegalGateID.EXCEPTIONAL_AGM]
            d.readiness_policy_effect = "REVIEW: extension order scope/chronology requires legal review"
        else:
            d.review_gate_ids = [LegalGateID.EXCEPTIONAL_AGM]
            d.readiness_policy_effect = "REVIEW: claimed extension lacks verified order evidence"
    d.late = Truth.NO if evaluation_date <= d.effective_due_date else Truth.YES
    delta = (d.effective_due_date - evaluation_date).days
    d.days_remaining = max(delta, 0)
    d.days_late = max(-delta, 0)
    if d.late is Truth.YES and not d.readiness_policy_effect:
        d.readiness_policy_effect = "LATE: policy decision separate from legal filing possibility"
    d.implementation_status = "IMPLEMENTED"
    return d


def _unresolved(d, reason, gate):
    d.statutory_due_date = d.effective_due_date = None
    d.days_remaining = d.days_late = None
    d.late = Truth.UNKNOWN
    d.legal_filing_possibility = "UNKNOWN"
    d.reference_basis = reason
    d.review_gate_ids = [gate]
    d.readiness_policy_effect = "REVIEW: statutory basis or required fact unresolved"
    d.implementation_status = "IMPLEMENTED"
    return d
