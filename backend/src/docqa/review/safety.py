"""Safety checks: nothing may change except what a person approved.

check_fix, check_font and check_edits try a change on a copy of one paragraph, before it is offered.
same_words, same_document and checklist_again compare the whole corrected file with the
original, before it is downloaded.
"""
from __future__ import annotations

import copy
import io
import zipfile
from collections import Counter, defaultdict
from collections.abc import Sequence

from docx.oxml.ns import qn
from lxml import etree

from docqa.models import CheckChoices, Finding, SpaceFinding
from docqa.parser import read_document
from docqa.review.font_fix import cannot_change_font
from docqa.review.models import FontFix, Problem, SavedFinding, TextEdit
from docqa.review.word_text import (
    DOCUMENT_XML,
    FONT_NAMES,
    SIZE_CS,
    THEME_FONTS,
    CannotEdit,
    apply_edits,
    apply_font,
    characters,
    skeleton,
    text_of,
    visible_runs,
)
from docqa.skills.rules import (
    RULE_SKILLS,
    font_and_size,
    leftover_markup,
    numbering_gaps,
    run_checklist,
    run_rules,
)
from docqa.skills.rules.spaces import NBSP
from docqa.word_file import open_word

SPACES = {" ", NBSP}
MOVED_AWAY = "The text is no longer exactly where it was found."


def is_spaces(text: str) -> bool:
    return bool(text) and set(text) <= SPACES


def edited_text(text: str, edits: Sequence[TextEdit]) -> str:
    """The text after the edits. Worked out from the text alone, to compare with the Word file."""
    for edit in sorted(edits, key=lambda edit: (edit.start, edit.end), reverse=True):
        text = text[:edit.start] + edit.replacement + text[edit.end:]
    return text


def moved(position: int, edits: Sequence[TextEdit]) -> int:
    """Where a position is after the edits. Edits in the same paragraph only."""
    return position + sum(len(edit.replacement) - (edit.end - edit.start)
                          for edit in edits if edit.end <= position)


def place_after(start: int, end: int, edits: Sequence[TextEdit]) -> tuple[int, int]:
    """Where a place in a paragraph is after its edits. An edit across one of its ends belongs to it."""
    def growth(limit: int, include_insertion: bool) -> int:
        return sum(len(edit.replacement) - (edit.end - edit.start) for edit in edits
                   if edit.end <= limit and (include_insertion or edit.start < limit))

    over_start = next((edit for edit in edits if edit.start < start < edit.end), None)
    over_end = next((edit for edit in edits if edit.start < end < edit.end), None)
    new_start = (over_start.start if over_start else start) + growth(start, include_insertion=False)
    new_end = (over_end.start + len(over_end.replacement) if over_end else end) + growth(end, include_insertion=True)
    return new_start, new_end


def unchanged_parts(length: int, edits: Sequence[TextEdit]) -> list[tuple[int, int]]:
    """The stretches of a text of this length that no edit touches."""
    parts, start = [], 0
    for edit in sorted(edits, key=lambda edit: (edit.start, edit.end)):
        parts.append((start, edit.start))
        start = max(start, edit.end)
    return [*parts, (start, length)]


def changes_more_than_spaces(text: str, edit: TextEdit) -> bool:
    return edit.spaces_only and not (is_spaces(text[edit.start:edit.end]) and is_spaces(edit.replacement))


def has_font(p, font: FontFix) -> bool:
    """Every run of the fix has exactly the chosen font and size, and no theme font. Read from the
    XML and not from apply_font, so that a mistake there is noticed."""
    half_points = f"{font.size * 2:g}"
    runs = visible_runs(p)
    for number in font.runs:
        properties = runs[number].rPr
        fonts = properties.find(qn("w:rFonts")) if properties is not None else None
        if fonts is None or any(fonts.get(name) for name in THEME_FONTS):
            return False
        sizes = [properties.find(tag) for tag in (qn("w:sz"), SIZE_CS)]
        if (any(fonts.get(name) != font.font for name in FONT_NAMES)
                or any(size is None or size.get(qn("w:val")) != half_points for size in sizes)):
            return False
    return True


def keeps_look(before, after, font: FontFix | None = None) -> bool:
    """The same runs, links, tracked changes and formatting, except for the font of the fix."""
    runs = font.runs if font else ()
    return skeleton(before, runs) == skeleton(after, runs) and (font is None or has_font(after, font))


