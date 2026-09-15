"""Independent labelled-text extraction; observations are never declarations.

Unrecognised layouts remain absent. Dates require an unambiguous ISO format or
named month; ambiguous numeric dates are retained as low-confidence candidates.
"""
from dataclasses import dataclass, field
from datetime import datetime
import re
import math
from core.models import ExtractedField
from .schema import ADT1Evidence, EvidenceObservation


LABELS = {
    'form.version': r'form version', 'form.date': r'form date',
    'company.cin': r'CIN|corporate identity number',
    'company.name': r'company name|name of (?:the )?company',
    'company.registered_office': r'registered office(?: address)?',
    'auditor.category': r'auditor type|auditor category',
    'auditor.name': r'auditor name|name of (?:the )?auditor',
    'auditor.firm_name': r'firm name|name of (?:the )?firm',
    'auditor.frn': r'FRN|firm registration number',
    'auditor.membership_number': r'membership (?:number|no\.?)',
    'auditor.pan': r'auditor PAN',
    'auditor.person_pan': r'person PAN|signing person PAN',
    'auditor.firm_pan': r'firm PAN',
    'auditor.signing_person': r'signing person|signing partner',
    'auditor.email': r'auditor email|firm email',
    'auditor.address': r'auditor address|firm address',
    'event.joint_auditors': r'joint auditors?',
    'event.appointment_type': r'appointment type|appointment category|nature of appointment',
    'event.appointing_authority': r'appointing authority|appointed by',
    'event.decision_date': r'appointment date|date of appointment|decision date',
    'event.agm_resolution_date': r'AGM (?:resolution )?date|member(?:s)? resolution date',
    'event.board_resolution_date': r'board resolution date',
    'event.start_date': r'appointment start date|office start date',
    'event.tenure_wording': r'tenure|end wording|term of appointment',
    'consent.date': r'consent date',
    'consent.written': r'written consent',
    'consent.received_date': r'consent received date',
    'eligibility.date': r'certificate date',
    'eligibility.received_date': r'certificate received date',
    'eligibility.act_ca_act': r'Act and CA Act eligibility',
    'eligibility.term_compliant': r'statutory term compliant',
    'eligibility.appointment_limits': r'appointment limits compliant',
    'eligibility.proceedings_disclosure': r'proceedings disclosure true',
    'intimation.sent': r'intimation sent',
    'account_period.start_date': r'account period start date',
    'account_period.end_date': r'account period end date',
    'account_period.number_of_years': r'number of financial years',
    'signatory.name': r'signatory name',
    'signatory.designation': r'signatory designation',
    'signatory.din': r'signatory DIN',
    'signatory.resolution_number': r'signing authorisation resolution number',
    'signatory.resolution_date': r'signing authorisation resolution date',
    'eligibility.section_141_assertion': r'section 141(?: assertion)?',
    'previous_auditor.name': r'previous auditor(?: name)?',
    'previous_auditor.resignation_date': r'resignation(?: effective)? date',
    'previous_auditor.cessation_date': r'cessation date',
    'previous_auditor.vacancy_reason': r'vacancy reason|removal reason|reason for (?:vacancy|removal)',
}


def _date_candidates(raw):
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


def extract_evidence(pages, document_id, *, event_id=None, auditor_id=None):
    """No expected/declared-value argument; every occurrence retains its page."""
    observations = []
    def add(path, value, raw, page, confidence=.95, candidates=None, method='ADT1_LABEL_REGEX'):
        observations.append(EvidenceObservation(document_id, path,
            ExtractedField(path, value, document_id, confidence, page, raw, method,
                           candidates if candidates is not None else [value]), event_id, auditor_id))
    for page in pages:
        number, text = page['page_number'], page['text']
        for path, label in LABELS.items():
            for match in re.finditer(r'(?im)^[ \t]*(?:' + label + r')[ \t]*:[ \t]*([^\r\n]+)', text):
                raw = match.group(1).strip()
                if not raw:
                    continue
                if path.endswith('date'):
                    value, confidence, candidates = _date_candidates(raw)
                else:
                    value, confidence, candidates = raw, .95, [raw]
                if path == 'company.cin' and not re.fullmatch(r'[LU]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6}', raw):
                    confidence = .4
                add(path, value, match.group(0).strip(), number, confidence, candidates)
        indicators = {
            'form.identity': (r'(?im)^\s*(?:form\s+)?ADT\s*[-\u2013]?\s*1\b', 'ADT-1'),
            'consent.present': (r'(?im)^\s*(?:auditor consent|consent letter|consent to act as auditor)\b', True),
            'eligibility.certificate_indicator': (r'(?im)^\s*(?:eligibility certificate|certificate of eligibility)\b', True),
        }
        for path, (pattern, value) in indicators.items():
            for match in re.finditer(pattern, text):
                add(path, value, match.group(0).strip(), number, .85, method='ADT1_HEADING_REGEX')
    return ADT1Evidence(observations=observations)


@dataclass
class ExtractionConflict:
    key: tuple
    selected: EvidenceObservation
    competing: EvidenceObservation
    reason: str
    future_outcome_if_material: str = 'REVIEW'


@dataclass
class MergedEvidence:
    selected: dict = field(default_factory=dict)
    observations: list[EvidenceObservation] = field(default_factory=list)
    conflicts: list[ExtractionConflict] = field(default_factory=list)


def merge_evidence(*evidence_sets):
    """Highest confidence wins; ties retain first with explicit competing evidence.

    Subject keys prevent known joint auditors/events from being conflated. An
    unassigned subject stays unassigned; conflicts require later identity review.
    """
    result = MergedEvidence()
    groups = {}
    for evidence in evidence_sets:
        for observation in evidence.observations:
            key = (observation.event_id, observation.auditor_id, observation.field_path)
            groups.setdefault(key, []).append(observation)
            result.observations.append(observation)
    for key, group in groups.items():
        def strength(o):
            c = o.extracted.confidence
            return c if isinstance(c, (int, float)) and math.isfinite(c) and 0 <= c <= 1 else -1
        selected = max(group, key=strength)
        result.selected[key] = selected
        for other in group:
            if other is not selected and other.extracted.value != selected.extracted.value:
                reason = 'Equal-confidence conflict' if other.extracted.confidence == selected.extracted.confidence else 'Lower-confidence contradiction'
                result.conflicts.append(ExtractionConflict(key, selected, other, reason))
    return result

