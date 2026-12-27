import hashlib
import json
from pathlib import Path

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from word_xml import block_control, built_in_control, control, docx_with, paragraph, run

from docqa.parser import parse_docx

SAMPLES = sorted(Path("data/synthetic").glob("*/*.docx"))
# Taken before the parser kept tabs and line breaks. The samples have none, so it must not change.
SAMPLE_TEXT_SHA256 = "e48ff10545051099631a5cf3475c4d3e1e6ae59d90ed1fa2807e87b6fcde9d19"


def add_tracked(paragraph, tag: str, text: str) -> None:
    """Add a <w:ins> or <w:del> holding one run, as Word does for tracked changes."""
    wrapper = OxmlElement(tag)
    wrapper.set(qn("w:id"), "1")
    wrapper.set(qn("w:author"), "Tester")
    run = OxmlElement("w:r")
    text_element = OxmlElement("w:delText" if tag == "w:del" else "w:t")
    text_element.text = text
    run.append(text_element)
    wrapper.append(run)
    paragraph._p.append(wrapper)


def test_paragraph_indexes_follow_document_order(new_doc, parse):
    new_doc.add_heading("Title text", level=0)
    new_doc.add_heading("1. First", level=1)
    new_doc.add_paragraph("Body text.")
    doc = parse(new_doc)
    assert [p.index for p in doc.paragraphs] == [0, 1, 2]
    assert [p.heading_level for p in doc.paragraphs] == [0, 1, None]
    assert doc.paragraphs[2].is_body


def test_fonts_are_resolved_from_the_style(new_doc, parse):
    new_doc.add_paragraph("Inherits the Normal style.")
    doc = parse(new_doc)
    run = doc.paragraphs[0].runs[0]
    assert (run.font_name, run.font_size) == ("Calibri", 11.0)


def test_tracked_insertion_is_in_text_and_flagged(new_doc, parse):
    paragraph = new_doc.add_paragraph("Pay within 30 days")
    add_tracked(paragraph, "w:ins", " of invoice")
    doc = parse(new_doc)
    p = doc.paragraphs[0]
    assert p.text == "Pay within 30 days of invoice"
    assert p.inserted_text == [" of invoice"]
    assert [run.inserted for run in p.runs] == [False, True]


def test_tracked_deletion_is_not_in_text(new_doc, parse):
    paragraph = new_doc.add_paragraph("Pay within 30 days")
    add_tracked(paragraph, "w:del", " promptly")
    p = parse(new_doc).paragraphs[0]
    assert p.text == "Pay within 30 days"
    assert p.deleted_text == [" promptly"]


def test_comments_are_attached_to_their_paragraph(new_doc, parse):
    new_doc.add_paragraph("No comment here.")
    run = new_doc.add_paragraph("Check me.").runs[0]
    new_doc.add_comment(run, text="Is this right?", author="Tester")
    doc = parse(new_doc)
    assert doc.paragraphs[0].comments == []
    assert doc.paragraphs[1].comments == ["Is this right?"]


def test_metadata_counts(new_doc, parse):
    new_doc.add_paragraph("One two three.")
    new_doc.add_table(rows=1, cols=2)
    doc = parse(new_doc)
    assert doc.meta.paragraph_count == 1
    assert doc.meta.table_count == 1
    assert doc.meta.word_count == 3


def test_form_fields_around_paragraphs_are_counted_and_not_read(tmp_path):
    path = tmp_path / "form.docx"
    path.write_bytes(docx_with(block_control("Hidden name", "Hidden address"), paragraph(run("Fee")),
                               block_control("Hidden date")))
    doc = parse_docx(path)
    assert [p.text for p in doc.paragraphs] == ["Fee"]
    assert doc.meta.form_field_count == 2


def test_table_of_contents_is_recognised_by_its_mark_and_is_not_a_form_field(tmp_path):
    path = tmp_path / "contents.docx"
    path.write_bytes(docx_with(built_in_control("Table of Contents", "1. Fees"), block_control("Hidden")))
    meta = parse_docx(path).meta
    assert (meta.has_table_of_contents, meta.form_field_count) == (True, 1)


def test_form_field_that_only_says_table_of_contents_is_a_form_field(tmp_path):
    path = tmp_path / "contents.docx"
    path.write_bytes(docx_with(block_control("Table of Contents"), built_in_control("Cover Pages", "Contents")))
    meta = parse_docx(path).meta
    assert (meta.has_table_of_contents, meta.form_field_count) == (False, 2)


def test_form_field_with_another_inside_is_counted_once(tmp_path):
    outer = block_control("Hidden")
    outer[0].append(block_control("Hidden too"))
    path = tmp_path / "form.docx"
    path.write_bytes(docx_with(outer))
    assert parse_docx(path).meta.form_field_count == 1


def test_form_field_inside_a_paragraph_is_read_and_not_counted(tmp_path):
    path = tmp_path / "form.docx"
    path.write_bytes(docx_with(paragraph(run("Name: "), control(run("Sam")))))
    doc = parse_docx(path)
    assert doc.paragraphs[0].text == "Name: Sam"
    assert doc.meta.form_field_count == 0


def test_text_of_all_40_samples_is_unchanged():
    text = {f"{path.parent.name}/{path.name}": [p.text for p in parse_docx(path).paragraphs]
            for path in SAMPLES}
    assert len(text) == 40
    digest = hashlib.sha256(json.dumps(text, sort_keys=True).encode()).hexdigest()
    assert digest == SAMPLE_TEXT_SHA256


def test_tabs_and_line_breaks_are_kept(new_doc, parse):
    new_doc.add_paragraph("Pay the fee\twithin\n30 days.")  # python-docx writes w:tab and w:br
    assert parse(new_doc).paragraphs[0].text == "Pay the fee\twithin\n30 days."


def test_non_breaking_hyphen_is_kept(new_doc, parse):
    paragraph = new_doc.add_paragraph("long")
    paragraph.runs[0]._r.append(OxmlElement("w:noBreakHyphen"))
    paragraph.add_run("term")
    assert parse(new_doc).paragraphs[0].text == "long-term"


def test_tab_stop_settings_are_not_text(new_doc, parse):
    paragraph = new_doc.add_paragraph("Fee")
    paragraph.paragraph_format.tab_stops.add_tab_stop(Pt(72))  # also stored as w:tab
    assert parse(new_doc).paragraphs[0].text == "Fee"


def test_tab_in_tracked_insertion_is_kept(new_doc, parse):
    paragraph = new_doc.add_paragraph("Pay within 30 days ")
    add_tracked(paragraph, "w:ins", "of")
    inserted_run = paragraph._p.find(qn("w:ins")).find(qn("w:r"))
    inserted_run.add_tab()
    inserted_run.add_t("invoice")
    p = parse(new_doc).paragraphs[0]
    assert p.inserted_text == ["of\tinvoice"]
    assert p.text == "Pay within 30 days of\tinvoice"


def test_text_is_the_runs_joined(new_doc, parse):
    paragraph = new_doc.add_paragraph("Pay\t")
    paragraph.add_run("the fee").bold = True
    add_tracked(paragraph, "w:del", " promptly")
    add_tracked(paragraph, "w:ins", " in full")
    p = parse(new_doc).paragraphs[0]
    assert p.text == "Pay\tthe fee in full"
    assert p.text == "".join(run.text for run in p.runs)