def keeps_formatting(before, after, edits: Sequence[TextEdit], font: FontFix | None = None) -> bool:
    """The same look, with every character outside the edits still in its own run. The text itself
    must already be right."""
    old, new = [char.run for char in characters(before)], [char.run for char in characters(after)]
    return keeps_look(before, after, font) and all(
        old[start:end] == new[moved(start, edits):moved(start, edits) + end - start]
        for start, end in unchanged_parts(len(old), edits))


def check_edits(p, edits: Sequence[TextEdit], fields_open: int = 0, font: FontFix | None = None) -> str | None:
    """Try the edits, and a font fix if there is one, on a copy of the paragraph. Returns why they
    are not safe, or None."""
    text = text_of(p)
    if any(changes_more_than_spaces(text, edit) for edit in edits):
        return "The suggested change is not only a change of spaces."

    trial = copy.deepcopy(p)
    try:
        apply_edits(trial, edits, fields_open)
    except CannotEdit as error:
        return str(error)
    if font:
        apply_font(trial, font)
    if text_of(trial) != edited_text(text, edits):
        return "The text after the change is not what was expected."
    if not keeps_formatting(p, trial, edits, font):
        return "The change would affect the formatting of other text."
    return None


def space_edit(finding: SavedFinding) -> TextEdit | None:
    """The change a finding on spaces suggests, or None for any other finding."""
    if finding.start_position is None or finding.end_position is None or finding.replacement is None:
        return None
    return TextEdit(finding_id=finding.id, paragraph_index=finding.paragraph_index,
                    start=finding.start_position, end=finding.end_position,
                    replacement=finding.replacement, spaces_only=True)


def is_in_place(text: str, finding: SavedFinding, edit: TextEdit) -> bool:
    """Whether the paragraph is unchanged and its quote surrounds the text to change."""
    if text != finding.context or not 0 <= edit.start <= edit.end <= len(text):
        return False
    if text[edit.start - 1:edit.start] in SPACES or text[edit.end:edit.end + 1] in SPACES:
        return False  # only a part of the gap
    first, last = max(0, edit.end - len(finding.quote)), edit.start
    return any(text.startswith(finding.quote, start) for start in range(first, last + 1))


def check_fix(p, finding: SavedFinding, fields_open: int = 0) -> str | None:
    """Why a suggested fix cannot be offered, or None when it is safe."""
    edit = space_edit(finding)
    if edit is None:
        return "The app has no exact correction for this."
    if not is_in_place(text_of(p), finding, edit):
        return MOVED_AWAY
    return check_edits(p, [edit], fields_open)


def check_font(p, finding: SavedFinding, fix: FontFix, fields_open: int = 0) -> str | None:
    """Why a font fix cannot be offered, or None when it is safe."""
    if text_of(p) != finding.context:
        return MOVED_AWAY
    if not fix.runs:
        return "The app found no text in the wrong font here."
    return cannot_change_font(p, fix.runs, fields_open) or check_edits(p, [], fields_open, fix)


# --- The whole document, before the download ---------------------------------------------

UNEXPLAINED = "No approved change explains this."


def in_paragraphs(edits: Sequence[TextEdit]) -> dict[int, list[TextEdit]]:
    grouped: dict[int, list[TextEdit]] = defaultdict(list)
    for edit in edits:
        grouped[edit.paragraph_index].append(edit)
    return grouped


def font_in_paragraph(fonts: Sequence[FontFix]) -> dict[int, FontFix]:
    """At most one for each paragraph, because the font check reports a paragraph once."""
    return {fix.paragraph_index: fix for fix in fonts}


def nearest(position: int, edits: Sequence[TextEdit]) -> TextEdit | None:
    """The edit at a position in the new text of a paragraph, or else the closest one."""
    def distance(edit: TextEdit) -> int:
        start = moved(edit.start, [other for other in edits if other is not edit])
        return max(start - position, position - (start + len(edit.replacement)), 0)
    return min(edits, key=distance, default=None)


def problem(check: str, message: str, index: int, original: str, new: str,
            cause: TextEdit | FontFix | None, position: int = 0) -> Problem:
    start, end = min(position, len(original)), len(original)
    if isinstance(cause, TextEdit):
        start, end = cause.start, cause.end
    elif cause:  # a font fix is about the whole paragraph
        start = 0
    return Problem(check=check, message=message if cause else f"{message} {UNEXPLAINED}",
                   finding_id=cause.finding_id if cause else None, paragraph_index=index,
                   start=start, end=end, original_text=original, new_text=new)


