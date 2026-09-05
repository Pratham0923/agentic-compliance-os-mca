"""Deterministic MGT-7/MGT-7A classification and form selection.

The dated thresholds and exclusions are the bounded propositions recorded in
Phase 1. A missing or transition-sensitive fact produces an unresolved decision;
no private-company or declared-form shortcut is used.
"""

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal

from .schema import (
    AnnualReturnContext, AnnualReturnForm, CompanyClass, DataState, FormComparison,
    LegalGateID, Scope, Truth,
)


@dataclass(frozen=True)
class ThresholdRegime:
    regime_id: str
    effective_from: date
    effective_to: date | None
    paid_up_capital: Decimal
    turnover: Decimal
    source_ids: tuple[str, ...]


THRESHOLD_REGIMES = (
    ThresholdRegime("2021", date(2021, 4, 1), date(2022, 9, 15), Decimal("20000000"), Decimal("200000000"), ("SRC-2021-92",)),
    ThresholdRegime("2022", date(2022, 9, 15), date(2025, 12, 1), Decimal("40000000"), Decimal("400000000"), ("SRC-2022-700",)),
    ThresholdRegime("2025", date(2025, 12, 1), None, Decimal("100000000"), Decimal("1000000000"), ("SRC-2025-880",)),
)


@dataclass(frozen=True)
class ApplicabilityDecision:
    expected_form: AnnualReturnForm
    scope: Scope
    classification_date: date | None
    threshold_regime: str | None
    source_ids: tuple[str, ...]
    facts_used: tuple[str, ...]
    exclusions_considered: tuple[str, ...]
    unresolved_facts: tuple[str, ...]
    decision_basis: str
    confidence: str
    small_company: Truth
    declared_small_company: Truth
    declared_status_conflict: bool


def _regime(on: date) -> ThresholdRegime | None:
    for regime in THRESHOLD_REGIMES:
        if on >= regime.effective_from and (regime.effective_to is None or on < regime.effective_to):
            return regime
    return None


def classify_small_company(context: AnnualReturnContext) -> ApplicabilityDecision:
    c = context.declared.classification
    unresolved: list[str] = []
    facts_used = ["classification_date", "paid_up_capital", "turnover", "turnover_reference_period"]
    exclusions = ["holding_company", "subsidiary_company", "section_8", "special_act", "public_company"]
    on = c.classification_date
    regime = _regime(on) if on else None
    if on is None:
        unresolved.append("classification_date")
    elif regime is None:
        unresolved.append("historical_threshold_regime")
    if c.turnover_reference_period.start is None or c.turnover_reference_period.end is None:
        unresolved.append("turnover_reference_period")
    if c.paid_up_capital.state is not DataState.PROVIDED or c.paid_up_capital.value is None:
        unresolved.append("paid_up_capital")
    if c.turnover.state is not DataState.PROVIDED or c.turnover.value is None:
        unresolved.append("turnover")
    if c.opc is Truth.YES or c.company_class is CompanyClass.OPC:
        # OPC has the MGT-7A form route, but its deadline remains a separate gate.
        return ApplicabilityDecision(AnnualReturnForm.MGT7A, Scope.SUPPORTED, on, None,
                                     ("SRC-2021-159", "SRC-2025-358"), tuple(facts_used), tuple(exclusions),
                                     tuple(unresolved), "OPC form route verified; deadline mechanics separate", "HIGH", Truth.NOT_APPLICABLE,
                                     c.declared_small_company, False)
    if c.company_class is CompanyClass.PUBLIC:
        small = Truth.NO
    elif any(v is Truth.YES for v in (c.holding_company, c.subsidiary_company, c.section_8, c.special_act)):
        small = Truth.NO
    elif unresolved:
        small = Truth.UNKNOWN
    else:
        assert regime is not None
        capital = c.paid_up_capital.value.amount
        turnover = c.turnover.value.amount
        small = Truth.YES if capital <= regime.paid_up_capital and turnover <= regime.turnover else Truth.NO
    expected = AnnualReturnForm.MGT7A if small is Truth.YES else AnnualReturnForm.MGT7 if small is Truth.NO else AnnualReturnForm.UNRESOLVED
    source_ids = tuple((regime.source_ids if regime else ())) + ("SRC-ACT",)
    conflict = c.declared_small_company not in (Truth.UNKNOWN, Truth.MISSING, Truth.NOT_APPLICABLE) and c.declared_small_company is not small
    return ApplicabilityDecision(expected, Scope.SUPPORTED if not unresolved or small is not Truth.UNKNOWN else Scope.UNRESOLVED,
                                 on, regime.regime_id if regime else None, source_ids, tuple(facts_used), tuple(exclusions), tuple(unresolved),
                                 "dated thresholds and statutory exclusions" if not unresolved else "material facts unresolved", "HIGH" if not unresolved else "LOW",
                                 small, c.declared_small_company, conflict)


def determine_applicability(context: AnnualReturnContext) -> ApplicabilityDecision:
    decision = classify_small_company(context)
    context.applicability.expected_form = decision.expected_form
    context.applicability.scope = decision.scope
    context.applicability.classification_date = decision.classification_date
    context.applicability.source_ids = list(decision.source_ids)
    context.applicability.review_gate_ids = [LegalGateID.THRESHOLD_TIMING] if decision.unresolved_facts else []
    context.applicability.implementation_status = "IMPLEMENTED"
    return decision


def compare_requested_form(context: AnnualReturnContext, decision: ApplicabilityDecision | None = None) -> FormComparison:
    decision = decision or determine_applicability(context)
    if context.requested_form is AnnualReturnForm.UNRESOLVED or decision.expected_form is AnnualReturnForm.UNRESOLVED:
        return FormComparison.UNRESOLVED
    return FormComparison.MATCH if context.requested_form is decision.expected_form else FormComparison.MISMATCH
