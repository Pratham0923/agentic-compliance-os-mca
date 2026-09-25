"""Generate a tiny non-confidential corpus and report measured Phase F metrics."""
from __future__ import annotations
import argparse, json, tempfile
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fitz

from document_ai.evaluation import BenchmarkCase, evaluate_cases
from document_ai.cache import ExtractionCache, extract_document_cached


def _pdf(path: Path, pages: list[str]) -> None:
    doc = fitz.open()
    for text in pages:
        page = doc.new_page(width=595, height=842)
        if text:
            page.insert_text((50, 70), text, fontsize=14)
    doc.save(path)
    doc.close()


def build_corpus(root: Path) -> list[BenchmarkCase]:
    specs = [
        ("aoc4", "AOC-4\nCIN: U12345DL2020PTC123456\nABC Private Limited", "AOC4", {"cin": "U12345DL2020PTC123456", "company_name": "ABC Private Limited"}),
        ("mgt7", "FORM MGT-7\nCIN: U12345DL2020PTC123456\nABC Private Limited", "MGT7", {"cin": "U12345DL2020PTC123456"}),
        ("mgt7a", "FORM MGT-7A\nABC Private Limited", "MGT7A", {}),
        # Two equally plausible role signals intentionally exercise conservative ambiguity handling.
        ("adt1", "FORM ADT-1\nAUDITOR CONSENT\nFRN: 123456W", "UNKNOWN", {"frn": "123456W"}),
        ("agm", "NOTICE OF ANNUAL GENERAL MEETING\nAGM DATE: 24 Sep 2026", "AGM_NOTICE", {"agm_date": "24 Sep 2026"}),
        ("moa", "MEMORANDUM OF ASSOCIATION\nABC Private Limited", "MOA", {}),
        ("aoa", "ARTICLES OF ASSOCIATION\nABC Private Limited", "AOA", {}),
        ("blank", "", "UNKNOWN", {}),
    ]
    cases = []
    for name, text, expected_type, fields in specs:
        path = root / f"{name}.pdf"
        _pdf(path, [text])
        cases.append(BenchmarkCase(name, str(path), expected_type, fields))
    return cases


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", dest="json_path")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="document-ai-eval-") as temp:
        report = evaluate_cases(build_corpus(Path(temp)))
        # Explicitly exercise the safe in-memory cache contract.
        first = build_corpus(Path(temp))[0]
        cache = ExtractionCache()
        a = extract_document_cached(first.path, cache=cache)
        b = extract_document_cached(first.path, cache=cache)
        report["cache_deterministic"] = a == b
        report["cache_entries"] = len(cache._items)
    rendered = json.dumps(report, indent=2, sort_keys=True)
    print(rendered)
    if args.json_path:
        Path(args.json_path).write_text(rendered + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
