"""Synthetic typed storage examples, not legally valid/invalid case labels."""
from copy import deepcopy
from datetime import date
from decimal import Decimal

from domains.mca.compliance.aoa import schema as s


def fact(value):
    return s.Fact(s.DataState.PROVIDED, value)


def ordinary_private():
    c = s.AOACase(case_id='synthetic-private')
    c.declared.company = s.Company(
        cin=fact('U62000MH2024PTC123456'), name=fact('Synthetic Example Private Limited'),
        company_class=s.CompanyClass.PRIVATE, opc=s.Truth.NO, section8=s.Truth.NO,
        legal_structure=s.LegalStructure.LIMITED_BY_SHARES, has_share_capital=s.Truth.YES,
        incorporation_date=fact(date(2024, 6, 1)), member_count=fact(2), section268_count=fact(2))
    a = c.declared.articles
    a.articles_id = 'aoa-original'
    a.purpose = s.AOAPurpose.EXISTING
    a.regime = s.AOARegime.COMPANIES_ACT_2013
    a.legal_regime_date = fact(date(2024, 6, 1))
    a.declared_model = s.ScheduleModel.TABLE_F
    a.document_form = s.DocumentForm.PHYSICAL
    a.private_restrictions = s.PrivateCompanyRestrictions(
        transfer_of_shares=s.RestrictionClause(s.Truth.YES, fact('The right to transfer shares is restricted.'), ['private-transfer']),
        member_limit=s.RestrictionClause(s.Truth.YES, fact('Membership is limited subject to section 2(68).'), ['private-members']),
        public_invitation_securities=s.RestrictionClause(s.Truth.YES, fact('Public invitation to subscribe for securities is prohibited.'), ['private-invitation']),
        stated_member_limit=fact(200))
    a.groups = s.Schedule([
        s.Article('private-transfer', s.ArticleGroup.TRANSFER_TRANSMISSION, text=a.private_restrictions.transfer_of_shares.text),
        s.Article('private-members', s.ArticleGroup.MEMBERS, text=a.private_restrictions.member_limit.text),
        s.Article('private-invitation', s.ArticleGroup.CUSTOM, text=a.private_restrictions.public_invitation_securities.text),
    ], s.DataState.PROVIDED, s.Completeness.INCOMPLETE)
    c.documents = s.Schedule([s.EvidenceDocument('doc-aoa', s.DocumentType.AOA,
        supplied=s.Truth.YES, articles_ids=['aoa-original'])], s.DataState.PROVIDED, s.Completeness.UNKNOWN)
    return c


def ordinary_public():
    c = ordinary_private()
    c.case_id = 'synthetic-public'
    c.declared.company.company_class = s.CompanyClass.PUBLIC
    c.declared.company.cin = fact('U62000MH2024PLC123456')
    c.declared.company.name = fact('Synthetic Example Limited')
    c.declared.company.member_count = fact(7)
    c.declared.company.section268_count = s.Fact(s.DataState.NOT_APPLICABLE)
    c.declared.articles.private_restrictions = s.PrivateCompanyRestrictions()
    c.declared.articles.groups = s.Schedule()
    return c


def ready_ordinary(factory=ordinary_private):
    """Evidence-complete ordinary fixture for Phase 5/6 readiness checks."""
    c = factory()
    company, articles = c.declared.company, c.declared.articles
    company.special_act_or_exemption = s.Truth.NO
    company.subsidiary_of_nonprivate_company = s.Truth.NO
    articles.adoption = s.ModelAdoption.WHOLLY
    if articles.entrenchment.present == s.Truth.UNKNOWN:
        articles.entrenchment.present = s.Truth.NO
    articles.groups.state = s.DataState.PROVIDED
    articles.groups.completeness = s.Completeness.COMPLETE
    for row in articles.groups.rows:
        row.present = s.Truth.YES
    document = c.documents.rows[0]
    document.identified = s.Truth.YES
    document.identified_type = document.declared_type
    document.completeness = s.Completeness.COMPLETE
    c.documents.state = s.DataState.PROVIDED
    c.documents.completeness = s.Completeness.COMPLETE
    return c


def opc():
    c = ordinary_private()
    c.case_id = 'synthetic-opc'
    c.declared.company.opc = s.Truth.YES
    c.declared.company.name = fact('Synthetic Example (OPC) Private Limited')
    c.declared.company.cin = fact('U62000MH2024OPC123456')
    c.declared.company.member_count = fact(1)
    c.declared.company.section268_count = s.Fact(s.DataState.NOT_APPLICABLE)
    c.declared.articles.private_restrictions.member_limit = s.RestrictionClause(s.Truth.NOT_APPLICABLE)
    c.declared.articles.private_restrictions.stated_member_limit = s.Fact(s.DataState.NOT_APPLICABLE)
    c.declared.articles.groups = s.Schedule()
    return c


