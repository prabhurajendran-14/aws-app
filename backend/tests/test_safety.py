"""A fix is tried on a copy of its paragraph before it is offered."""
import io
import time
from pathlib import Path

import pytest
from docx import Document
from docx.oxml.ns import qn
from lxml import etree
from word_xml import docx_with, field, in_font, inserted, link, paragraph, real, run, show, text_box

from docqa.models import SpaceFinding
from docqa.parser import parse_docx
from docqa.review import safety
from docqa.review.models import FontFix, SavedFinding, TextEdit
from docqa.review.safety import check_edits, check_fix, check_font, edited_text, moved
from docqa.review.word_text import apply_edits, apply_font, characters
from docqa.skills.rules import run_checklist

DEV = sorted(Path("data/synthetic/dev").glob("*.docx"))


def saved(text, quote, start, end, replacement, context=None):
    return SavedFinding(id=1, route="reported", skill="spacing", paragraph_index=0, quote=real(quote),
                        issue="x", suggested_fix="y", severity="low", confidence=1.0,
                        context=real(context or text), start_position=start, end_position=end,
                        replacement=real(replacement))


def from_check(finding: SpaceFinding, context):
    return SavedFinding(id=1, route="reported", context=context, **finding.model_dump())


def edit(start, end, replacement, spaces_only=True):
    return TextEdit(finding_id=1, paragraph_index=0, start=start, end=end, replacement=replacement,
                    spaces_only=spaces_only)


@pytest.mark.parametrize("parts, quote, start, end, replacement", [
    ([run("Section ", bold=True), run(" 4")], "Section  4", 7, 9, "°"),
    ([run("see "), link(run("the site ")), run(" now")], "site  now", 12, 14, " "),
    ([run("pay "), inserted(run(" now"))], "pay  now", 3, 5, " "),
    ([run("ends.", bold=True), run(" The")], "ends. The", 5, 6, "  "),
], ids=["bold", "link", "insertion", "sentence"])
def test_good_fix_is_offered(parts, quote, start, end, replacement):
    p = paragraph(*parts)
    before = show(p)
    text = "".join(c.value for c in characters(p))
    assert check_fix(p, saved(text, quote, start, end, replacement)) is None
    assert show(p) == before  # tried on a copy


def test_every_fix_in_the_samples_is_offered():
    count = 0
    for path in DEV:
        doc = parse_docx(path)
        paragraphs = Document(path).paragraphs
        for finding in run_checklist(doc, "us"):
            index = finding.paragraph_index
            assert check_fix(paragraphs[index]._p, from_check(finding, doc.paragraphs[index].text)) is None
            count += 1
    assert count > 100


@pytest.mark.parametrize("start, end, replacement", [
    (11, 12, "x"), (11, 12, ""), (10, 12, " "), (9, 9, " "),
], ids=["a letter", "nothing", "over a letter", "no space to replace"])
def test_fix_that_changes_more_than_spaces_is_not_offered(start, end, replacement):
    text = "See Section 4 now"
    reason = check_fix(paragraph(run(text)), saved(text, "Section 4", start, end, replacement))
    assert reason == "The suggested change is not only a change of spaces."


@pytest.mark.parametrize("text, finding", [
    ("Now see Section 4", saved("See Section 4", "Section 4", 11, 12, "°")),
    ("See Section 4", saved("See Section 4", "Section 4", 3, 4, "°")),
    ("See Section  4", saved("See Section  4", "Section  4", 11, 12, "°")),
    ("See Section 4", saved("See Section 4", "Section 4", 40, 41, "°")),
], ids=["text changed", "another space", "half of the gap", "after the end"])
def test_fix_in_the_wrong_place_is_not_offered(text, finding):
    assert check_fix(paragraph(run(text)), finding) == "The text is no longer exactly where it was found."


@pytest.mark.parametrize("part, reason", [
    (field(run("4  5")), "Word fills in"), (text_box("4  5"), "text box")], ids=["field", "text box"])
def test_fix_that_word_would_lose_is_not_offered(part, reason):
    assert reason in check_fix(paragraph(part), saved("4  5", "4  5", 1, 3, " "))


