import pytest
from docx.enum.text import WD_COLOR_INDEX
from docx.shared import Pt
from word_xml import docx_with, inserted, moved_away, moved_here, paragraph, run, run_with, tracked_format

from docqa.models import HouseStyle
from docqa.parser import parse_docx
from docqa.skills.rules import (
    RULE_SKILLS,
    font_and_size,
    heading_styles,
    leftover_markup,
    numbering_gaps,
    placeholders,
    run_rules,
)

STYLE = HouseStyle()


# font_and_size -------------------------------------------------------------

def test_font_flags_wrong_font_and_size(new_doc, parse):
    new_doc.add_paragraph("Correct text.")
    new_doc.add_paragraph().add_run("Wrong font.").font.name = "Times New Roman"
    new_doc.add_paragraph().add_run("Wrong size.").font.size = Pt(10)
    findings = font_and_size.check(parse(new_doc), STYLE)
    assert [(f.paragraph_index, f.quote) for f in findings] == [(1, "Wrong font."), (2, "Wrong size.")]


def test_font_ignores_headings(new_doc, parse):
    new_doc.add_heading("1. Heading in its own font", level=1)
    assert font_and_size.check(parse(new_doc), STYLE) == []


@pytest.mark.parametrize("font", ["Symbol", "Wingdings", "Wingdings 2", "Wingdings 3", "Webdings"])
def test_font_ignores_symbol_fonts(new_doc, parse, font):
    paragraph = new_doc.add_paragraph("Agreed ")
    symbol = paragraph.add_run("\u00fc")
    symbol.font.name, symbol.font.size = font, Pt(14)
    assert font_and_size.check(parse(new_doc), STYLE) == []
    paragraph.add_run(" wrong").font.name = "Arial"
    assert [f.quote for f in font_and_size.check(parse(new_doc), STYLE)] == ["wrong"]


# heading_styles ------------------------------------------------------------

def test_heading_flags_bold_body_heading(new_doc, parse):
    new_doc.add_heading("1. Real heading", level=1)
    new_doc.add_paragraph().add_run("2. Fake heading").bold = True
    findings = heading_styles.check(parse(new_doc), STYLE)
    assert [(f.paragraph_index, f.quote) for f in findings] == [(1, "2. Fake heading")]


def test_heading_ignores_bold_sentences(new_doc, parse):
    new_doc.add_paragraph().add_run("This bold sentence ends with a full stop.").bold = True
    assert heading_styles.check(parse(new_doc), STYLE) == []


@pytest.mark.parametrize("text", [
    "https://www.example.com/fees",
    "Read more at http://example.com",
    "www.example.com",
    "Visit WWW.EXAMPLE.COM today",
    "Find us at example.co.uk/contact",
    "example.org",
])
def test_heading_ignores_bold_text_with_a_web_address(new_doc, parse, text):
    new_doc.add_paragraph().add_run(text).bold = True
    assert heading_styles.check(parse(new_doc), STYLE) == []


@pytest.mark.parametrize("text", ["2.1 Fees", "Fees and com.pliance", "ASP.NET Services", "Web addresses"])
def test_heading_without_a_web_address_is_still_flagged(new_doc, parse, text):
    new_doc.add_paragraph().add_run(text).bold = True
    assert [f.quote for f in heading_styles.check(parse(new_doc), STYLE)] == [text]


# leftover_markup -----------------------------------------------------------

def test_markup_flags_highlight_and_comment(new_doc, parse):
    new_doc.add_paragraph().add_run("Highlighted.").font.highlight_color = WD_COLOR_INDEX.YELLOW
    run = new_doc.add_paragraph("Commented.").runs[0]
    new_doc.add_comment(run, text="Check", author="Tester")
    findings = leftover_markup.check(parse(new_doc), STYLE)
    assert [(f.paragraph_index, f.quote) for f in findings] == [(0, "Highlighted."), (1, "Commented.")]


def test_markup_clean_document(new_doc, parse):
    new_doc.add_paragraph("Nothing to see.")
    assert leftover_markup.check(parse(new_doc), STYLE) == []


@pytest.fixture
def markup(tmp_path):
    """What the check finds in these paragraphs: (paragraph, quote, issue)."""
    def _markup(*paragraphs):
        path = tmp_path / "markup.docx"
        path.write_bytes(docx_with(*paragraphs))
        return [(f.paragraph_index, f.quote, f.issue) for f in leftover_markup.check(parse_docx(path), STYLE)]
    return _markup


