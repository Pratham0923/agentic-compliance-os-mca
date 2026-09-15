"""Bounded applicability decisions; no appointment-validity or readiness verdicts."""
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import date
from .schema import (ADT1Context, ApplicabilityPlaceholder, ApplicabilityStatus as Status,
                     AppointmentType as Type, Authority, CompanyClass, DataState,
                     ImplementationScope, LegalGateID as Gate, Truth)


@dataclass
class OrdinaryBranchClearance:
    """Case-specific reviewed facts, never inferred from a selected form category.

    Source IDs identify the retained legal basis; reference identifies the review
    record establishing this case's ordinary regime (not global gate closure).
    """
    reference: str = ""
    source_ids: list[str] = field(default_factory=list)
    regime_date: date | None = None
    ordinary_regime_verified: bool = False
    no_new_appointment_verified: bool = False


@dataclass
class ADT1ApplicabilityDecision(ApplicabilityPlaceholder):
    implementation_status: str = field(default="IMPLEMENTED", init=False)


def classify_authority(event):
    """Only explicit operative appointment records count; recommendations do not."""
    values = {event.appointing_authority} - {Authority.UNKNOWN}
    for resolution in (event.agm_resolution, event.member_resolution,
                       event.board_appointment_resolution):
        if resolution.state == DataState.PROVIDED and resolution.authority != Authority.UNKNOWN:
            values.add(resolution.authority)
    return next(iter(values)) if len(values) == 1 else Authority.UNKNOWN


def assess_applicability(context: ADT1Context, clearance: OrdinaryBranchClearance | None = None):
    c = clearance or OrdinaryBranchClearance()
    d, e = context.declared, context.declared.event
    result = ADT1ApplicabilityDecision(
        triggering_event_id=e.event_id, event_type=e.appointment_type,
        appointing_authority=classify_authority(e),
        appointment_provision=e.appointment_provision_declared,
        legal_regime_date=context.legal_regime_date,
        form_version=context.form_version.identifier,
        facts_used=[repr(deepcopy(d)), repr(c)], source_ids=["ADT-S01", "ADT-S02"],
        legal_review_gate_ids=[Gate.CURRENT_RULES, Gate.CURRENT_KIT, Gate.CURRENT_LAW_EXEMPTIONS])
    gates = []
    if e.appointment_type == Type.FIRST_AUDITOR:
        gates.append(Gate.FIRST_AUDITOR)
    if e.appointment_type in {Type.CASUAL_VACANCY, Type.RESIGNATION_REPLACEMENT}:
        gates.append(Gate.CASUAL_VACANCY)
    government_values = [getattr(d.government, name) for name in (
        'government_company', 'central_government_owned_or_controlled',
        'state_government_owned_or_controlled', 'joint_government_owned_or_controlled',
        'indirect_control', 'accounts_subject_to_cag_appointed_audit')]
    if any(v != Truth.NO for v in government_values) or e.appointment_type in {Type.CAG_APPOINTMENT, Type.CAG_REAPPOINTMENT}:
        gates.append(Gate.CAG_GOVERNMENT)
    if d.classification.company_class in {CompanyClass.OPC, CompanyClass.UNKNOWN} or e.appointment_type == Type.OPC_MEMBER_APPOINTMENT:
        gates.append(Gate.OPC)
    if e.appointment_type in {Type.REMOVAL_REPLACEMENT, Type.NON_REAPPOINTMENT_REPLACEMENT,
                            Type.TRIBUNAL, Type.CENTRAL_GOVERNMENT, Type.OTHER, Type.UNKNOWN} or e.orders.rows:
        gates.append(Gate.AUDITOR_TRANSITIONS)
    if e.meetings.disputed_or_order_directed != Truth.NO:
        gates.append(Gate.AUDITOR_TRANSITIONS)
    if d.classification.special_regime_claimed != Truth.NO or d.classification.exemption_claimed != Truth.NO:
        gates.append(Gate.CURRENT_LAW_EXEMPTIONS)
    if not (c.reference and c.source_ids and c.ordinary_regime_verified and
            c.regime_date is not None and c.regime_date == context.legal_regime_date):
        result.unresolved_facts.append("Case-specific ordinary legal regime clearance")
    if gates:
        result.unresolved_facts.append("Exceptional, disputed or unknown branch facts")
    result.legal_review_gate_ids = list(dict.fromkeys(result.legal_review_gate_ids + gates))
    if e.appointment_type == Type.CONTINUATION:
        if not c.no_new_appointment_verified or any(r.state == DataState.PROVIDED for r in
                (e.agm_resolution, e.member_resolution, e.board_appointment_resolution)):
            result.unresolved_facts.append("No new appointment must be established without conflicting appointment records")
            result.legal_review_gate_ids.append(Gate.AUDITOR_TRANSITIONS)
        target = Status.NOT_REQUIRED
    elif e.appointment_type in {Type.AGM_APPOINTMENT, Type.AGM_REAPPOINTMENT}:
        target = Status.REQUIRED
        if result.appointing_authority != Authority.MEMBERS:
            result.unresolved_facts.append("Verified members' appointing authority")
        if e.appointment_provision_declared not in {"139(1)", "139(9)"}:
            result.unresolved_facts.append("Ordinary appointment provision")
        if not (e.event_id and e.meetings.appointment_at_agm == Truth.YES and
                e.agm_resolution.state == DataState.PROVIDED):
            result.unresolved_facts.append("Established ordinary appointing event")
    else:
        target = Status.UNRESOLVED
        result.unresolved_facts.append("Unsupported appointment branch")
    if result.unresolved_facts:
        result.decision_reason = "; ".join(result.unresolved_facts)
        result.implementation_scope = ImplementationScope.REVIEW_ONLY
    else:
        result.status = target
        result.implementation_scope = ImplementationScope.SUPPORTED
        result.source_ids = list(dict.fromkeys(result.source_ids + c.source_ids))
        result.filing_obligation_basis = "Section 139(1); Rule 4(2)" if target == Status.REQUIRED else "Established continuation without new appointment"
        result.decision_reason = result.filing_obligation_basis
    return result
