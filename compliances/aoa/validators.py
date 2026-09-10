"""Deterministic AOA validations and conservative legal review routing."""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from core.models import Finding

from . import schema as s
from .applicability import MODELS, provided


def finding(rule_id: str, status: str, title: str, message: str,
            evidence: dict[str, Any] | None = None, confidence: float = 1.0) -> Finding:
    severity = {'FAIL': 'ERROR', 'REVIEW': 'REVIEW', 'PASS': 'INFO',
                'NOT_APPLICABLE': 'INFO'}[status]
    return Finding(finding_id=f'{rule_id}-AOA', compliance='AOA', rule_id=rule_id,
                   rule_type='LEGAL_VALIDATION', status=status, severity=severity,
                   title=title, message=message, evidence=evidence or {}, confidence=confidence)


def _truth(rule_id: str, title: str, value: s.Truth, *, no_is_fail: bool = False) -> Finding:
    if value == s.Truth.YES:
        return finding(rule_id, 'PASS', title, 'Required fact is supported.')
    if value == s.Truth.NOT_APPLICABLE:
        return finding(rule_id, 'NOT_APPLICABLE', title, 'Requirement is not applicable.')
    if value == s.Truth.NO and no_is_fail:
        return finding(rule_id, 'FAIL', title, 'Required provision is deterministically absent.')
    return finding(rule_id, 'REVIEW', title, 'The fact or supporting evidence is unresolved.')


def _group_state(case: s.AOACase, groups: Iterable[s.ArticleGroup]) -> s.Truth:
    wanted = set(groups)
    rows = [row for row in case.declared.articles.groups.rows if row.group in wanted]
    if any(row.present == s.Truth.YES or provided(row.text) or provided(row.heading) for row in rows):
        return s.Truth.YES
    if rows and all(row.present == s.Truth.NO for row in rows):
        return s.Truth.NO
    schedule = case.declared.articles.groups
    if schedule.state == s.DataState.PROVIDED and schedule.completeness == s.Completeness.COMPLETE:
        return s.Truth.NO
    return s.Truth.UNKNOWN


def validate_applicability(case: s.AOACase) -> list[Finding]:
    c, a = case.declared.company, case.declared.articles
    basic_known = (c.company_class in (s.CompanyClass.PRIVATE, s.CompanyClass.PUBLIC)
                   and c.legal_structure in MODELS and c.opc in (s.Truth.YES, s.Truth.NO)
                   and c.section8 in (s.Truth.YES, s.Truth.NO))
    share_known = c.has_share_capital in (s.Truth.YES, s.Truth.NO) and provided(a.legal_regime_date)
    review = (a.regime != s.AOARegime.COMPANIES_ACT_2013
              or c.special_act_or_exemption != s.Truth.NO
              or c.subsidiary_of_nonprivate_company != s.Truth.NO)
    return [
        finding('AOA-APP-001', 'PASS' if basic_known else 'REVIEW', 'AOA applicability facts',
                'Core company classification facts are established.' if basic_known else 'Company class, structure, OPC or Section 8 status is unresolved.'),
        finding('AOA-APP-002', 'PASS' if share_known else 'REVIEW', 'Capital and legal-date applicability',
                'Share-capital status and legal date are established.' if share_known else 'Share-capital status or legal date is unresolved.'),
        finding('AOA-APP-003', 'REVIEW' if review else 'PASS', 'Historical and special classification',
                'Historical, exemption or deemed-public treatment requires legal review.' if review else 'No historical, exemption or deemed-public branch is declared.'),
    ]


def validate_model_consistency(case: s.AOACase) -> list[Finding]:
    c, a = case.declared.company, case.declared.articles
    expected = MODELS.get(c.legal_structure, (s.ScheduleModel.UNKNOWN, s.Truth.UNKNOWN))[0]
    if expected == s.ScheduleModel.UNKNOWN or a.declared_model == s.ScheduleModel.UNKNOWN:
        status, message = 'REVIEW', 'The applicable or declared Schedule I model is unresolved.'
    elif expected != a.declared_model:
        status, message = 'FAIL', f'Declared {a.declared_model.value} conflicts with expected {expected.value}.'
    else:
        status, message = 'PASS', f'{a.declared_model.value} matches the established legal structure.'
    known = a.adoption in (s.ModelAdoption.WHOLLY, s.ModelAdoption.PARTLY, s.ModelAdoption.NOT_ADOPTED)
    return [
        finding('AOA-MODEL-001', status, 'Schedule I model consistency', message,
                {'declared_model': a.declared_model.value, 'expected_model': expected.value}),
        finding('AOA-MODEL-002', 'PASS' if known else 'REVIEW', 'Model adoption record',
                'Model adoption and modifications are recorded.' if known else 'Model adoption is unresolved.'),
        finding('AOA-MODEL-003', 'PASS' if a.adoption == s.ModelAdoption.WHOLLY else 'REVIEW',
                'Model default and incorporation references',
                'Whole adoption resolves the ordinary model relationship.' if a.adoption == s.ModelAdoption.WHOLLY else 'Section 5(8) defaults or incorporated-table mechanics require review.'),
    ]