def section8():
    c = ordinary_private()
    c.case_id = 'synthetic-section8'
    c.declared.company.section8 = s.Truth.YES
    c.declared.company.name = fact('Synthetic Education Foundation')
    c.declared.articles.document_form = s.DocumentForm.SECTION8_EAOA_INC31
    c.documents.rows[0].declared_type = s.DocumentType.SECTION8_EAOA_INC31
    return c


def guarantee(with_capital=False):
    c = ordinary_public()
    c.case_id = 'synthetic-guarantee-' + str(with_capital)
    c.declared.company.legal_structure = (s.LegalStructure.GUARANTEE_WITH_SHARE_CAPITAL if with_capital
                                        else s.LegalStructure.GUARANTEE_WITHOUT_SHARE_CAPITAL)
    c.declared.company.has_share_capital = s.Truth.YES if with_capital else s.Truth.NO
    c.declared.articles.declared_model = s.ScheduleModel.TABLE_G if with_capital else s.ScheduleModel.TABLE_H
    return c


def unlimited(with_capital=False):
    c = ordinary_public()
    c.case_id = 'synthetic-unlimited-' + str(with_capital)
    c.declared.company.legal_structure = (s.LegalStructure.UNLIMITED_WITH_SHARE_CAPITAL if with_capital
                                        else s.LegalStructure.UNLIMITED_WITHOUT_SHARE_CAPITAL)
    c.declared.company.has_share_capital = s.Truth.YES if with_capital else s.Truth.NO
    c.declared.articles.declared_model = s.ScheduleModel.TABLE_I if with_capital else s.ScheduleModel.TABLE_J
    return c


def adopted_model():
    c = ordinary_public()
    c.declared.articles.adoption = s.ModelAdoption.WHOLLY
    c.declared.articles.adoption_text = fact('Table F regulations adopted.')
    return c


def modified_custom():
    c = ordinary_private()
    c.declared.articles.adoption = s.ModelAdoption.PARTLY
    c.declared.articles.model_exclusions = s.Schedule(['F 9'], s.DataState.PROVIDED, s.Completeness.COMPLETE)
    c.declared.articles.model_modifications = s.Schedule(['F 65'], s.DataState.PROVIDED, s.Completeness.COMPLETE)
    c.declared.articles.groups.rows.append(s.Article('custom-board', s.ArticleGroup.BOARD_PROCEEDINGS,
        text=fact('Synthetic custom Board clause.'), declared_basis=s.ProvisionBasis.COMPANY_SPECIFIC, modified=s.Truth.YES))
    return c


def not_adopted():
    c = modified_custom()
    c.declared.articles.adoption = s.ModelAdoption.NOT_ADOPTED
    return c


def missing_private_restriction():
    c = ordinary_private()
    c.declared.articles.private_restrictions.public_invitation_securities = s.RestrictionClause(
        s.Truth.NO, s.Fact(s.DataState.MISSING))
    c.declared.articles.groups.rows = [a for a in c.declared.articles.groups.rows if a.article_id != 'private-invitation']
    return c


def inconsistent_model():
    c = ordinary_private()
    c.declared.articles.declared_model = s.ScheduleModel.TABLE_H
    return c


def entrenchment(incorporation=False):
    c = ordinary_private()
    c.declared.articles.entrenchment = s.Entrenchment(
        present=s.Truth.YES,
        stage=s.EntrenchmentStage.INCORPORATION if incorporation else s.EntrenchmentStage.LATER_INSERTION,
        article_ids=['entrenched-1'], restrictive_conditions_text=fact('Synthetic restrictive amendment condition.'),
        all_members_agreed=s.Truth.UNKNOWN if incorporation else s.Truth.YES,
        approval_evidence=[s.EvidenceRef('doc-entrenchment', 'aoa-original', 1, 'member agreement')])
    c.declared.articles.groups.rows.append(s.Article('entrenched-1', s.ArticleGroup.ENTRENCHMENT))
    c.documents.rows.append(s.EvidenceDocument('doc-entrenchment', s.DocumentType.ENTRENCHMENT_EVIDENCE))
    if incorporation:
        c.declared.articles.purpose = s.AOAPurpose.INCORPORATION
        c.declared.company.cin = s.Fact(s.DataState.NOT_APPLICABLE)
    return c


