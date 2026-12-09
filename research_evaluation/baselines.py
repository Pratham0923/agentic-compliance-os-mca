"""Research-only adapters. Production source and readiness policies are unchanged."""
from copy import deepcopy
from dataclasses import asdict, is_dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from enum import Enum
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
HERE = ROOT / 'research_evaluation'
LABELS = {'READY_FOR_FILING': 'READY', 'NOT_READY_FOR_FILING': 'BLOCKED',
          'REVIEW_REQUIRED': 'REVIEW', 'NOT_REQUIRED': 'REVIEW'}

def plain(value):
    if is_dataclass(value):
        return plain(asdict(value))
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [plain(v) for v in value]
    if isinstance(value, (Decimal, date, Path)):
        return str(value)
    return value

def decimal(value):
    return Decimal(str(value)) if value is not None else None

def b3(case):
    """Small independently written decision-stage rules reference.

    Inputs are investigator-constructed facts, not OCR outputs or expert-approved
    legal facts. It implements the bounded task contract, not complete statutes.
    Never use this reference to generate or revise the frozen labels.
    """
    f, domain = case['facts'], case['domain']
    fail, review = [], []
    if domain == 'MCA':
        for a, b in [('entity', 'document_entity'), ('cin', 'document_cin'), ('period', 'document_period')]:
            if f[a] != f[b]:
                fail.append(a + ' mismatch')
        if date.fromisoformat(f['evaluation_date']) > date.fromisoformat(f['agm']) + timedelta(days=30):
            fail.append('ordinary 30-day deadline exceeded')
        if not f['documents_complete'] or not f['authority_known'] or f['conflict']:
            review.append('evidence or authority unresolved')
    elif domain == 'GST':
        if f['gstin'] != f['document_gstin'] or f['period'] != f['document_period'] or f['period'] != f['invoice_month']:
            fail.append('entity or period mismatch')
        if abs(decimal(f['taxable']) * Decimal('.18') - decimal(f['tax'])) > Decimal('1'):
            fail.append('stipulated tax arithmetic mismatch')
        if not f['summary_present']:
            review.append('missing summary')
        elif any(abs(decimal(f[a]) - decimal(f[b])) > 1 for a, b in [('taxable', 'summary_taxable'), ('tax', 'summary_tax')]):
            fail.append('summary mismatch')
        if f['duplicate'] or f['taxpayer_type'] == 'UNKNOWN':
            review.append('duplicate or unresolved scope')
    elif domain == 'EPFO':
        if f['establishment_code'] != f['document_establishment_code'] or f['period'] != f['document_period']:
            fail.append('entity or period mismatch')
        for a, b in [('ecr_total', 'challan_amount'), ('challan_amount', 'paid_amount')]:
            if f[a] is None or f[b] is None:
                review.append('missing financial amount')
            elif abs(decimal(f[a]) - decimal(f[b])) > Decimal('.01'):
                fail.append('financial reconciliation mismatch')
        if not f['trrn'] or not f['legal_scope_verified']:
            review.append('linkage or legal scope unverified')
    else:
        if f['employer_code'] != f['payment_employer_code'] or f['period'] != f['payment_period']:
            fail.append('entity or period mismatch')
        if f['wage'] is None or not f['ip_number'] or not f['register_present'] or f['duplicate']:
            review.append('missing or duplicate employee evidence')
        if f['period'] < '2019-07':
            review.append('historical rate regime unverified')
        elif f['wage'] is not None:
            wage = decimal(f['wage'])
            employee = Decimal('0') if wage / f['days'] <= 176 else (wage * Decimal('.0075')).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
            employer = (wage * Decimal('.0325')).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
            if employee != decimal(f['employee_share']) or employer != decimal(f['employer_share']):
                fail.append('contribution mismatch')
        if any(decimal(f[a]) != decimal(f[b]) for a, b in [('total', 'challan'), ('challan', 'payment')]):
            fail.append('payment reconciliation mismatch')
    return {'label': 'BLOCKED' if fail else 'REVIEW' if review else 'READY', 'reasons': fail + review,
            'citations': [], 'scope': 'BOUNDED_STRUCTURED_REFERENCE'}

def _pdf(path, text):
    from reportlab.pdfgen.canvas import Canvas
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        return
    canvas = Canvas(str(path), invariant=1, pagesize=(612, 792))
    obj = canvas.beginText(35, 750)
    obj.setFont('Helvetica', 10)
    for line in text.splitlines():
        obj.textLine(line)
    canvas.drawText(obj)
    canvas.save()

