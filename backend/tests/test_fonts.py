"""The font and size of a run, worked out in the order Word uses: formatting by hand, character
style, paragraph style and the styles it is based on, then the document defaults."""
import re

import pytest
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt

from docqa import storage
from docqa.config import Settings, Storage
from docqa.models import CheckChoices
from docqa.run_logging import check_and_log
from docqa.workflow import check_document


@pytest.fixture
def word_doc():
    """An ordinary document: Normal sets no font, and the defaults use the theme's body font."""
    document = Document()
    set_theme(document, body="Aptos", heading="Aptos Display")
    return document


def set_theme(document, body, heading):
    part = document.part.part_related_by(RELATIONSHIP_TYPE.THEME)
    for kind, font in (("minor", body), ("major", heading)):
        pattern = rb'(<a:%sFont>\s*<a:latin typeface=")[^"]*' % kind.encode()
        part._blob, count = re.subn(pattern, rb"\g<1>" + font.encode(), part.blob)
        assert count == 1


def remove_theme(document):
    [rel_id] = [i for i, rel in document.part.rels.items() if rel.reltype == RELATIONSHIP_TYPE.THEME]
    del document.part.rels[rel_id]


def defaults(document):
    return document.styles.element.find(qn("w:docDefaults")).find(qn("w:rPrDefault")).find(qn("w:rPr"))


def set_fonts(properties, **attributes):
    """Write <w:rFonts> with exactly these attributes, for example asciiTheme="minorHAnsi"."""
    for old in properties.findall(qn("w:rFonts")):
        properties.remove(old)
    fonts = OxmlElement("w:rFonts")
    for name, value in attributes.items():
        fonts.set(qn(f"w:{name}"), value)
    properties.insert(0, fonts)


def fonts_of(document, parse):
    """(font, size) of the first run of each paragraph."""
    return [(p.runs[0].font_name, p.runs[0].font_size) for p in parse(document).paragraphs]


# Where the font comes from --------------------------------------------------------

def test_font_from_the_theme_through_the_defaults(word_doc, parse):
    word_doc.add_paragraph("The fee is due.")
    assert fonts_of(word_doc, parse) == [("Aptos", 11.0)]


def test_font_named_in_the_defaults(word_doc, parse):
    set_fonts(defaults(word_doc), ascii="Georgia", hAnsi="Georgia")
    defaults(word_doc).find(qn("w:sz")).set(qn("w:val"), "19")
    word_doc.add_paragraph("The fee is due.")
    assert fonts_of(word_doc, parse) == [("Georgia", 9.5)]


def test_font_from_a_character_style(word_doc, parse):
    word_doc.styles["Strong"].font.name, word_doc.styles["Strong"].font.size = "Georgia", Pt(9)
    word_doc.add_paragraph().add_run("The fee", style="Strong")
    assert fonts_of(word_doc, parse) == [("Georgia", 9.0)]


def test_character_style_uses_the_style_it_is_based_on(word_doc, parse):
    word_doc.styles["Strong"].font.name = "Georgia"
    child = word_doc.styles.add_style("Very Strong", WD_STYLE_TYPE.CHARACTER)
    child.base_style, child.font.size = word_doc.styles["Strong"], Pt(9)
    word_doc.add_paragraph().add_run("The fee", style="Very Strong")
    assert fonts_of(word_doc, parse) == [("Georgia", 9.0)]


def test_nearest_level_wins_for_font_and_size_separately(word_doc, parse):
    word_doc.styles["Normal"].font.name = "Verdana"
    word_doc.styles["Body Text"].font.size = Pt(8)
    word_doc.styles["Strong"].font.name = "Georgia"

    def add(style=None, font=None, size=None):
        run = word_doc.add_paragraph(style="Body Text").add_run("The fee", style=style)
        run.font.name, run.font.size = font, size

    add()  # size from Body Text, font from Normal, which it is based on
    add(style="Strong")
    add(style="Strong", font="Tahoma")
    add(style="Strong", size=Pt(20))
    assert fonts_of(word_doc, parse) == [("Verdana", 8), ("Georgia", 8), ("Tahoma", 8), ("Georgia", 20)]


@pytest.mark.parametrize("level", ["run", "character style", "paragraph style", "base style", "defaults"])
@pytest.mark.parametrize("theme, expected", [
    ("minorHAnsi", "Aptos"), ("minorAscii", "Aptos"), ("majorHAnsi", "Aptos Display"),
    ("majorAscii", "Aptos Display")])
def test_theme_font_at_every_level(word_doc, parse, level, theme, expected):
    set_fonts(defaults(word_doc), ascii="Georgia")  # so that only the level under test gives the theme font
    run = word_doc.add_paragraph(style="Body Text").add_run("The fee", style="Strong")
    properties = {
        "run": run._r.get_or_add_rPr,
        "character style": word_doc.styles["Strong"].element.get_or_add_rPr,
        "paragraph style": word_doc.styles["Body Text"].element.get_or_add_rPr,
        "base style": word_doc.styles["Normal"].element.get_or_add_rPr,
        "defaults": lambda: defaults(word_doc),
    }[level]()
    set_fonts(properties, asciiTheme=theme, ascii="Ignored")  # Word uses the theme font of the two
    assert fonts_of(word_doc, parse) == [(expected, 11.0)]


