"""Synthetic storage examples only; 'valid' is intent, never a legal outcome."""
from datetime import date
from decimal import Decimal

from domains.mca.compliance.moa import schema as s


def fact(value):
    return s.Fact(s.DataState.PROVIDED, value)


def money(value):
    return s.Money(Decimal(value), 'INR')


def complete(rows):
    return s.Schedule(rows, s.DataState.PROVIDED, s.Completeness.COMPLETE, len(rows))


def valid_private():
    c = s.MOAContext(context_id='synthetic-moa', evaluation_date=date(2026, 9, 9), legal_regime_date=date(2026, 9, 9))
    company = c.declared.company
    company.company_class = s.CompanyClass.PRIVATE
    company.legal_structure = s.LegalStructure.LIMITED_BY_SHARES
    company.liability_type = s.LiabilityType.LIMITED_BY_SHARES
    company.has_share_capital = company.domestic = s.Truth.YES
    company.opc = company.section8 = company.special_act_or_exemption = s.Truth.NO
    company.stage = s.CompanyStage.PROPOSED
    company.cin = s.Fact(s.DataState.NOT_APPLICABLE)
    company.proposed_name = fact('Synthetic Learning Private Limited')
    m = c.declared.memorandum
    m.memorandum_id = 'moa-original'
    m.purpose = s.MemorandumPurpose.INCORPORATION
    m.regime = s.MOARegime.COMPANIES_ACT_2013
    m.declared_model = s.ScheduleModel.TABLE_A
    m.document_form = s.DocumentForm.ELECTRONIC_INC33
    m.name = s.NameClause(present=s.Truth.YES, stated_name=fact(company.proposed_name.value), stated_suffix=fact('Private Limited'))
    m.office = s.OfficeClause(present=s.Truth.YES, stated_state=fact('Karnataka'))
    m.objects = s.ObjectsClause(present=s.Truth.YES, objects_text=fact('Develop educational software.'),
                              furtherance_text=fact('Acquire equipment and engage personnel for those objects.'))
    m.liability = s.LiabilityClause(present=s.Truth.YES, liability_type=s.LiabilityType.LIMITED_BY_SHARES,
                                   wording=fact('Liability limited to unpaid amounts on shares.'), unpaid_share_amount_limitation=s.Truth.YES)
    m.capital = s.CapitalClause(present=s.Truth.YES, authorised_capital=fact(money('100000')),
        share_classes=complete([s.ShareClass(class_id='equity-1', kind=s.ShareKind.EQUITY,
            number_of_shares=fact(10000), face_value=fact(money('10')), stated_class_capital=fact(money('100000')))]))
    m.subscription.present = s.Truth.YES
    m.subscription.association_text = fact('Subscribers intend to form the company and take their stated shares.')
    m.subscription.subscribers = complete([subscriber('subscriber-1'), subscriber('subscriber-2')])
    m.subscription.witnesses = complete([s.Witness(witness_id='witness-1', name=fact('Synthetic Witness'),
        subscriber_ids=['subscriber-1', 'subscriber-2'], authentication=s.Authentication(mode=s.AuthenticationMode.DIGITAL_SIGNATURE, present=s.Truth.YES))])
    c.documents = complete([s.EvidenceDocument(document_id='moa-doc', declared_type=s.DocumentType.EMOA_INC33,
                                              memorandum_ids=['moa-original'], supplied=s.Truth.UNKNOWN)])
    return c


def subscriber(identity):
    return s.Subscriber(subscriber_id=identity, kind=s.PersonKind.NATURAL_PERSON, name=fact('Synthetic ' + identity),
        address=s.Address(text=fact('Synthetic address, Bengaluru'), state=fact('Karnataka'), country=fact('India')),
        occupation=fact('Engineer'), nationality=fact('Indian'),
        shares=complete([s.ShareCommitment('equity-1', fact(100), fact(money('1000')))]),
        authentication=s.Authentication(mode=s.AuthenticationMode.DIGITAL_SIGNATURE, present=s.Truth.YES))


def valid_public():
    c = valid_private()
    c.declared.company.company_class = s.CompanyClass.PUBLIC
    c.declared.company.proposed_name = fact('Synthetic Learning Limited')
    c.declared.memorandum.name.stated_name = fact('Synthetic Learning Limited')
    c.declared.memorandum.name.stated_suffix = fact('Limited')
    c.declared.memorandum.subscription.subscribers = complete([subscriber('subscriber-' + str(i)) for i in range(1, 8)])
    c.declared.memorandum.subscription.witnesses.rows[0].subscriber_ids = ['subscriber-' + str(i) for i in range(1, 8)]
    return c


