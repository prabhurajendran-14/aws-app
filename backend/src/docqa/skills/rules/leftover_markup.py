"""Tracked changes, comments and highlighting must not be left in a final document."""
from __future__ import annotations

from docqa.models import Document, Finding, HouseStyle

SKILL = "leftover_markup"
MOVED_AWAY = "Unaccepted tracked move: the text was moved away from here."
MOVED_HERE = "Unaccepted tracked move: the text was moved here."
REFORMATTED = "Unaccepted tracked formatting change."
ADDED_LATER = (MOVED_AWAY, MOVED_HERE, REFORMATTED)  # not in the findings of documents checked earlier


def finding(index: int, quote: str, issue: str, fix: str) -> Finding:
    return Finding(skill=SKILL, paragraph_index=index, quote=quote, issue=issue,
                   suggested_fix=fix, severity="high", confidence=1.0)


def check(doc: Document, style: HouseStyle) -> list[Finding]:
    findings = []
    for p in doc.paragraphs:
        for texts, issue in (
            (p.inserted_text, "Unaccepted tracked insertion."),
            (p.deleted_text, "Unaccepted tracked deletion."),
            (p.moved_away_text, MOVED_AWAY),
            (p.moved_here_text, MOVED_HERE),
            (p.reformatted_text, REFORMATTED),
        ):
            for text in texts:
                if text.strip():
                    findings.append(finding(p.index, text.strip(), issue, "Accept or reject the tracked change."))
        if p.comments:
            findings.append(finding(p.index, p.text.strip() or "(comment)",
                                    f"Comment left in the document: \"{p.comments[0]}\"",
                                    "Resolve and delete the comment."))
        highlighted = "".join(run.text for run in p.runs if run.highlight).strip()
        if highlighted:
            findings.append(finding(p.index, highlighted, "Highlighting left in the text.",
                                    "Remove the highlight."))
    return findings
