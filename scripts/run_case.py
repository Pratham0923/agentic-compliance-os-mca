"""Assess a folder of PDFs through an existing compliance pipeline."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from domains.mca.workflows.case_assessment import assess_case, format_assessment
from domains.mca.workflows.case_input import CaseInputError


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compliance', required=True, choices=('aoc4', 'mgt7', 'adt1', 'agm', 'moa', 'aoa'))
    parser.add_argument('--case', required=True, type=Path)
    parser.add_argument('--form', choices=('mgt7', 'mgt7a'))
    parser.add_argument('--verbose', action='store_true')
    parser.add_argument('--json-output', type=Path)
    args = parser.parse_args(argv)
    try:
        if args.json_output:
            output = args.json_output.resolve()
            if output == (args.case / 'context.json').resolve() or output.is_relative_to((args.case / 'documents').resolve()):
                raise CaseInputError('--json-output must not overwrite context.json or document inputs')
        report = assess_case(args.case, args.compliance, args.form)
        if args.json_output:
            args.json_output.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
        # Redirected Windows consoles may use CP1252; PDF text can contain
        # ligatures or non-Latin names. Preserve originals in UTF-8 JSON and
        # escape only characters the output stream cannot represent.
        encoding = sys.stdout.encoding or 'utf-8'
        rendered = format_assessment(report, args.verbose)
        print(rendered.encode(encoding, errors='backslashreplace').decode(encoding))
    except (CaseInputError, OSError) as exc:
        print(f'Case error: {exc}', file=sys.stderr)
        return 2
    return 0  # Successful assessment, including NOT_READY and REVIEW outcomes.


if __name__ == '__main__':
    raise SystemExit(main())
