"""Independent, conservative text observations; never imports a declaration.

No absence is inferred from an unmatched regex. Unsupported/ambiguous values
remain raw candidates for REVIEW. Merge scope is (articles_id or document_id,
field_path), with MOA paths separate. Callers may explicitly share an articles_id
only for evidence known to describe the same version.
"""
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
import math
import re

from . import schema as s
from .document_intake import AOA_FAMILY, IntakeResult, IntakeStatus, identify_document


GROUP_PATTERNS = {
    s.ArticleGroup.DEFINITIONS: r'interpretation|definitions(?:\s+and\s+interpretation)?',
    s.ArticleGroup.MEMBERS: r'members|membership|number of members',
    s.ArticleGroup.SHARE_CAPITAL_CLASSES: r'share capital(?: and (?:variation of rights|classes))?|shares(?: and capital)?|classes of shares',
    s.ArticleGroup.TRANSFER_TRANSMISSION: r'transfer(?: of shares)?|transmission(?: of shares)?|transfer(?: and|/)transmission|transfer and transmission(?: of shares)?',
    s.ArticleGroup.LIEN_CALLS_FORFEITURE: r'lien|calls(?: on shares)?|forfeiture(?: of shares)?|lien/calls/forfeiture',
    s.ArticleGroup.CAPITAL_ALTERATION: r'alteration of capital|capital alteration',
    s.ArticleGroup.MEETINGS: r'(?:general|extraordinary general|annual general) meetings?|proceedings at general meetings|adjournment of meeting',
    s.ArticleGroup.VOTING: r'voting(?: rights)?|proxy|proxies',
    s.ArticleGroup.DIRECTORS_BOARD: r'board(?: of directors)?|directors',
    s.ArticleGroup.BOARD_PROCEEDINGS: r'proceedings of (?:the )?board|board proceedings',
    s.ArticleGroup.DIVIDENDS_RESERVES: r'dividends?(?: and reserves?)?|reserves',
    s.ArticleGroup.ACCOUNTS: r'accounts|books of account',
    s.ArticleGroup.WINDING_UP_INDEMNITY: r'winding[- ]up|indemnity|winding[- ]up(?: and|/)indemnity',
    s.ArticleGroup.ENTRENCHMENT: r'entrenchment(?: provisions)?',
    s.ArticleGroup.CUSTOM: r'custom provisions|additional articles',
}

LABELS = {
    'company.name': (r'(?:the )?company name|(?:the )?name of (?:the )?company', 'text'),
    'company.cin': (r'CIN|corporate identi(?:ty|fication) number', 'cin'),
    'company.class': (r'company (?:class|type)', 'class'),
    'company.legal_structure': (r'legal structure|company category', 'text'),
    'company.opc': (r'OPC|one person company', 'truth'),
    'company.section8': (r'section\s*8 company', 'truth'),
    'company.has_share_capital': (r'(?:company )?having share capital|share capital status', 'truth'),
    'capital.authorised': (r'authori[sz]ed(?: share)? capital', 'money'),
    'schedule.model': (r'schedule\s*I\s*(?:model|table)|applicable table|table applicable', 'table'),
    'model.adoption': (r'model (?:articles )?adoption|model articles adopted', 'adoption'),
    'model.exclusions': (r'excluded model articles|model exclusions', 'text'),
    'model.modifications': (r'modified model articles|model modifications', 'text'),
    'document.version': (r'document version|form version', 'text'),
    'document.as_of': (r'as of|document date', 'date'),
    'private.transfer_restriction': (r'transfer restriction', 'truth'),
    'private.member_limit': (r'member limit|maximum number of members', 'int'),
    'private.public_invitation_prohibited': (r'public subscription prohibited|public invitation prohibited', 'truth'),
    'entrenchment.present': (r'entrenchment present|whether articles (?:are|is) entrenched', 'truth'),
    'entrenchment.stage': (r'entrenchment stage', 'text'),
    'entrenchment.approval': (r'entrenchment approval|all members agreed', 'text'),
    'entrenchment.notice': (r'entrenchment notice reference|registrar notice', 'text'),
    'alteration.article_references': (r'amended articles?|altered articles?|amended article references', 'text'),
    'alteration.special_resolution_date': (r'special resolution date', 'date'),
    'alteration.conversion': (r'conversion|conversion type', 'text'),
    'alteration.approval_reference': (r'approval reference|order reference|order (?:no\.?|number)', 'text'),
    'alteration.order_date': (r'order date', 'date'),
    'alteration.order_received_on': (r'order received on', 'date'),
    'alteration.filed_on': (r'filed on|filing date', 'date'),
    'alteration.srn': (r'SRN|service request number', 'text'),
    'alteration.registration_date': (r'registration date|registered on', 'date'),
    'alteration.effective_date': (r'effective date|effective from', 'date'),
}


