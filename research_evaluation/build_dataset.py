"""Author and freeze synthetic cases. NEVER imports ACOS or reads its predictions.

Labels are explicit investigator judgments, not engine-generated ground truth.
Legal labels require independent practitioner adjudication before publication.
"""
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCES = {
    'MCA': 'https://www.indiacode.nic.in/bitstream/123456789/2114/5/A2013-18.pdf',
    'ESIC': 'https://www.esic.gov.in/attachments/publicationfile/b830b6c5a968aae81fdbc3a09e9063fb.pdf',
    'GST': 'Task-defined arithmetic/identity consistency; statutory scope requires review',
    'EPFO': 'Task-defined reconciliation; rates, ceilings, eligibility and legal scope unverified',
}

def main():
    cases = []
    def add(domain, variant, expected, reason, facts, split='evaluation'):
        cases.append({'case_id': f'{domain}-{variant}', 'domain': domain, 'family': domain,
                      'variant': variant, 'split': split, 'expected': expected,
                      'label_status': 'PROVISIONAL_INVESTIGATOR_AUTHORED', 'reason': reason,
                      'source': SOURCES[domain], 'rule_version': facts.get('period', '2026-10'),
                      'evidence_requirements': {'MCA': ['financial_statements', 'board_report', 'auditors_report'],
                          'GST': ['return', 'invoice_register', 'summary'],
                          'EPFO': ['ecr', 'challan', 'payment'],
                          'ESIC': ['employee_register', 'contribution', 'challan', 'payment']}[domain],
                      'facts': deepcopy(facts)})
    for domain in ('MCA', 'GST', 'EPFO', 'ESIC'):
        if domain == 'MCA':
            base = {'entity': 'Synthetic Research Private Limited', 'document_entity': 'Synthetic Research Private Limited',
                'cin': 'U62000KA2020PTC000001', 'document_cin': 'U62000KA2020PTC000001',
                'period': '2025-04-01/2026-03-31', 'document_period': '2025-04-01/2026-03-31',
                'agm': '2026-09-20', 'evaluation_date': '2026-10-10', 'documents_complete': True,
                'authority_known': True, 'duplicate': False, 'conflict': False,
                'scope': 'Ordinary private-company adopted standalone AOC-4; no group companies, no special regime; evaluate supplied synthetic corporate evidence and filing deadline. No actual filing is performed.'}
            variations = [
                ('valid', 'READY', 'Complete consistent synthetic evidence, ordinary adopted branch, before the 30-day deadline.', {}, 'development'),
                ('missing_document', 'REVIEW', 'Missing board report prevents evidence-sufficient readiness.', {'documents_complete': False}, 'development'),
                ('wrong_entity', 'BLOCKED', 'Financial statement entity contradicts declared company.', {'document_entity': 'Other Synthetic Enterprise'}),
                ('wrong_cin', 'BLOCKED', 'Financial statement CIN contradicts the declared entity.', {'document_cin': 'U62000KA2020PTC000002'}),
                ('wrong_period', 'BLOCKED', 'Statements cover a different financial year.', {'document_period': '2024-04-01/2025-03-31'}),
                ('late', 'BLOCKED', 'Evaluation is after the ordinary 30-day filing deadline.', {'evaluation_date': '2026-10-25'}),
                ('boundary_due', 'READY', 'Evaluation falls on 30th day after AGM; ordinary counting assumption provisional.', {'evaluation_date': '2026-10-20'}),
                ('boundary_after', 'BLOCKED', 'Evaluation falls one day beyond ordinary deadline.', {'evaluation_date': '2026-10-21'}),
                ('unknown_authority', 'REVIEW', 'Signing authority is unknown.', {'authority_known': False}),
                ('duplicate', 'READY', 'Exact repeated upload should not change readiness.', {'duplicate': True}),
                ('conflict', 'REVIEW', 'Two retained financial statements assert incompatible names; resolve evidence conflict.', {'conflict': True}),
                ('future_date', 'READY', 'Consistent ordinary evidence assessed earlier within filing window.', {'evaluation_date': '2026-10-01'}),
            ]
        elif domain == 'GST':
            base = {'entity': 'Synthetic Research Private Limited', 'gstin': '29ABCDE0001F1Z5',
                'document_gstin': '29ABCDE0001F1Z5', 'period': '2026-09', 'document_period': '2026-09',
                'taxable': '10000', 'tax': '1800', 'summary_taxable': '10000', 'summary_tax': '1800',
                'invoice_count': 1, 'summary_present': True, 'duplicate': False, 'invoice_month': '2026-09',
                'taxpayer_type': 'REGULAR', 'scope': 'GSTR-1 invoice-to-summary consistency on supplied structured records; domestic B2B at an explicitly stipulated 18% rate. Registration and rate applicability are assumed for this bounded task.'}
            variations = [
                ('valid', 'READY', 'One internally consistent invoice and matching summary.', {}, 'development'),
                ('missing_summary', 'REVIEW', 'Declared return summary is missing.', {'summary_present': False}, 'development'),
                ('tax_mismatch', 'BLOCKED', 'Stipulated 18% tax does not match invoice tax.', {'tax': '1700', 'summary_tax': '1700'}),
                ('summary_mismatch', 'BLOCKED', 'Summary differs materially from invoice total.', {'summary_tax': '1900'}),
                ('turnover_mismatch', 'BLOCKED', 'Summary taxable value differs materially.', {'summary_taxable': '20000'}),
                ('wrong_entity', 'BLOCKED', 'Return belongs to another GSTIN.', {'document_gstin': '29ABCDE0002F1Z5'}),
                ('wrong_period', 'BLOCKED', 'Return is for the wrong reporting month.', {'document_period': '2026-08'}),
                ('invoice_period', 'BLOCKED', 'Invoice date is outside the stipulated period.', {'invoice_month': '2026-08'}),
                ('duplicate', 'REVIEW', 'Duplicate invoice identifiers require checking before totals are accepted.', {'duplicate': True}),
                ('small_exact', 'READY', 'Smaller invoice with exactly matching totals.', {'taxable': '1000', 'tax': '180', 'summary_taxable': '1000', 'summary_tax': '180'}),
                ('large_exact', 'READY', 'Larger invoice with exactly matching totals.', {'taxable': '50000', 'tax': '9000', 'summary_taxable': '50000', 'summary_tax': '9000'}),
                ('unknown_applicability', 'REVIEW', 'Registration scope is unspecified.', {'taxpayer_type': 'UNKNOWN'}),
            ]
        elif domain == 'EPFO':
            base = {'establishment_code': '1234567', 'document_establishment_code': '1234567',
                'period': '2026-09', 'document_period': '2026-09', 'ecr_total': '2400', 'challan_amount': '2400',
                'paid_amount': '2400', 'payment_status': 'PAID', 'trrn': 'SYNTH123456',
                'payment_date': '2026-10-10', 'member_wage': '10000', 'declared_rate': '0.12',
                'legal_scope_verified': False, 'scope': 'EPFO ECR/challan/payment consistency plus conservative readiness. Membership, rates, ceilings, due dates and source authenticity have not been independently verified; matching money alone cannot establish READY.'}
            variations = [
                ('consistent_unverified', 'REVIEW', 'Equal amounts do not establish statutory correctness.', {}, 'development'),
                ('underpayment', 'BLOCKED', 'Payment is materially below challan.', {'paid_amount': '2300'}, 'development'),
                ('challan_mismatch', 'BLOCKED', 'Challan and ECR totals differ.', {'challan_amount': '2500'}),
                ('overpayment', 'BLOCKED', 'Payment materially exceeds the declared challan.', {'paid_amount': '2500'}),
                ('wrong_entity', 'BLOCKED', 'Independent record establishment conflicts with assessment entity.', {'document_establishment_code': '7654321'}),
                ('wrong_period', 'BLOCKED', 'Contribution period differs from assessment period.', {'document_period': '2026-08'}),
                ('missing_payment', 'REVIEW', 'Payment amount absent.', {'paid_amount': None}),
                ('missing_trrn', 'REVIEW', 'Payment linkage is absent.', {'trrn': None}),
                ('unknown_wage', 'REVIEW', 'Member wage unavailable; statutory eligibility unresolved.', {'member_wage': None}),
                ('ceiling_boundary', 'REVIEW', 'Wage 15000 alone does not settle membership or contribution basis.', {'member_wage': '15000'}),
                ('above_ceiling', 'REVIEW', 'Wage 15001 alone does not settle membership or contribution basis.', {'member_wage': '15001'}),
                ('old_period', 'REVIEW', 'Historical statutory scope is unverified.', {'period': '2013-09', 'document_period': '2013-09', 'payment_date': '2013-10-10'}),
            ]
        else:
            base = {'employer_code': 'EMP-SYNTH-001', 'payment_employer_code': 'EMP-SYNTH-001',
                'period': '2024-03', 'payment_period': '2024-03', 'wage': '10000', 'days': 25,
                'employee_share': '75', 'employer_share': '325', 'total': '400', 'challan': '400',
                'payment': '400', 'payment_date': '2024-04-10', 'evaluation_date': '2024-04-12',
                'register_present': True, 'duplicate': False, 'ip_number': 'IP-SYNTH-001',
                'scope': 'ESIC contribution arithmetic for an already-covered employee and establishment. Coverage is stipulated, not inferred from wage. Check identity, month, evidence and payment. Only the rate regime from July 2019 is verified in this task; older periods require review.'}
            variations = [
                ('valid', 'READY', '10000 x 0.75%=75; x3.25%=325; paid 400.', {}, 'development'),
                ('missing_register', 'REVIEW', 'Independent employee register missing.', {'register_present': False}, 'development'),
                ('employee_mismatch', 'BLOCKED', 'Reported employee contribution is arithmetically wrong.', {'employee_share': '85', 'total': '410', 'challan': '410', 'payment': '410'}),
                ('payment_mismatch', 'BLOCKED', 'Payment does not discharge declared challan.', {'payment': '390'}),
                ('wrong_entity', 'BLOCKED', 'Payment belongs to another employer.', {'payment_employer_code': 'EMP-SYNTH-002'}),
                ('wrong_period', 'BLOCKED', 'Payment covers another contribution month.', {'payment_period': '2024-02'}),
                ('unknown_wage', 'REVIEW', 'Missing wage prevents contribution validation.', {'wage': None}),
                ('old_period', 'REVIEW', 'Pre-July-2019 regime not verified in task.', {'period': '2019-06', 'payment_period': '2019-06', 'payment_date': '2019-07-10', 'evaluation_date': '2019-07-12'}),
                ('version_boundary', 'READY', 'July 2019 is the first supported rate month.', {'period': '2019-07', 'payment_period': '2019-07', 'payment_date': '2019-08-10', 'evaluation_date': '2019-08-12'}),
                ('duplicate', 'REVIEW', 'Repeated IP rows need reconciliation, not double charging.', {'duplicate': True}),
                ('exemption_boundary', 'READY', '4400/25=176: employee share exempt; employer share 143.', {'wage': '4400', 'employee_share': '0', 'employer_share': '143', 'total': '143', 'challan': '143', 'payment': '143'}),
                ('missing_employee', 'REVIEW', 'Missing employee identifier requires evidence resolution.', {'ip_number': ''}),
            ]
        for item in variations:
            variant, label, reason, changes, *split = item
            facts = {**base, **changes}
            add(domain, variant, label, reason, facts, split[0] if split else 'evaluation')
    target = HERE / 'dataset.jsonl'
    if target.exists():
        raise SystemExit('Dataset already frozen; do not overwrite. Use a new version for changes.')
    data = ''.join(json.dumps(c, sort_keys=True) + '\n' for c in cases)
    target.write_text(data, encoding='utf-8')
    (HERE / 'raw/dataset_freeze.json').write_text(json.dumps({'utc': datetime.now(timezone.utc).isoformat(),
        'sha256': sha256(target.read_bytes()).hexdigest(), 'cases': len(cases), 'seed': 20261031,
        'sampling': 'explicit fixed adversarial scenarios; not random population sample',
        'independent_human_validation': False, 'final_held_out_benchmark': False}, indent=2), encoding='utf-8')
    print(f'Frozen {len(cases)} cases; labels are provisional; no ACOS output used.')

if __name__ == '__main__':
    main()
