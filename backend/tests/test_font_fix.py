"""Setting the chosen font on the wrong text of a paragraph, and on nothing else."""
import io
import zipfile

import pytest
from docx import Document
from docx.oxml.ns import qn
from lxml import etree
from word_xml import (
    control,
    deleted,
    docx_with,
    field,
    in_font,
    inserted,
    link,
    moved_away,
    paragraph,
    run,
    run_with,
    simple_field,
    text_box,
)

from docqa.fonts import FontReader
from docqa.models import HouseStyle
from docqa.review.font_fix import cannot_change_font, wrong_runs
from docqa.review.models import FontFix, TextEdit
from docqa.review.word_text import corrected_docx, visible_runs

ARIAL = HouseStyle(body_font="Arial", body_size=10)
RIGHT = "<w:rFonts w:ascii='Arial' w:hAnsi='Arial' w:cs='Arial'/><w:sz w:val='20'/><w:szCs w:val='20'/>"


def opened(data):
    """The first paragraph of a file, and a reader for its fonts."""
    document = Document(io.BytesIO(data))
    return document.paragraphs[0]._p, FontReader(document)


def wrong_in(data):
    p, fonts = opened(data)
    return wrong_runs(p, fonts, ARIAL)


def fix(runs, index=0):
    return FontFix(finding_id=1, paragraph_index=index, runs=runs, font="Arial", size=10)


def fixed(original, edits=()):
    return corrected_docx(original, edits, [fix(wrong_in(original))])


def xml(element):
    return etree.tostring(element, with_tail=False)


def font_of(r):
    fonts = r.rPr.find(qn("w:rFonts"))
    return ([fonts.get(qn(f"w:{name}")) for name in ("ascii", "hAnsi", "cs")],
            [r.rPr.find(qn(f"w:{name}")).get(qn("w:val")) for name in ("sz", "szCs")])


CHOSEN = (["Arial"] * 3, ["20"] * 2)


def test_every_wrong_run_is_set():
    original = docx_with(paragraph(in_font("Calibri", 11, "Señor’s fee"), run_with(RIGHT, "is"),
                                   in_font("Calibri", 11, " "), in_font("Arial", 14, "due")))
    assert wrong_in(original) == (0, 2, 3)
    corrected = fixed(original)
    assert wrong_in(corrected) == ()
    before, after = visible_runs(opened(original)[0]), visible_runs(opened(corrected)[0])
    assert [font_of(after[number]) for number in (0, 2, 3)] == [CHOSEN] * 3
    assert xml(after[1]) == xml(before[1])
    assert [r.text for r in after] == [r.text for r in before]


def test_only_the_given_paragraph_changes():
    original = docx_with(paragraph(run("First")), paragraph(run("Second")))
    first, second = Document(io.BytesIO(fixed(original))).paragraphs
    assert font_of(first._p.r_lst[0]) == CHOSEN
    assert second._p.r_lst[0].rPr is None


def test_font_from_the_style_is_overridden_on_the_text():
    original = docx_with(paragraph(run("The fee is due.")))  # Normal is Calibri 11
    corrected = fixed(original)
    assert font_of(opened(corrected)[0].r_lst[0]) == CHOSEN
    before, after = (zipfile.ZipFile(io.BytesIO(data)) for data in (original, corrected))
    assert [n for n in before.namelist() if before.read(n) != after.read(n)] == ["word/document.xml"]


def test_theme_font_is_removed():
    theme = ('<w:rFonts w:asciiTheme="minorHAnsi" w:hAnsiTheme="minorHAnsi" w:cstheme="minorBidi" '
             'w:eastAsiaTheme="minorEastAsia"/>')
    corrected = fixed(docx_with(paragraph(run_with(theme, "The fee"))))
    [r] = opened(corrected)[0].r_lst
    assert font_of(r) == CHOSEN
    assert dict(r.rPr.find(qn("w:rFonts")).attrib) == {
        qn("w:ascii"): "Arial", qn("w:hAnsi"): "Arial", qn("w:cs"): "Arial",
        qn("w:eastAsiaTheme"): "minorEastAsia"}


