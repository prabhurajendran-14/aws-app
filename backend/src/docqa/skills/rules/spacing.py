"""Spacing between sentences and words, for the chosen document type.

US documents have two spaces after a sentence end, other documents have one. Any other run
of spaces becomes one. A full stop does not always end a sentence, so where the text could
be read either way, one and two spaces are both accepted. The rules and their examples are
in docs/specs/smart-checklist.md, section 4.
"""
from __future__ import annotations

import re

from docqa.models import Document, DocumentType, Finding
from docqa.skills.rules.non_breaking_spaces import KEYWORD, keeps_together
from docqa.skills.rules.spaces import GAP, NBSP, SpaceEdit, gaps, to_finding

SKILL = "spacing"

# How many spaces are right for a gap. The first is used when the gap has another number.
ONE, TWO, ONE_OR_TWO = (1,), (2,), (1, 2)

CLOSERS = r"[\"'”’»)\]]*"
OPENERS = "\"'“‘«(["
BLANK_LINE = re.compile(rf"_[_ {NBSP}]*(?:\Z|[\t\n])")  # By: ____
SENTENCE_END = re.compile(rf"(?P<mark>[.:?])(?P<closers>{CLOSERS})\Z")

# --- Full stops that do not end a sentence -----------------------------------------

NUMBER = r"\(?(?:\d{1,3}(?:\.\w{1,3})*|[A-Za-z]|[ivx]+|[IVX]+)\)?\."  # 1. 2.1. a. iv. (a).
LINE_START = rf"(?:\A|\n)[ {NBSP}]*"
ENDS_NUMBER = re.compile(rf"(?<!\w){NUMBER}\Z")  # quick to rule out, so it is tried first
PARAGRAPH_NUMBER = re.compile(rf"{LINE_START}{NUMBER}\Z")
# Section 1. The Supplier, or a list inside a paragraph: as follows: 1. The Supplier
POSSIBLE_NUMBER = re.compile(rf"(?:{LINE_START}{KEYWORD}{GAP}|[:;]\s*(?:(?:and|or)\s+)?){NUMBER}\Z")

NEVER_LAST = re.compile(
    r"\b(?i:e\.g|i\.e|eg|ie|viz|vs|cf|approx|est|tel|Mr|Mrs|Ms|Dr|Messrs|Prof|Gen|Rev|Hon)\.\Z")
SOMETIMES_LAST = re.compile(
    r"(?:\b(?i:Inc|Ltd|Co|Corp|Plc|Pty|Bros|Dept|Sr|Jr|St|Ave|al|etc"
    r"|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)"
    r"|(?<!\w)(?<!\w['’])[A-Za-z])\.\Z")  # an initial or a letter: J. U.S. p.m. Schedule B.
BEFORE_NUMBER = re.compile(
    r"\b(?P<word>(?i:Nos?|Arts?|Secs?|Cl|Paras?|pp?|Vol|Fig|Ex|Sch|App))\.\Z")
STARTS_LABEL = re.compile(r"(?:[A-Z]|[IVX]+|_+)(?!\w)|\[")  # App. B, Vol. II, No. ____, No. [●]
ELLIPSIS = re.compile(r"[.…\s]\.\Z")
LAST_WORD = 12  # characters that hold any abbreviation above; searching only these keeps it fast


def after_full_stop(left: str, right: str) -> tuple[int, ...]:
    """The right number of spaces between a full stop, without closing marks, and the next word."""
    last = left[-LAST_WORD:]
    number = ENDS_NUMBER.search(last)
    if NEVER_LAST.search(last) or (number and PARAGRAPH_NUMBER.search(left)):
        return ONE
    word = right.lstrip(OPENERS)
    abbreviation = BEFORE_NUMBER.search(last)
    if abbreviation and word[:1].isdigit():
        return ONE if abbreviation["word"][0].isupper() else ONE_OR_TWO  # a work of art. 5 people
    if abbreviation and STARTS_LABEL.match(right):
        return ONE_OR_TWO
    if SOMETIMES_LAST.search(last):
        return ONE if word[:1].islower() else ONE_OR_TWO
    if (number and POSSIBLE_NUMBER.search(left)) or ELLIPSIS.search(last) or right[0] == ".":
        return ONE_OR_TWO
    return TWO


def us_spaces(left: str, right: str) -> tuple[int, ...]:
    end = SENTENCE_END.search(left)
    if not end:
        return ONE
    if end["mark"] == ".":
        allowed = after_full_stop(left[:end.end("mark")], right)
        if allowed != TWO:
            return allowed
    if end["mark"] == ":" and BLANK_LINE.match(right):
        return ONE
    # A small letter suggests that the sentence goes on: asked "Is it due?" and left.
    if right[0].islower() and (end["mark"] == "." or end["closers"]):
        return ONE_OR_TWO
    return TWO


def suggest(text: str, document_type: DocumentType) -> list[SpaceEdit]:
    edits = []
    for start, end, left, right in gaps(text):
        if not right or right[0].isspace():
            continue  # the end of a line or paragraph, or a tab
        if start == 0:
            continue  # an indent made with spaces
        if NBSP in text[start:end]:
            continue  # someone chose a non-breaking space
        allowed = us_spaces(left, right) if document_type == "us" else ONE
        if end - start not in allowed and not keeps_together(left, right):
            edits.append(SpaceEdit(start, end, " " * allowed[0]))
    return edits


def describe(edit: SpaceEdit) -> tuple[str, str]:
    """The issue and the suggested fix, in words."""
    if len(edit.replacement) == 2:
        return ("A US document has two spaces after a full stop, colon or question mark.",
                "Use two spaces.")
    return "There is more than one space here.", "Use one space."


def check(doc: Document, document_type: DocumentType) -> list[Finding]:
    return [
        to_finding(SKILL, paragraph, edit, *describe(edit))
        for paragraph in doc.paragraphs if paragraph.is_body
        for edit in suggest(paragraph.text, document_type)
    ]
