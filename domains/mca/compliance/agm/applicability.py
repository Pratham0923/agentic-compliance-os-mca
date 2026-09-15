"""Ordinary section 96 baseline decisions, not meeting readiness or legal clearance."""
from copy import deepcopy

from .schema import (
    AGMContext, ApplicabilityAssessment, ApplicabilityStatus, CompanyClass,
    DataState, Fact, LegalGateID as Gate, MeetingKind, MeetingMode, Truth,
)


def provided(fact: Fact):
    """Missing/unknown/NA values are never promoted merely because value is populated."""
    return fact.value if fact.state == DataState.PROVIDED else None


def assess_applicability(context: AGMContext) -> ApplicabilityAssessment:
    d = context.declared
    c, e = d.company, d.meeting.event
    result = ApplicabilityAssessment(
        implementation_status='IMPLEMENTED', event_id=e.event_id,
        source_ids=['AGM-S01'], input_snapshot=deepcopy(d),
        evaluation_date=context.evaluation_date, legal_regime_date=context.legal_regime_date,
        review_gate_ids=[Gate.CURRENT_LAW, Gate.SS2])

    def unresolved(reason, gate=Gate.SPECIAL_CLASSES):
        result.reason = reason
        if gate not in result.review_gate_ids:
            result.review_gate_ids.append(gate)
        return result

    if c.incorporated_in_india != Truth.YES:
        return unresolved('Domestic company status is missing, disputed or outside the ordinary branch.')
    if c.opc == Truth.YES:
        if (c.company_class != CompanyClass.OPC or c.public == Truth.YES or c.deemed_public == Truth.YES
                or c.section8 == Truth.YES or c.producer_company == Truth.YES):
            return unresolved('OPC declaration conflicts with company classification.')
        result.status = ApplicabilityStatus.NOT_REQUIRED
        result.reason = 'Established domestic OPC: section 96 excludes AGM; member action is separate.'
        return result
    if c.opc != Truth.NO or c.company_class not in (CompanyClass.PRIVATE, CompanyClass.PUBLIC):
        return unresolved('Explicit non-OPC and ordinary private/public classification required.')
    if ((c.company_class == CompanyClass.PRIVATE and (c.private != Truth.YES or c.public != Truth.NO))
            or (c.company_class == CompanyClass.PUBLIC and (c.public != Truth.YES or c.private != Truth.NO))):
        return unresolved('Independent private/public facts are missing or contradictory.')
    special = ('deemed_public', 'government_company', 'section8', 'producer_company',
               'nidhi', 'ifsc', 'special_act', 'exemption_claimed', 'listed', 'equity_listed')
    if any(getattr(c, name) != Truth.NO for name in special):
        return unresolved('Special-class, listing, government or exemption facts are unresolved or require review.')
    if c.other_special_regime.state != DataState.NOT_APPLICABLE:
        return unresolved('Other special regimes must be explicitly recorded as not applicable.')
    if d.requirement.historical_relief_claimed != Truth.NO:
        return unresolved('Historical relief scope is not cleared.', Gate.HISTORICAL_RELIEF)
    if e.mode != MeetingMode.PHYSICAL:
        return unresolved('Virtual/hybrid or unknown meeting mechanics are outside the ordinary physical branch.', Gate.VIRTUAL_HYBRID)
    if e.kind in (MeetingKind.OPC_MEMBER_ACTION, MeetingKind.TRIBUNAL_DIRECTED):
        return unresolved('Declared event requires separate member-action/Tribunal analysis.', Gate.ADJOURNMENT)
    result.status = ApplicabilityStatus.REQUIRED
    result.reason = 'Section 96 ordinary domestic non-OPC baseline requires AGM; timing classification is assessed separately.'
    return result