def validate_private_restrictions(case: s.AOACase) -> list[Finding]:
    c, r = case.declared.company, case.declared.articles.private_restrictions
    specs = (('AOA-PRIVATE-001', 'Transfer restriction'), ('AOA-PRIVATE-002', 'Member limit'),
             ('AOA-PRIVATE-003', 'Public invitation prohibition'), ('AOA-PRIVATE-004', 'Member-count separation'))
    if c.company_class == s.CompanyClass.PUBLIC:
        return [finding(rule, 'NOT_APPLICABLE', title, 'Private-company requirement is not applicable.') for rule, title in specs]
    if c.company_class != s.CompanyClass.PRIVATE:
        return [finding(rule, 'REVIEW', title, 'Private-company applicability is unresolved.') for rule, title in specs]
    first = _truth('AOA-PRIVATE-001', 'Transfer restriction', r.transfer_of_shares.present, no_is_fail=True)
    second = (finding('AOA-PRIVATE-002', 'NOT_APPLICABLE', 'Member limit', 'The 200-member clause does not apply to an OPC.')
              if c.opc == s.Truth.YES else _truth('AOA-PRIVATE-002', 'Member limit', r.member_limit.present, no_is_fail=True))
    if second.status == 'PASS' and provided(r.stated_member_limit) and r.stated_member_limit.value > 200:
        second = finding('AOA-PRIVATE-002', 'FAIL', 'Member limit', 'The stated member limit exceeds 200.', {'limit': r.stated_member_limit.value})
    third = _truth('AOA-PRIVATE-003', 'Public invitation prohibition', r.public_invitation_securities.present, no_is_fail=True)
    count_status = 'PASS' if c.opc == s.Truth.YES or (provided(c.member_count) and provided(c.section268_count)) else 'REVIEW'
    fourth = finding('AOA-PRIVATE-004', count_status, 'Member-count separation',
                     'Actual and statutory member counts are separately represented.' if count_status == 'PASS' else 'Actual and statutory member counts are not both established.')
    return [first, second, third, fourth]


def validate_article_structure(case: s.AOACase) -> list[Finding]:
    a = case.declared.articles
    known = a.groups.state == s.DataState.PROVIDED and a.groups.completeness == s.Completeness.COMPLETE
    locators = all(row.article_id and (row.evidence_refs or provided(row.text) or provided(row.heading)) for row in a.groups.rows)
    structure_status = 'PASS' if known and locators else 'REVIEW'
    if a.purpose != s.AOAPurpose.INCORPORATION:
        execution_status = 'NOT_APPLICABLE'
    elif a.execution.state != s.DataState.PROVIDED or a.execution.completeness != s.Completeness.COMPLETE:
        execution_status = 'REVIEW'
    elif any(x.signature_present != s.Truth.YES or x.witness_attestation_present != s.Truth.YES for x in a.execution.rows):
        execution_status = 'FAIL'
    else:
        execution_status = 'PASS'
    return [
        finding('AOA-STRUCT-001', structure_status, 'Article structure and locators',
                'Article structure has complete locators or text provenance.' if structure_status == 'PASS' else 'Article coverage or provenance is incomplete.'),
        finding('AOA-STRUCT-002', execution_status, 'Execution evidence',
                'Execution evidence was evaluated.' if a.purpose == s.AOAPurpose.INCORPORATION else 'Execution evidence is outside this existing-document assessment.'),
    ]


