"""Independent AGM text observations and conflict-aware merging.

Supported labelled layouts and conservative narrative patterns only. Missing text
is not a negative legal fact. Every match retains document/page/raw text. No API
accepts expected company, dates, counts, venue or declared context.
"""
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation
import math
import re

from .schema import DataState, EvidenceObservation, EvidenceRef, Fact, IndependentEvidence


# A separate field path for each event fact prevents notice/signature/order dates
# from being promoted into meeting dates. Item lists remain textual observations.
LABELS = {
    'meeting.not_held': ('meeting not held', 'truth'),
    'meeting.conclusion_date': ('meeting conclusion date|conclusion date', 'date'),
    'meeting.national_holiday': ('national holiday', 'truth'),
    'meeting.annual_history_complete': ('annual history complete', 'truth'),
    'meeting.adjourned': ('meeting adjourned', 'truth'),
    'venue.country': ('venue country', 'text'),
    'venue.advance_consent': ('all members advance venue consent', 'truth'),
    'venue.consent_date': ('venue consent date', 'date'),
    'venue.consent_written': ('venue consent written or electronic', 'truth'),
    'notice.service_date': ('service date', 'date'),
    'notice.recipient_coverage_complete': ('recipient coverage complete', 'truth'),
    'notice.omission_deliberate': ('deliberate recipient omission', 'truth'),
    'notice.electronic_records_complete': ('electronic sending records complete', 'truth'),
    'notice.consent_written': ('consent written or electronic', 'truth'),
    'notice.consent_date': ('consent date', 'date'),
    'business.classification': ('business classification', 'text'),
    'business.ordinary_category': ('ordinary business category', 'text'),
    'attendance.complete': ('attendance coverage complete', 'truth'),
    'attendance.chairman_selection': ('chairman selection', 'text'),
    'company.member_count': ('member count', 'int'),
    'company.member_count_date': ('member count date', 'date'),
    'company.articles_quorum': ('articles quorum', 'int'),
    'governance.auditor_exempted': ('auditor exempted', 'truth'),
    'governance.auditor_representative_qualified': ('qualified auditor representative present', 'truth'),
    'governance.committee_chairs_required': ('committee chairs required', 'truth'),
    'proxy.signed': ('proxy signed', 'truth'),
    'proxy.deposit_date': ('proxy deposit date', 'date'),
    'proxy.member_count': ('proxy represented member count', 'int'),
    'proxy.capital_percent': ('proxy voting capital percentage', 'decimal'),
    'representative.authority': ('representative authority evidenced', 'truth'),
    'representative.distinct_members': ('representative members distinct', 'truth'),
    'voting.poll_demanded': ('poll demanded', 'truth'),
    'resolution.special_notice': ('special notice required', 'truth'),
    'resolution.special_intention': ('special resolution intention in notice', 'truth'),
    'resolution.votes_for': ('votes for', 'int'),
    'resolution.votes_against': ('votes against', 'int'),
    'minutes.entered_date': ('minutes entered date', 'date'),
    'minutes.book_reference': ('minutes book reference', 'text'),
    'minutes.numbered': ('minutes consecutively numbered', 'truth'),
    'minutes.pages_signed': ('minutes pages signed', 'truth'),
    'minutes.permanent': ('minutes permanent preservation', 'truth'),
    'minutes.storage': ('minutes storage', 'text'),
    'minutes.custody': ('minutes custody', 'text'),
    'company.cin': ('CIN|corporate identity number', 'cin'),
    'company.name': ('company name|name of (?:the )?company', 'text'),
    'company.registered_office': ('registered office(?: address)?', 'text'),
    'company.registered_office_city': ('registered office city', 'text'),
    'financial_year': ('financial year|FY', 'text'),
    'financial_year.end': ('financial year end|FY end', 'date'),
    'meeting.identity': ('AGM identity|meeting identity|AGM number', 'text'),
    'meeting.date': ('AGM date|meeting date|date of (?:the )?(?:AGM|meeting)', 'date'),
    'meeting.time': ('AGM time|meeting time|time of (?:the )?meeting', 'time'),
    'meeting.venue': ('venue|meeting venue|place of meeting', 'text'),
    'meeting.city': ('meeting city|venue city', 'text'),
    'notice.date': ('notice date|date of notice', 'date'),
    'notice.dispatch_date': ('dispatch date|date of dispatch', 'date'),
    'notice.period_text': ('notice period', 'text'),
    'notice.shorter_notice': ('shorter notice(?: indicator)?', 'truth'),
    'notice.consent_percent': ('consent percentage|consent percent', 'decimal'),
    'notice.consenting_members': ('consenting members|members consenting', 'int'),
    'notice.eligible_members': ('eligible members|members entitled to vote', 'int'),
    'notice.recipients': ('recipients|recipient categories', 'text'),
    'business.ordinary_items': ('ordinary business(?: items)?', 'text'),
    'business.special': ('special business(?: indicator)?', 'truth'),
    'business.explanatory_statement': ('explanatory statement(?: annexed| attached)?', 'truth'),
    'resolution.text': ('resolution text', 'text'),
    'resolution.type': ('resolution type', 'text'),
    'resolution.result': ('resolution result|voting result', 'text'),
    'attendance.members_present': ('(?:number of )?members (?:personally )?present', 'int'),
    'attendance.proxies': ('(?:number of )?proxies(?: present)?', 'int'),
    'attendance.corporate_representatives': ('(?:number of )?corporate representatives(?: present)?', 'int'),
    'attendance.chairman': ('chairman|chairperson', 'text'),
    'attendance.quorum_statement': ('quorum(?: statement)?', 'text'),
    'governance.directors_present': ('directors present', 'text'),
    'governance.auditor_present': ('auditor (?:presence|present)', 'truth'),
    'governance.kmp_present': ('KMP present', 'text'),
    'governance.secretarial_auditor_present': ('secretarial auditor (?:presence|present)', 'truth'),
    'voting.mode': ('voting (?:mode|method)', 'text'),
    'voting.scrutinizer_reference': ('scrutini[sz]er report(?: reference)?', 'text'),
    'minutes.date': ('minutes date', 'date'),
    'minutes.signing_date': ('(?:minutes )?signing date|signed (?:on|date)', 'date'),
    'minutes.signatory': ('signatory|signed by', 'text'),
    'meeting.adjournment': ('adjournment(?: reference| reason)?', 'text'),
    'extension.granted': ('extension granted', 'truth'),
    'extension.period': ('extension period', 'text'),
    'extension.months': ('extension months', 'int'),
    'extension.original_due_date': ('original due date', 'date'),
    'extension.extended_date': ('extended (?:due )?date|extension end date', 'date'),
    'extension.authority': ('authority|issuing authority', 'text'),
    'extension.order_reference': (r'order (?:reference|number|no\.?)', 'text'),
    'extension.order_date': ('order date', 'date'),
}

