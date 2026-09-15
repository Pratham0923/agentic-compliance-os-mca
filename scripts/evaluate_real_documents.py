"""Evaluate user-supplied real/realistic MCA PDFs and optional case ground truth."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from document_ai.real_evaluation import RealDatasetError, evaluate_real_dataset


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", help="Dataset directory; see docs/document_ai/real_document_evaluation.md")
    parser.add_argument("--json", dest="json_path", help="Optional report output path")
    args = parser.parse_args(argv)
    try:
        report = evaluate_real_dataset(args.dataset)
    except RealDatasetError as exc:
        print(json.dumps({"status": "DATASET_ERROR", "error": str(exc)}, indent=2))
        return 2
    rendered = json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False)
    print(rendered)
    if args.json_path:
        Path(args.json_path).write_text(rendered + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
