"""Inventory-backed mandatory rule-slot accounting for AOA readiness."""
import json
from collections import Counter
from pathlib import Path

from .validators import finding


INVENTORY = Path(__file__).with_name('rule_inventory.json')
CONTROL_IDS = {'AOA-COMPLETE-001', 'AOA-COMPLETE-002'}


def expected_slots() -> tuple[str, ...]:
    data = json.loads(INVENTORY.read_text(encoding='utf-8'))
    return tuple(rule['rule_id'] for rule in data['rules'] if rule['rule_id'] not in CONTROL_IDS)


def evaluate_mandatory_completeness(findings, expected=None):
    expected = tuple(expected or expected_slots())
    counts = Counter(item.rule_id for item in findings)
    allowed = set(expected) | CONTROL_IDS
    missing = [rule for rule in expected if counts[rule] == 0]
    duplicate = [rule for rule in expected if counts[rule] > 1]
    unexpected = sorted(rule for rule in counts if rule not in allowed)
    invalid = [item.rule_id for item in findings if item.status not in {'PASS', 'FAIL', 'REVIEW', 'NOT_APPLICABLE'}]
    complete = not (missing or duplicate or unexpected or invalid)
    return [
        finding('AOA-COMPLETE-001', 'PASS' if complete else 'REVIEW', 'Mandatory rule coverage',
                'Every applicable inventory rule has exactly one evaluation.' if complete else 'Mandatory evaluation slots are missing, duplicated, unexpected, or invalid.',
                {'missing_slots': missing, 'duplicate_slots': duplicate,
                 'unexpected_slots': unexpected, 'invalid_status_slots': invalid}),
        finding('AOA-COMPLETE-002', 'PASS' if complete else 'REVIEW', 'Completeness classification',
                'Optional, applicable and unresolved rules have explicit outcomes.' if complete else 'Completeness cannot be established until rule-slot defects are resolved.'),
    ]