DATE_TEXT = r'(?:\d{4}-\d{2}-\d{2}|\d{1,2}[ /-][A-Za-z]+[ /-]\d{4}|\d{1,2}[/\-]\d{1,2}[/\-]\d{4})'


def _parse(raw, kind):
    if kind == 'date':
        for fmt in ('%Y-%m-%d', '%d %B %Y', '%d %b %Y', '%d-%B-%Y', '%d-%b-%Y'):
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
        # Even an apparently Indian numeric date is not silently disambiguated.
        return raw, .4, candidates or [raw]
    if kind == 'time':
        for fmt in ('%H:%M', '%H:%M:%S', '%I:%M %p', '%I %p'):
            try:
                value = datetime.strptime(raw.upper(), fmt).time()
                return value, .95, [value]
            except ValueError:
                pass
        return raw, .4, [raw]
    if kind == 'int' and re.fullmatch(r'\d+', raw):
        return int(raw), .95, [int(raw)]
    if kind == 'decimal':
        try:
            value = Decimal(raw.rstrip('%').strip())
            if value.is_finite():
                return value, .95, [value]
        except InvalidOperation:
            pass
    if kind == 'truth':
        if raw.casefold() in ('yes', 'present', 'attached', 'annexed', 'granted', 'true'):
            return 'YES', .95, ['YES']
        if raw.casefold() in ('no', 'absent', 'not attached', 'not annexed', 'not granted', 'false', 'rejected'):
            return 'NO', .95, ['NO']
    if kind == 'cin':
        value = raw.upper()
        if re.fullmatch(r'[LU]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6}', value):
            return value, .95, [value]
    return raw, .95 if kind == 'text' else .4, [raw]