def valid_opc():
    c = valid_private()
    c.declared.company.company_class = s.CompanyClass.OPC
    c.declared.company.opc = s.Truth.YES
    c.declared.company.proposed_name = fact('Synthetic Learning (OPC) Private Limited')
    c.declared.memorandum.name.stated_name = fact('Synthetic Learning (OPC) Private Limited')
    c.declared.memorandum.name.opc_marker = fact('(OPC)')
    sub = c.declared.memorandum.subscription
    sub.subscribers = complete([subscriber('subscriber-1')])
    sub.witnesses.rows[0].subscriber_ids = ['subscriber-1']
    sub.opc_nominee = s.OPCNominee(name=fact('Synthetic Nominee'), subscriber_id='subscriber-1', consent_given=s.Truth.YES)
    return c


def section8_review():
    c = valid_private()
    c.declared.company.section8 = s.Truth.YES
    c.declared.memorandum.declared_model = s.ScheduleModel.TABLE_A
    c.declared.memorandum.document_form = s.DocumentForm.SECTION8_INC13
    c.declared.memorandum.name.stated_name = fact('Synthetic Learning Foundation')
    c.declared.company.proposed_name = fact('Synthetic Learning Foundation')
    c.declared.memorandum.name.stated_suffix = s.Fact(s.DataState.NOT_APPLICABLE)
    next(g for g in c.legal_gates if g.gate_id == s.LegalGateID.SECTION8).relevance = s.Truth.YES
    return c


def guarantee_without_capital():
    c = valid_private()
    c.declared.company.legal_structure = s.LegalStructure.GUARANTEE_WITHOUT_SHARE_CAPITAL
    c.declared.company.liability_type = s.LiabilityType.LIMITED_BY_GUARANTEE
    c.declared.company.has_share_capital = s.Truth.NO
    m = c.declared.memorandum
    m.declared_model = s.ScheduleModel.TABLE_B
    m.capital = s.CapitalClause(present=s.Truth.NOT_APPLICABLE)
    m.subscription.association_text = fact('Subscribers intend to form the company.')
    m.liability = s.LiabilityClause(present=s.Truth.YES, liability_type=s.LiabilityType.LIMITED_BY_GUARANTEE,
        guarantee=s.GuaranteeUndertaking(maximum_contribution=fact(money('1000')), applies_while_member=s.Truth.YES,
            former_member_period_text=fact('within one year after ceasing membership'), prior_debts_covered=s.Truth.YES,
            winding_up_costs_covered=s.Truth.YES, contributory_adjustment_covered=s.Truth.YES))
    for sub in m.subscription.subscribers.rows:
        sub.shares = s.Schedule(state=s.DataState.NOT_APPLICABLE, completeness=s.Completeness.NOT_APPLICABLE)
    return c


def guarantee_with_capital():
    c = guarantee_without_capital()
    c.declared.company.legal_structure = s.LegalStructure.GUARANTEE_WITH_SHARE_CAPITAL
    c.declared.company.has_share_capital = s.Truth.YES
    c.declared.memorandum.declared_model = s.ScheduleModel.TABLE_C
    c.declared.memorandum.capital = valid_private().declared.memorandum.capital
    c.declared.memorandum.subscription.subscribers = valid_private().declared.memorandum.subscription.subscribers
    c.declared.memorandum.subscription.association_text = valid_private().declared.memorandum.subscription.association_text
    return c


def unlimited_without_capital():
    c = guarantee_without_capital()
    c.declared.company.legal_structure = s.LegalStructure.UNLIMITED_WITHOUT_SHARE_CAPITAL
    c.declared.company.liability_type = s.LiabilityType.UNLIMITED
    c.declared.memorandum.declared_model = s.ScheduleModel.TABLE_D
    c.declared.memorandum.name.stated_name = fact('Synthetic Learning Company')
    c.declared.company.proposed_name = fact('Synthetic Learning Company')
    c.declared.memorandum.name.stated_suffix = s.Fact(s.DataState.NOT_APPLICABLE)
    c.declared.memorandum.liability = s.LiabilityClause(present=s.Truth.YES, liability_type=s.LiabilityType.UNLIMITED,
                                                     wording=fact('Member liability is unlimited.'))
    return c


