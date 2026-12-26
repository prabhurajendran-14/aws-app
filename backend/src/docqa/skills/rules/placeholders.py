"""Unfilled placeholders such as [INSERT DATE], TBC or XX."""
from __future__ import annotations

import re

from docqa.models import Document, Finding, HouseStyle

SKILL = "placeholders"

PATTERNS = [
    re.compile(r"\[\s*INSERT[^\]]*\]", re.IGNORECASE),  # [INSERT DATE], [insert name]
    re.compile(r"\[\s*[●•]?\s*\]"),                       # [ ], [●]
    re.compile(r"\b(?:TBC|TBA|TBD)\b"),                   # to be confirmed / arranged / decided
    re.compile(r"\bX{2,}\b"),                             # XX, XXX
]


def check(doc: Document, style: HouseStyle) -> list[Finding]:
    findings = []
    for p in doc.paragraphs:
        for pattern in PATTERNS:
            for match in pattern.finditer(p.text):
                findings.append(Finding(
                    skill=SKILL,
                    paragraph_index=p.index,
                    quote=match.group(0),
                    issue=f"Unfilled placeholder \"{match.group(0)}\".",
                    suggested_fix="Replace the placeholder with the agreed value.",
                    severity="high",
                    confidence=1.0,
                ))
    return findings
