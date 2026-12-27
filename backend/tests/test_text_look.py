"""The colour, bold and italic of each piece of text, worked out the way Word does it. For display only."""
import pytest
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import parse_xml
from docx.oxml.ns import qn
from word_xml import W, docx_with, in_font, paragraph, run, run_with, save

from docqa.review.models import FontFix
from docqa.review.shown_fonts import read_shown, with_fonts
from docqa.review.text_look import LookReader, tinted


def looks(data, index=0):
    block = [block for block in read_shown(data) if block.type == "paragraph"][index]
    return [(block.text[p.start:p.end], p.colour, p.bold, p.italic) for p in block.fonts]


def styled(*parts, change=lambda document: None, style=None):
    """A document with one paragraph, whose styles a test can change first."""
    document = Document()
    change(document)
    document.element.body.insert(0, paragraph(*parts, style=style))
    return save(document)


def character_style(document, name, properties):
    style = document.styles.add_style(name, WD_STYLE_TYPE.CHARACTER)
    style.element.append(parse_xml(f"<w:rPr {W}>{properties}</w:rPr>"))


def set_defaults(document, properties):
    defaults = document.styles.element.find("/".join(qn(f"w:{t}") for t in ("docDefaults", "rPrDefault", "rPr")))
    for element in parse_xml(f"<w:rPr {W}>{properties}</w:rPr>"):
        defaults.append(element)


# --- Formatting by hand ---------------------------------------------------------------------

def test_formatting_by_hand():
    data = docx_with(paragraph(run("Plain "), run_with('<w:b/><w:color w:val="C00000"/>', "red "),
                               run_with("<w:i/>", "slanted")))
    assert looks(data) == [("Plain ", None, False, False), ("red ", "C00000", True, False),
                           ("slanted", None, False, True)]


@pytest.mark.parametrize("value, bold", [("1", True), ("true", True), ("on", True),
                                         ("0", False), ("false", False), ("off", False)])
def test_every_way_to_write_on_and_off(value, bold):
    assert looks(docx_with(paragraph(run_with(f'<w:b w:val="{value}"/>', "Text"))))[0][2] is bold


@pytest.mark.parametrize("colour, shown", [("c00000", "C00000"), ("auto", None), ("red", None), ("12345", None),
                                           ("FF0000;x:y", None), ("", None)])
def test_only_six_digit_colours(colour, shown):
    data = docx_with(paragraph(run_with(f'<w:color w:val="{colour}"/>', "Text")))
    assert looks(data)[0][1] == shown


def test_underlines_do_not_cut_the_text():
    assert looks(docx_with(paragraph(run("One "), run_with('<w:u w:val="single"/>', "two")))) == [
        ("One two", None, False, False)]


# --- Styles ----------------------------------------------------------------------------------

def test_heading_takes_its_look_from_its_style():
    def change(document):
        font = document.styles["Heading 2"].font
        font.bold, font.italic = False, True
        font.color._element.get_or_add_rPr().find(qn("w:color")).attrib.clear()
        font.color._element.rPr.find(qn("w:color")).set(qn("w:val"), "123456")
    assert looks(styled(run("Fees"), change=change, style="Heading2")) == [("Fees", "123456", False, True)]


def test_style_based_on_another_can_switch_it_off():
    def change(document):
        base = document.styles.add_style("Base", WD_STYLE_TYPE.PARAGRAPH)
        base.font.bold = base.font.italic = True
        child = document.styles.add_style("Child", WD_STYLE_TYPE.PARAGRAPH)
        child.base_style, child.font.bold = base, False
    assert looks(styled(run("Text"), change=change, style="Child")) == [("Text", None, False, True)]


