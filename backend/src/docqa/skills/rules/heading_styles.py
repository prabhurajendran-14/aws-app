"""Headings must use Heading styles, not bold body text."""
from __future__ import annotations

import re

from docqa.models import Document, Finding, HouseStyle, Paragraph

SKILL = "heading_styles"
MAX_HEADING_WORDS = 12
# https://..., www..., or a name with a common ending. The ending is in small letters, so that
# "ASP.NET Services" is not taken for an address.
WEB_ADDRESS = re.compile(r"(?i:https?://|\bwww\.)\S|\b[\w-]+\.(?:com|org|net|edu|gov|info|biz|io|eu|uk)\b")


def looks_like_fake_heading(paragraph: Paragraph) -> bool:
    """Short, all-bold body paragraph with no closing full stop and no web address."""
    text = paragraph.text.strip()
    runs_with_text = [run for run in paragraph.runs if run.text.strip()]
    return (
        paragraph.is_body
        and bool(runs_with_text)
        and all(run.bold for run in runs_with_text)
        and len(text.split()) <= MAX_HEADING_WORDS
        and not text.endswith((".", ":", ";"))
        and not WEB_ADDRESS.search(text)
    )


def check(doc: Document, style: HouseStyle) -> list[Finding]:
    return [
        Finding(
            skill=SKILL,
            paragraph_index=paragraph.index,
            quote=paragraph.text.strip(),
            issue="This looks like a heading but is bold body text, so it will not appear "
                  "in the navigation pane or table of contents.",
            suggested_fix="Apply the correct Heading style and remove the manual bold.",
            severity="medium",
            confidence=1.0,
        )
        for paragraph in doc.paragraphs
        if looks_like_fake_heading(paragraph)
    ]
