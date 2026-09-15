import json

import fitz
import pytest

from document_ai.real_evaluation import RealDatasetError, evaluate_real_dataset


def _pdf(path, text):
    document = fitz.open()
    page = document.new_page()
    page.insert_text((50, 70), text)
    document.save(path)
    document.close()


def test_real_dataset_reports_extraction_provenance_and_honest_metrics(tmp_path):
    folder = tmp_path / "AOC4"
    folder.mkdir()
    _pdf(folder / "filing.pdf", "FORM AOC-4\nCIN: U12345DL2020PTC123456")
    (tmp_path / "manifest.json").write_text(json.dumps({
        "schema_version": 1,
        "documents": [{"id": "aoc", "path": "AOC4/filing.pdf", "module": "AOC4",
                       "expected_classification": "AOC4",
                       "expected_fields": {"cin": "U12345DL2020PTC123456"}}],
    }), encoding="utf-8")

    report = evaluate_real_dataset(tmp_path)

    row = report["documents"][0]
    assert row["classification"]["predicted_type"] == "AOC4"
    assert next(field for field in row["extracted_key_fields"] if field["field"] == "cin")["provenance"]["page_number"] == 1
    assert row["pipeline_outcome"] == "NOT_EVALUATED"
    assert report["metrics"]["classification_accuracy"] == 1.0
    assert report["metrics"]["field_exact_match"] == 1.0


def test_real_dataset_without_ground_truth_does_not_fabricate_metrics(tmp_path):
    folder = tmp_path / "MOA"
    folder.mkdir()
    _pdf(folder / "memorandum.pdf", "MEMORANDUM OF ASSOCIATION")

    report = evaluate_real_dataset(tmp_path)

    assert report["documents"][0]["module"] == "MOA"
    assert report["benchmark_status"] == "PENDING_GROUND_TRUTH"
    assert report["metrics"]["classification_accuracy"] is None
    assert report["metrics"]["field_exact_match"] is None


def test_real_dataset_rejects_malformed_or_escaping_manifest(tmp_path):
    (tmp_path / "manifest.json").write_text('{"documents": "wrong"}', encoding="utf-8")
    with pytest.raises(RealDatasetError, match="documents"):
        evaluate_real_dataset(tmp_path)

    (tmp_path / "manifest.json").write_text(json.dumps({
        "documents": [{"path": "../secret.pdf", "module": "AOC4"}]
    }), encoding="utf-8")
    with pytest.raises(RealDatasetError, match="escapes"):
        evaluate_real_dataset(tmp_path)
