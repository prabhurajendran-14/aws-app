"""Shared test helpers. pytest loads conftest.py automatically."""
import pytest
from docx import Document
from docx.shared import Pt

from docqa.parser import parse_docx


@pytest.fixture
def new_doc():
    """A blank python-docx document already set to the house style (Calibri 11)."""
    document = Document()
    document.styles["Normal"].font.name = "Calibri"
    document.styles["Normal"].font.size = Pt(11)
    return document


@pytest.fixture
def parse(tmp_path):
    """Save a python-docx document to a temp file and parse it with our parser."""
    def _parse(document):
        path = tmp_path / "sample.docx"
        document.save(path)
        return parse_docx(path)
    return _parse
