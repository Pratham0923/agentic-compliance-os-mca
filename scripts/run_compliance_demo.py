"""Manual synthetic pipeline harness. Run from any directory with --all.

Reuses repository fixtures; generated PDFs live only in a temporary directory.
ADT-1 clearances are synthetic case-scoped inputs, not real legal approval.
"""

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

# Direct script execution must work without pytest's import-path setup.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.models import ComplianceResult, DocumentRecord
from domains.mca.compliance.mgt7.schema import AnnualReturnForm
from domains.mca.workflows import aoc4_pipeline, mgt7_pipeline, adt1_pipeline
from tests.aoc4_fixtures import valid_context
from tests.mgt7_fixtures import ready_context
from tests.adt1_pipeline_fixtures import ready_case, write_pdf, TEXTS


@dataclass
class DemoResult:
    case_name: str
    result: ComplianceResult
    applicability: str
    due_date: object = None
    filing_action: str | None = None


def annual_return_context(directory, form):
    context = ready_context(form)
    # Independently authored text matching the existing synthetic declarations.
    # Replace cached fixture evidence so intake and extraction read an actual PDF.
    small = form == AnnualReturnForm.MGT7A
    path = directory / 'annual_return.pdf'
    write_pdf(path, ('Form MGT-7A\n' if small else 'Form MGT-7\n')
              + ('CIN: U62000MH2018PTC123456\n' if small
                 else 'CIN: U62000MH2018PLC123456\n')
              + 'Company name: Synthetic Annual Return Example Limited\n'
              + 'Financial year: 2025-2026\nAGM date: 2026-08-31\n'
              + 'Member: Synthetic Member One | shares: 10000\n'
              + 'Director: Synthetic Director | DIN: 00123456\n'
              + 'Board Meeting: 2025-06-10 | Synthetic Director present\n')
    context.documents = [DocumentRecord(
        'draft', 'MGT7A_DRAFT' if small else 'MGT7_DRAFT',
        file_name=path.name, file_path=str(path), uploaded=True)]
    return context