def test_bold_character_style_in_a_bold_paragraph_is_not_bold():
    """In Word the two styles switch each other off. Formatting by hand always counts."""
    def change(document):
        document.styles["Normal"].font.bold = True
        character_style(document, "Firm", "<w:b/>")
    firm = '<w:rStyle w:val="Firm"/>'
    assert looks(styled(run("a"), run_with(firm, "b"), run_with(f"{firm}<w:b/>", "c"), change=change)) == [
        ("a", None, True, False), ("b", None, False, False), ("c", None, True, False)]


def test_bold_in_the_document_defaults_stays():
    def change(document):
        set_defaults(document, "<w:b/>")
        character_style(document, "Firm", "<w:b/>")
    assert looks(styled(run_with('<w:rStyle w:val="Firm"/>', "b"), change=change))[0][2] is True


def test_nearest_colour_counts_and_automatic_is_a_colour_too():
    def change(document):
        set_defaults(document, '<w:color w:val="111111"/>')
        document.styles["Normal"].element.get_or_add_rPr().append(parse_xml(f'<w:color {W} w:val="222222"/>'))
        character_style(document, "Tinted", '<w:color w:val="333333"/>')
    tinted_run = '<w:rStyle w:val="Tinted"/>'
    data = styled(run("a"), run_with(tinted_run, "b"), run_with(f'{tinted_run}<w:color w:val="auto"/>', "c"),
                  change=change)
    assert [piece[1] for piece in looks(data)] == ["222222", "333333", None]


# --- Theme colours -----------------------------------------------------------------------------

def test_theme_colours():
    """python-docx's own template: accent 1 is 4F81BD. The saved value is ignored, as Word does."""
    def colour(attributes):
        return looks(docx_with(paragraph(run_with(f'<w:color w:val="ABCDEF" {attributes}/>', "Text"))))[0][1]

    assert colour('w:themeColor="accent1"') == "4F81BD"
    assert colour('w:themeColor="text1"') == "000000"
    assert colour('w:themeColor="background1"') == "FFFFFF"
    assert colour('w:themeColor="hyperlink"') == "0000FF"
    assert colour('w:themeColor="unknown"') is None
    assert colour('w:themeColor="accent1" w:themeShade="wrong"') is None


@pytest.mark.parametrize("colour, shade, tint, word", [
    ("4F81BD", "BF", None, "365F91"), ("4472C4", "BF", None, "2F5496"), ("5B9BD5", "BF", None, "2E74B5"),
    ("4472C4", "7F", None, "1F3763"), ("4472C4", None, "99", "8EAADB"), ("000000", None, "A6", "595959"),
])
def test_lighter_and_darker_theme_colours_are_as_in_word(colour, shade, tint, word):
    """The last value is what Word itself saves beside the theme colour. Rounding may differ by one or two."""
    ours = tinted(colour, shade, tint)
    pairs = [(int(ours[i:i + 2], 16), int(word[i:i + 2], 16)) for i in (0, 2, 4)]
    assert all(abs(a - b) <= 2 for a, b in pairs), (ours, word)


def test_damaged_theme_gives_no_colour(monkeypatch):
    monkeypatch.setattr("docqa.review.text_look.theme_of", lambda docx: None)
    data = docx_with(paragraph(run_with('<w:color w:val="123456" w:themeColor="accent1"/>', "Text")))
    assert looks(data)[0][1] is None


# --- With a font fix -----------------------------------------------------------------------------

def test_font_fix_changes_only_font_and_size():
    p = paragraph(in_font("Georgia", 9, "the fee").replace("<w:sz", '<w:b/><w:color w:val="C00000"/><w:sz'))
    document = Document()
    document.element.body.insert(0, p)
    from docqa.fonts import FontReader
    from docqa.review.places import blocks_of
    fix = FontFix(finding_id=1, paragraph_index=0, runs=(0,), font="Arial", size=10)
    [block] = with_fonts(blocks_of(document), [p], LookReader(document, FontReader(document)), [fix])
    [piece] = block.fonts
    assert (piece.font, piece.size, piece.colour, piece.bold) == ("Arial", 10, "C00000", True)
