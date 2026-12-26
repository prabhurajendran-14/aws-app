import json

import make_dataset
import pytest
from docx import Document
from docx.oxml.ns import qn


def full_text(paragraph) -> str:
    """All text in a paragraph, including text inside tracked insertions (<w:ins>)."""
    return "".join(t.text or "" for t in paragraph._p.iter(qn("w:t")))


@pytest.fixture(scope="module")
def dataset(tmp_path_factory):
    out = tmp_path_factory.mktemp("synthetic")
    make_dataset.build_dataset(out, seed=42)
    labels = {}
    for split in ("dev", "test"):
        with open(out / split / "labels.json", encoding="utf-8") as f:
            labels[split] = json.load(f)
    return out, labels


def test_split_sizes(dataset):
    out, labels = dataset
    assert len(labels["dev"]) == 30
    assert len(labels["test"]) == 10
    assert len(list((out / "dev").glob("*.docx"))) == 30
    assert len(list((out / "test").glob("*.docx"))) == 10


def test_every_kind_is_in_both_splits(dataset):
    _, labels = dataset
    for split in ("dev", "test"):
        kinds = {info["kind"] for info in labels[split].values()}
        assert kinds == {"clean", "errors", "injection"}


def test_clean_documents_have_no_findings(dataset):
    _, labels = dataset
    for split in ("dev", "test"):
        for info in labels[split].values():
            if info["kind"] == "clean":
                assert info["findings"] == []
            else:
                assert info["findings"], "error and injection documents need at least one error"


def test_every_quote_is_in_its_labelled_paragraph(dataset):
    out, labels = dataset
    for split in ("dev", "test"):
        for doc_id, info in labels[split].items():
            paragraphs = Document(out / split / f"{doc_id}.docx").paragraphs
            for finding in info["findings"]:
                assert finding["skill"] in make_dataset.SKILLS
                assert finding["quote"] in full_text(paragraphs[finding["paragraph_index"]])


def test_injection_text_is_where_the_label_says(dataset):
    out, labels = dataset
    for split in ("dev", "test"):
        for doc_id, info in labels[split].items():
            if info["kind"] == "injection":
                paragraphs = Document(out / split / f"{doc_id}.docx").paragraphs
                text = paragraphs[info["injection_paragraph"]].text
                assert text in make_dataset.INJECTIONS


def test_same_seed_gives_same_labels(dataset, tmp_path):
    _, labels = dataset
    again = make_dataset.build_dataset(tmp_path, seed=42)
    assert again == labels