def first_difference(a: str, b: str) -> int:
    return next((i for i, (x, y) in enumerate(zip(a, b, strict=False)) if x != y), min(len(a), len(b)))


def changed_words(expected: str, new: str) -> tuple[int, int]:
    """The words of the new text from the first difference to the last. Where words are only gone, the
    word beside the gap. Empty when nothing is left."""
    if expected == new:
        return 0, 0
    start = first_difference(expected, new)
    room = min(len(expected), len(new)) - start
    end = len(new) - min(first_difference(expected[::-1], new[::-1]), room)
    while start > 0 and not new[start - 1].isspace():
        start -= 1
    while end < len(new) and not new[end].isspace():
        end += 1
    if not new[start:end].strip():
        return 0, 0
    return start, end


def paragraph_texts(data: bytes) -> list[str]:
    with open_word(data) as document:
        return [text_of(paragraph._p) for paragraph in document.paragraphs]


def same_words(original: bytes, corrected: bytes, edits: Sequence[TextEdit]) -> list[Problem]:
    """Every paragraph has its original text plus the accepted changes, and a fix for spaces
    changed nothing but spaces."""
    before, after = paragraph_texts(original), paragraph_texts(corrected)
    grouped = in_paragraphs(edits)
    problems = []
    for index, (old, new) in enumerate(zip(before, after, strict=False)):
        expected = edited_text(old, grouped[index])
        wrong = next((edit for edit in grouped[index] if changes_more_than_spaces(old, edit)), None)
        if wrong:
            problems.append(problem("same_words", "This fix changed more than spaces.", index, old, new, wrong))
        elif new != expected:
            position = first_difference(expected, new)
            problems.append(problem("same_words", "The text is not what the approved changes give.", index,
                                    old, new, nearest(position, grouped[index]), position))
    return problems


def same_document(original: bytes, corrected: bytes, edits: Sequence[TextEdit],
                  fonts: Sequence[FontFix] = ()) -> list[Problem]:
    """Nothing but the accepted text and fonts has changed: not the other formatting, the tables or
    the other parts."""
    with open_word(original) as document:
        before, old_size = document.element.body, (len(document.paragraphs), len(document.tables))
    try:
        with open_word(corrected) as document:
            after, new_size = document.element.body, (len(document.paragraphs), len(document.tables))
    except Exception:  # python-docx raises many kinds of error on broken files
        return [Problem(check="same_document", message=f"The corrected file does not open. {UNEXPLAINED}")]
    if old_size != new_size:
        return [Problem(check="same_document",
                        message=f"The number of paragraphs or tables has changed. {UNEXPLAINED}")]
    return [*changed_parts(original, corrected),
            *changed_formatting(before, after, in_paragraphs(edits), font_in_paragraph(fonts))]


def changed_parts(original: bytes, corrected: bytes) -> list[Problem]:
    with zipfile.ZipFile(io.BytesIO(original)) as old, zipfile.ZipFile(io.BytesIO(corrected)) as new:
        names = set(old.namelist()) | set(new.namelist())
        shared = set(old.namelist()) & set(new.namelist())
        changed = any(name not in shared or old.read(name) != new.read(name)
                      for name in names - {DOCUMENT_XML})
    if not changed:
        return []
    return [Problem(check="same_document",
                    message="A part of the file other than its text has changed, such as the styles, a "
                            f"header or a picture. {UNEXPLAINED}")]


def changed_formatting(before, after, grouped: dict[int, list[TextEdit]],
                       fonts: dict[int, FontFix]) -> list[Problem]:
    problems = []
    index = -1  # of the paragraph
    for old, new in zip(before, after, strict=False):
        is_paragraph = old.tag == qn("w:p")
        index += is_paragraph
        edits = grouped.get(index, []) if is_paragraph else []
        font = fonts.get(index) if is_paragraph else None
        if edits or font:
            # A wrong text is reported by same_words.
            same = text_of(new) != edited_text(text_of(old), edits) or keeps_formatting(old, new, edits, font)
        else:
            same = etree.tostring(old) == etree.tostring(new)
        if same:
            continue
        if is_paragraph:
            # With the right look, only a text edit can have moved words to other formatting.
            by_an_edit = edits and (font is None or keeps_look(old, new, font))
            problems.append(problem("same_document", "The formatting of this paragraph has changed.", index,
                                    text_of(old), text_of(new), edits[0] if by_an_edit else font))
        else:
            kind = "A table" if old.tag == qn("w:tbl") else "Another part of the document"
            problems.append(Problem(check="same_document", message=f"{kind} has changed. {UNEXPLAINED}"))
    return problems


