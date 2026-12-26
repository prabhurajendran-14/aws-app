"""Safety checks: nothing may change except what a person approved."""
from __future__ import annotations

import copy
from collections.abc import Sequence

from docqa.review.models import SavedFinding, TextEdit
from docqa.review.word_text import CannotEdit, apply_edits, characters, skeleton, text_of
from docqa.skills.rules.spaces import NBSP

SPACES = {" ", NBSP}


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


def unchanged_parts(length: int, edits: Sequence[TextEdit]) -> list[tuple[int, int]]:
    """The stretches of a text of this length that no edit touches."""
    parts, start = [], 0
    for edit in sorted(edits, key=lambda edit: (edit.start, edit.end)):
        parts.append((start, edit.start))
        start = max(start, edit.end)
    return [*parts, (start, length)]


def check_edits(p, edits: Sequence[TextEdit], fields_open: int = 0) -> str | None:
    """Try the edits on a copy of the paragraph. Returns why they are not safe, or None."""
    before = characters(p, fields_open)
    text = "".join(char.value for char in before)
    for edit in edits:
        if edit.spaces_only and not (is_spaces(text[edit.start:edit.end]) and is_spaces(edit.replacement)):
            return "The suggested change is not only a change of spaces."

    trial = copy.deepcopy(p)
    try:
        apply_edits(trial, edits, fields_open)
    except CannotEdit as error:
        return str(error)
    after = characters(trial, fields_open)
    if "".join(char.value for char in after) != edited_text(text, edits):
        return "The text after the change is not what was expected."
    runs_before, runs_after = [char.run for char in before], [char.run for char in after]
    same_runs = all(
        runs_before[start:end] == runs_after[moved(start, edits):moved(start, edits) + end - start]
        for start, end in unchanged_parts(len(before), edits))
    if not same_runs or skeleton(trial) != skeleton(p):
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
        return "The text is no longer exactly where it was found."
    return check_edits(p, [edit], fields_open)
