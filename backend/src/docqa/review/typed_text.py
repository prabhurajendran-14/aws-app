"""Text the user types in place of highlighted words.

The new words are compared with the old ones, and only the parts that differ change. Each new
word then takes the place, and so the formatting, of the word it replaces. The spaces follow
the rules of the document: existing ones stay, new ones are set by the two checks on spaces.
"""
from __future__ import annotations

import difflib
import re
import unicodedata
from collections import Counter
from collections.abc import Sequence

from docqa.models import DocumentType
from docqa.review.models import Place, SavedFinding, TextEdit
from docqa.review.safety import edited_text, is_spaces, moved
from docqa.review.word_text import cannot_edit, characters
from docqa.skills.rules import non_breaking_spaces, placeholders, spacing
from docqa.skills.rules.spaces import GAP, SpaceEdit

MAX_TYPED = 500
PIECE = re.compile(rf"{GAP}|\w+|[^\w\s]|\s")  # a gap, a word, or one other character
ONE_LINE_ONLY = {"Cc", "Cs", "Zl", "Zp"}  # control characters, half characters and line separators
NOT_CHARACTERS = {"\ufffe", "\uffff"}  # not allowed in a Word file

Change = tuple[int, int, str]  # start, end, new text


class TypedTextError(ValueError):
    """The typed text cannot be used. The message is safe to show to the user."""


def cannot_type(p, place: Place, fields_open: int = 0) -> str | None:
    """Why the highlighted words cannot be typed over, or None."""
    if not place.exact:
        return "These words are not in the text in one piece."
    if place.repeated:
        return "These words appear more than once in the paragraph, so the place is not certain."
    return cannot_edit(characters(p, fields_open)[place.start:place.end])


def cleaned(typed: str) -> str:
    """The typed text with single ordinary spaces. The rules set the right ones afterwards."""
    typed = re.sub(GAP, " ", typed).strip(" ")
    if not typed:
        raise TypedTextError("The new text cannot be empty.")
    if len(typed) > MAX_TYPED:
        raise TypedTextError(f"The new text can have at most {MAX_TYPED} characters.")
    if any(unicodedata.category(char) in ONE_LINE_ONLY or char in NOT_CHARACTERS for char in typed):
        raise TypedTextError("The new text must be one line of ordinary text.")
    return typed


def trimmed(start: int, old: str, new: str) -> Change:
    """Leave out what both texts share at the start and the end."""
    shortest = min(len(old), len(new))
    head = next((i for i in range(shortest) if old[i] != new[i]), shortest)
    tail = next((i for i in range(shortest - head) if old[-1 - i] != new[-1 - i]), shortest - head)
    return start + head, start + len(old) - tail, new[head:len(new) - tail]


def differences(old: str, new: str) -> list[Change]:
    """The parts of the old text to replace. All gaps count as equal, so existing spaces stay."""
    before, after = PIECE.findall(old), PIECE.findall(new)
    before_keys = [" " if is_spaces(piece) else piece for piece in before]
    after_keys = [" " if is_spaces(piece) else piece for piece in after]
    starts = [0]
    for piece in before:
        starts.append(starts[-1] + len(piece))

    changes = []
    matcher = difflib.SequenceMatcher(None, before_keys, after_keys, autojunk=False)
    for kind, i, i_end, j, j_end in matcher.get_opcodes():
        if kind == "equal":
            continue
        same_shape = ([key == " " for key in before_keys[i:i_end]]
                      == [key == " " for key in after_keys[j:j_end]])
        if same_shape:  # word for word
            changes += [trimmed(starts[i + n], before[i + n], after[j + n]) for n in range(i_end - i)
                        if before_keys[i + n] != after_keys[j + n]]
        else:
            changes.append(trimmed(starts[i], "".join(before[i:i_end]), "".join(after[j:j_end])))
    return changes


def suggestions(text: str, document_type: DocumentType, is_heading: bool) -> list[SpaceEdit]:
    """What the two checks on spaces suggest for a paragraph."""
    found = non_breaking_spaces.suggest(text)
    return found if is_heading else found + spacing.suggest(text, document_type)


def with_right_spaces(text: str, edits: list[TextEdit], document_type: DocumentType,
                      is_heading: bool) -> list[TextEdit]:
    """Set the spaces inside the new text. Spaces outside it are not touched."""
    wanted = suggestions(edited_text(text, edits), document_type, is_heading)
    result = []
    for edit in edits:
        others = [other for other in edits if other is not edit]
        start = moved(edit.start, others)
        new = edit.replacement
        for space in sorted(wanted, key=lambda space: space.start, reverse=True):
            if start <= space.start and space.end <= start + len(edit.replacement):
                new = new[:space.start - start] + space.replacement + new[space.end - start:]
        result.append(edit.model_copy(update={"replacement": new}))
    return result


def refuse_new_problems(text: str, edits: list[TextEdit], document_type: DocumentType,
                        is_heading: bool) -> None:
    new_text = edited_text(text, edits)
    known = {(moved(space.start, edits), space.replacement)
             for space in suggestions(text, document_type, is_heading)}
    for space in suggestions(new_text, document_type, is_heading):
        if (space.start, space.replacement) not in known:
            left = re.search(r"\S*\Z", new_text[:space.start]).group()
            right = re.match(r"\S*", new_text[space.end:]).group()
            raise TypedTextError(f'With this text, the space in "{left} {right}" would be wrong, and it is '
                                 "outside the highlighted words.")

    def found(text: str) -> Counter[str]:
        return Counter(match.group() for pattern in placeholders.PATTERNS for match in pattern.finditer(text))
    for placeholder in found(new_text) - found(text):
        raise TypedTextError(f'This text contains a placeholder: "{placeholder}".')


def typed_edits(text: str, finding: SavedFinding, place: Place, typed: str,
                document_type: DocumentType, is_heading: bool) -> list[TextEdit]:
    """The edits that turn the highlighted words into the typed text."""
    old = text[place.start:place.end]
    changes = differences(old, cleaned(typed))
    if not changes:
        raise TypedTextError("This is the same text as before.")
    edits = []
    for start, end, new in changes:
        if start == end == 0:  # keep the formatting of the highlighted words, not of those before them
            end, new = 1, new + old[0]
        edits.append(TextEdit(finding_id=finding.id, paragraph_index=finding.paragraph_index,
                              start=place.start + start, end=place.start + end, replacement=new,
                              spaces_only=False))
    edits = with_right_spaces(text, edits, document_type, is_heading)
    refuse_new_problems(text, edits, document_type, is_heading)
    return edits


def final_text(text: str, place: Place, edits: Sequence[TextEdit]) -> str:
    """The highlighted words after the edits."""
    growth = len(edited_text(text, edits)) - len(text)
    return edited_text(text, edits)[place.start:place.end + growth]


def overlap(a: TextEdit, b: TextEdit) -> bool:
    """Whether two edits change the same characters. Edits that only touch do not."""
    if a.paragraph_index != b.paragraph_index:
        return False
    both_insert_here = a.start == a.end == b.start == b.end
    return both_insert_here or (a.start < b.end and b.start < a.end)
