"""Article-group and cross-document facts; no mandatory-completeness validator."""
from copy import deepcopy
from dataclasses import dataclass, field

from . import schema as s
from .applicability import Decision, assess_applicability, provided


COMMON = (s.ArticleGroup.DEFINITIONS, s.ArticleGroup.MEETINGS, s.ArticleGroup.VOTING,
          s.ArticleGroup.DIRECTORS_BOARD, s.ArticleGroup.BOARD_PROCEEDINGS)
SHARES = (s.ArticleGroup.SHARE_CAPITAL_CLASSES, s.ArticleGroup.TRANSFER_TRANSMISSION,
          s.ArticleGroup.LIEN_CALLS_FORFEITURE, s.ArticleGroup.CAPITAL_ALTERATION,
          s.ArticleGroup.DIVIDENDS_RESERVES, s.ArticleGroup.ACCOUNTS, s.ArticleGroup.WINDING_UP_INDEMNITY)


@dataclass(frozen=True)
class GroupAssessment:
    group: s.ArticleGroup
    model_reference: bool
    present: s.Truth
    article_ids: tuple[str, ...]
    declared_bases: tuple[s.ProvisionBasis, ...]
    mandatory: bool = False
    review_gate_ids: tuple[str, ...] = ()


@dataclass
class StructureResult:
    decision: Decision
    adoption: s.ModelAdoption
    groups: list[GroupAssessment]
    private_restrictions: s.PrivateCompanyRestrictions
    missing_restriction_facts: tuple[str, ...]
    model_exclusions: s.Schedule[str]
    model_modifications: s.Schedule[str]
    review_gate_ids: tuple[str, ...]
    effective_model_adoption: str = 'UNRESOLVED'
    company_facts: s.Company = field(default_factory=s.Company)


def expected_article_groups(model: s.ScheduleModel) -> tuple[s.ArticleGroup, ...]:
    """Reference groups only: their omission is never automatically a defect."""
    if model in (s.ScheduleModel.TABLE_F, s.ScheduleModel.TABLE_G, s.ScheduleModel.TABLE_I):
        return COMMON + SHARES + (() if model == s.ScheduleModel.TABLE_F else (s.ArticleGroup.MEMBERS,))
    if model in (s.ScheduleModel.TABLE_H, s.ScheduleModel.TABLE_J):
        return COMMON + (s.ArticleGroup.MEMBERS,)
    return ()


def assess_structure(case: s.AOACase) -> StructureResult:
    app = assess_applicability(case)
    a = case.declared.articles
    expected = expected_article_groups(app.schedule_model)
    groups = []
    gates = list(app.review_gate_ids) + [s.LegalGateID.MODEL_AMBIGUITY.value]
    for group in s.ArticleGroup:
        if group == s.ArticleGroup.UNKNOWN:
            continue
        rows = [r for r in a.groups.rows if r.group == group]
        flags = {r.present for r in rows}
        if s.Truth.YES in flags and s.Truth.NO not in flags:
            presence = s.Truth.YES
        elif rows and flags == {s.Truth.NO}:
            presence = s.Truth.NO
        elif not rows and a.groups.state == s.DataState.PROVIDED and a.groups.completeness == s.Completeness.COMPLETE:
            presence = s.Truth.NO
        else:
            presence = s.Truth.UNKNOWN
        gate_ids = ()
        if group == s.ArticleGroup.ENTRENCHMENT:
            gate_ids = (s.LegalGateID.ENTRENCHMENT.value,)
        elif group in (s.ArticleGroup.SHARE_CAPITAL_CLASSES, s.ArticleGroup.WINDING_UP_INDEMNITY):
            gate_ids = (s.LegalGateID.SPECIAL_CLASSES.value,)
        groups.append(GroupAssessment(group, group in expected, presence,
            tuple(r.article_id for r in rows), tuple(dict.fromkeys(r.declared_basis for r in rows)),
            review_gate_ids=gate_ids))
    restrictions = deepcopy(a.private_restrictions)
    missing = []
    if app.private_restrictions_apply == s.Truth.YES:
        for name in ('transfer_of_shares', 'member_limit', 'public_invitation_securities'):
            if name == 'member_limit' and app.member_limit_applies != s.Truth.YES:
                continue
            if getattr(restrictions, name).present == s.Truth.NO:
                missing.append(name)
    if a.entrenchment.present != s.Truth.NO:
        gates.append(s.LegalGateID.ENTRENCHMENT.value)
    decision = app.decision
    if missing or a.adoption in (s.ModelAdoption.PARTLY, s.ModelAdoption.NOT_ADOPTED):
        decision = Decision.REVIEW
    elif decision == Decision.SUPPORTED and a.adoption == s.ModelAdoption.UNKNOWN:
        decision = Decision.UNRESOLVED
    return StructureResult(decision, a.adoption, groups, restrictions, tuple(missing),
        deepcopy(a.model_exclusions), deepcopy(a.model_modifications), tuple(dict.fromkeys(gates)),
        company_facts=deepcopy(case.declared.company))