def run_scenarios(directory, modules=('aoc4', 'mgt7', 'adt1')):
    """Return actual pipeline results, without asserting or replacing readiness."""
    directory = Path(directory)
    outputs = []
    if 'aoa' in modules:
        from domains.mca.workflows.aoa_pipeline import run_aoa_pipeline
        from tests.aoa_fixtures import entrenchment, inconsistent_model, ordinary_private, ready_ordinary
        for name, context in (
            ('AOA valid ordinary private', ready_ordinary(ordinary_private)),
            ('AOA invalid Schedule I table', ready_ordinary(inconsistent_model)),
            ('AOA entrenchment review', ready_ordinary(entrenchment)),
        ):
            result = run_aoa_pipeline(context)
            app = next(f for f in result.findings if f.rule_id == 'AOA-APP-001')
            outputs.append(DemoResult(name, result, app.status))
    if 'moa' in modules:
        from domains.mca.workflows.moa_pipeline import run_moa_pipeline
        from tests.moa_fixtures import valid_private
        context = valid_private()
        result = run_moa_pipeline(context)
        outputs.append(DemoResult('MOA valid private structural fixture', result,
                                  result.metadata['applicability'].decision.value))
    if 'aoc4' in modules:
        for invalid in (False, True):
            context = valid_context()
            if invalid:
                context.documents = context.documents[1:]
            result = aoc4_pipeline.run_aoc4_pipeline(context)
            app = next(f for f in result.findings if f.rule_id == 'AOC4-APP-GROUP-001')
            due = next((f.evidence['due_date'] for f in result.findings
                        if 'due_date' in f.evidence), None)
            outputs.append(DemoResult(
                'invalid AOC-4 - missing financial statements' if invalid else 'valid AOC-4',
                result, f'Group reporting: {app.status}; '
                f'CFS required: {app.evidence.get("derived_cfs_required")}; '
                f'AOC-1 required: {app.evidence.get("derived_aoc1_required")}. '
                'Standalone form applicability is not separately exposed by this pipeline.', due))
    if 'mgt7' in modules:
        for name, form, invalid in (
            ('valid MGT-7', AnnualReturnForm.MGT7, False),
            ('valid MGT-7A', AnnualReturnForm.MGT7A, False),
            ('invalid annual return - missing draft', AnnualReturnForm.MGT7, True),
        ):
            case_dir = directory / name.split(' - ')[0].replace(' ', '_')
            case_dir.mkdir(parents=True, exist_ok=True)
            context = annual_return_context(case_dir, form)
            if invalid:
                context.documents = []
            result = mgt7_pipeline.run_mgt7_pipeline(context)
            outputs.append(DemoResult(name, result,
                f'{context.applicability.scope.value}; expected form: {context.applicability.expected_form.value}',
                context.deadline.effective_due_date or context.deadline.statutory_due_date))
    if 'adt1' in modules:
        for kind in ('valid', 'invalid', 'review'):
            case_dir = directory / f'adt1_{kind}'
            case_dir.mkdir(parents=True, exist_ok=True)
            replacements = {'AUDITOR_CONSENT': TEXTS['AUDITOR_CONSENT'].replace(
                'Written consent: yes', 'Written consent: no')} if kind == 'invalid' else None
            context, branch, time, review = ready_case(case_dir, replacements)
            if kind == 'review':
                review = None
            result = adt1_pipeline.run_adt1_pipeline(context, branch, time, review)
            names = {'valid': 'valid ADT-1 ordinary appointment (synthetic reviews)',
                     'invalid': 'invalid ADT-1 - written consent denied',
                     'review': 'ADT-1 review - case legal review absent'}
            outputs.append(DemoResult(names[kind], result,
                str(result.metadata['applicability'].status.value),
                result.metadata['deadline'].effective_due_date,
                result.metadata['filing_action']))
    if 'agm' in modules:
        from domains.mca.workflows.agm_pipeline import run_agm_pipeline
        from tests.agm_pipeline_fixtures import ready_case as agm_case, replace_text, synthetic_review
        from domains.mca.compliance.agm.schema import DocumentType as AGMDocumentType
        for kind in ('valid', 'invalid', 'review'):
            context, review = agm_case(directory / ('agm_' + kind), special=True)
            if kind == 'invalid':
                replace_text(context, AGMDocumentType.AGM_NOTICE,
                             'Explanatory statement attached: yes', 'Explanatory statement attached: no')
                review = synthetic_review(context)
            if kind == 'review':
                review = None
            result = run_agm_pipeline(context, review)
            outputs.append(DemoResult('AGM ' + kind + ' (synthetic statutory-subset review)', result,
                                      result.metadata['applicability'].status.value,
                                      result.metadata['deadline'].effective_due_date,
                                      result.metadata['agm_action']))
    return outputs


def format_summary(demo):
    result = demo.result
    lines = [f'{result.compliance} | {demo.case_name}',
             f'  Applicability: {demo.applicability}']
    if demo.filing_action is not None:
        lines.append(f'  Filing action: {demo.filing_action}')
    lines.extend([f'  Due date: {demo.due_date or "Not resolved / not applicable"}',
                  f'  Final readiness: {result.readiness}',
                  f'  PASS: {result.rules_passed} | FAIL: {result.rules_failed} | REVIEW: {result.rules_review}',
                  f'  Mandatory completeness: {result.metadata.get("mandatory_rules_complete")}',
                  f'  NOT_APPLICABLE: {result.rules_not_applicable}'])
    for status in ('FAIL', 'REVIEW'):
        findings = [f for f in result.findings if f.status == status]
        lines.append(f'  {status} findings:')
        lines.extend([f'    {f.rule_id}: {f.message}' for f in findings] or ['    None'])
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--all', action='store_true', help='Run all compliance module scenarios')
    for module in ('aoc4', 'mgt7', 'adt1', 'agm', 'moa', 'aoa'):
        parser.add_argument(f'--{module}', action='store_true')
    args = parser.parse_args(argv)
    selected = [m for m in ('aoc4', 'mgt7', 'adt1', 'agm', 'moa', 'aoa') if getattr(args, m)]
    modules = ('aoc4', 'mgt7', 'adt1', 'agm', 'moa', 'aoa') if args.all else selected or ('aoc4', 'mgt7', 'adt1')
    print('Synthetic compliance demo | fixed fixture evaluation dates')
    print('ADT-1 READY uses synthetic case-scoped reviews, not live legal clearance.\n')
    with TemporaryDirectory(prefix='compliance_demo_') as directory:
        for demo in run_scenarios(directory, modules):
            print(format_summary(demo))
            print()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
