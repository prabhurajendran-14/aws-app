"""Rule skills: exact checks written as plain Python.

Every rule skill has the same signature, check(doc, style) -> list[Finding],
so the workflow can run them all in a loop.
"""
from __future__ import annotations

from docqa.models import Document, DocumentType, Finding, HouseStyle
from docqa.skills.rules import (
    font_and_size,
    heading_styles,
    leftover_markup,
    non_breaking_spaces,
    numbering_gaps,
    placeholders,
    spacing,
)

RULE_SKILLS = {
    module.SKILL: module.check
    for module in (font_and_size, heading_styles, leftover_markup, numbering_gaps, placeholders)
}

# Checks that run only when the user has made their choices. They stay out of RULE_SKILLS
# because the evaluation labels do not cover them.
CHECKLIST_SKILLS = (non_breaking_spaces.SKILL, spacing.SKILL)


def run_rules(doc: Document, style: HouseStyle | None = None) -> list[Finding]:
    style = style or HouseStyle()
    findings: list[Finding] = []
    for check in RULE_SKILLS.values():
        findings.extend(check(doc, style))
    return findings


def run_checklist(doc: Document, document_type: DocumentType) -> list[Finding]:
    return non_breaking_spaces.check(doc) + spacing.check(doc, document_type)
