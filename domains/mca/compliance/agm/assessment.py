"""AGM-specific evidence, finding and case-review contracts; no global clearance."""
from dataclasses import asdict, dataclass, field
from datetime import date
from enum import Enum
from hashlib import sha256
import json
from pathlib import Path

from core.models import Finding
from .applicability import provided
from .schema import LegalGateID, Truth, MeetingState
from .document_intake import IntakeStatus, DocumentType

SCOPE = 'ORDINARY_STATUTORY_PROTOTYPE_EXCLUDES_SS2_ASSURANCE'
RULES = {r['rule_id']: r for r in json.loads(Path(__file__).with_name('rule_inventory.json').read_text())['rules']}
SOURCES = {s['source_id'] for s in json.loads(Path(__file__).with_name('sources.json').read_text())['sources']
           if s['status'] == 'VERIFIED_WITH_LIMITS'}


def norm(value):
    if isinstance(value, Enum):
        value = value.value
    return ' '.join(value.split()).casefold() if isinstance(value, str) else value


def fingerprint(context):
    docs = []
    for doc in context.documents.rows:
        path = provided(doc.file_path)
        try:
            digest = sha256(Path(path).read_bytes()).hexdigest() if path else None
        except OSError:
            digest = 'UNREADABLE'
        docs.append((asdict(doc), digest))
    payload = [asdict(context.declared), context.context_id, context.evaluation_date,
               context.legal_regime_date, asdict(context.documents), docs,
               [asdict(g) for g in context.legal_gates]]
    return sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


@dataclass(frozen=True)
class GateReview:
    disposition: str  # CASE_CLEARED or NOT_MATERIAL; never edits source status
    reason: str
    reference: str
    source_ids: tuple[str, ...] = ()


@dataclass
class CaseReview:
    context_fingerprint: str = ''
    reviewer: str = ''
    reviewed_on: date | None = None
    scope: str = SCOPE
    gates: dict[str, GateReview] = field(default_factory=dict)


def combine(parts):
    return next((s for s in ('FAIL', 'REVIEW', 'PASS') if any(p[0] == s for p in parts)), 'NOT_APPLICABLE')


