"""Which decisions are possible, and what the history adds up to."""
from __future__ import annotations

from collections.abc import Iterable, Sequence

from docqa.review.models import Action, HistoryEntry
from docqa.skills.llm import LLM_SKILLS


class DecisionRefused(Exception):
    """The decision was not saved. The message is safe to show to the user."""

    def __init__(self, message: str, finding_ids: Iterable[int]) -> None:
        super().__init__(message)
        self.finding_ids = sorted(finding_ids)


def current(history: Sequence[HistoryEntry]) -> dict[int, HistoryEntry]:
    """The decision that counts now for each finding, after every undo."""
    decided: dict[int, HistoryEntry] = {}
    for entry in history:
        for finding_id in entry.finding_ids:
            if entry.action == "undo":
                decided.pop(finding_id, None)
            else:
                decided[finding_id] = entry
    return decided


def possible_actions(skill: str, is_fix: bool, can_type: bool, is_decided: bool,
                     has_conflict: bool) -> list[Action]:
    if is_decided:
        return ["undo"]
    if is_fix:
        return ["reject"] if has_conflict else ["accept", "reject"]
    typing: list[Action] = ["replace"] if skill in LLM_SKILLS and can_type else []
    return [*typing, "correct_in_word", "not_a_problem"]
