"""One review, from the saved original and the history of decisions.

Nothing else is saved. The highlights, the fixes on offer and the corrected text are worked
out again on every call, so they can never disagree with the decisions.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Callable
from datetime import datetime

from docqa.review.decisions import DecisionRefused, current, possible_actions
from docqa.review.models import (
    Action,
    CheckedRun,
    Decision,
    DecisionRequest,
    HistoryEntry,
    ParagraphBlock,
    Problem,
    Result,
    Review,
    ReviewFinding,
    SavedFinding,
    TextEdit,
)
from docqa.review.places import blocks_of, place_findings
from docqa.review.safety import (
    check_edits,
    check_fix,
    checklist_again,
    same_document,
    same_words,
    space_edit,
)
from docqa.review.stores import OriginalStore, RunStore
from docqa.review.typed_text import cannot_type, final_text, overlap, typed_edits
from docqa.review.word_text import CannotEdit, corrected_docx, open_fields
from docqa.skills.llm import LLM_SKILLS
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
        edit = space_edit(finding)
        reason = None
        if edit and entry and entry.action in ("accept", "reject"):
            pass  # it was offered, so it has passed; the download checks accepted fixes again
        elif edit:
            reason = check_fix(p, finding, fields_open)
        elif finding.skill in LLM_SKILLS:
            reason = cannot_type(p, place, fields_open)
        is_fix = edit is not None and reason is None
        conflicts = self.conflicts([edit]) if is_fix and entry is None else []
        return ReviewFinding(
            **finding.model_dump(include={"id", "skill", "severity", "quote", "issue", "suggested_fix",
                                          "paragraph_index"}),
            uncertain=finding.route == "queued",
            start=place.start, end=place.end, exact=place.exact,
            kind="fix" if is_fix else "flag",
            after=re.sub(GAP, edit.replacement, finding.quote, count=1) if is_fix else None,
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
            run_id=self.run.run_id, document=self.run.document, blocks=self.blocks, findings=findings,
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
        raise DecisionRefused("Another accepted change covers the same text. Undo that one first.", finding_ids)

    def check_together(self, new: dict[int, list[TextEdit]]) -> None:
        """The new edits must also be safe together with every accepted one."""
        for edits in new.values():
            if conflicts := self.conflicts(edits):
                self.refuse_conflict(conflicts)
        new_in: dict[int, list[TextEdit]] = defaultdict(list)
        for edits in new.values():
            for edit in edits:
                new_in[edit.paragraph_index].append(edit)
        for index, edits in new_in.items():
            together = [*self.accepted_in[index], *edits]
            if reason := check_edits(self.paragraphs[index], together, self.fields_open[index]):
                raise DecisionRefused(reason, {edit.finding_id for edit in edits})


class ReviewService:
    def __init__(self, runs: RunStore, originals: OriginalStore, now: Callable[[], datetime]) -> None:
        self.runs = runs
        self.originals = originals
        self.now = now

    def open(self, run_id: str) -> OpenReview:
        run = self.runs.load(run_id)
        if run is None:
            raise RunNotFound(run_id)
        original = self.originals.read(run_id)
        if run.status == "rejected_input" or run.choices is None or original is None:
            raise ReviewUnavailable("This document cannot be reviewed, because it was refused or was "
                                    "checked before fixes could be approved. Upload it again.")
        return OpenReview(run, original, self.runs.history(run_id))

    def review(self, run_id: str) -> Review:
        return self.open(run_id).review()

    def document_name(self, run_id: str) -> str:
        run = self.runs.load(run_id)
        if run is None:
            raise RunNotFound(run_id)
        return run.document

    def history(self, run_id: str) -> list[HistoryEntry]:
        if self.runs.load(run_id) is None:
            raise RunNotFound(run_id)
        return self.runs.history(run_id)

    def preview(self, run_id: str, finding_id: int, text: str) -> str:
        """The final text for a typed replacement, to show before the user confirms."""
        return self.check_typed(self.open(run_id), finding_id, text)

    def check_typed(self, state: OpenReview, finding_id: int, text: str) -> str:
        state.check_actions("replace", [finding_id])
        finding = state.findings[finding_id]
        edits = state.typed(finding, text)
        state.check_together({finding_id: edits})
        return state.final_text(finding, edits)

    def decide(self, run_id: str, request: DecisionRequest) -> Review:
        """Save one decision for all the findings in the request, or for none of them."""
        state = self.open(run_id)
        text = None
        if request.action == "replace":
            text = self.check_typed(state, request.finding_ids[0], request.text or "")
        else:
            state.check_actions(request.action, request.finding_ids)
        if request.action == "accept":
            state.check_together({id: [space_edit(state.findings[id])] for id in request.finding_ids})
        self.runs.add(run_id, HistoryEntry(
            number=len(state.history) + 1, action=request.action, finding_ids=request.finding_ids,
            text=text, reviewer=request.reviewer, at=self.now().isoformat(timespec="seconds")))
        return self.review(run_id)

    def accepted_edits(self, run_id: str) -> list[TextEdit]:
        return self.open(run_id).accepted_edits()

    def corrected(self, run_id: str) -> tuple[Result, bytes | None]:
        """The corrected file, built from the original, and whether it is ready. No file when blocked."""
        state = self.open(run_id)
        corrected, problems = self.build(state)
        undecided = [id for id in state.findings if id not in state.decided]
        if problems:
            result = "blocked"
        else:
            result = "draft" if undecided or state.run.failed_skills else "ready"
        return Result(
            result=result, problems=problems, undecided=undecided,
            correct_in_word=[id for id in state.findings
                             if id in state.decided and state.decided[id].action == "correct_in_word"],
            checks_not_run=state.run.failed_skills, not_checked=state.run.not_checked,
        ), None if problems else corrected

    @staticmethod
    def build(state: OpenReview) -> tuple[bytes, list[Problem]]:
        edits = state.accepted_edits()
        try:
            corrected = corrected_docx(state.original, edits)
        except CannotEdit as error:
            return b"", [Problem(check="same_document", message=f"The file could not be built. {error}")]
        problems = same_document(state.original, corrected, edits)
        if not any(problem.paragraph_index is None for problem in problems):  # it opens and is complete
            problems = same_words(state.original, corrected, edits) + problems
        # A document that is already wrong would only give misleading results here.
        return corrected, problems or checklist_again(corrected, edits, state.run.findings, state.run.choices)