@dataclass
class Assessment:
    context: object
    applicability: object
    deadline: object
    intakes: list
    evidence: object
    evaluation_id: str
    input_fingerprint: str
    case_review: CaseReview | None = None

    @property
    def event(self):
        return self.context.declared.meeting.event

    @property
    def ordinary(self):
        return self.applicability.status == 'REQUIRED'

    @property
    def minutes_due(self):
        from datetime import timedelta
        conclusion = provided(self.event.conclusion_date)
        evaluation = self.context.evaluation_date
        return (evaluation > conclusion + timedelta(days=30)) if type(conclusion) is date and type(evaluation) is date else None

    def gates(self):
        review = self.case_review
        valid = bool(review and review.context_fingerprint == self.input_fingerprint and review.scope == SCOPE
                     and review.reviewer.strip() and type(review.reviewed_on) is date
                     and type(self.context.evaluation_date) is date
                     and review.reviewed_on <= self.context.evaluation_date)
        results = []
        for gate in LegalGateID:
            record = review.gates.get(gate.value) if valid else None
            accepted = bool(record and record.reason.strip() and record.reference.strip()
                            and record.disposition in ('CASE_CLEARED', 'NOT_MATERIAL')
                            and set(record.source_ids) <= SOURCES)
            if gate in (LegalGateID.CURRENT_LAW, LegalGateID.TIME_COMPUTATION, LegalGateID.PRIVATE_ARTICLES):
                accepted = accepted and record.disposition == 'CASE_CLEARED' and bool(record.source_ids)
            # Full SS-2 and virtual authority were not obtained. A review cannot
            # manufacture that authority. Exclusion is explicit in prototype scope.
            if gate in (LegalGateID.SS2, LegalGateID.VIRTUAL_HYBRID):
                accepted = accepted and record.disposition == 'NOT_MATERIAL'
            if any(g.gate_id == gate and g.relevance == Truth.YES for g in self.context.legal_gates):
                accepted = accepted and record.disposition == 'CASE_CLEARED' and bool(record.source_ids)
            if not self.ordinary:
                accepted = False
            results.append({'gate_id': gate.value, 'status': 'NEEDS_LEGAL_REVIEW',
                            'case_review_accepted': bool(accepted),
                            'case_disposition': record.disposition if record else 'UNRESOLVED',
                            'reason': record.reason if record else None,
                            'reference': record.reference if record else None})
        return results

    def cleared(self, rule_id):
        accepted = {g['gate_id'] for g in self.gates() if g['case_review_accepted']}
        required = set(RULES[rule_id]['legal_review_gate_ids'])
        if RULES[rule_id]['source_ids']:
            required.add('AGM-LR-08')
        return required <= accepted

    def finding(self, rule_id, status, message, subject='event', **evidence):
        rule = RULES[rule_id]
        key = f'{rule_id}:{subject}'
        return Finding(key, 'AGM', rule_id, rule['provenance_category'], status,
                       'ERROR' if status == 'FAIL' else 'REVIEW' if status == 'REVIEW' else 'INFO',
                       rule['title'], message,
                       {'evaluation_key': key, 'evaluation_id': self.evaluation_id,
                        'readiness_scope': SCOPE, **evidence},
                       source={'source_ids': rule['source_ids'], 'legal_review_gate_ids': rule['legal_review_gate_ids']})

    def outcome(self, rule_id, parts, subject='event', **evidence):
        status = combine(parts)
        if status in ('PASS', 'FAIL') and not self.cleared(rule_id):
            status = 'REVIEW'
            parts = parts + [('REVIEW', 'Material legal gate not cleared for this case.')]
        return self.finding(rule_id, status, '; '.join(p[1] for p in parts), subject,
                            checks=[{'status': p[0], 'detail': p[1]} for p in parts], **evidence)

    def excluded(self, rule_id, subject='event'):
        if self.applicability.status == 'NOT_REQUIRED':
            return self.finding(rule_id, 'NOT_APPLICABLE', 'OPC: no AGM action; no meeting validity opinion.', subject)
        if not self.ordinary:
            return self.finding(rule_id, 'REVIEW', 'Unsupported or unresolved regime; ordinary rule not applied.', subject)
        return None

    def observations(self, path, roles=None):
        accepted = {i.document_id for i in self.intakes if i.status == IntakeStatus.ACCEPTED
                    and (roles is None or i.document_type in roles)}
        return [o for o in self.evidence.observations if o.field_path == path and o.reference
                and o.reference.document_id in accepted and o.reference.event_id == self.event.event_id]

    def value(self, path, roles=None):
        observations = self.observations(path, roles)
        if not observations:
            return 'REVIEW', None, f'{path}: reliable role-bound evidence missing.'
        # Check conflicts across all accepted roles too, not just the preferred
        # source, so a notice/minutes disagreement cannot disappear in selection.
        shared = {'company.cin', 'company.name', 'financial_year.end', 'meeting.date', 'meeting.time',
                  'meeting.venue', 'meeting.city', 'attendance.members_present', 'company.member_count',
                  'extension.extended_date', 'extension.order_reference', 'resolution.type', 'business.classification'}
        all_obs = self.observations(path) if path in shared else observations
        values = [norm(o.value.value) for o in all_obs]
        if any(v != values[0] for v in values[1:]):
            return 'REVIEW', None, f'{path}: competing values retained.'
        for o in observations:
            intake = next(i for i in self.intakes if i.document_id == o.reference.document_id)
            page = next((p for p in intake.pages if p['page_number'] == o.reference.page_number), None)
            if (not page or not o.raw_text or o.raw_text not in page['text'] or not .8 <= o.confidence <= 1
                    or not o.extraction_method or not o.candidate_values
                    or any(norm(v) != norm(o.value.value) for v in o.candidate_values)):
                return 'REVIEW', None, f'{path}: weak/ambiguous provenance.'
        return 'PASS', observations[0].value.value, f'{path}: strong independent evidence.'

    def compare(self, path, expected, roles=None):
        status, value, message = self.value(path, roles)
        if status != 'PASS':
            return status, message
        if expected is None or norm(expected) in ('', 'unknown', 'missing'):
            return 'REVIEW', f'{path}: declaration unresolved.'
        return ('PASS', f'{path}: evidence agrees.') if norm(value) == norm(expected) else ('FAIL', f'{path}: reliable contradiction with declaration.')

    def check(self, path, predicate, roles=None):
        status, value, message = self.value(path, roles)
        if status != 'PASS':
            return status, message
        try:
            result = predicate(value)
        except (TypeError, ValueError):
            result = None
        detail = 'requirement unresolved' if result is None else 'requirement satisfied' if result else 'explicit requirement not satisfied'
        return ('REVIEW' if result is None else 'PASS' if result else 'FAIL', message + ' ' + detail + '.')

    def yes(self, path, roles=None):
        return self.check(path, lambda v: norm(v) == 'yes' if norm(v) in ('yes', 'no') else None, roles)

    def inactive(self, path, roles=None):
        status, value, _ = self.value(path, roles)
        return status == 'PASS' and (value == 0 or norm(value) == 'no')
