"""An opened Word file must leave memory as soon as it is not needed."""
import base64
import gc
import io

import pytest
from docx import Document
from docx.opc.package import OpcPackage
from review_setup import Checked
from word_xml import docx_with, paragraph, run

from docqa.parser import parse_docx
from docqa.review.places import read_blocks

PIXEL = base64.b64decode(  # the smallest PNG picture
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")


@pytest.fixture
def checked(tmp_path):
    made = Checked(tmp_path, docx_with(paragraph(run("See Section 4"))), ai=None)
    made.decide("accept", *made.ids(action="accept"))
    yield made
    made.conn.close()


def open_files():
    return sum(isinstance(thing, OpcPackage) for thing in gc.get_objects())


@pytest.mark.parametrize("use", [
    lambda checked: parse_docx(checked.path),
    lambda checked: read_blocks(checked.data),
    lambda checked: checked.review(),
    lambda checked: checked.service.corrected(checked.run_id),
], ids=["check", "read the text", "review", "corrected"])
def test_word_file_is_freed_without_waiting_for_the_garbage_collector(checked, use):
    gc.collect()
    gc.disable()
    try:
        before = open_files()
        kept = use(checked)
        assert open_files() == before
        assert kept
    finally:
        gc.enable()


def test_word_file_with_a_picture_is_freed():
    document, data = Document(), io.BytesIO()
    document.add_paragraph("See Section 4")
    document.add_picture(io.BytesIO(PIXEL))
    document.save(data)
    del document
    gc.collect()
    gc.disable()
    try:
        before = open_files()
        assert len(read_blocks(data.getvalue())) == 2
        assert open_files() == before
    finally:
        gc.enable()
