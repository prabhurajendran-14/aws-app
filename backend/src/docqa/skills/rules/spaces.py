"""Shared by the checks on spaces: finding the gaps in a text and describing a suggested edit."""
from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass

from docqa.models import Paragraph, SpaceFinding

NBSP = "\u00a0"
GAP = f"[ {NBSP}]+"  # tabs and line breaks are not part of a gap
CONTEXT = 60  # characters a rule may look at on each side; keeps very long paragraphs fast


@dataclass(frozen=True)
class SpaceEdit:
    """Replace text[start:end], which holds only spaces, with the replacement."""

    start: int  # position in Paragraph.text
    end: int
    replacement: str


def around(text: str, start: int, end: int) -> tuple[str, str]:
    return text[max(0, start - CONTEXT):start], text[end:end + CONTEXT]


def gaps(text: str) -> Iterator[tuple[int, int, str, str]]:
    """Every gap as (start, end, text on its left, text on its right)."""
    for match in re.finditer(GAP, text):
        yield match.start(), match.end(), *around(text, match.start(), match.end())


def to_finding(skill: str, paragraph: Paragraph, edit: SpaceEdit, issue: str,
               fix: str) -> SpaceFinding:
    """Quote the gap with the word on each side, exactly as in the document."""
    left, right = around(paragraph.text, edit.start, edit.end)
    before = re.search(r"\S*\Z", left).group()
    after = re.match(r"\S*", right).group()
    return SpaceFinding(
        skill=skill,
        paragraph_index=paragraph.index,
        quote=before + paragraph.text[edit.start:edit.end] + after,
        issue=issue,
        suggested_fix=fix,
        severity="low",
        confidence=1.0,
        start_position=edit.start,
        end_position=edit.end,
        replacement=edit.replacement,
    )
