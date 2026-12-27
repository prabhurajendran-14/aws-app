"""The font and size of the text, for drawing the document as it stands now."""
from __future__ import annotations

from collections.abc import Sequence

from docqa.fonts import FontReader
from docqa.review.models import FontFix, FontLook, FontPiece, ParagraphBlock, PlaceholderBlock
from docqa.review.places import blocks_of
from docqa.review.word_text import visible_runs
from docqa.word_file import open_word


def look_of(r, p, fonts: FontReader) -> FontLook:
    font = fonts.of_run(r, p)
    return FontLook(font=font.name or None, size=font.size)  # an unreadable name becomes None


def look_after(fix: FontFix) -> FontLook:
    return FontLook(font=fix.font, size=fix.size)


def font_pieces(p, fonts: FontReader, accepted: FontFix | None = None) -> list[FontPiece]:
    """The paragraph's text cut wherever the font or size changes. An accepted fix counts as made."""
    pieces: list[FontPiece] = []
    end = 0
    for number, r in enumerate(visible_runs(p)):
        length = len(r.text)
        if not length:
            continue
        look = look_after(accepted) if accepted and number in accepted.runs else look_of(r, p, fonts)
        start, end = end, end + length
        if pieces and (pieces[-1].font, pieces[-1].size) == (look.font, look.size):
            pieces[-1] = pieces[-1].model_copy(update={"end": end})
        else:
            pieces.append(FontPiece(start=start, end=end, font=look.font, size=look.size))
    return pieces


def with_fonts(blocks: Sequence[ParagraphBlock | PlaceholderBlock], paragraphs: Sequence, fonts: FontReader,
               accepted: Sequence[FontFix] = ()) -> list[ParagraphBlock | PlaceholderBlock]:
    fixes = {fix.paragraph_index: fix for fix in accepted}
    return [block.model_copy(update={"fonts": font_pieces(paragraphs[block.index], fonts, fixes.get(block.index))})
            if isinstance(block, ParagraphBlock) else block for block in blocks]


def read_shown(data: bytes) -> list[ParagraphBlock | PlaceholderBlock]:
    """The text and fonts of a Word file, as they are in that file."""
    with open_word(data) as document:
        return with_fonts(blocks_of(document), [paragraph._p for paragraph in document.paragraphs],
                          FontReader(document))


def look_before(p, fonts: FontReader, fix: FontFix) -> FontLook:
    """The look of the first wrong words, which are the ones that the finding is about."""
    runs = visible_runs(p)
    wrong = [runs[number] for number in fix.runs]
    return look_of(next((r for r in wrong if r.text.strip()), wrong[0]), p, fonts)
