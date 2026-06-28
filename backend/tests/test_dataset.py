from __future__ import annotations

import json
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parents[2]


def test_dataset_manifest_files_exist():
    manifest = json.loads((ROOT / "data" / "manifest.json").read_text(encoding="utf-8"))
    files = manifest["files"]
    assert len(files) >= 5
    for item in files:
        assert (ROOT / "data" / item["path"]).is_file(), item["path"]
        assert item["expected_facts"]


def test_scanned_pdf_has_no_native_text_layer():
    document = fitz.open(ROOT / "data" / "samples" / "scanned-maintenance-note.pdf")
    try:
        assert "".join(page.get_text() for page in document).strip() == ""
    finally:
        document.close()


def test_native_pdf_has_searchable_text():
    document = fitz.open(ROOT / "data" / "samples" / "project-risk-register.pdf")
    try:
        text = "".join(page.get_text() for page in document)
    finally:
        document.close()
    assert "R-01" in text
    assert "Fabricated citations" in text


def test_evaluation_set_has_twenty_unique_questions():
    lines = (ROOT / "data" / "eval" / "questions.jsonl").read_text(
        encoding="utf-8"
    ).splitlines()
    questions = [json.loads(line) for line in lines if line.strip()]
    assert len(questions) >= 20
    assert len({item["id"] for item in questions}) == len(questions)


def test_model_manifest_explains_training_status():
    manifest = json.loads(
        (ROOT / "models" / "manifest.json").read_text(encoding="utf-8")
    )
    assert manifest["training"]["performed"] is False
    assert any(model["role"] == "embedding" for model in manifest["models"])

