"""The document's text for the review screen, and where each finding is in it."""
from __future__ import annotations

import re
from collections import Counter

from docx.document import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml.ns import qn

from docqa.parser import heading_level
from docqa.review.models import ParagraphBlock, Place, PlaceholderBlock, SavedFinding
from docqa.review.word_text import text_of
from docqa.word_file import open_word

PARAGRAPH, TABLE = qn("w:p"), qn("w:tbl")


def read_blocks(original: bytes) -> list[ParagraphBlock | PlaceholderBlock]:
    with open_word(original) as document:
        return blocks_of(document)


def blocks_of(document: Document) -> list[ParagraphBlock | PlaceholderBlock]:
    """Every paragraph in order, with a placeholder for each table and for anything else that
    holds text the app does not read. Reads no fonts, so it is much faster than parse_docx."""
    levels = {style.style_id: heading_level(style.name) for style in document.styles
              if style.type == WD_STYLE_TYPE.PARAGRAPH}
    default = document.styles.default(WD_STYLE_TYPE.PARAGRAPH)
    default_level = heading_level(default.name) if default is not None else None

    blocks: list[ParagraphBlock | PlaceholderBlock] = []
    index = 0
    for element in document.element.body:
        if element.tag == PARAGRAPH:
            blocks.append(ParagraphBlock(index=index, text=text_of(element),
                                         heading_level=levels.get(element.style, default_level)))
            index += 1
        elif element.tag == TABLE:
            blocks.append(PlaceholderBlock(type="table", rows=len(element.tr_lst),
                                           columns=len(element.tblGrid.gridCol_lst)))
        elif element.tag == qn("w:altChunk") or element.find(f".//{PARAGRAPH}") is not None:
            blocks.append(PlaceholderBlock(type="not_shown"))
    return blocks


def loose_pattern(quote: str) -> str:
    """Matches the quote with any spacing and either quote style, as the evidence check allows."""
    pattern = r"\s+".join(re.escape(word) for word in quote.split())
    pattern = re.sub("['‘’]", "['‘’]", pattern)
    return re.sub('["“”]', '["“”]', pattern)


def occurrences(text: str, quote: str) -> list[tuple[int, int]]:
    exact = [match.span() for match in re.finditer(re.escape(quote), text)]
    if exact or not quote.strip():
        return exact
    return [match.span() for match in re.finditer(loose_pattern(quote), text)]


def place_findings(text: str, findings: list[SavedFinding]) -> dict[int, Place]:
    """The place of each finding of one paragraph. Findings of the same check with the same quote
    take the places where the quote appears in turn."""
    same_quote = Counter((finding.skill, finding.quote) for finding in findings)
    taken: Counter[tuple[str, str]] = Counter()
    places = {}
    for finding in findings:
        if finding.start_position is not None and finding.end_position is not None:
            places[finding.id] = Place(start=finding.start_position, end=finding.end_position, exact=True)
            continue
        found = occurrences(text, finding.quote)
        if not found:
            places[finding.id] = Place(start=0, end=len(text), exact=False)
            continue
        key = (finding.skill, finding.quote)
        start, end = found[min(taken[key], len(found) - 1)]
        taken[key] += 1
        places[finding.id] = Place(start=start, end=end, exact=True, repeated=len(found) > same_quote[key])
    return places


def highlight_of(finding: SavedFinding, place: Place) -> tuple[int, int]:
    """A gap alone is hard to see, so its highlight has the word on each side, as its quote does."""
    if finding.replacement is None:
        return place.start, place.end
    word_before = len(re.match(r"\S*", finding.quote).group())
    start = place.start - word_before
    return start, start + len(finding.quote)


def to_javascript(text: str, position: int) -> int:
    """The same position counted the way JavaScript does: in UTF-16 units, so an emoji is two."""
    return position + sum(ord(char) > 0xFFFF for char in text[:position])
