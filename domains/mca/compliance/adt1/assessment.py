"""ADT-1 finding/evidence contracts and case-bound legal review records."""
from dataclasses import asdict, dataclass, field
from datetime import date
from enum import Enum
from hashlib import sha256
import json
from pathlib import Path
import re
from core.models import Finding
from .schema import AppointmentType, Authority, LegalGateID, Truth
from .document_intake import DocumentType, IntakeStatus

RULES = {r['rule_id']: r for r in json.loads(
    Path(__file__).with_name('rule_inventory.json').read_text(encoding='utf-8'))['rules']}
ORDINARY = {AppointmentType.AGM_APPOINTMENT, AppointmentType.AGM_REAPPOINTMENT}
HIGH_CONFIDENCE = .8


def fingerprint(context):
    """Bind reviews to declarations, dates, evidence and actual file content.

    Cached applicability/deadline/document extracted_fields are deliberately
    excluded: the pipeline regenerates them and never trusts cached findings.
    """
    docs = []
    for d in context.documents:
        try:
            digest = sha256(Path(d.file_path).read_bytes()).hexdigest() if d.file_path else None
        except OSError:
            digest = 'UNREADABLE'
        docs.append((d.document_id, d.document_type, d.file_path, digest))
    data = [asdict(context.declared), context.evaluation_date, context.requested_filing_date,
            context.legal_regime_date, asdict(context.form_version), asdict(context.legal),
            asdict(context.evidence), docs]
    return sha256(json.dumps(data, default=str, sort_keys=True).encode()).hexdigest()


@dataclass(frozen=True)
class GateReview:
    disposition: str  # CASE_CLEARED, NOT_MATERIAL, or unresolved
    reason: str
    reference: str
    source_ids: tuple[str, ...] = ()


@dataclass
class CaseReview:
    context_fingerprint: str = ''
    gates: dict[str, GateReview] = field(default_factory=dict)
    scope: str = 'ORDINARY_PRESCRIBED_FORM_PROTOTYPE'


def norm(value):
    if isinstance(value, Enum):
        value = value.value
    if isinstance(value, str):
        return re.sub(r'\s+', ' ', value.strip()).casefold()
    return value


def canonical(value, kind=None):
    v = norm(value)
    if kind == 'authority':
        return {'members': 'members', 'member': 'members', 'shareholders': 'members',
                'board of directors': 'board', 'board': 'board'}.get(v, v)
    if kind == 'category':
        return {'agm appointment': 'agm_appointment', 'appointment at agm': 'agm_appointment',
                'agm reappointment': 'agm_reappointment', 'reappointment at agm': 'agm_reappointment'}.get(v, v)
    return v


def combine(parts):
    statuses = [p[0] for p in parts]
    return next((s for s in ('FAIL', 'REVIEW', 'PASS') if s in statuses), 'NOT_APPLICABLE')