def test_other_formatting_is_kept():
    properties = ('<w:rStyle w:val="Strong"/><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="SimSun"/>'
                  '<w:b/><w:i/><w:color w:val="FF0000"/><w:sz w:val="28"/><w:highlight w:val="yellow"/>'
                  '<w:u w:val="single"/><w:vertAlign w:val="superscript"/>')
    original = docx_with(paragraph(link(run_with(properties, "the fee"))))
    old, new = (opened(data)[0].find(qn("w:hyperlink")) for data in (original, fixed(original)))
    assert dict(new.attrib) == dict(old.attrib)

    def others(hyperlink):
        return [xml(child) for child in hyperlink.find(qn("w:r")).rPr
                if child.tag not in (qn("w:rFonts"), qn("w:sz"), qn("w:szCs"))]
    assert others(new) == others(old) and len(others(new)) == 7
    # Word refuses a file whose formatting is not in this order.
    assert [etree.QName(child).localname for child in new.find(qn("w:r")).rPr] == [
        "rStyle", "rFonts", "b", "i", "color", "sz", "szCs", "highlight", "u", "vertAlign"]


@pytest.mark.parametrize("font", ["Symbol", "Wingdings", "Wingdings 2", "Wingdings 3", "Webdings"])
def test_symbol_font_is_left_alone(font):
    original = docx_with(paragraph(run("Agreed "), in_font(font, 14, "\u00fc")))
    assert wrong_in(original) == (0,)
    before, after = opened(original)[0].r_lst[1], opened(fixed(original))[0].r_lst[1]
    assert xml(after) == xml(before)


def tracked_format(kind):
    old = "<w:rPr><w:b/></w:rPr>" if kind == "rPr" else "<w:pPr/>"
    return f'<w:{kind}Change w:id="3" w:author="Reviewer">{old}</w:{kind}Change>'


TRACKED = "This paragraph has tracked changes."


@pytest.mark.parametrize("parts, reason", [
    ([run("fee "), inserted(run("due"))], TRACKED),
    ([run("fee "), deleted("due")], TRACKED),
    ([run("fee "), moved_away(run("due"))], TRACKED),
    ([run("fee "), moved_away(run("due")).replace("moveFrom", "moveTo")], TRACKED),
    ([run_with(tracked_format("rPr"), "fee")], TRACKED),
    ([f"<w:pPr>{tracked_format('pPr')}</w:pPr>", run("fee")], TRACKED),
    ([run("see "), field(run("clause 4"))], "automatic cross-reference"),
    ([run("see "), simple_field(run("clause 4"))], "automatic cross-reference"),
    ([run("see "), text_box("BOX")], "This text is in a text box."),
    ([run("see "), control(run("name"))], "This text is in a content control."),
], ids=["insertion", "deletion", "moved from", "moved to", "run format", "paragraph format", "field",
        "simple field", "text box", "content control"])
def test_paragraph_that_cannot_be_changed(parts, reason):
    p, fonts = opened(docx_with(paragraph(*parts)))
    assert reason in cannot_change_font(p, wrong_runs(p, fonts, ARIAL))


def test_message_for_a_cross_reference_says_why():
    p, fonts = opened(docx_with(paragraph(run("see "), field(run("clause 4")))))
    assert cannot_change_font(p, wrong_runs(p, fonts, ARIAL)) == (
        "Some of the wrong text is filled in by Word itself, such as an automatic cross-reference. "
        "Word could undo the change, so correct this paragraph in Word.")


def test_field_in_the_right_font_does_not_matter():
    p, fonts = opened(docx_with(paragraph(run("see "), field(run_with(RIGHT, "clause 4")))))
    runs = wrong_runs(p, fonts, ARIAL)
    assert runs and cannot_change_font(p, runs) is None


def test_field_that_started_in_an_earlier_paragraph():
    p, fonts = opened(docx_with(paragraph(run("clause 4"))))
    runs = wrong_runs(p, fonts, ARIAL)
    assert cannot_change_font(p, runs) is None
    assert "automatic cross-reference" in cannot_change_font(p, runs, fields_open=1)


def test_font_and_text_edit_together():
    original = docx_with(paragraph(run("See  Section 4")))
    space = TextEdit(finding_id=2, paragraph_index=0, start=3, end=5, replacement=" ", spaces_only=True)
    [r] = opened(fixed(original, [space]))[0].r_lst
    assert (r.text, font_of(r)) == ("See Section 4", CHOSEN)