def validate_operating_provisions(case: s.AOACase) -> list[Finding]:
    c, a = case.declared.company, case.declared.articles
    whole = a.adoption == s.ModelAdoption.WHOLLY
    def group(rule, title, targets, applicable=True, specialist=False):
        if not applicable:
            return finding(rule, 'NOT_APPLICABLE', title, 'Provision group is not applicable.')
        state = _group_state(case, targets)
        if specialist and state == s.Truth.YES:
            return finding(rule, 'REVIEW', title, 'Specialist or custom provision requires legal review.')
        if state == s.Truth.YES or whole:
            return finding(rule, 'PASS', title, 'Provision is present or supplied by whole model adoption.')
        if state == s.Truth.NO:
            return finding(rule, 'NOT_APPLICABLE', title, 'Optional model provision is expressly absent.')
        return finding(rule, 'REVIEW', title, 'Provision coverage or model adoption is unresolved.')
    share_yes = c.has_share_capital == s.Truth.YES
    share_no = c.has_share_capital == s.Truth.NO
    capital_action = any(x.kind == s.AlterationType.CAPITAL_OR_SHARE_RIGHTS for x in case.declared.alterations.rows)
    return [
        group('AOA-CAPITAL-001', 'Capital and share-class provisions', (s.ArticleGroup.SHARE_CAPITAL_CLASSES,), share_yes),
        group('AOA-CAPITAL-002', 'Lien, calls and forfeiture', (s.ArticleGroup.LIEN_CALLS_FORFEITURE,), share_yes),
        group('AOA-CAPITAL-003', 'Capital alteration authority', (s.ArticleGroup.CAPITAL_ALTERATION,), capital_action),
        group('AOA-CAPITAL-004', 'Specialist capital provisions', (s.ArticleGroup.SHARE_CAPITAL_CLASSES,), share_yes),
        group('AOA-TRANSFER-001', 'Transfer and transmission', (s.ArticleGroup.TRANSFER_TRANSMISSION,), not share_no),
        group('AOA-TRANSFER-002', 'Transfer limitations', (s.ArticleGroup.TRANSFER_TRANSMISSION,), not share_no,
              specialist=c.special_act_or_exemption == s.Truth.YES),
        group('AOA-MEETING-001', 'General meeting provisions', (s.ArticleGroup.MEETINGS,)),
        group('AOA-MEETING-002', 'Voting provisions', (s.ArticleGroup.VOTING,), specialist=c.opc == s.Truth.YES),
        group('AOA-BOARD-001', 'Directors and Board', (s.ArticleGroup.DIRECTORS_BOARD,)),
        group('AOA-BOARD-002', 'Board proceedings', (s.ArticleGroup.BOARD_PROCEEDINGS,), specialist=c.opc == s.Truth.YES),
        group('AOA-FINANCIAL-001', 'Dividends and reserves', (s.ArticleGroup.DIVIDENDS_RESERVES,), share_yes,
              specialist=c.section8 == s.Truth.YES),
        group('AOA-FINANCIAL-002', 'Accounts provisions', (s.ArticleGroup.ACCOUNTS,)),
        group('AOA-FINANCIAL-003', 'Winding-up and indemnity', (s.ArticleGroup.WINDING_UP_INDEMNITY,),
              specialist=c.section8 == s.Truth.YES),
    ]


def validate_entrenchment(case: s.AOACase) -> list[Finding]:
    e = case.declared.articles.entrenchment
    specs = (('AOA-ENTRENCH-001', 'Entrenchment identification'), ('AOA-ENTRENCH-002', 'Entrenchment approval'),
             ('AOA-ENTRENCH-003', 'Entrenchment notice'))
    if e.present == s.Truth.NO:
        return [finding(rule, 'NOT_APPLICABLE', title, 'No entrenchment is declared.') for rule, title in specs]
    message = 'Entrenchment mechanics and evidence require legal review.' if e.present == s.Truth.YES else 'Whether entrenchment exists is unresolved.'
    return [finding(rule, 'REVIEW', title, message) for rule, title in specs]


def validate_alterations(case: s.AOACase) -> list[Finding]:
    alterations = case.declared.alterations.rows
    applicable = bool(alterations) or case.declared.articles.purpose == s.AOAPurpose.ALTERATION
    specs = (('AOA-ALTER-001', 'Alteration linkage'), ('AOA-ALTER-002', 'Alteration lifecycle'),
             ('AOA-ALTER-003', 'Notation in copies'))
    if not applicable:
        return [finding(rule, 'NOT_APPLICABLE', title, 'No alteration is in scope.') for rule, title in specs]
    if not alterations:
        return [finding(rule, 'REVIEW', title, 'An altered AOA lacks a complete alteration record.') for rule, title in specs]
    links = all(x.previous_articles_id and x.amended_articles_id and x.resolution_evidence for x in alterations)
    explicit_failure = any(x.special_resolution_passed == s.Truth.NO for x in alterations)
    return [
        finding('AOA-ALTER-001', 'FAIL' if explicit_failure else 'REVIEW' if not links else 'PASS',
                'Alteration linkage', 'Prior and amended versions and resolution evidence were assessed.'),
        finding('AOA-ALTER-002', 'REVIEW', 'Alteration lifecycle',
                'Registration and legal effectiveness remain review gated.'),
        finding('AOA-ALTER-003', 'FAIL' if any(x.noted_in_every_copy == s.Truth.NO for x in alterations) else 'REVIEW',
                'Notation in copies', 'Section 15 notation or its evidence requires review.'),
    ]