def document_texts(case):
    """Fixed source transcript for MCA PDFs. All other domains use structured facts."""
    if case['domain'] != 'MCA':
        return []
    f = case['facts']
    end = date.fromisoformat(f['document_period'].split('/')[1]).strftime('%d %B %Y')
    common = f"Company Name: {f['document_entity']}\nCIN: {f['document_cin']}\nFor the financial year ended {end}\n"
    texts = [
        ('FINANCIAL_STATEMENTS', common + 'Balance Sheet\nStatement of Profit and Loss\nNotes to Accounts\nSigned by: Synthetic Director\nDesignation: Chairperson\nNo subsidiaries, associates or joint ventures.\n'),
        ('BOARD_REPORT', f"Board's Report\nCompany Name: {f['entity']}\nFor the financial year ended 31 March 2026\nSigned by: Synthetic Director\nDesignation: Chairperson\nNo subsidiaries, associates or joint ventures.\n"),
        ('AUDITORS_REPORT', f"Independent Auditor's Report\nCompany Name: {f['entity']}\nFor the financial year ended 31 March 2026\nIn our opinion the financial statements give a true and fair view.\nFor Synthetic Audit LLP\nFirm Registration Number: 000001N\nSigned by: Synthetic Partner\nMembership Number: 000001\n"),
    ]
    if not f['documents_complete']:
        texts = [t for t in texts if t[0] != 'BOARD_REPORT']
    if f['duplicate']:
        texts.append(texts[0])
    if f['conflict']:
        texts.append(('FINANCIAL_STATEMENTS', texts[0][1].replace(f['document_entity'], 'Contradictory Synthetic Company')))
    return [{'source_document': f'{role}_{i}.pdf', 'page': 1, 'text': text, 'role': role}
            for i, (role, text) in enumerate(texts)]