def unlimited_with_capital():
    c = unlimited_without_capital()
    c.declared.company.legal_structure = s.LegalStructure.UNLIMITED_WITH_SHARE_CAPITAL
    c.declared.company.has_share_capital = s.Truth.YES
    c.declared.memorandum.declared_model = s.ScheduleModel.TABLE_E
    c.declared.memorandum.capital = valid_private().declared.memorandum.capital
    c.declared.memorandum.subscription.subscribers = valid_private().declared.memorandum.subscription.subscribers
    c.declared.memorandum.subscription.association_text = valid_private().declared.memorandum.subscription.association_text
    return c


def variant(path, value):
    def factory():
        c = valid_private()
        target = c
        parts = path.split('.')
        for part in parts[:-1]:
            target = getattr(target, part)
        from copy import deepcopy
        setattr(target, parts[-1], deepcopy(value))
        return c
    return factory


def objects_alteration():
    from copy import deepcopy
    c = valid_private()
    original = deepcopy(c.declared.memorandum)
    c.declared.related_memoranda = complete([original])
    c.declared.company.stage = s.CompanyStage.EXISTING
    c.declared.company.cin = fact('U62000KA2020PTC000001')
    c.declared.company.existing_name = deepcopy(c.declared.company.proposed_name)
    c.declared.memorandum.purpose = s.MemorandumPurpose.ALTERATION
    c.declared.memorandum.memorandum_id = 'moa-amended'
    c.declared.memorandum.objects.alteration_claimed = s.Truth.YES
    c.declared.memorandum.objects.objects_text = fact('Develop and distribute educational software and training materials.')
    c.declared.alterations = complete([s.Alteration(alteration_id='alteration-1', kind=s.AlterationType.OBJECTS,
        previous_memorandum_id='moa-original', amended_memorandum_id='moa-amended',
        resolution_kind=s.ResolutionKind.SPECIAL, special_resolution_date=fact(date(2026, 8, 1)),
        filed_on=fact(date(2026, 8, 5)), registered=s.Truth.UNKNOWN)])
    c.documents.rows.append(s.EvidenceDocument(document_id='amended-doc', declared_type=s.DocumentType.AMENDED_MOA,
        memorandum_ids=['moa-amended'], alteration_ids=['alteration-1'], supplied=s.Truth.UNKNOWN))
    c.documents.declared_count = len(c.documents.rows)
    return c


def interstate_alteration():
    c = objects_alteration()
    c.declared.memorandum.objects.alteration_claimed = s.Truth.NO
    c.declared.memorandum.objects.objects_text = valid_private().declared.memorandum.objects.objects_text
    c.declared.memorandum.office = s.OfficeClause(present=s.Truth.YES, stated_state=fact('Maharashtra'),
        current_state=fact('Karnataka'), proposed_state=fact('Maharashtra'), alteration_claimed=s.Truth.YES, interstate=s.Truth.YES)
    c.declared.alterations.rows[0].kind = s.AlterationType.INTERSTATE_OFFICE
    c.declared.alterations.rows[0].approvals = s.Schedule(rows=[s.AuthorityRecord(reference=fact('APPLICATION-ONLY'))])
    return c


FACTORIES = {
    'valid_private_shares': valid_private, 'valid_public_shares': valid_public, 'valid_opc': valid_opc,
    'section8_review': section8_review, 'guarantee_without_capital': guarantee_without_capital,
    'guarantee_with_capital': guarantee_with_capital, 'unlimited_without_capital': unlimited_without_capital,
    'unlimited_with_capital': unlimited_with_capital,
    'wrong_table': variant('declared.memorandum.declared_model', s.ScheduleModel.TABLE_B),
    'missing_name': variant('declared.memorandum.name', s.NameClause(present=s.Truth.NO)),
    'wrong_suffix': variant('declared.memorandum.name.stated_suffix', fact('Limited')),
    'missing_state': variant('declared.memorandum.office.stated_state', s.Fact(s.DataState.MISSING)),
    'missing_objects': variant('declared.memorandum.objects', s.ObjectsClause(present=s.Truth.NO)),
    'missing_liability': variant('declared.memorandum.liability', s.LiabilityClause(present=s.Truth.NO)),
    'capital_mismatch': variant('declared.memorandum.capital.authorised_capital', fact(money('99999'))),
    'insufficient_subscribers': variant('declared.memorandum.subscription.subscribers', complete([subscriber('subscriber-1')])),
    'objects_alteration': objects_alteration, 'interstate_alteration': interstate_alteration,
    'unknown': s.MOAContext,
}