def _parse(raw, kind):
    raw = raw.strip().rstrip('.;')
    if kind == 'date':
        for fmt in ('%Y-%m-%d', '%d %B %Y', '%d %b %Y'):
            try:
                value = datetime.strptime(raw, fmt).date()
                return value, .95, [value]
            except ValueError:
                pass
        candidates = []
        for fmt in ('%d/%m/%Y', '%m/%d/%Y', '%d-%m-%Y', '%m-%d-%Y'):
            try:
                value = datetime.strptime(raw, fmt).date()
                if value not in candidates:
                    candidates.append(value)
            except ValueError:
                pass
        return raw, .4, candidates or [raw]
    if kind == 'money':
        # No invented currency, no lakh/crore scaling or first-number guessing.
        match = re.fullmatch(r'(INR|Rs\.?|₹|USD|EUR|GBP)\s*([0-9][0-9,]*(?:\.\d{1,2})?)(?:\s*/-)?', raw, re.I)
        if match:
            numeric = match[2].split('.')[0]
            if not re.fullmatch(r'(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})*,\d{3})', numeric):
                return raw, .35, [raw]
            currency = match[1].upper()
            if currency in ('RS', 'RS.', '₹'):
                currency = 'INR'
            value = s.Money(Decimal(match[2].replace(',', '')), currency)
            return value, .95, [value]
        return raw, .35, [raw]
    if kind == 'cin':
        value = raw.upper()
        return value, .95 if re.fullmatch(r'[LU]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6}', value) else .35, [value]
    if kind == 'int':
        if raw.lower() in ('two hundred', '200'):
            return 200, .95, [200]
        if re.fullmatch(r'\d+', raw):
            return int(raw), .95, [int(raw)]
        return raw, .35, [raw]
    if kind == 'truth':
        if raw.lower() in ('yes', 'true', 'present'):
            return True, .95, [True]
        if raw.lower() in ('no', 'false', 'absent'):
            return False, .95, [False]
        return raw, .35, [raw]
    if kind == 'class':
        if raw.lower() in ('private', 'private company', 'public', 'public company'):
            value = raw.split()[0].upper()
            return value, .95, [value]
        return raw, .35, [raw]
    if kind == 'table':
        match = re.fullmatch(r'(?:table\s*[-–]?\s*)?([F-J])', raw, re.I)
        if match:
            value = 'TABLE_' + match[1].upper()
            return value, .95, [value]
        return raw, .35, [raw]
    if kind == 'adoption':
        value = {'wholly': 'WHOLLY', 'all': 'WHOLLY', 'partly': 'PARTLY',
                 'not adopted': 'NOT_ADOPTED', 'custom': 'NOT_ADOPTED'}.get(raw.lower())
        return (value, .95, [value]) if value else (raw, .35, [raw])
    return raw, .95, [raw]