def extract_evidence(pages: list[dict], document_id: str, *, event_id: str = '') -> IndependentEvidence:
    """event_id is an external binding only; it is never used to search the text."""
    result = IndependentEvidence()

    def add(path, raw_value, kind, page, raw_text, method='AGM_LABEL_REGEX', ceiling=.95):
        value, confidence, candidates = _parse(raw_value.strip(), kind)
        result.observations.append(EvidenceObservation(
            field_path=path, value=Fact(DataState.PROVIDED, value),
            reference=EvidenceRef(document_id, event_id, page), raw_text=raw_text,
            extraction_method=method, candidate_values=candidates, confidence=min(confidence, ceiling)))

    for page in pages:
        number, text = page['page_number'], page['text']
        for path, (label, kind) in LABELS.items():
            for match in re.finditer(r'(?im)^[ \t]*(?:' + label + r')[ \t]*:[ \t]*([^\r\n]+)', text):
                add(path, match.group(1), kind, number, match.group(0).strip())
        narrative = [
            ('meeting.date', r'\b(?:annual general meeting|AGM)\s+(?:will be held|was held|held)\s+on\s+(' + DATE_TEXT + ')', 'date'),
            ('meeting.venue', r'\b(?:venue of (?:the )?(?:AGM|annual general meeting)|meeting venue)\s+(?:is|was)\s+([^\r\n]+)', 'text'),
            ('attendance.members_present', r'\b(\d+)\s+members\s+(?:were\s+)?personally present\b', 'int'),
            ('minutes.signing_date', r'\b(?:minutes\s+)?signed on\s+(' + DATE_TEXT + ')', 'date'),
            ('extension.extended_date', r'\bextension\s+(?:is\s+)?granted\s+(?:until|up to)\s+(' + DATE_TEXT + ')', 'date'),
        ]
        for path, pattern, kind in narrative:
            for match in re.finditer(pattern, text, re.I):
                add(path, match.group(1), kind, number, match.group(0), 'AGM_NARRATIVE_REGEX', .85)
        # Indicators record explicit headings/statements; never infer an annexure
        # from a passing reference or turn a negative sentence into positive proof.
        indicators = [
            ('meeting.identity', r'(?im)^[ \t]*(?:AGM notice|AGM minutes|notice of (?:the )?annual general meeting|minutes of (?:the )?annual general meeting)[ \t]*$', 'AGM'),
            ('business.special', r'(?im)^[ \t]*special business[ \t]*:?[ \t]*$', 'YES'),
            ('business.explanatory_statement', r'(?im)^[ \t]*explanatory statement(?: pursuant to section 102)?[ \t]*:?[ \t]*$', 'YES'),
            ('business.ordinary_items', r'(?im)^[ \t]*(?:\d+[.)][ \t]*)?(to (?:receive|consider|adopt)[^\r\n]*financial statements[^\r\n]*|to declare[^\r\n]*dividend[^\r\n]*|to appoint[^\r\n]*(?:retir(?:e|ing)|auditor)[^\r\n]*)$', None),
            ('voting.mode', r'(?im)^[ \t]*(?:voting was (?:conducted )?by|votes were taken by)[ \t]+(show of hands|poll|e-voting)[ \t]*[.]?[ \t]*$', None),
            ('meeting.adjournment', r'(?im)^[ \t]*(?:the )?meeting was adjourned[^\r\n]*', None),
            ('extension.granted', r'(?im)^[ \t]*(?:the )?extension (?:is |was )?(?:not granted|rejected)[ \t]*[.]?[ \t]*$', 'NO'),
            ('extension.granted', r'(?im)^[ \t]*(?:the )?extension (?:is |was )?granted(?: until[^\r\n]*| up to[^\r\n]*)?[ \t]*[.]?[ \t]*$', 'YES'),
        ]
        for path, pattern, fixed in indicators:
            for match in re.finditer(pattern, text):
                raw = match.group(0).strip()
                value = fixed if fixed is not None else (match.group(1) if match.lastindex else raw)
                add(path, value, 'text', number, raw, 'AGM_EXPLICIT_INDICATOR', .85)
    return result


@dataclass
class ExtractionConflict:
    key: tuple[str, str]
    selected: EvidenceObservation
    competing: EvidenceObservation
    reason: str
    future_outcome_if_material: str = 'REVIEW'


@dataclass
class MergedEvidence:
    selected: dict[tuple[str, str], EvidenceObservation] = field(default_factory=dict)
    observations: list[EvidenceObservation] = field(default_factory=list)
    candidate_values: dict[tuple[str, str], list] = field(default_factory=dict)
    conflicts: list[ExtractionConflict] = field(default_factory=list)
    review_keys: list[tuple[str, str]] = field(default_factory=list)


def merge_evidence(*evidence_sets: IndependentEvidence) -> MergedEvidence:
    """Highest confidence selected; ties retain first without dropping competitors.

    Different bound events never merge. Unbound observations are isolated by
    document and remain reviewable, rather than assuming company/event identity.
    Low-confidence differences have REVIEW metadata, never FAIL findings.
    """
    result = MergedEvidence()
    groups = {}
    for evidence in evidence_sets:
        for o in evidence.observations:
            ref = o.reference
            subject = ref.event_id if ref and ref.event_id else '@unbound:' + (ref.document_id if ref else '@missing')
            key = (subject, o.field_path)
            groups.setdefault(key, []).append(o)
            result.observations.append(o)
    for key, observations in groups.items():
        def strength(o):
            c = o.confidence
            return c if type(c) in (int, float) and math.isfinite(c) and 0 <= c <= 1 else -1
        selected = max(observations, key=strength)
        result.selected[key] = selected
        candidates = []
        for o in observations:
            for candidate in [o.value.value] + o.candidate_values:
                if candidate not in candidates:
                    candidates.append(candidate)
            if o is not selected and o.value.value != selected.value.value:
                reason = ('Equal-confidence conflict' if strength(o) == strength(selected)
                          else 'Lower-confidence contradiction')
                result.conflicts.append(ExtractionConflict(key, selected, o, reason))
        result.candidate_values[key] = candidates
        if len(candidates) > 1 or key[0].startswith('@unbound:') or any(strength(o) < .8 for o in observations):
            result.review_keys.append(key)
    return result
