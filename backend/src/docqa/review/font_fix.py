"""Which text of a paragraph gets the chosen font, and when a person must do it in Word."""
from __future__ import annotations

from collections.abc import Sequence

from docx.oxml.ns import qn

from docqa.fonts import FontReader
from docqa.models import HouseStyle
from docqa.review.word_text import cannot_reach, characters, visible_runs
from docqa.skills.rules.font_and_size import is_wrong

TRACKED_CHANGES = tuple(qn(f"w:{tag}") for tag in (
    "ins", "del", "moveFrom", "moveTo", "rPrChange", "pPrChange"))


def wrong_runs(p, fonts: FontReader, style: HouseStyle) -> tuple[int, ...]:
    """The runs with text in the wrong font or size. Spaces count too: words typed there later
    would get the wrong font."""
    found = []
    for number, r in enumerate(visible_runs(p)):
        font = fonts.of_run(r, p)
        if r.text and is_wrong(font.name or None, font.size, style):  # no name: it could not be read
            found.append(number)
    return tuple(found)


def cannot_change_font(p, runs: Sequence[int], fields_open: int = 0) -> str | None:
    """Why the font of these runs cannot be set, or None. One such run keeps the whole paragraph
    a flag, so that a paragraph is never half corrected."""
    if next(p.iter(*TRACKED_CHANGES), None) is not None:
        return "This paragraph has tracked changes."
    chars = [char for char in characters(p, fields_open) if char.run in runs]
    if any(char.in_field for char in chars):
        return ("Some of the wrong text is filled in by Word itself, such as an automatic cross-reference. "
                "Word could undo the change, so correct this paragraph in Word.")
    return next((reason for char in chars if (reason := cannot_reach(char))), None)
