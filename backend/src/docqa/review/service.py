"""One review, from the saved original and the history of decisions.

Nothing else is saved. The highlights, the fixes on offer and the corrected text are worked
out again on every call, so they can never disagree with the decisions.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Callable, Collection, Mapping, Sequence
from datetime import datetime
from typing import get_args

from docqa.check_limits import LimitReached
from docqa.config import Limits
from docqa.fonts import FontReader
from docqa.review.checklist import check_states
from docqa.review.decisions import DecisionRefused, current, possible_actions
from docqa.review.font_fix import wrong_runs
from docqa.review.models import (
    Action,
    CheckedRun,
    Decision,
    DecisionRequest,
    FontFix,
    HistoryEntry,
    Mark,
    Original,
    ParagraphBlock,
    PlaceholderBlock,
    Problem,
    Result,
    Review,
    ReviewFinding,
    RunRecord,
    RunStatus,
    SafetyCheck,
    SafetyCheckName,
    SavedFinding,
    TextChange,
    TextEdit,
)
from docqa.review.places import blocks_of, highlight_of, place_findings
from docqa.review.report import checked_run, report_of
from docqa.review.safety import (
    changed_words,
    check_edits,
    check_fix,
    check_font,
    checklist_again,
    edited_text,
    place_after,
    same_document,
    same_words,
    space_edit,
)
from docqa.review.shown_fonts import look_after, look_before, read_shown, with_fonts
from docqa.review.state import CHECK_STOPPED, STILL_CHECKING, DocumentDeleted, is_forgotten, state_of, status_of
from docqa.review.stores import OriginalStore, RunStore
from docqa.review.text_look import LookReader
from docqa.review.typed_text import TypedTextError, cannot_type, final_text, overlap, typed_edits
from docqa.review.word_text import CannotEdit, corrected_docx, open_fields
from docqa.skills.llm import LLM_SKILLS
from docqa.skills.rules import font_and_size
from docqa.skills.rules.spaces import GAP
from docqa.word_file import open_word


class RunNotFound(Exception):
    """There is no run with this ID."""


class ReviewUnavailable(Exception):
    """The run exists, but has nothing to review. The message is safe to show to the user."""


class OpenReview:
    """The original, its findings and the decisions so far, all in memory."""

    def __init__(self, run: CheckedRun, original: bytes, history: list[HistoryEntry]) -> None:
        self.run = run
        self.original = original
        self.history = history
        self.decided = current(history)
        self.findings = {finding.id: finding for finding in run.findings}

        with open_word(original) as document:
            self.blocks = blocks_of(document)
            self.paragraphs = [paragraph._p for paragraph in document.paragraphs]
            self.fonts = FontReader(document)
            self.looks = LookReader(document, self.fonts)  # for drawing only
        self.font_fixes = self.find_font_fixes()  # finding ID -> its fix
        self.fields_open = open_fields(self.paragraphs)
        self.text_blocks = [block for block in self.blocks if isinstance(block, ParagraphBlock)]

        by_paragraph: dict[int, list[SavedFinding]] = defaultdict(list)
        for finding in run.findings:
            by_paragraph[finding.paragraph_index].append(finding)
        self.places = {}
        for index, findings in by_paragraph.items():
            self.places.update(place_findings(self.text_blocks[index].text, findings))

        self.accepted: dict[int, list[TextEdit]] = {}  # finding ID -> its edits
        for finding_id, entry in self.decided.items():
            finding = self.findings[finding_id]
            if entry.action == "accept" and (edit := space_edit(finding)):
                self.accepted[finding_id] = [edit]
            elif entry.action == "replace":
                self.accepted[finding_id] = self.typed(finding, entry.text or "")
        self.accepted_in: dict[int, list[TextEdit]] = defaultdict(list)  # paragraph -> its edits
        for edits in self.accepted.values():
            for edit in edits:
                self.accepted_in[edit.paragraph_index].append(edit)
        self.accepted_fonts = [fix for id, fix in self.font_fixes.items()
                               if id in self.decided and self.decided[id].action == "accept"]

    def find_font_fixes(self) -> dict[int, FontFix]:
        style = self.run.choices.house_style()
        return {finding.id: FontFix(
                    finding_id=finding.id, paragraph_index=finding.paragraph_index,
                    runs=wrong_runs(self.paragraphs[finding.paragraph_index], self.fonts, style),
                    font=style.body_font, size=style.body_size)
                for finding in self.run.findings if finding.skill == font_and_size.SKILL}

    def typed(self, finding: SavedFinding, text: str) -> list[TextEdit]:
        block = self.text_blocks[finding.paragraph_index]
        return typed_edits(block.text, finding, self.places[finding.id], text,
                           self.run.choices.document_type, block.heading_level is not None)

    def final_text(self, finding: SavedFinding, edits: list[TextEdit]) -> str:
        return final_text(self.text_blocks[finding.paragraph_index].text, self.places[finding.id], edits)

    def conflicts(self, edits: list[TextEdit]) -> list[int]:
        """The accepted changes that change the same text as these edits."""
        return sorted({accepted.finding_id for edit in edits
                       for accepted in self.accepted_in[edit.paragraph_index] if overlap(accepted, edit)})

    def describe(self, finding: SavedFinding) -> ReviewFinding:
        index = finding.paragraph_index
        place = self.places[finding.id]
        p, fields_open = self.paragraphs[index], self.fields_open[index]
        entry = self.decided.get(finding.id)
        edit, font = space_edit(finding), self.font_fixes.get(finding.id)
        reason = None
        if (edit or font) and entry and entry.action in ("accept", "reject"):
            pass  # it was offered, so it has passed; the download checks accepted fixes again
        elif edit:
            reason = check_fix(p, finding, fields_open)
        elif font:
            reason = check_font(p, finding, font, fields_open)
        elif finding.skill in LLM_SKILLS:
            reason = cannot_type(p, place, fields_open)
        is_fix = (edit or font) is not None and reason is None
        conflicts = self.conflicts([edit]) if edit and is_fix and entry is None else []
        highlight_start, highlight_end = highlight_of(finding, place)
        after, suggested_fix = None, finding.suggested_fix
        if is_fix and edit:
            after = re.sub(GAP, edit.replacement, finding.quote, count=1)
        elif is_fix:  # no word changes, so the sentence says what does
            after = finding.quote
            suggested_fix = f"Set the wrong text in this paragraph to {font.font} {font.size:g} pt."
        return ReviewFinding(
            **finding.model_dump(include={"id", "skill", "severity", "quote", "paragraph_index"}),
            issue=font_and_size.short_sizes(finding.issue),  # saved as "11.0 pt" in older documents
            suggested_fix=suggested_fix,
            uncertain=finding.route == "queued",
            start=place.start, end=place.end, exact=place.exact,
            highlight_start=highlight_start, highlight_end=highlight_end,
            kind="fix" if is_fix else "flag",
            after=after,
            font_before=look_before(p, self.fonts, font) if is_fix and font else None,
            font_after=look_after(font) if is_fix and font else None,
            changes=[TextChange(start=edit.start, end=edit.end, text=edit.replacement)
                     for edit in self.accepted.get(finding.id, [])],
            reason=reason,
            actions=possible_actions(finding.skill, is_fix, reason is None, entry is not None, bool(conflicts)),
            conflicts_with=conflicts,
            decision=Decision(**entry.model_dump(include=set(Decision.model_fields))) if entry else None,
        )

    def accepted_edits(self) -> list[TextEdit]:
        return [edit for edits in self.accepted.values() for edit in edits]

    def review(self) -> Review:
        findings = [self.describe(finding) for finding in self.run.findings]
        return Review(
            run_id=self.run.run_id, checked_at=self.run.timestamp, document=self.run.document,
            document_type=self.run.choices.document_type, font=self.run.choices.font,
            saved_ai_answers=self.run.saved_ai_answers,
            checks=check_states(findings, self.run.failed_skills), findings=findings,
            blocks=with_fonts(self.blocks, self.paragraphs, self.looks, self.accepted_fonts),
            fixes_per_check=dict(Counter(f.skill for f in findings if "accept" in f.actions)))

    # --- Refusing a decision ----------------------------------------------------------

    def check_actions(self, action: Action, finding_ids: list[int]) -> None:
        """Every finding must allow the action. Raises DecisionRefused for those that do not."""
        unknown = [id for id in finding_ids if id not in self.findings]
        if unknown:
            raise DecisionRefused("This finding is not part of this document.", unknown)
        described = [self.describe(self.findings[id]) for id in finding_ids]
        refused = [finding for finding in described if action not in finding.actions]
        if not refused:
            return
        first = refused[0]
        if action == "undo":
            message = "There is no decision to undo."
        elif first.decision:
            message = "This has already been decided. Undo that first."
        elif first.conflicts_with:
            self.refuse_conflict(first.conflicts_with)
        else:
            message = first.reason or "This action is not possible for this finding."
        raise DecisionRefused(message, [finding.id for finding in refused])

    def refuse_conflict(self, finding_ids: list[int]) -> None:
        raise DecisionRefused("Another approved change covers the same text. Undo that one first.", finding_ids)

    def check_together(self, new: dict[int, list[TextEdit]], new_fonts: Sequence[FontFix] = ()) -> None:
        """The new changes must also be safe together with every accepted one."""
        for edits in new.values():
            if conflicts := self.conflicts(edits):
                self.refuse_conflict(conflicts)
        new_in: dict[int, list[TextEdit]] = defaultdict(list)
        for edits in new.values():
            for edit in edits:
                new_in[edit.paragraph_index].append(edit)
        fonts = {fix.paragraph_index: fix for fix in [*self.accepted_fonts, *new_fonts]}
        added = [*(edit for edits in new.values() for edit in edits), *new_fonts]
        for index in sorted({change.paragraph_index for change in added}):
            together = [*self.accepted_in[index], *new_in[index]]
            if reason := check_edits(self.paragraphs[index], together, self.fields_open[index], fonts.get(index)):
                raise DecisionRefused(reason, {c.finding_id for c in added if c.paragraph_index == index})


class ReviewService:
    def __init__(self, runs: RunStore, originals: OriginalStore, now: Callable[[], datetime],
                 tour: Limits | None = None) -> None:
        """tour: set for a visitor without the access code. Then only sample documents exist, with these limits."""
        self.runs = runs
        self.originals = originals
        self.now = now
        self.tour = tour

    def any_record(self, run_id: str) -> RunRecord:
        """A run, also while it is being checked, and after its document is deleted."""
        record = self.runs.record(run_id)
        if record is None or is_forgotten(record, self.now()):
            raise RunNotFound(run_id)
        if self.tour and not (record.log and record.log.saved_ai_answers):
            raise RunNotFound(run_id)
        return record

    def record(self, run_id: str) -> RunRecord:
        """A run whose check has finished. Everything that shows text asks here first. So a deleted document, and
        one that is older than a day, is refused here, whatever is still stored of it."""
        record = self.any_record(run_id)
        state = state_of(record, self.now())
        if state == "gone":
            raise DocumentDeleted(run_id)
        if state == "checking":
            raise ReviewUnavailable(STILL_CHECKING)
        if state == "failed":
            raise ReviewUnavailable(CHECK_STOPPED)
        return record

    def status(self, run_id: str) -> RunStatus:
        return status_of(self.any_record(run_id), self.now())

    def failed_check(self, run_id: str) -> RunRecord:
        """The run, if its document may be checked again."""
        record = self.any_record(run_id)
        state = state_of(record, self.now())
        if state == "gone":
            raise DocumentDeleted(run_id)
        if state == "checking":
            raise ReviewUnavailable(STILL_CHECKING)
        if state == "ready":
            raise ReviewUnavailable("This document has already been checked.")
        if state == "refused":
            raise ReviewUnavailable("This document cannot be checked again, because it was refused. "
                                    "Upload another document.")
        if self.originals.read(run_id) is None:
            raise RunNotFound(run_id)  # the server stopped before the file was saved
        return record

    def check_again(self, record: RunRecord) -> str:
        """Notes that a failed check begins again, and gives the time that names the new check."""
        # With its microseconds, so that two checks of one document never have the same name.
        started = self.now().isoformat()
        if not self.runs.restart(record.run_id, record.check_started_at, started):
            raise ReviewUnavailable(STILL_CHECKING)  # someone else was first
        return started

    def open(self, run_id: str) -> OpenReview:
        record = self.record(run_id)
        original = self.originals.read(run_id)
        if (record.status == "rejected_input" or record.choices is None or record.document is None
                or original is None):
            raise ReviewUnavailable("This document cannot be reviewed, because it was refused or was "
                                    "checked before fixes could be approved. Upload it again.")
        return OpenReview(checked_run(record), original, record.history)

    def review(self, run_id: str) -> Review:
        return self.open(run_id).review()

    def original(self, run_id: str) -> Original:
        """The document before any change. Nothing is built for it."""
        state = self.open(run_id)
        return Original(blocks=with_fonts(state.blocks, state.paragraphs, state.looks))

    def report(self, run_id: str) -> dict:
        return report_of(self.record(run_id))

    def document_name(self, run_id: str) -> str:
        return self.record(run_id).document or "document.docx"

    def history(self, run_id: str) -> list[HistoryEntry]:
        """Every decision. Once the document is deleted, without the typed text."""
        record = self.any_record(run_id)
        if state_of(record, self.now()) == "gone":
            return [entry.model_copy(update={"text": None}) for entry in record.history]
        return self.record(run_id).history

    def preview(self, run_id: str, finding_id: int, text: str) -> str:
        """The final text for a typed replacement, to show before the user confirms."""
        return self.check_typed(self.open(run_id), finding_id, text)

    def check_typed(self, state: OpenReview, finding_id: int, text: str) -> str:
        state.check_actions("replace", [finding_id])
        if self.tour and len(text) > self.tour.max_tour_characters:
            raise TypedTextError(
                f"In the tour, your wording can have at most {self.tour.max_tour_characters} characters.")
        finding = state.findings[finding_id]
        edits = state.typed(finding, text)
        state.check_together({finding_id: edits})
        return state.final_text(finding, edits)

    def decide(self, run_id: str, request: DecisionRequest) -> Review:
        """Save one decision for all the findings in the request, or for none of them."""
        state = self.open(run_id)
        if self.tour and len(state.history) >= self.tour.max_tour_decisions:
            raise LimitReached(f"This tour has reached its {self.tour.max_tour_decisions} decisions. All of them are "
                               "saved. Start a new tour, or enter the access code.")
        text = None
        if request.action == "replace":
            text = self.check_typed(state, request.finding_ids[0], request.text or "")
        else:
            state.check_actions(request.action, request.finding_ids)
        if request.action == "accept":
            state.check_together(
                {id: [edit] for id in request.finding_ids if (edit := space_edit(state.findings[id]))},
                [state.font_fixes[id] for id in request.finding_ids if id in state.font_fixes])
        self.runs.add(run_id, HistoryEntry(
            number=len(state.history) + 1, action=request.action, finding_ids=request.finding_ids,
            text=text, reviewer=request.reviewer, at=self.now().isoformat(timespec="seconds")))
        return self.review(run_id)

    def accepted_edits(self, run_id: str) -> list[TextEdit]:
        return self.open(run_id).accepted_edits()

    def corrected(self, run_id: str) -> tuple[Result, bytes | None]:
        """The corrected file, built from the original, and whether it is ready. No file when blocked."""
        state = self.open(run_id)
        corrected, problems, safety_checks = self.build(state)
        undecided = [id for id in state.findings if id not in state.decided]
        if problems:
            result = "blocked"
        else:
            result = "draft" if undecided or state.run.failed_skills else "ready"
        correct_in_word = [id for id in state.findings
                           if id in state.decided and state.decided[id].action == "correct_in_word"]
        is_complete = all(problem.paragraph_index is not None for problem in problems)
        blocks = read_shown(corrected) if is_complete else with_fonts(state.blocks, state.paragraphs, state.looks)
        return Result(
            result=result, problems=problems, undecided=undecided, correct_in_word=correct_in_word,
            checks_not_run=state.run.failed_skills, not_checked=state.run.not_checked,
            safety_checks=safety_checks, blocks=blocks,
            marks=marks_of(state, blocks, state.accepted_in if is_complete else {}, problems,
                           sorted([*undecided, *correct_in_word])),
        ), None if problems else corrected

    @staticmethod
    def build(state: OpenReview) -> tuple[bytes, list[Problem], list[SafetyCheck]]:
        """The copy, what is wrong with it, and how each safety check ended."""
        edits, fonts = state.accepted_edits(), state.accepted_fonts
        try:
            corrected = corrected_docx(state.original, edits, fonts)
        except CannotEdit as error:
            problems = [Problem(check="same_document", message=f"The file could not be built. {error}")]
            return b"", problems, checks_run(problems, ["same_document"])
        problems = same_document(state.original, corrected, edits, fonts)
        ran: list[SafetyCheckName] = ["same_document"]
        if not any(problem.paragraph_index is None for problem in problems):  # it opens and is complete
            problems = same_words(state.original, corrected, edits) + problems
            ran.append("same_words")
        if not problems:  # a document that is already wrong would only give misleading results here
            problems = checklist_again(corrected, edits, state.run.findings, state.run.choices, fonts)
            ran.append("checklist_again")
        return corrected, problems, checks_run(problems, ran)


def checks_run(problems: Sequence[Problem], ran: Collection[SafetyCheckName]) -> list[SafetyCheck]:
    failed = {problem.check for problem in problems}
    return [SafetyCheck(check=check, status="failed" if check in failed else "passed" if check in ran else "not_run")
            for check in get_args(SafetyCheckName)]


def marks_of(state: OpenReview, blocks: Sequence[ParagraphBlock | PlaceholderBlock],
             edits_in: Mapping[int, list[TextEdit]], problems: Sequence[Problem],
             open_ids: Sequence[int]) -> list[Mark]:
    """The places to mark in the shown text. edits_in: the changes that this text has."""
    lengths = {block.index: len(block.text) for block in blocks if isinstance(block, ParagraphBlock)}

    def mark(finding_id: int | None, index: int, start: int, end: int, is_new: bool = False) -> Mark:
        if not is_new:  # a place in the original text
            start, end = place_after(start, end, edits_in.get(index, []))
        start, end = min(start, lengths[index]), min(end, lengths[index])
        if start >= end:  # the words are gone, so the whole paragraph is marked
            start, end = 0, lengths[index]
        return Mark(finding_id=finding_id, paragraph_index=index, start=start, end=end)

    if not problems:
        return [mark(id, state.findings[id].paragraph_index, *highlight_of(state.findings[id], state.places[id]))
                for id in open_ids]
    marks = []
    for problem in problems:
        index = problem.paragraph_index
        if index is None:
            continue
        cause = state.findings.get(problem.finding_id) if problem.finding_id is not None else None
        original, new = problem.original_text or "", problem.new_text or ""
        expected = edited_text(original, edits_in.get(index, []))
        if new != expected:  # these words are wrong, wherever the change that caused it is
            marks.append(mark(problem.finding_id, index, *changed_words(expected, new), is_new=True))
        elif cause is not None and cause.paragraph_index == index:
            marks.append(mark(cause.id, index, *highlight_of(cause, state.places[cause.id])))
        else:  # the cause is in another paragraph, or not known
            marks.append(mark(problem.finding_id, index, 0, len(original)))
    return marks