def test_named_font_by_hand_beats_a_theme_font_in_the_style(word_doc, parse):
    set_fonts(word_doc.styles["Normal"].element.get_or_add_rPr(), asciiTheme="majorHAnsi")
    word_doc.add_paragraph().add_run("The fee").font.name = "Arial"
    assert fonts_of(word_doc, parse) == [("Arial", 11.0)]


def test_styles_based_on_each_other_do_not_hang(word_doc, parse):
    for style, base in (("BodyText", "BodyText2"), ("BodyText2", "BodyText")):
        element = word_doc.styles.element.get_by_id(style)
        element.get_or_add_basedOn().set(qn("w:val"), base)
        properties = element.get_or_add_rPr()
        properties.insert(0, OxmlElement("w:b"))
    word_doc.add_paragraph("The fee", style="Body Text")
    assert fonts_of(word_doc, parse) == [("Aptos", 11.0)]


# What the check says ---------------------------------------------------------------

ARIAL = CheckChoices(document_type="us", font="arial_10")


@pytest.fixture
def advice(tmp_path):
    def _advice(document):
        path = tmp_path / "fonts.docx"
        document.save(path)
        result = check_document(str(path), Settings(), client=None, choices=ARIAL)
        return [(f.quote, f.suggested_fix) for f in result.findings if f.skill == "font_and_size"]
    return _advice


def test_ordinary_document_in_the_wrong_theme_font_is_reported(word_doc, advice):
    word_doc.add_paragraph("The fee is due.")
    assert advice(word_doc) == [("The fee is due.", "Change the Normal style to Arial 10 pt.")]


def test_ordinary_document_in_the_right_theme_font_passes(word_doc, advice):
    set_theme(word_doc, body="Arial", heading="Arial")
    defaults(word_doc).find(qn("w:sz")).set(qn("w:val"), "20")
    word_doc.add_paragraph("The fee is due.")
    assert advice(word_doc) == []


def test_wrong_character_style_is_named(word_doc, advice):
    word_doc.styles["Normal"].font.name, word_doc.styles["Normal"].font.size = "Arial", Pt(10)
    word_doc.styles["Strong"].font.name = "Georgia"
    paragraph = word_doc.add_paragraph("The fee is ")
    paragraph.add_run("due", style="Strong")
    assert advice(word_doc) == [("due", "Change the Strong style to Arial 10 pt.")]


def test_wrong_character_and_paragraph_styles_are_both_named(word_doc, advice):
    word_doc.styles["Strong"].font.name = "Georgia"
    word_doc.add_paragraph().add_run("due", style="Strong").font.size = Pt(20)
    assert advice(word_doc) == [("due", "Clear the direct formatting on this text. "
                                        "Change the Strong style to Arial 10 pt. "
                                        "Change the Normal style to Arial 10 pt.")]


def test_right_character_style_on_a_wrong_paragraph_style_passes(word_doc, advice):
    word_doc.styles["Strong"].font.name, word_doc.styles["Strong"].font.size = "Arial", Pt(10)
    word_doc.add_paragraph().add_run("due", style="Strong")
    assert advice(word_doc) == []


# Fonts that cannot be read ---------------------------------------------------------

@pytest.fixture
def not_checked(tmp_path):
    def _not_checked(document):
        settings = Settings(storage=Storage(log_dir=str(tmp_path / "logs"), db_path=str(tmp_path / "f.db")))
        path = tmp_path / "fonts.docx"
        document.save(path)
        _, log = check_and_log(path, settings, client=None, choices=ARIAL)
        conn = storage.connect(settings.storage.database())
        lines = storage.run_report(conn, log.run_id)["not_checked"]
        conn.close()
        return lines
    return _not_checked


def add_fee_paragraphs(document, count):
    for _ in range(count):
        document.add_paragraph("The fee is due.")


@pytest.mark.parametrize("count, line", [
    (1, "The font of 1 paragraph could not be read."), (3, "The font of 3 paragraphs could not be read.")])
def test_unreadable_fonts_are_counted(word_doc, not_checked, count, line):
    remove_theme(word_doc)
    add_fee_paragraphs(word_doc, count)
    word_doc.add_paragraph("In Arial.").runs[0].font.name = "Arial"
    word_doc.add_paragraph("")
    word_doc.add_paragraph("   ")
    word_doc.add_heading("Fees", 1)  # headings are not checked for font
    assert line in not_checked(word_doc)


def test_readable_fonts_add_no_line(word_doc, not_checked):
    add_fee_paragraphs(word_doc, 2)
    assert not any("could not be read" in line for line in not_checked(word_doc))


def test_no_font_or_size_anywhere_is_unreadable(word_doc, parse, not_checked):
    word_doc.styles.element.remove(word_doc.styles.element.find(qn("w:docDefaults")))
    add_fee_paragraphs(word_doc, 1)
    assert fonts_of(word_doc, parse) == [(None, None)]
    assert "The font of 1 paragraph could not be read." in not_checked(word_doc)


@pytest.mark.parametrize("break_theme", [
    lambda d: set_theme(d, body="", heading=""),
    lambda d: setattr(d.part.part_related_by(RELATIONSHIP_TYPE.THEME), "_blob", b"not xml"),
    lambda d: set_fonts(d.styles["Normal"].element.get_or_add_rPr(), asciiTheme="minorEastAsia"),
], ids=["empty name", "damaged theme", "no name for the script"])
def test_unreadable_theme_font_is_not_replaced_by_a_guess(word_doc, parse, break_theme):
    break_theme(word_doc)
    add_fee_paragraphs(word_doc, 1)
    assert fonts_of(word_doc, parse) == [(None, 11.0)]
