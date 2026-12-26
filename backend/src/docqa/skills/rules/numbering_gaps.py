"""Clause numbers in headings must run 1, 2, 3... with no gaps or repeats."""
from __future__ import annotations

import re

from docqa.models import Document, Finding, HouseStyle
from docqa.skills.rules.heading_styles import looks_like_fake_heading

SKILL = "numbering_gaps"
NUMBERED = re.compile(r"^(\d+)\.\s+\S")


def check(doc: Document, style: HouseStyle) -> list[Finding]:
    findings = []
    previous = 0
    for p in doc.paragraphs:
        # Fake headings count too: they still carry a clause number.
        if not (p.heading_level == 1 or looks_like_fake_heading(p)):
            continue
        match = NUMBERED.match(p.text.strip())
        if not match:
            continue
        number = int(match.group(1))
        expected = previous + 1
        if number != expected:
            if number == previous:
                issue = f"Clause number {number} is repeated."
            elif number > expected:
                issue = f"Numbering jumps from {previous} to {number}."
            else:
                issue = f"Numbering goes back from {previous} to {number}."
            findings.append(Finding(
                skill=SKILL,
                paragraph_index=p.index,
                quote=p.text.strip(),
                issue=issue,
                suggested_fix=f"Renumber this heading to {expected} and check later numbers "
                              "and cross-references.",
                severity="medium",
                confidence=1.0,
            ))
        previous = number  # continue from the actual number so one error is reported once
    return findings