def extract_evidence(pages, document_id, *, articles_id='') -> s.IndependentEvidence:
    """Extract from supplied text only. No case/context or expected type input."""
    identity = identify_document(pages, document_id)
    out = s.IndependentEvidence()
    prefix = 'moa.' if identity.document_type == s.DocumentType.MOA else ''

    def emit(path, value, raw, page, confidence=.95, candidates=None, method='AOA_LABEL_REGEX', locator=None):
        ref = s.EvidenceRef(document_id, articles_id, page, locator)
        values = [value] if candidates is None else candidates
        ambiguous = confidence < .5 or len(values) > 1
        obs = s.EvidenceObservation(f'{document_id}:obs-{len(out.observations)+1}', prefix + path,
            s.Fact(s.DataState.UNRESOLVED if ambiguous else s.DataState.PROVIDED, value, [ref]),
            ref, raw, method, confidence, values)
        out.observations.append(obs)
        if ambiguous:
            out.conflicts.append(s.EvidenceConflict(obs.field_path, articles_id, [obs.observation_id],
                'Ambiguous or unsupported parse; candidate values retained for REVIEW.'))

    for item in identity.identity_evidence:
        path = 'document.identity' if item.document_type in identity.candidate_types else 'document.identity_heading'
        emit(path, item.document_type.value, item.raw_text, item.page_number,
             method=item.extraction_method)
        if item.document_type == s.DocumentType.AMENDED_AOA:
            emit('document.amended', True, item.raw_text, item.page_number, method=item.extraction_method)
    # Unknown/competing identity cannot manufacture AOA fields from an unrelated PDF.
    if identity.document_type == s.DocumentType.UNKNOWN:
        return out
    active_group = None
    for index, page in enumerate(pages, 1):
        number = page.get('page_number', index)
        lines = page.get('text', '').splitlines()
        for line_no, original in enumerate(lines, 1):
            line = original.strip()
            clause = re.sub(r'^(?:\(?[ivx\d]+\)?[.)]?)\s+', '', line, flags=re.I)
            locator = f'line {line_no}'
            for path, (label, kind) in LABELS.items():
                if prefix and not (path.startswith(('company.', 'capital.', 'document.'))):
                    continue
                match = re.fullmatch(r'(?:' + label + r')\s*(?::|\bis\b)\s*(.+)', line, re.I)
                if match:
                    value, confidence, candidates = _parse(match[1], kind)
                    emit(path, value, original, number, confidence, candidates, locator=locator)
                    if path == 'company.name' and re.search(r'\bprivate\s+limited\b', str(value), re.I):
                        emit('company.class', 'PRIVATE', original, number, .65, method='AOA_NAME_INDICATOR', locator=locator)
                    if path == 'company.name' and re.search(r'\(OPC\)', str(value), re.I):
                        emit('company.opc', True, original, number, .65, method='AOA_NAME_INDICATOR', locator=locator)
            company_class = re.fullmatch(r'(?:the )?company is (?:a )?(private|public) company\.?', line, re.I)
            if company_class:
                emit('company.class', company_class[1].upper(), original, number, .9,
                     method='AOA_COMPANY_CLASS_SENTENCE', locator=locator)
            name = re.fullmatch(r'(?:the )?name of (?:the )?company is\s+["\u201c]?(.+?)["\u201d]?\.?', line, re.I)
            if name and ':' not in line:
                emit('company.name', name[1].strip('".'), original, number, .9, method='AOA_NAME_SENTENCE', locator=locator)
            # Standalone name near a constitutional heading is weaker than a label.
            if identity.document_type in AOA_FAMILY | {s.DocumentType.MOA} and line_no <= 5:
                if re.fullmatch(r'[A-Za-z][A-Za-z0-9 &.,()\-]{1,150}\b(?:Private Limited|Limited|Foundation|Association)', line, re.I) and not re.match(r'(?:name|company|articles|memorandum)\b', line, re.I):
                    emit('company.name', line, original, number, .65, method='AOA_NAME_HEADING', locator=locator)
                    if re.search(r'\bprivate limited$', line, re.I):
                        emit('company.class', 'PRIVATE', original, number, .6, method='AOA_NAME_INDICATOR', locator=locator)
            if prefix:
                continue
            if identity.document_type in AOA_FAMILY:
                article_number = re.match(r'^(?:article\s+)?(\d+)[.)]?\s+', line, re.I)
                heading = re.sub(r'^(?:(?:article\s+)?\d+[.)]?|[IVX]+[.)])\s+', '', line, flags=re.I).rstrip(':').strip()
                for group, pattern in GROUP_PATTERNS.items():
                    if re.fullmatch(pattern, heading, re.I):
                        active_group = group
                        if article_number:
                            emit('articles.' + article_number[1] + '.group', group.value, original, number,
                                 method='AOA_NUMBERED_ARTICLE_HEADING', locator=locator)
                        emit('article_groups.' + group.value + '.present', True, original, number,
                             method='AOA_ARTICLE_HEADING', locator=locator)
                        emit('article_groups.' + group.value + '.heading', heading, original, number,
                             method='AOA_ARTICLE_HEADING', locator=locator)
                if active_group is not None and line:
                    emit('article_groups.' + active_group.value + '.text', line, original, number,
                         .8, method='AOA_ARTICLE_SECTION_TEXT', locator=locator)
                table = re.fullmatch(r'Table\s*[-–]?\s*([F-J])', line, re.I)
                if table:
                    emit('schedule.model', 'TABLE_' + table[1].upper(), original, number,
                         method='AOA_TABLE_HEADING', locator=locator)
                adopted = re.search(r'\b(all|some)\s+(?:the\s+)?(?:regulations|articles)\s+(?:of|in|contained in)\s+Table\s+([F-J])\s+(?:are\s+)?adopted\b', line, re.I)
                if adopted:
                    emit('model.adoption', 'WHOLLY' if adopted[1].lower() == 'all' else 'PARTLY', original, number,
                         method='AOA_ADOPTION_SENTENCE', locator=locator)
                    emit('model.referenced_table', 'TABLE_' + adopted[2].upper(), original, number,
                         method='AOA_ADOPTION_SENTENCE', locator=locator)
                if re.match(r'^(?:the )?(?:right to transfer (?:its )?shares|transfer of shares)\s+(?:is|shall be)\s+(?:restricted|not restricted|unrestricted)\b', clause, re.I):
                    positive = not re.search(r'\b(?:not restricted|unrestricted)\b', line, re.I)
                    emit('private.transfer_restriction', positive, original, number, .9, method='AOA_RESTRICTION_SENTENCE', locator=locator)
                elif re.match(r'^(?:the company\s+)?restricts the right to transfer (?:its )?shares\b', clause, re.I):
                    emit('private.transfer_restriction', True, original, number, .9, method='AOA_RESTRICTION_SENTENCE', locator=locator)
                members = re.match(r'^(?:the )?(?:number of (?:its )?members|membership)\s+(?:is|shall be)\s+(?:limited to|not (?:exceed|exceeding))\s+(two hundred|\d+)\b', clause, re.I)
                if members:
                    value = 200 if members[1].lower() == 'two hundred' else int(members[1])
                    emit('private.member_limit', value, original, number, .9, method='AOA_RESTRICTION_SENTENCE', locator=locator)
                invitation = re.match(r'^(?:any )?invitation to the public to subscribe for (?:any )?(securities|shares)(?: of the company)?\s+(?:is|shall be)\s+(prohibited|not prohibited|permitted)\b', clause, re.I)
                if invitation:
                    path = 'private.public_invitation_prohibited' if invitation[1].lower() == 'securities' else 'private.shares_only_invitation_prohibited'
                    emit(path, invitation[2].lower() == 'prohibited', original, number, .9,
                         method='AOA_RESTRICTION_SENTENCE', locator=locator)
                elif re.match(r'^(?:the company )?prohibits any invitation to the public to subscribe for any securities\b', clause, re.I):
                    emit('private.public_invitation_prohibited', True, original, number, .9, method='AOA_RESTRICTION_SENTENCE', locator=locator)
            if re.search(r'\b(?:no entrenchment provisions|articles (?:are|is) not entrenched)\b', line, re.I):
                emit('entrenchment.present', False, original, number, .9, method='AOA_ENTRENCHMENT_SENTENCE', locator=locator)
            elif re.search(r'\b(?:articles?\s+[\d, and]+\s+(?:is|are) entrenched|entrenchment provisions (?:are|were) (?:included|inserted))\b', line, re.I):
                emit('entrenchment.present', True, original, number, .9, method='AOA_ENTRENCHMENT_SENTENCE', locator=locator)
            conversion = re.search(r'\bconversion\s+(?:of (?:the )?company\s+)?from\s+(private|public)(?: company)?\s+(?:in)?to\s+(private|public)(?: company)?\b', line, re.I)
            if conversion:
                emit('alteration.conversion', conversion[1].upper() + '_TO_' + conversion[2].upper(), original, number,
                     .9, method='AOA_CONVERSION_SENTENCE', locator=locator)
            amended = re.search(r'\barticles?\s+([0-9][0-9, and]*)\s+(?:is|are|was|were)\s+(?:hereby )?(?:amended|altered|substituted)\b', line, re.I)
            if amended:
                emit('alteration.article_references', amended[1].strip(), original, number, .9,
                     method='AOA_ALTERATION_SENTENCE', locator=locator)
            resolution = re.search(r'\bspecial resolution\s+(?:passed\s+)?(?:on|dated)\s+(.+?)(?:[.;]|$)', line, re.I)
            if resolution:
                value, confidence, candidates = _parse(resolution[1], 'date')
                emit('alteration.special_resolution_date', value, original, number, confidence, candidates,
                     method='AOA_RESOLUTION_SENTENCE', locator=locator)
            for path, label in [('alteration.registration_date', r'(?:the altered articles (?:were|are) )?registered on'),
                                ('alteration.effective_date', r'(?:the alteration is )?effective (?:from|on)')]:
                explicit_date = re.fullmatch(label + r'\s+(\d[^;]+?)\.?', line, re.I)
                if explicit_date:
                    value, confidence, candidates = _parse(explicit_date[1], 'date')
                    emit(path, value, original, number, confidence, candidates,
                         method='AOA_EXPLICIT_DATE_SENTENCE', locator=locator)
    return out