def without_spaces(text: str) -> str:
    return "".join(text.split())


def checklist_again(corrected: bytes, edits: Sequence[TextEdit], findings: Sequence[SavedFinding],
                    choices: CheckChoices, fonts: Sequence[FontFix] = ()) -> list[Problem]:
    """The rule checks on the corrected copy: every accepted fix is gone, and nothing is new."""
    with open_word(corrected) as document:
        doc = read_document(document, "corrected")
    grouped, font_fixes = in_paragraphs(edits), font_in_paragraph(fonts)
    spaces = run_checklist(doc, choices.document_type)
    others = run_rules(doc, choices.house_style(), chosen_font=True)
    texts = [paragraph.text for paragraph in doc.paragraphs]
    return [*space_problems(spaces, grouped, font_fixes, findings, texts),
            *other_problems(others, grouped, font_fixes, findings, texts)]


def space_problems(found: Sequence[SpaceFinding], grouped: dict[int, list[TextEdit]],
                   fonts: dict[int, FontFix], findings: Sequence[SavedFinding], texts: list[str]) -> list[Problem]:
    left_alone = set()  # findings nobody accepted, at their new places
    for finding in findings:
        edits = grouped[finding.paragraph_index]
        if finding.start_position is not None and all(edit.finding_id != finding.id for edit in edits):
            left_alone.add((finding.skill, finding.paragraph_index, moved(finding.start_position, edits),
                            finding.replacement))
    problems = []
    for finding in found:
        index = finding.paragraph_index
        if (finding.skill, index, finding.start_position, finding.replacement) in left_alone:
            continue
        cause = nearest(finding.start_position, grouped[index])
        at_the_fix = cause and cause.spaces_only and finding.start_position == moved(
            cause.start, [edit for edit in grouped[index] if edit is not cause])
        message = (f'The fix is still needed: "{finding.quote}".' if at_the_fix
                   else f'There is a new problem at "{finding.quote}": {finding.issue}')
        problems.append(problem("checklist_again", message, index, original_text(findings, index) or texts[index],
                                texts[index], cause or fonts.get(index), finding.start_position))
    return problems


def original_text(findings: Sequence[SavedFinding], index: int) -> str | None:
    """The paragraph's text when it was checked. Every changed paragraph has a finding."""
    return next((finding.context for finding in findings if finding.paragraph_index == index), None)


def other_problems(found: Sequence[Finding], grouped: dict[int, list[TextEdit]],
                   fonts: dict[int, FontFix], findings: Sequence[SavedFinding], texts: list[str]) -> list[Problem]:
    # An accepted fix can change the spaces inside a quoted placeholder. That is not a new problem.
    # Neither is a font that was saved as "11.0 pt", as documents checked earlier have it.
    def key(finding: Finding | SavedFinding) -> tuple[str, int, str]:
        return finding.skill, finding.paragraph_index, without_spaces(font_and_size.short_sizes(finding.issue))

    known = Counter(key(finding) for finding in findings if finding.skill in RULE_SKILLS)
    problems = []
    for finding in found:
        index = finding.paragraph_index
        original = original_text(findings, index) or texts[index]
        if finding.skill == font_and_size.SKILL and index in fonts:  # even though it was there before
            problems.append(problem("checklist_again", f"The fix is still needed: {finding.issue}", index,
                                    original, texts[index], fonts[index]))
            continue
        if known[key(finding)]:
            known[key(finding)] -= 1
            continue
        if finding.issue in leftover_markup.ADDED_LATER:
            continue  # it was in the original: same_document notices a tracked change that a fix adds
        edits = grouped.get(index, [])
        if not edits and finding.skill == numbering_gaps.SKILL:  # an earlier heading can cause it
            earlier = max((other for other in grouped if other < index and grouped[other]), default=index)
            edits = grouped.get(earlier, [])
        position = max(texts[index].find(finding.quote), 0)
        problems.append(problem("checklist_again", f"There is a new problem: {finding.issue}", index,
                                original, texts[index], nearest(position, edits) or fonts.get(index), position))
    return problems
