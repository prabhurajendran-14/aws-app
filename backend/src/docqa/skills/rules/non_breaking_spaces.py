"""Words and numbers that must stay on one line need a non-breaking space between them.

Each rule looks at the text on the left and the right of one gap, starting with the cheaper
side, because a long document has a great many gaps. The rules and their examples are in
docs/specs/smart-checklist.md, section 3.
"""
from __future__ import annotations

import re

from docqa.models import Document, Finding
from docqa.skills.rules.spaces import GAP, NBSP, SpaceEdit, gaps, to_finding

SKILL = "non_breaking_spaces"

# --- References: Section 4, paragraph (a) ---------------------------------------

SINGULAR = (r"(?:article|section|subsection|clause|paragraph|subparagraph|exhibit|series|rule|title"
            r"|appendix|schedule)")
PLURAL = (r"(?:articles|sections|subsections|clauses|paragraphs|subparagraphs|exhibits|rules|titles"
          r"|appendices|appendixes|schedules)")
KEYWORD = rf"\b(?i:{PLURAL}|{SINGULAR})"
DETERMINER = r"\b(?i:the|this|that|a|an|each|every|any|such|its|their|our|your)"

ROMAN = r"(?=[IVXL])(?:XL|L?X{0,3})(?:IX|IV|V?I{0,3})"
LETTER_LABEL = r"\((?:[A-Za-z]|([a-z])\1|[ivx]+|[IVX]+)\)"  # (a), (aa), (iv)
NUMBER_LABEL = r"\(\d{1,3}\)"  # (2)
ANY_LETTER_LABEL = r"\((?:[A-Za-z]|[a-z]{2}|[ivx]+|[IVX]+)\)"  # looser, so it can be repeated in a pattern
LABEL = rf"(?:{ANY_LETTER_LABEL}|{NUMBER_LABEL})"
REFERENCE = rf"(?:\d[\w.]*(?:{LABEL})*|(?:{LABEL})+|(?:{ROMAN}|[A-Z])(?:{LABEL})*)"
SEPARATOR = r"\s*(?:,\s*(?:and\b|or\b|to\b)?|and\b|or\b|to\b|[-–])\s*"

AFTER_KEYWORD = re.compile(rf"{KEYWORD}\Z")
AFTER_ORDINARY_NOUN = re.compile(rf"(?:{DETERMINER}{GAP}{KEYWORD}|\b(?i:{PLURAL}))\Z")
AFTER_DETERMINED_NOUN = re.compile(rf"{DETERMINER}{GAP}{KEYWORD}\Z")
STARTS_REFERENCE = re.compile(rf"(?:\d(?![\d.,]*\s*%)|{LABEL}|(?:{ROMAN}|[A-Z])(?![\w'’]))")
STARTS_PRONOUN = re.compile(r"I(?!\w)")
IN_FIRST_REFERENCE = re.compile(rf"(?P<noun>{KEYWORD}){GAP}{REFERENCE}\Z")
IN_LATER_REFERENCE = re.compile(rf"{KEYWORD}{GAP}{REFERENCE}(?:{SEPARATOR}{REFERENCE})+\Z")

# --- Numbers and units: 30 days, thirty (30) days, 30 business days ----------------

PERIOD = rf"(?i:(?:(?:business|calendar|working){GAP})?(?:days?|weeks?|months?|years?|hours?))"
UNIT = rf"(?:{PERIOD}|(?i:million|billion)|times?)\b"  # "5 Times Square" is a place
# Always a quantity, even after a keyword: send Schedule 30 days before.
PERIOD_QUANTITY = re.compile(rf"\d[\d,.]*{GAP}(?:{PERIOD}|times)\b")
# A quantity only where a reference is unlikely. "time" is left out: clause 5 time is of the essence.
QUANTITY = re.compile(
    rf"\d[\d,.]*{GAP}(?!time\b)(?:{UNIT}|(?i:minutes?|business|calendar|working)\b)")
AFTER_NUMBER = re.compile(r"(?:(?<![A-Za-z\d])\d(?:[\d,.]*\d)?|(?<!\w)\(\d[\d,.]*\))\Z")
STARTS_UNIT = re.compile(UNIT)
STARTS_TIME = re.compile(r"time\b")

# --- Dates: January 5, 5 January ---------------------------------------------------

MONTH = (r"\b(?:January|February|March|April|May|June|July|August|September|October|November"
         r"|December)")
DAY = r"(?:3[01]|[12]\d|0?[1-9])(?:st|nd|rd|th)?"
AFTER_MONTH = re.compile(rf"{MONTH}\Z")
AFTER_DAY_AND_MONTH = re.compile(rf"(?<!\w){DAY}{GAP}{MONTH}\Z")
STARTS_DAY = re.compile(rf"{DAY}(?!\w|[.:]\d|,\d{{3}}\b)")
AFTER_DAY = re.compile(rf"(?<!\w)(?<!\d[.,:/]){DAY}\Z")
STARTS_MONTH = re.compile(rf"{MONTH}\b")

# --- Names and labels: Dr. Smith, (a) the Supplier, condition (1) is met -------------