@dataclass
class DocumentExtraction:
    document_id: str
    intake_status: IntakeStatus
    document_type: s.DocumentType
    evidence: s.IndependentEvidence
    sha256: str | None
    text_coverage_complete: bool
    future_outcome_if_material: str = 'REVIEW'


def extract_document(intake: IntakeResult, *, articles_id='') -> DocumentExtraction:
    evidence = extract_evidence(intake.pages, intake.document_id, articles_id=articles_id)
    return DocumentExtraction(intake.document_id, intake.status, intake.document_type, evidence, intake.sha256,
        bool(intake.pages) and all(p.get('text', '').strip() for p in intake.pages))


@dataclass
class ExtractionConflict:
    scope: str
    field_path: str
    selected: s.EvidenceObservation
    competing: s.EvidenceObservation
    reason: str
    future_outcome_if_material: str = 'REVIEW'


@dataclass
class MergedEvidence:
    selected: dict[tuple[str, str], s.EvidenceObservation] = field(default_factory=dict)
    observations: list[s.EvidenceObservation] = field(default_factory=list)
    conflicts: list[ExtractionConflict] = field(default_factory=list)
    parse_conflicts: list[s.EvidenceConflict] = field(default_factory=list)
    repeated_fields: dict[tuple[str, str], list[s.EvidenceObservation]] = field(default_factory=dict)