def validate_conversions(case: s.AOACase) -> list[Finding]:
    conversions = [x for x in case.declared.alterations.rows if x.kind in (
        s.AlterationType.PRIVATE_TO_PUBLIC, s.AlterationType.PUBLIC_TO_PRIVATE,
        s.AlterationType.OPC_CONVERSION, s.AlterationType.LIABILITY_CONVERSION)]
    specs = (('AOA-CONVERT-001', 'Private-to-public conversion'),
             ('AOA-CONVERT-002', 'Public-to-private conversion'),
             ('AOA-CONVERT-003', 'Conversion filing boundaries'))
    if not conversions:
        if case.declared.articles.purpose == s.AOAPurpose.ALTERATION and not case.declared.alterations.rows:
            return [finding(rule, 'REVIEW', title, 'Conversion applicability is unresolved.') for rule, title in specs]
        return [finding(rule, 'NOT_APPLICABLE', title, 'No conversion is in scope.') for rule, title in specs]
    private_to_public = [x for x in conversions if x.kind == s.AlterationType.PRIVATE_TO_PUBLIC]
    public_to_private = [x for x in conversions if x.kind == s.AlterationType.PUBLIC_TO_PRIVATE]
    removed_no = any(x.conversion.restrictions_removed == s.Truth.NO for x in private_to_public)
    approval_no = any(any(a.granted == s.Truth.NO for a in x.approvals.rows) for x in public_to_private)
    return [
        finding('AOA-CONVERT-001', 'FAIL' if removed_no else 'REVIEW' if private_to_public else 'NOT_APPLICABLE',
                'Private-to-public conversion', 'Restriction removal and status-change mechanics were routed conservatively.'),
        finding('AOA-CONVERT-002', 'FAIL' if approval_no else 'REVIEW' if public_to_private else 'NOT_APPLICABLE',
                'Public-to-private conversion', 'Government approval and transition evidence remain review gated.'),
        finding('AOA-CONVERT-003', 'REVIEW', 'Conversion filing boundaries',
                'Current forms, order filing and registration evidence require review.'),
    ]


def validate_special_branches(case: s.AOACase) -> list[Finding]:
    c, a = case.declared.company, case.declared.articles
    electronic = a.document_form in (s.DocumentForm.EAOA_INC34, s.DocumentForm.SECTION8_EAOA_INC31)
    return [
        finding('AOA-OPC-001', 'REVIEW' if c.opc != s.Truth.NO else 'NOT_APPLICABLE', 'OPC provisions',
                'OPC mechanics require legal review.' if c.opc != s.Truth.NO else 'The company is not an OPC.'),
        finding('AOA-SEC8-001', 'REVIEW' if c.section8 != s.Truth.NO else 'NOT_APPLICABLE', 'Section 8 provisions',
                'Section 8 articles and licence conditions require legal review.' if c.section8 != s.Truth.NO else 'The company is not a Section 8 company.'),
        finding('AOA-FORM-001', 'REVIEW' if electronic else 'NOT_APPLICABLE', 'e-AOA form identity',
                'Electronic form version and current portal treatment require review.' if electronic else 'No e-AOA form is used.'),
        finding('AOA-FORM-002', 'REVIEW' if electronic else 'NOT_APPLICABLE', 'e-AOA attachment exceptions',
                'Portal and physical-attachment exceptions require review.' if electronic else 'No e-AOA exception is engaged.'),
    ]


def validate_case(case: s.AOACase) -> list[Finding]:
    return (validate_applicability(case) + validate_model_consistency(case) +
            validate_private_restrictions(case) + validate_article_structure(case) +
            validate_operating_provisions(case) + validate_entrenchment(case) +
            validate_special_branches(case))