def test_moved_letter_is_noticed(monkeypatch):
    def careless(p, edits, fields_open=0):
        apply_edits(p, edits, fields_open)
        first, second = p.r_lst
        first.t_lst[0].text, second.t_lst[0].text = first.text[:-1], first.text[-1] + second.text

    monkeypatch.setattr(safety, "apply_edits", careless)
    p = paragraph(run("Pay  the", bold=True), run(" fee"))
    assert "formatting" in check_edits(p, [edit(3, 5, " ")])


def test_lost_formatting_is_noticed(monkeypatch):
    def careless(p, edits, fields_open=0):
        apply_edits(p, edits, fields_open)
        p.r_lst[0].remove(p.r_lst[0].rPr)

    monkeypatch.setattr(safety, "apply_edits", careless)
    assert "formatting" in check_edits(paragraph(run("Pay  the", bold=True)), [edit(3, 5, " ")])


def test_wrong_text_is_noticed(monkeypatch):
    monkeypatch.setattr(safety, "apply_edits", lambda p, edits, fields_open=0: None)
    assert "text" in check_edits(paragraph(run("Pay  the")), [edit(3, 5, " ")])


def font_finding(context):
    return SavedFinding(id=1, route="reported", skill="font_and_size", paragraph_index=0, quote="fee",
                        issue="x", suggested_fix="y", severity="low", confidence=1.0, context=context)


def font_fix(*runs):
    return FontFix(finding_id=1, paragraph_index=0, runs=runs, font="Arial", size=10)


def test_good_font_fix_is_offered():
    p = paragraph(run("the ", bold=True), in_font("Arial", 10, "fee"))
    before = etree.tostring(p)
    assert check_font(p, font_finding("the fee"), font_fix(0)) is None
    assert etree.tostring(p) == before  # tried on a copy


@pytest.mark.parametrize("parts, context, runs, fields_open, reason", [
    ([run("fee")], "the fee", (0,), 0, "no longer exactly where it was found"),
    ([run("fee")], "fee", (), 0, "no text in the wrong font"),
    ([run("fee "), inserted(run("due"))], "fee due", (0,), 0, "tracked changes"),
    ([run("fee")], "fee", (0,), 1, "automatic cross-reference"),
], ids=["text changed", "nothing to change", "tracked change", "field"])
def test_unsafe_font_fix_is_not_offered(parts, context, runs, fields_open, reason):
    assert reason in check_font(paragraph(*parts), font_finding(context), font_fix(*runs), fields_open)


def test_font_fix_that_loses_bold_is_not_offered(monkeypatch):
    def careless(p, fix):
        apply_font(p, fix)
        p.r_lst[0].rPr.remove(p.r_lst[0].rPr.find(qn("w:b")))

    monkeypatch.setattr(safety, "apply_font", careless)
    assert "formatting" in check_font(paragraph(run("fee", bold=True)), font_finding("fee"), font_fix(0))


def test_font_fix_and_edits_are_tried_together():
    p = Document(io.BytesIO(docx_with(paragraph(run("Pay  the fee"))))).paragraphs[0]._p
    assert check_edits(p, [edit(3, 5, " ")], font=font_fix(0)) is None


def test_edited_text_and_moved_positions():
    text = "Pay  the fee now"
    edits = [edit(9, 12, "sum of", spaces_only=False), edit(3, 5, " "), edit(16, 16, "!", spaces_only=False)]
    assert edited_text(text, edits) == "Pay the sum of now!"
    for word in ("Pay", "the", "now"):
        start = moved(text.index(word), edits)
        assert edited_text(text, edits)[start:start + len(word)] == word


def test_trying_600_fixes_is_fast():
    parts = [run("Pay in 30 days. ")] + [run("See Section 4 of this Agreement.", bold=i % 2) for i in range(3)]
    text = "Pay in 30 days. " + "See Section 4 of this Agreement." * 3
    paragraphs = [paragraph(*parts) for _ in range(100)]
    finding = saved(text, "30 days.", 9, 10, "°")

    def seconds():
        start = time.process_time()
        for p in paragraphs:
            for _ in range(6):
                assert check_fix(p, finding) is None
        return time.process_time() - start

    assert min(seconds() for _ in range(3)) < 3
