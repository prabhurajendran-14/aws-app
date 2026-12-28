"""The data shapes of a review."""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

from docqa.models import CheckChoices, DocumentType, FontChoice, RunLog

Action = Literal["accept", "reject", "replace", "correct_in_word", "not_a_problem", "undo"]


class TextEdit(BaseModel, frozen=True):
    """Replace text[start:end] of one paragraph. Positions count characters the way Python does."""

    finding_id: int
    paragraph_index: int
    start: int
    end: int  # equal to start for an insertion
    replacement: str
    spaces_only: bool  # True for the checks on spaces, False for text the user typed


class FontFix(BaseModel, frozen=True):
    """Set the chosen font and size on some of the runs of one paragraph."""

    finding_id: int
    paragraph_index: int
    runs: tuple[int, ...]  # numbers in visible_runs(p)
    font: str
    size: float  # in points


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


class StoredFinding(SavedFinding):
    """Any finding of a check, also one that is not shown for a decision."""

    route: Literal["reported", "queued", "dismissed", "blocked"]
    block_reason: str | None = None


class CheckedRun(BaseModel):
    """A checked document, as far as a review needs it."""

    run_id: str
    timestamp: str  # when it was uploaded: ISO 8601, UTC
    document: str
    status: str
    choices: CheckChoices | None
    saved_ai_answers: bool = False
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


class RunRecord(BaseModel):
    """Everything that is saved about one document, except the file itself."""

    run_id: str
    uploaded_at: str  # ISO 8601, UTC
    check_started_at: str
    status: str  # checking, failed, rejected_input, needs_review or final
    document: str | None  # None: the text is deleted, and then there are no findings either
    choices: CheckChoices | None
    log: RunLog | None  # None until the check has finished
    findings: list[StoredFinding]  # in the order of the document
    history: list[HistoryEntry]  # oldest first


State = Literal["checking", "ready", "failed", "refused", "gone"]


class RunStatus(BaseModel):
    """What the page asks for while it waits."""

    state: State
    message: str | None  # for failed, refused and gone, to show to the user


class Deletion(BaseModel):
    state: Literal["gone", "deleting"]  # deleting: nobody can open it, but a part of it is still to be deleted


class Place(BaseModel):
    """Where a finding is highlighted in its paragraph."""

    start: int
    end: int
    exact: bool  # False: the words are not in the text, so the whole paragraph is highlighted
    repeated: bool = False  # the quote is in the paragraph more often than it was reported


class FontLook(BaseModel):
    """A font and its size. None: the document does not say, or it could not be read."""

    font: str | None  # as the document names it, so it can hold anything
    size: float | None  # in points


class FontPiece(FontLook):
    """A part of a paragraph's text that looks the same."""

    start: int
    end: int
    colour: str | None = None  # six hex digits. None: the normal colour, or not known
    bold: bool = False
    italic: bool = False


class ParagraphBlock(BaseModel):
    type: Literal["paragraph"] = "paragraph"
    index: int  # the paragraph_index that findings use
    text: str
    heading_level: int | None
    # The whole text in pieces, as it looks now: an accepted font fix counts. Positions are in text.
    fonts: list[FontPiece] = []


class PlaceholderBlock(BaseModel):
    """Stands where the document has something that the app does not read."""

    type: Literal["table", "not_shown"]
    rows: int | None = None  # tables only
    columns: int | None = None


class Decision(BaseModel):
    """The decision that counts now for one finding."""

    action: Action
    text: str | None
    reviewer: str
    at: str


class TextChange(BaseModel):
    """What the document now says instead of its original text[start:end]."""

    start: int
    end: int  # equal to start when text was added
    text: str


class ReviewFinding(BaseModel):
    """Everything the review screen needs to show one finding."""

    id: int
    skill: str
    severity: Literal["low", "medium", "high"]
    quote: str
    issue: str
    suggested_fix: str
    uncertain: bool  # the AI was not sure
    paragraph_index: int
    start: int
    end: int
    exact: bool
    highlight_start: int  # the same place, with the words around it when it is only spaces
    highlight_end: int
    kind: Literal["fix", "flag"]
    after: str | None  # the quote after the fix
    font_before: FontLook | None  # for a font fix only: the font of the wrong words
    font_after: FontLook | None
    changes: list[TextChange]  # what the accepted fix or typed text changed. Empty for anything else
    reason: str | None  # why no fix is offered, or why the words cannot be typed over
    actions: list[Action]  # what the user can do now
    conflicts_with: list[int]  # accepted changes to the same text
    decision: Decision | None


class CheckState(BaseModel):
    """One line of the checklist."""

    skill: str
    name: str  # for the user
    by_ai: bool
    # passed: nothing found. needs_you: at least one finding that only a person can solve.
    status: Literal["passed", "to_fix", "needs_you", "not_checked"]
    total: int
    left: int  # without a decision


class Review(BaseModel):
    run_id: str
    checked_at: str  # ISO 8601, UTC
    document: str
    document_type: DocumentType
    font: FontChoice
    saved_ai_answers: bool  # the sample document: its AI findings come from an earlier check
    checks: list[CheckState]  # every check, in the order of the page
    blocks: list[ParagraphBlock | PlaceholderBlock]
    findings: list[ReviewFinding]
    fixes_per_check: dict[str, int]  # what "Apply all rule fixes" would accept


class DecisionRequest(BaseModel):
    """One action on one or more findings. Accept all and undo all are lists too."""

    action: Action
    finding_ids: list[int] = Field(min_length=1)
    reviewer: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    text: str | None = None  # the typed text, for "replace" only

    @model_validator(mode="after")
    def is_well_formed(self) -> DecisionRequest:
        if len(set(self.finding_ids)) != len(self.finding_ids):
            raise ValueError("A finding is in the list twice.")
        if (self.action == "replace") != (self.text is not None):
            raise ValueError("Typed text belongs to a replacement, and a replacement needs it.")
        if self.action == "replace" and len(self.finding_ids) != 1:
            raise ValueError("Only one finding can be replaced at a time.")
        return self


class Original(BaseModel):
    """The uploaded document as it was, with its own fonts."""

    blocks: list[ParagraphBlock | PlaceholderBlock]


SafetyCheckName = Literal["same_words", "same_document", "checklist_again"]


class Problem(BaseModel):
    """Why the corrected document cannot be downloaded."""

    check: SafetyCheckName
    message: str
    finding_id: int | None = None  # the accepted change that caused it
    paragraph_index: int | None = None
    start: int | None = None  # in the original text of the paragraph
    end: int | None = None
    original_text: str | None = None  # of the whole paragraph
    new_text: str | None = None


class SafetyCheck(BaseModel):
    check: SafetyCheckName
    status: Literal["passed", "failed", "not_run"]


class Mark(BaseModel):
    """A place in the shown text that still needs a person, or that a safety check refused."""

    finding_id: int | None  # None: no accepted change explains the problem
    paragraph_index: int
    start: int
    end: int


class Result(BaseModel):
    """Whether the corrected document is ready, and what is left to do."""

    result: Literal["ready", "draft", "blocked"]
    problems: list[Problem]
    undecided: list[int]
    correct_in_word: list[int]
    checks_not_run: dict[str, str]
    not_checked: list[str]
    safety_checks: list[SafetyCheck]
    # Read from the corrected copy, or from the original when there is no complete copy.
    blocks: list[ParagraphBlock | PlaceholderBlock]
    marks: list[Mark]  # when blocked only what failed, otherwise the undecided and those to correct in Word