AFTER_TITLE_WITH_STOP = re.compile(r"\b(?:Mr|Mrs|Ms|Dr)\.\Z")
AFTER_TITLE = re.compile(r"\b(?:Mr|Mrs|Ms|Dr)\Z")
AFTER_LABEL = re.compile(rf"(?<![\w)])(?:{LETTER_LABEL}|{NUMBER_LABEL})+\Z")
# A number in brackets is a label only after one of these words, or where a list item can start.
LABEL_WORD = rf"(?:{KEYWORD}|\b(?i:condition|item|part|point|step|note)(?i:s)?)"
BEFORE_NUMBER_LABEL = re.compile(
    rf"(?:{LABEL_WORD}{GAP}|(?:\A|[\n\t:;,.]|\b(?:and|or))\s*)\Z")
# A number in brackets after a number is a quantity: thirty (30) units, 30 (30) units.
NUMBER_WORD = (r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen"
               r"|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy"
               r"|eighty|ninety|hundred|thousand|million|billion|dozen)")
ENDS_NUMBER = re.compile(rf"(?:\b(?i:{NUMBER_WORD})|\d)[ {NBSP}]*\Z")
# Labels that name items instead of starting one: (a) and (b), (a) to (c).
BEFORE_NEXT_LABEL = re.compile(rf"(?:and|or)\b|to\s+{LABEL}")
AFTER_LABEL_SERIES = re.compile(rf"{LABEL}{SEPARATOR}(?:{LABEL})+\Z")
COPYRIGHT_YEAR = re.compile(r"\d{4}\b")


def is_reference(left: str, right: str) -> bool:
    """The gap between a keyword and its number, letter or label: Section | 4."""
    if not STARTS_REFERENCE.match(right) or not AFTER_KEYWORD.search(left):
        return False
    if PERIOD_QUANTITY.match(right):
        return False  # send Schedule 30 days before
    if AFTER_ORDINARY_NOUN.search(left) and QUANTITY.match(right):
        return False  # the schedule 10 minutes before
    return not (AFTER_DETERMINED_NOUN.search(left) and STARTS_PRONOUN.match(right))  # this Section I will


def number_is_in_reference(left: str, right: str) -> bool:
    """The number just before the gap belongs to a reference: clause 5 | time is of the essence."""
    first = IN_FIRST_REFERENCE.search(left)
    if first:
        number = left[first.end("noun"):].lstrip(f" {NBSP}")
        return is_reference(left[:first.end("noun")], f"{number} {right}")
    return bool(IN_LATER_REFERENCE.search(left) and STARTS_TIME.match(right))


def is_quantity(left: str, right: str) -> bool:
    return bool(STARTS_UNIT.match(right) and AFTER_NUMBER.search(left)
                and not number_is_in_reference(left, right))


def is_date(left: str, right: str) -> bool:
    if STARTS_DAY.match(right) and AFTER_MONTH.search(left):
        return not QUANTITY.match(right) and not AFTER_DAY_AND_MONTH.search(left)
    return bool(STARTS_MONTH.match(right) and AFTER_DAY.search(left)
                and not number_is_in_reference(left, right))


def is_name(left: str, right: str) -> bool:
    if AFTER_TITLE_WITH_STOP.search(left):
        return right[:1].isalpha()
    return bool(AFTER_TITLE.search(left)) and right[:1].isupper()


def is_bracketed_quantity(left: str, label: re.Match[str]) -> bool:
    """Whether the bracket holds a quantity and not a label: thirty (30) units."""
    return label.group()[1].isdigit() and bool(ENDS_NUMBER.search(left[:label.start()]))


def is_after_label(left: str, right: str) -> bool:
    """The gap after a single label: (a) | the Supplier, condition (1) | is met."""
    if not left.endswith(")") or not right or right[0].isspace() or BEFORE_NEXT_LABEL.match(right):
        return False
    label = AFTER_LABEL.search(left)
    if not label:
        return False
    if label.group()[1].isdigit() and not BEFORE_NUMBER_LABEL.search(left[:label.start()]):
        return False  # a loss of (25) compared with
    series = AFTER_LABEL_SERIES.search(left)
    if series and not is_bracketed_quantity(left, series):  # hire fifty (50), and (b) pay is no series
        return False
    return not (left.endswith("(c)") and COPYRIGHT_YEAR.match(right))


def keeps_together(left: str, right: str) -> bool:
    """Whether the gap between left and right must be a non-breaking space."""
    return (is_reference(left, right) or is_date(left, right) or is_name(left, right)
            or is_quantity(left, right) or is_after_label(left, right))


def suggest(text: str) -> list[SpaceEdit]:
    return [SpaceEdit(start, end, NBSP) for start, end, left, right in gaps(text)
            if text[start:end] != NBSP and keeps_together(left, right)]


def check(doc: Document) -> list[Finding]:
    return [
        to_finding(SKILL, paragraph, edit,
                   issue="These should stay on the same line, but an ordinary space lets them split.",
                   fix="Replace the space with one non-breaking space.")
        for paragraph in doc.paragraphs
        for edit in suggest(paragraph.text)
    ]
