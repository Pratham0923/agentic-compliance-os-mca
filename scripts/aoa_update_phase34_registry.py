"""Authoring-only, idempotent Phase 3/4 registry overlay. No law is cleared."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / 'domains/mca/compliance/aoa'

# Implemented factual/helper scopes; all legal validation remains unimplemented.
IMPLEMENTED = {
    'AOA-APP-001': ('applicability.assess_applicability', 'Class/structure facts and unknown status.'),
    'AOA-APP-002': ('applicability.assess_applicability', 'Capital-flag consistency and declared legal date classification.'),
    'AOA-APP-003': ('applicability.assess_applicability', 'Historical, deemed-public and exemption review classification.'),
    'AOA-MODEL-001': ('applicability.assess_applicability', 'F-J baseline mapping and declared-table equality; no legal FAIL.'),
    'AOA-MODEL-002': ('structure.assess_structure', 'Adoption mode, exclusions and modifications retained; effective adoption unresolved.'),
    'AOA-PRIVATE-004': ('structure.assess_structure', 'Restriction records and raw/counting-basis company snapshot kept separate.'),
    'AOA-CAPITAL-001': ('structure.expected_article_groups', 'Share-capital reference groups conditional on baseline model; no mandatory clause verdict.'),
    'AOA-CAPITAL-002': ('structure.assess_structure', 'Lien/calls/forfeiture groups and declared provision bases; no power validation.'),
    'AOA-TRANSFER-001': ('structure.assess_structure', 'Transfer/transmission presence and declared model/custom provenance.'),
    'AOA-MEETING-001': ('structure.assess_structure', 'Meeting reference groups; independent headings/provision text captured by extraction.'),
    'AOA-BOARD-001': ('structure.assess_structure', 'Directors/Board group identification, with no universal first-director naming rule.'),
    'AOA-FINANCIAL-002': ('structure.assess_structure', 'Accounts group identification only; no account-law validation.'),
    'AOA-ENTRENCH-001': ('alterations.classify_entrenchment', 'Present/stage classification retaining unresolved approval/notice gate.'),
    'AOA-ALTER-002': ('alterations.classify_alteration', 'Full lifecycle snapshot; no effective date inferred.'),
    'AOA-OPC-001': ('applicability.assess_applicability', 'OPC facts, member-limit exception classification and legal-review branch.'),
    'AOA-MOA-001': ('structure.compare_moa_facts', 'Scoped comparable snapshot equality facts; no object interpretation or legal outcome.'),
    'AOA-STRUCT-001': ('evidence_extraction.extract_evidence', 'Bounded headings, clause text, article references and per-page provenance; no completeness verdict.'),
}


def update():
    path = MODULE / 'rule_inventory.json'
    data = json.loads(path.read_text(encoding='utf-8'))
    assert set(IMPLEMENTED) <= {r['rule_id'] for r in data['rules']}
    for row in data['rules']:
        row['validation_status'] = 'NOT_IMPLEMENTED'
        if row['rule_id'] in IMPLEMENTED:
            function, scope = IMPLEMENTED[row['rule_id']]
            row.update(implementation_status='IMPLEMENTED', implementation_phase='PHASE_3_4',
                implementation_scope=scope, implementation_ref='domains.mca.compliance.aoa.' + function)
        else:
            row['implementation_status'] = 'NOT_IMPLEMENTED'
    data.update(phase=4, implementation_status='PARTIALLY_IMPLEMENTED',
        implemented_rule_count=len(IMPLEMENTED),
        global_semantics='Phase 3/4 factual helpers and extraction only. Intended PASS/FAIL semantics are not executed. All validation, mandatory completeness and readiness remain NOT_IMPLEMENTED; legal gates remain NEEDS_LEGAL_REVIEW -> future REVIEW.')
    path.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    path = MODULE / 'document_profiles.json'
    data = json.loads(path.read_text(encoding='utf-8'))
    data['phase'] = 4
    for profile in data['profiles']:
        profile.update(implementation_status='IMPLEMENTED', implementation_scope='PDF_INTAKE_AND_CONTENT_IDENTITY_ONLY',
            requirement_validation_status='NOT_IMPLEMENTED', implementation_ref='domains.mca.compliance.aoa.document_intake.identify_document')
    path.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    print(f'{len(IMPLEMENTED)} helper rules implemented; {42-len(IMPLEMENTED)} remain NOT_IMPLEMENTED; all legal validators remain NOT_IMPLEMENTED.')


if __name__ == '__main__':
    update()