def merge_evidence(*sets: s.IndependentEvidence) -> MergedEvidence:
    """Retain every observation; select strongest with stable first-seen ties.

    Group headings/references are multivalued; they are retained rather than
    falsely treated as scalar contradictions. Confidence is never legal certainty.
    """
    result = MergedEvidence()
    groups = {}
    for evidence in sets:
        result.observations.extend(evidence.observations)
        result.parse_conflicts.extend(evidence.conflicts)
        for obs in evidence.observations:
            scope = (obs.reference.articles_id or obs.reference.document_id) if obs.reference else 'UNSCOPED'
            groups.setdefault((scope, obs.field_path), []).append(obs)
    for key, items in groups.items():
        if key[1].endswith(('.heading', '.text', '.identity_heading', '.article_references', '.exclusions', '.modifications', '.referenced_table')):
            result.repeated_fields[key] = items
            continue
        def strength(obs):
            c = obs.confidence
            return c if isinstance(c, (int, float)) and not isinstance(c, bool) and math.isfinite(c) and 0 <= c <= 1 else -1
        selected = max(items, key=strength)
        result.selected[key] = selected
        for other in items:
            if other is not selected and other.value.value != selected.value.value:
                reason = 'Equal-confidence conflict' if strength(other) == strength(selected) else 'Lower-confidence contradiction'
                result.conflicts.append(ExtractionConflict(key[0], key[1], selected, other, reason))
    return result
