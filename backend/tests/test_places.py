"""The document text for the review screen, and where each finding is in it."""
from pathlib import Path

import pytest
from docx import Document
from docx.oxml import parse_xml
from word_xml import W, docx_with, paragraph, run, save

from docqa.parser import parse_docx
from docqa.review.models import ParagraphBlock, Place, PlaceholderBlock, SavedFinding
from docqa.review.places import place_findings, read_blocks, to_javascript

SAMPLES = sorted(Path("data/synthetic").glob("*/*.docx"))


def saved(id, quote, skill="placeholders", start=None, end=None, replacement=None):
    return SavedFinding(id=id, route="reported", skill=skill, paragraph_index=0, quote=quote, issue="x",
                        suggested_fix="y", severity="low", confidence=1.0, context=None,
                        start_position=start, end_position=end, replacement=replacement)


def places(text, *findings):
    return {id: (p.start, p.end, p.exact) for id, p in place_findings(text, list(findings)).items()}


def test_blocks_are_in_document_order():
    table = Document().add_table(rows=2, cols=3)._tbl
    control = parse_xml(f"<w:sdt {W}><w:sdtContent><w:p>{run('Hidden')}</w:p></w:sdtContent></w:sdt>")
    data = docx_with(paragraph(run("First")), table, paragraph(), control,
                     paragraph(run("Last"), style="Heading1"))
    assert read_blocks(data) == [
        ParagraphBlock(index=0, text="First", heading_level=None),
        PlaceholderBlock(type="table", rows=2, columns=3),
        ParagraphBlock(index=1, text="", heading_level=None),
        PlaceholderBlock(type="not_shown"),
        ParagraphBlock(index=2, text="Last", heading_level=1),
    ]


def test_block_text_matches_the_parser():
    for path in SAMPLES:
        blocks = [b for b in read_blocks(path.read_bytes()) if b.type == "paragraph"]
        assert ([(b.index, b.text, b.heading_level) for b in blocks]
                == [(p.index, p.text, p.heading_level) for p in parse_docx(path).paragraphs])


def test_bookmarks_between_paragraphs_get_no_placeholder():
    bookmark = parse_xml(f'<w:bookmarkEnd {W} w:id="1"/>')
    assert [b.type for b in read_blocks(docx_with(paragraph(run("A")), bookmark))] == ["paragraph"]


def test_page_setup_is_not_a_block():
    assert read_blocks(save(Document())) == []


def test_saved_position_comes_first():
    text = "Section 4 and Section 4"
    assert places(text, saved(1, "Section 4", "non_breaking_spaces", 21, 22, "\u00a0")) == {1: (21, 22, True)}


def test_quote_is_found():
    assert places("See Exhibit X here", saved(1, "Exhibit X")) == {1: (4, 13, True)}


def test_same_placeholder_twice_has_two_places():
    text = "[INSERT] and [INSERT]"
    assert places(text, saved(1, "[INSERT]"), saved(2, "[INSERT]")) == {1: (0, 8, True), 2: (13, 21, True)}


def test_same_quote_from_two_checks_has_one_place():
    assert places("the Fee and the Fee", saved(1, "the Fee", "defined_terms"),
                  saved(2, "the Fee", "party_names")) == {1: (0, 7, True), 2: (0, 7, True)}


@pytest.mark.parametrize("quote", ['the "Fee"', "the “Fee”", "the  'Fee'"])
def test_quote_with_other_quote_marks_or_spacing_is_placed(quote):
    text = "Pay the  “Fee” now" if "'" not in quote else "Pay the ‘Fee’ now"
    [(start, end, exact)] = places(text, saved(1, quote)).values()
    assert exact and text[start:end] in ("the  “Fee”", "the ‘Fee’")


@pytest.mark.parametrize("quote", ["deleted words", "(comment)"])
def test_text_that_is_not_there_highlights_the_whole_paragraph(quote):
    assert places("What is left.", saved(1, quote)) == {1: (0, 13, False)}


def test_finding_on_an_empty_paragraph_still_has_a_place():
    assert place_findings("", [saved(1, "(comment)")]) == {1: Place(start=0, end=0, exact=False)}


def test_positions_count_like_javascript():
    text = "🙂 Section 4"
    assert to_javascript(text, 9) == 10
    assert to_javascript("Section 4", 7) == 7
    units = text.encode("utf-16-le")  # what JavaScript slices, two bytes for each unit
    start, end = to_javascript(text, 2), to_javascript(text, 11)
    assert units[start * 2:end * 2].decode("utf-16-le") == "Section 4"
