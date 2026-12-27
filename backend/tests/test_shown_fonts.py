"""The font and size of each piece of text, as the document stands now."""
import io

import pytest
from docx import Document
from docx.shared import Pt
from review_setup import Checked
from word_xml import docx_with, in_font, inserted, paragraph, run, run_with, save

from docqa.api_positions import review_for_javascript


@pytest.fixture
def check(tmp_path):
    opened = []

    def _check(*paragraphs, **options):
        data = paragraphs[0] if isinstance(paragraphs[0], bytes) else docx_with(*paragraphs)
        opened.append(Checked(tmp_path, data, **options))
        return opened[-1]
    yield _check
    for made in opened:
        made.conn.close()


def pieces(review, index=0):
    block = review.blocks[index]
    return [(block.text[piece.start:piece.end], piece.font, piece.size) for piece in block.fonts]


def test_each_paragraph_has_its_fonts(check):
    review = check(paragraph(run("In the style "), in_font("Georgia", 9, "by hand"), run(" and back"))).review()
    assert pieces(review) == [
        ("In the style ", "Calibri", 11), ("by hand", "Georgia", 9), (" and back", "Calibri", 11)]


def test_runs_that_look_the_same_are_one_piece(check):
    review = check(paragraph(run("One "), run_with('<w:u w:val="single"/>', "two "), run(""), run("three"))).review()
    assert pieces(review) == [("One two three", "Calibri", 11)]


def test_empty_paragraph_has_no_pieces(check):
    assert pieces(check(paragraph(run("Text")), paragraph()).review(), 1) == []


def test_headings_have_fonts_too(check):
    document = Document()
    document.styles["Heading 1"].font.name, document.styles["Heading 1"].font.size = "Georgia", Pt(16)
    for name in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        fonts = document.styles["Heading 1"].element.rPr.rFonts
        fonts.attrib.pop(f"{{{fonts.nsmap['w']}}}{name}", None)
    document.add_heading("Fees", 1)
    assert pieces(check(save(document)).review()) == [("Fees", "Georgia", 16)]


def test_unknown_font_or_size_is_null(check):
    document = Document()
    document.styles.element.remove(document.styles.element.find(
        "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}docDefaults"))
    normal = document.styles["Normal"].element
    if normal.rPr is not None:
        normal.remove(normal.rPr)
    document.add_paragraph("No font at all")
    assert pieces(check(save(document)).review()) == [("No font at all", None, None)]


def test_accepted_font_fix_changes_the_piece_and_undo_brings_it_back(check):
    checked = check(paragraph(run("Pay "), in_font("Georgia", 9, "the fee"), run(" now")), font="calibri_11")
    before = pieces(checked.review())
    [id] = checked.ids("font_and_size")
    assert pieces(checked.decide("accept", id)) == [("Pay the fee now", "Calibri", 11)]
    assert pieces(checked.decide("undo", id)) == before
    assert pieces(checked.decide("reject", id)) == before


def test_accepting_changes_only_the_wrong_runs(check):
    symbol = in_font("Wingdings", 14, "\u00fc")
    checked = check(paragraph(in_font("Georgia", 9, "Agreed "), symbol))
    assert pieces(checked.decide("accept", *checked.ids("font_and_size"))) == [
        ("Agreed ", "Calibri", 11), ("\u00fc", "Wingdings", 14)]


def test_pieces_are_the_same_as_in_the_corrected_file(check):
    checked = check(paragraph(run("One "), in_font("Georgia", 9, "two")), paragraph(in_font("Arial", 12, "Three")))
    review = checked.decide("accept", *checked.ids(action="accept"))
    corrected = checked.service.corrected(checked.run_id)[1]
    runs = [[r for r in p.runs] for p in Document(io.BytesIO(corrected)).paragraphs]
    assert runs[0][1].font.name == pieces(review, 0)[0][1] == "Calibri"
    assert runs[1][0].font.size.pt == pieces(review, 1)[0][2] == 11


def test_positions_count_like_javascript(check):
    review = check(paragraph(run("🙂 a"), in_font("Georgia", 9, "😀b"), run("c"))).review()
    assert [(p.start, p.end) for p in review.blocks[0].fonts] == [(0, 3), (3, 5), (5, 6)]
    shown = review_for_javascript(review).blocks[0].fonts
    assert [(p.start, p.end) for p in shown] == [(0, 4), (4, 7), (7, 8)]


def test_font_finding_has_both_fonts(check):
    checked = check(paragraph(run("Pay "), in_font("Georgia", 9, "the fee")))
    [id] = checked.ids("font_and_size")
    for finding in (checked.finding(id), checked.decide("accept", id).findings[0]):
        assert (finding.font_before.font, finding.font_before.size) == ("Georgia", 9)
        assert (finding.font_after.font, finding.font_after.size) == ("Calibri", 11)


def test_only_a_font_that_can_be_fixed_has_them(check):
    checked = check(paragraph(in_font("Georgia", 9, "The  fee "), inserted(run("is due"))))
    assert {f.skill for f in checked.review().findings} == {"font_and_size", "spacing", "leftover_markup"}
    assert all(f.font_before is None and f.font_after is None for f in checked.review().findings)


def test_harmful_font_name_is_only_a_name(check):
    name = "x&quot;; } body { display: none } url(//evil.example)"
    checked = check(paragraph(run_with(f'<w:rFonts w:ascii="{name}" w:hAnsi="{name}"/>', "Text")))
    assert pieces(checked.review())[0][1] == name.replace("&quot;", '"')  # the page makes it safe