@dataclass(frozen=True)
class ComparisonFact:
    field_path: str
    aoa_value: object
    moa_value: object
    equal: s.Truth
    comparable: s.Truth


@dataclass
class ConsistencyResult:
    decision: Decision
    comparisons: list[ComparisonFact] = field(default_factory=list)
    review_gate_ids: tuple[str, ...] = (s.LegalGateID.MOA_INTERPRETATION.value,)
    reason: str = ''


def compare_moa_facts(context: s.MOAConsistency) -> ConsistencyResult:
    """Compare identified snapshots only; never interpret MOA objects/powers.

    Raw equality is a fact even when scope is unresolved. Only comparable=YES
    can be used by later validators; distinct document versions need their own
    version identifiers, not identical version labels across MOA and AOA.
    """
    a, m = context.aoa, context.moa
    scoped = (bool(a.document_id and m.document_id and a.document_id != m.document_id)
              and all(provided(v) for v in (context.moa_reference, context.comparison_scope,
                  a.document_version, m.document_version, a.as_of, m.as_of, a.cin, m.cin))
              and a.as_of.value == m.as_of.value and a.cin.value == m.cin.value)
    pairs = [('cin', a.cin, m.cin), ('name', a.name, m.name),
             ('authorised_capital', a.authorised_capital, m.authorised_capital)]
    comparisons = []
    for path, left, right in pairs:
        known = provided(left) and provided(right)
        comparable = scoped and known
        if path == 'authorised_capital' and known:
            comparable = comparable and isinstance(left.value, s.Money) and isinstance(right.value, s.Money)
            comparable = comparable and bool(left.value.currency) and left.value.currency == right.value.currency
            comparable = comparable and left.value.amount is not None and right.value.amount is not None
        equal = s.Truth.YES if known and left.value == right.value else s.Truth.NO if known else s.Truth.UNKNOWN
        comparisons.append(ComparisonFact(path, deepcopy(left.value), deepcopy(right.value), equal,
            s.Truth.YES if comparable else s.Truth.UNKNOWN))
    for path in ('company_class', 'legal_structure', 'has_share_capital'):
        left, right = getattr(a, path), getattr(m, path)
        known = left.value not in ('UNKNOWN', 'NOT_APPLICABLE', 'OTHER') and right.value not in ('UNKNOWN', 'NOT_APPLICABLE', 'OTHER')
        comparisons.append(ComparisonFact(path, left, right,
            s.Truth.YES if known and left == right else s.Truth.NO if known else s.Truth.UNKNOWN,
            s.Truth.YES if scoped and known else s.Truth.UNKNOWN))
    mismatch = any(c.comparable == s.Truth.YES and c.equal == s.Truth.NO for c in comparisons)
    complete = all(c.comparable == s.Truth.YES for c in comparisons)
    decision = Decision.REVIEW if mismatch else Decision.SUPPORTED if complete else Decision.UNRESOLVED
    return ConsistencyResult(decision, comparisons,
        reason='Comparable factual mismatch.' if mismatch else 'Snapshot comparison only; objects/powers and legal validity remain unassessed.')
