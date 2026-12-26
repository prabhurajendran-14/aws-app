"""The data shapes of a review."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from docqa.models import CheckChoices

Action = Literal["accept", "reject", "replace", "correct_in_word", "not_a_problem", "undo"]


class TextEdit(BaseModel, frozen=True):
    """Replace text[start:end] of one paragraph. Positions count characters the way Python does."""

    finding_id: int
    paragraph_index: int
    start: int
    end: int  # equal to start for an insertion
    replacement: str
    spaces_only: bool  # True for the checks on spaces, False for text the user typed


class SavedFinding(BaseModel):
    """One finding as it was saved when the document was checked."""

    id: int
    route: Literal["reported", "queued"]
    skill: str
    paragraph_index: int
    quote: str
    issue: str
    suggested_fix: str
    severity: Literal["low", "medium", "high"]
    confidence: float
    context: str | None  # the paragraph's text
    start_position: int | None = None
    end_position: int | None = None
    replacement: str | None = None


class CheckedRun(BaseModel):
    """A checked document, as far as a review needs it."""

    run_id: str
    document: str
    status: str
    choices: CheckChoices | None
    failed_skills: dict[str, str]
    not_checked: list[str]
    findings: list[SavedFinding]


class HistoryEntry(BaseModel):
    """One decision by one person. Accepting many fixes at once is one entry."""

    number: int  # 1, 2, 3... within the run
    action: Action
    finding_ids: list[int]
    text: str | None = None  # the final text of a typed replacement
    reviewer: str
    at: str  # ISO 8601, UTC


class Place(BaseModel):
    """Where a finding is highlighted in its paragraph."""

    start: int
    end: int
    exact: bool  # False: the words are not in the text, so the whole paragraph is highlighted
    repeated: bool = False  # the quote is in the paragraph more often than it was reported


class ParagraphBlock(BaseModel):
    type: Literal["paragraph"] = "paragraph"
    index: int  # the paragraph_index that findings use
    text: str
    heading_level: int | None


class PlaceholderBlock(BaseModel):
    """Stands where the document has something that the app does not read."""

    type: Literal["table", "not_shown"]
    rows: int | None = None  # tables only
    columns: int | None = None