def altered_aoa():
    c = ordinary_private()
    original = deepcopy(c.declared.articles)
    c.declared.related_articles = s.Schedule([original], s.DataState.PROVIDED, s.Completeness.COMPLETE)
    c.declared.articles.articles_id = 'aoa-amended'
    c.declared.articles.purpose = s.AOAPurpose.ALTERATION
    c.declared.alterations = s.Schedule([s.Alteration(
        alteration_id='alter-1', kind=s.AlterationType.GENERAL,
        previous_articles_id='aoa-original', amended_articles_id='aoa-amended',
        special_resolution_passed=s.Truth.YES, special_resolution_date=fact(date(2026, 8, 1)),
        resolution_evidence=[s.EvidenceRef('doc-resolution', 'aoa-amended')],
        filings=s.Schedule([s.FilingRecord(form_name=fact('MGT-14'), srn=fact('SYNTHETIC-SRN'),
            submitted_on=fact(date(2026, 8, 5)))], s.DataState.PROVIDED, s.Completeness.UNKNOWN)
    )], s.DataState.PROVIDED, s.Completeness.COMPLETE)
    c.documents.rows.extend([
        s.EvidenceDocument('doc-amended', s.DocumentType.AMENDED_AOA, articles_ids=['aoa-amended'], alteration_ids=['alter-1']),
        s.EvidenceDocument('doc-resolution', s.DocumentType.SPECIAL_RESOLUTION, alteration_ids=['alter-1'])])
    return c


def conversion(public_to_private=True):
    c = altered_aoa()
    a = c.declared.alterations.rows[0]
    a.kind = s.AlterationType.PUBLIC_TO_PRIVATE if public_to_private else s.AlterationType.PRIVATE_TO_PUBLIC
    a.conversion = s.ConversionFacts(present=s.Truth.YES,
        from_class=s.CompanyClass.PUBLIC if public_to_private else s.CompanyClass.PRIVATE,
        to_class=s.CompanyClass.PRIVATE if public_to_private else s.CompanyClass.PUBLIC)
    a.approvals = s.Schedule([s.ApprovalRecord(authority=fact('Regional Director'),
        order_reference=fact('SYNTHETIC-ORDER'), granted=s.Truth.UNKNOWN)]) if public_to_private else s.Schedule()
    return c


def moa_inconsistency():
    c = ordinary_private()
    c.declared.moa_consistency = s.MOAConsistency(moa_reference=fact('synthetic-moa'),
        moa=s.ComparableLegalFacts(document_id='doc-moa', authorised_capital=fact(s.Money(Decimal('100000'), 'INR'))),
        aoa=s.ComparableLegalFacts(document_id='doc-aoa', authorised_capital=fact(s.Money(Decimal('200000'), 'INR'))))
    c.documents.rows.append(s.EvidenceDocument('doc-moa', s.DocumentType.MOA))
    return c


def electronic():
    c = ordinary_private()
    c.declared.articles.document_form = s.DocumentForm.EAOA_INC34
    c.declared.articles.form_version = fact('Synthetic declaration: 2023-01-23')
    c.documents.rows[0].declared_type = s.DocumentType.EAOA_INC34
    return c


def historical():
    c = ordinary_private()
    c.declared.articles.regime = s.AOARegime.HISTORICAL_1956
    c.declared.articles.legal_regime_date = fact(date(2000, 1, 1))
    c.declared.articles.declared_model = s.ScheduleModel.UNKNOWN
    return c


FACTORIES = {
    'ordinary_private_shares': ordinary_private, 'ordinary_public': ordinary_public,
    'opc': opc, 'section8_review': section8, 'guarantee_without_capital': guarantee,
    'guarantee_with_capital': lambda: guarantee(True), 'unlimited_without_capital': unlimited,
    'unlimited_with_capital': lambda: unlimited(True), 'model_adopted': adopted_model,
    'modified_custom': modified_custom, 'not_adopted': not_adopted,
    'missing_private_restriction': missing_private_restriction, 'inconsistent_model': inconsistent_model,
    'entrenchment_later': entrenchment, 'entrenchment_incorporation': lambda: entrenchment(True),
    'altered_aoa': altered_aoa, 'public_to_private': conversion,
    'private_to_public': lambda: conversion(False), 'aoa_moa_inconsistency': moa_inconsistency,
    'electronic_inc34': electronic, 'historical': historical, 'incomplete_unknown': s.AOACase,
}
