"""MGT-specific mandatory evaluation slots and completeness accounting."""

from collections import Counter

from .validators import finding


MANDATORY_SLOTS = (
    {"MGT7-APP-SCOPE-001"},
    {"MGT7-APP-FORM-001"},
    {"MGT7-DATE-FILING-001"},
    {"MGT7-STRUCT-FILE-001", "MGT7-STRUCT-FORM-001"},
    {"MGT7-ID-CIN-001"},
    {"MGT7-XVAL-FY-001"},
    {"MGT7-CAP-CLASS-001"},
    {"MGT7-MEM-TOTAL-001"},
    {"MGT7-DIR-MOVEMENT-001"},
    {"MGT7-MEET-COUNT-001"},
    {"MGT7-SIGN-ROLE-001"},
    {"MGT7-CERT-APP-001", "MGT7-CERT-EVIDENCE-001"},
)


def evaluate_mgt_mandatory_completeness(findings):
    ids = [item.rule_id for item in findings]
    counts = Counter(ids)
    duplicates = sorted(rule_id for rule_id, count in counts.items() if count > 1 and rule_id.startswith("MGT7-"))
    observed = set(ids)
    missing = [sorted(slot) for slot in MANDATORY_SLOTS if not observed.intersection(slot)]
    complete = not missing and not duplicates
    generated = []
    if missing:
        generated.append(finding("MGT7-CONTROL-COVERAGE-001", "REVIEW", "Mandatory evaluations missing", "One or more mandatory MGT evaluation slots were not produced.", {"missing_slots": missing}))
    if duplicates:
        generated.append(finding("MGT7-CONTROL-COVERAGE-001", "REVIEW", "Duplicate rule IDs", "Stable MGT rule IDs were emitted more than once.", {"duplicate_rule_ids": duplicates}))
    return complete, missing, duplicates, generated