MOVED_AWAY = "Unaccepted tracked move: the text was moved away from here."
MOVED_HERE = "Unaccepted tracked move: the text was moved here."
REFORMATTED = "Unaccepted tracked formatting change."


def test_markup_flags_moved_text_at_both_places(markup):
    assert markup(paragraph(run("First. "), moved_away(run("Pay "), run("now."))), paragraph(run("Second.")),
                  paragraph(moved_here(run("Pay "), run("now.")))) == [
        (0, "Pay now.", MOVED_AWAY), (2, "Pay now.", MOVED_HERE)]


def test_markup_ignores_a_moved_paragraph_mark_without_text(markup):
    mark = '<w:pPr><w:rPr><w:moveTo w:id="4" w:author="Reviewer"/></w:rPr></w:pPr>'
    assert markup(paragraph(mark, run("Fee"))) == []


def test_markup_flags_each_stretch_of_reformatted_text_once(markup):
    new = tracked_format("rPr")
    assert markup(paragraph(run("Pay "), run_with(new, "the "), run_with("<w:b/>" + new, "fee"), run(" by "),
                            run_with(new, "May"), run_with(new, " "))) == [
        (0, "the fee", REFORMATTED), (0, "May", REFORMATTED)]


def test_markup_flags_a_reformatted_paragraph_once(markup):
    settings = f"<w:pPr>{tracked_format('pPr')}</w:pPr>"
    assert markup(paragraph(settings, run("Pay "), run_with(tracked_format("rPr"), "now"))) == [
        (0, "Pay now", REFORMATTED)]


def test_markup_flags_inserted_text_that_was_also_reformatted(markup):
    assert markup(paragraph(inserted(run_with(tracked_format("rPr"), "now")))) == [
        (0, "now", "Unaccepted tracked insertion."), (0, "now", REFORMATTED)]


# numbering_gaps ------------------------------------------------------------

def headings(new_doc, numbers):
    for n in numbers:
        new_doc.add_heading(f"{n}. Section", level=1)
        new_doc.add_paragraph("Body.")


def test_numbering_flags_skip_once(new_doc, parse):
    headings(new_doc, [1, 2, 4, 5])
    findings = numbering_gaps.check(parse(new_doc), STYLE)
    assert [f.quote for f in findings] == ["4. Section"]
    assert "jumps from 2 to 4" in findings[0].issue


def test_numbering_flags_repeat(new_doc, parse):
    headings(new_doc, [1, 2, 2, 3])
    findings = numbering_gaps.check(parse(new_doc), STYLE)
    assert len(findings) == 1 and "repeated" in findings[0].issue


def test_numbering_reads_a_tab_after_the_number(new_doc, parse):
    new_doc.add_heading("1.\tFirst", level=1)
    new_doc.add_heading("3.\tThird", level=1)
    findings = numbering_gaps.check(parse(new_doc), STYLE)
    assert len(findings) == 1 and "jumps from 1 to 3" in findings[0].issue


def test_numbering_counts_fake_headings(new_doc, parse):
    new_doc.add_heading("1. Section", level=1)
    new_doc.add_paragraph().add_run("2. Fake heading").bold = True
    new_doc.add_heading("3. Section", level=1)
    assert numbering_gaps.check(parse(new_doc), STYLE) == []


# placeholders ------------------------------------------------------------

def test_placeholders_found(new_doc, parse):
    new_doc.add_paragraph("Dated [INSERT DATE] for a fee of £XX, start TBC.")
    findings = placeholders.check(parse(new_doc), STYLE)
    assert sorted(f.quote for f in findings) == ["TBC", "XX", "[INSERT DATE]"]


def test_placeholders_ignore_normal_words(new_doc, parse):
    new_doc.add_paragraph("The TBCX project starts in May; see section 3.")
    assert placeholders.check(parse(new_doc), STYLE) == []


# all rules together --------------------------------------------------------

def test_every_rule_quote_is_in_its_paragraph(new_doc, parse):
    new_doc.add_paragraph().add_run("3. Fake").bold = True
    new_doc.add_paragraph("Fee: [INSERT AMOUNT].").runs[0].font.name = "Arial"
    doc = parse(new_doc)
    findings = run_rules(doc)
    assert {f.skill for f in findings} == {"heading_styles", "numbering_gaps",
                                           "font_and_size", "placeholders"}
    assert set(RULE_SKILLS) == {"font_and_size", "heading_styles", "leftover_markup",
                                "numbering_gaps", "placeholders"}
    for f in findings:
        assert f.quote in doc.paragraphs[f.paragraph_index].text