@dataclass
class Assessment:
    context: object
    applicability: object
    deadline: object
    intakes: list
    evidence: object
    evaluation_id: str
    ordinary_scope: bool = False
    case_review: CaseReview | None = None
    input_fingerprint: str = ''

    def finding(self, rule_id, status, message, subject='event', **evidence):
        rule = RULES[rule_id]
        key = f'{rule_id}:{subject}'
        return Finding(key, 'ADT-1', rule_id, rule['provenance_category'], status,
                       'ERROR' if status == 'FAIL' else 'REVIEW' if status == 'REVIEW' else 'INFO',
                       rule['title'], message,
                       {'evaluation_key': key, 'evaluation_id': self.evaluation_id, **evidence},
                       source={'source_ids': rule['source_ids'],
                               'legal_review_gate_ids': rule['legal_review_gate_ids'],
                               'section_or_rule': rule['section_or_rule']})

    def outcome(self, rule_id, parts, subject='event', **evidence):
        return self.finding(rule_id, combine(parts), '; '.join(p[1] for p in parts),
                            subject, checks=[{'status': p[0], 'detail': p[1]} for p in parts], **evidence)

    def excluded(self, rule_id, subject='event'):
        if self.applicability.status == 'NOT_REQUIRED':
            return self.finding(rule_id, 'NOT_APPLICABLE', 'No new filing event; no filing action.', subject)
        if not self.ordinary_scope:
            return self.finding(rule_id, 'REVIEW', 'Exceptional or unresolved branch; ordinary rule not applied.', subject)
        return None

    def documents(self, role=None):
        return [(d, i) for d, i in zip(self.context.documents, self.intakes)
                if role is None or d.document_type == role or i.document_type == role or role in i.candidate_types]

    def observations(self, path, auditor_id=None, roles=None):
        accepted = {i.document_id for i in self.intakes if i.status == IntakeStatus.ACCEPTED
                    and (roles is None or i.document_type in roles)}
        return [o for o in self.evidence.observations if o.field_path == path
                and o.document_id in accepted
                and o.event_id in (None, self.context.declared.event.event_id)
                and (auditor_id is None or o.auditor_id == auditor_id or
                     (o.auditor_id is None and len(self.context.declared.event.auditors.rows) == 1))]

    def value(self, path, auditor_id=None, roles=None, document_id=None, kind=None):
        all_obs = self.observations(path, auditor_id)
        all_values = [canonical(o.extracted.value, kind) for o in all_obs]
        if all_values and any(v != all_values[0] for v in all_values[1:]):
            return 'REVIEW', None, f'{path}: cross-document competing evidence retained'
        obs = self.observations(path, auditor_id, roles)
        if document_id is not None:
            obs = [o for o in obs if o.document_id == document_id]
        if not obs:
            return 'REVIEW', None, f'{path}: independent evidence absent'
        for o in obs:
            x = o.extracted
            intake = next((i for i in self.intakes if i.document_id == o.document_id), None)
            page = next((p for p in intake.pages if p['page_number'] == x.page_number), None) if intake else None
            if (not page or not x.raw_text or x.raw_text not in page['text'] or not isinstance(x.confidence, (int, float)) or not HIGH_CONFIDENCE <= x.confidence <= 1
                    or not x.raw_text or not x.extraction_method or not x.page_number
                    or x.source_document != o.document_id or not x.candidate_values
                    or any(canonical(v, kind) != canonical(x.value, kind) for v in x.candidate_values)):
                return 'REVIEW', None, f'{path}: weak, ambiguous or untraceable observation'
        values = [canonical(o.extracted.value, kind) for o in obs]
        if any(v != values[0] for v in values[1:]):
            return 'REVIEW', None, f'{path}: competing extraction values retained'
        return 'PASS', obs[0].extracted.value, f'{path}: strong independent evidence'

    def compare(self, path, expected, auditor_id=None, roles=None, document_id=None, kind=None):
        status, value, message = self.value(path, auditor_id, roles, document_id, kind)
        if status != 'PASS':
            return status, message
        if expected is None or norm(expected) in ('unknown', 'missing', ''):
            return 'REVIEW', f'{path}: declaration missing/unknown'
        if canonical(value, kind) != canonical(expected, kind):
            return 'FAIL', f'{path}: reliable evidence {value!s} contradicts declaration {expected!s}'
        return 'PASS', f'{path}: independent evidence agrees'

    def required_document(self, role):
        docs = self.documents(role)
        if not docs:
            return 'FAIL', f'{role}: required evidence missing'
        if any(i.status in {IntakeStatus.OCR_REQUIRED, IntakeStatus.IDENTITY_REVIEW_REQUIRED} for _, i in docs):
            return 'REVIEW', f'{role}: identity or OCR review required'
        if any(i.status != IntakeStatus.ACCEPTED for _, i in docs):
            return 'FAIL', f'{role}: required file missing, unreadable or reliably wrong identity'
        return 'PASS', f'{role}: readable evidence identified'

    def gate_findings(self):
        review = self.case_review
        valid = (review is not None and review.context_fingerprint == self.input_fingerprint
                 and review.scope == 'ORDINARY_PRESCRIBED_FORM_PROTOTYPE')
        results = []
        for gate in LegalGateID:
            record = review.gates.get(gate.value) if valid else None
            accepted = bool(record and record.reason.strip() and record.reference.strip()
                            and record.disposition in {'CASE_CLEARED', 'NOT_MATERIAL'})
            # Current substantive rules/law and time computation need case clearance.
            if gate in {LegalGateID.CURRENT_RULES, LegalGateID.CURRENT_LAW_EXEMPTIONS,
                        LegalGateID.TIME_COMPUTATION}:
                accepted = accepted and record.disposition == 'CASE_CLEARED' and bool(record.source_ids)
            if record and record.source_ids:
                accepted = accepted and set(record.source_ids) <= {'ADT-S01','ADT-S02','ADT-S04','ADT-S07','ADT-S08','ADT-S09'}
            if gate in {LegalGateID.CURRENT_KIT, LegalGateID.ELIGIBILITY_ASSURANCE}:
                # Retained sources cannot clear live kit or external assurance.
                accepted = accepted and record.disposition == 'NOT_MATERIAL'
            if not self.ordinary_scope:
                accepted = False
            if gate == LegalGateID.TIME_COMPUTATION and self.deadline.status != 'RESOLVED':
                accepted = False
            # A material gate explicitly present in the context cannot be dismissed.
            material = any(g.gate_id == gate and g.relevance == Truth.YES for g in self.context.legal.gates)
            if material and (not record or record.disposition != 'CASE_CLEARED' or not record.source_ids):
                accepted = False
            results.append({'gate_id': gate.value, 'status': 'NEEDS_LEGAL_REVIEW',
                            'case_disposition': record.disposition if record else 'UNRESOLVED',
                            'case_review_accepted': bool(accepted),
                            'reference': record.reference if record else None,
                            'reason': record.reason if record else None})
        return results