def request_for(case):
    from core.orchestration_models import OrchestrationRequest
    from core.models import DocumentRecord
    f, domain = case['facts'], case['domain']
    if domain == 'MCA':
        from domains.mca.compliance.aoc4.schema import (AOC4Context, CompanyDetails, FinancialYear, FilingDetails,
            AGMDetails, Signatory, AuditorDetails, ReportingDetails)
        documents = []
        for item in document_texts(case):
            p = HERE / 'synthetic_documents' / case['case_id'] / item['source_document']
            _pdf(p, item['text'])
            documents.append(DocumentRecord(p.stem, item['role'], file_name=p.name, file_path=str(p), uploaded=True))
        context = AOC4Context(
            company=CompanyDetails(cin=f['cin'], company_name=f['entity'], company_type='PRIVATE',
                financial_year=FinancialYear(*f['period'].split('/')), number_of_directors=2,
                managing_director_appointed=False, chief_executive_officer_appointed=False,
                chief_financial_officer_appointed=False, company_secretary_appointed=False),
            filing=FilingDetails('ADOPTED'), agm=AGMDetails(True, f['agm'], '2026-09-30'),
            financial_statement_signatories=[Signatory('Synthetic Director', 'CHAIRPERSON',
                authorized_by_board_as_chairperson=True if f['authority_known'] else None)],
            board_report_signatories=[Signatory('Synthetic Director', 'CHAIRPERSON', authorized_by_board_as_chairperson=True)],
            auditor=AuditorDetails('FIRM', 'Synthetic Audit LLP', firm_registration_number='000001N'),
            reporting=ReportingDetails(auditor_has_qualification=False, cash_flow_statement_required=False,
                statement_of_changes_in_equity_required=False), documents=documents, evaluation_date=f['evaluation_date'])
        module = 'AOC4'
    elif domain == 'GST':
        from domains.gst.context import GSTPeriod, GSTRegistrationProfile, GSTTaxpayerType, GSTRegistrationStatus
        from domains.gst.compliance.gstr1.schema import GSTR1Context, GSTR1Facts, GSTR1InvoiceItem, GSTR1SummaryTotals
        def period(s):
            y, m = map(int, s.split('-'))
            return GSTPeriod(f'{m:02}{y}', f'{y}-{str(y+1)[-2:]}', month=m, year=y)
        profile = GSTRegistrationProfile(f['gstin'], f['entity'], state_code='29',
            registration_status=GSTRegistrationStatus.ACTIVE,
            taxpayer_type=GSTTaxpayerType.OTHER if f['taxpayer_type'] == 'UNKNOWN' else GSTTaxpayerType.REGULAR)
        item = GSTR1InvoiceItem('SYNTH-INVOICE-1', invoice_date=date.fromisoformat(f['invoice_month'] + '-10'),
            recipient_gstin='27ABCDE0002F1Z5', pos_state_code='27', rate=Decimal('18'),
            taxable_value=decimal(f['taxable']), igst_amount=decimal(f['tax']),
            total_invoice_value=decimal(f['taxable']) + decimal(f['tax']))
        summary = GSTR1SummaryTotals(total_taxable_value=decimal(f['summary_taxable']), total_igst=decimal(f['summary_tax']),
            total_tax_liability=decimal(f['summary_tax']), total_invoice_count=1) if f['summary_present'] else None
        context = GSTR1Context(profile, period(f['period']), GSTR1Facts(gstin=f['document_gstin'],
            tax_period=period(f['document_period']), filing_status='FILED', arn='SYNTH-ARN',
            invoices=[item, deepcopy(item)] if f['duplicate'] else [item], declared_summary=summary))
        module = 'GSTR1'
    elif domain == 'EPFO':
        from domains.epfo.context import EPFOAssessmentContext
        context = EPFOAssessmentContext(context={'establishment_code': f['establishment_code'], 'assessment_period': f['period']},
            evidence={'contribution': {'period': f['document_period'], 'establishment_code': f['document_establishment_code'],
                'ecr_total': f['ecr_total'], 'challan_amount': f['challan_amount'], 'paid_amount': f['paid_amount'],
                'trrn': f['trrn'], 'payment_date': f['payment_date'], 'payment_status': f['payment_status']}})
        module = 'EPFO_CONTRIBUTION'
    else:
        from domains.esic.compliance.contribution.schema import ContributionContext, ESICEmployee, ESICEmployeeRegisterRecord
        emp = ESICEmployee(f['ip_number'], 'Synthetic Employee', decimal(f['wage']), f['days'],
            decimal(f['employee_share']), decimal(f['employer_share']), decimal(f['total']), f['employer_code'], f['period'])
        reg = ESICEmployeeRegisterRecord(f['ip_number'], 'Synthetic Employee', decimal(f['wage']), f['days'], f['employer_code'], f['period'])
        context = ContributionContext(employer_code=f['employer_code'], contribution_month=f['period'],
            employees=[emp, deepcopy(emp)] if f['duplicate'] else [emp], employee_register=[reg] if f['register_present'] else [],
            employee_register_employer_code=f['employer_code'], challan_employer_code=f['employer_code'],
            payment_employer_code=f['payment_employer_code'], challan_contribution_month=f['period'],
            payment_contribution_month=f['payment_period'], challan_number='SYNTH-CHALLAN', challan_amount=decimal(f['challan']),
            payment_reference='SYNTH-PAYMENT', payment_amount=decimal(f['payment']), payment_date=date.fromisoformat(f['payment_date']),
            payment_challan_number='SYNTH-CHALLAN', payment_status='PAID',
            declared_employee_contribution_total=decimal(f['employee_share']), declared_employer_contribution_total=decimal(f['employer_share']),
            declared_total_contribution=decimal(f['total']), evaluation_date=date.fromisoformat(f['evaluation_date']))
        module = 'CONTRIBUTION'
    return OrchestrationRequest(domain=domain, requested_compliances=[module], module_contexts={module: context})

def b4(request):
    from services.agentic_workflow_service import AgenticWorkflowService
    from services.orchestration_service import OrchestrationService
    from services.platform_registry import build_platform_registry
    workflow = AgenticWorkflowService(OrchestrationService(build_platform_registry(enable_epfo=True))).assess(deepcopy(request))
    return {'label': LABELS[workflow.critic_result.effective_readiness], 'workflow': plain(workflow),
            'citations': [], 'scope': 'NORMAL_SELECTED_MODULE_WORKFLOW'}, workflow

def llm_input(case, *, rag=False):
    payload = {'domain': case['domain'], 'task': case['facts']['scope'], 'facts': case['facts'],
               'documents': document_texts(case)}
    if rag:
        from legal_rag.service import get_default_legal_rag_service
        from legal_rag.models import RetrievalQuery
        retrieval = get_default_legal_rag_service().search(RetrievalQuery(
            case['facts']['scope'], domain=case['domain'], top_k=3))
        payload['legal_retrieval'] = plain(retrieval)
    return payload
