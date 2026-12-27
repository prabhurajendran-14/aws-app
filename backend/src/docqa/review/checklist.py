"""The checklist beside the document: how each check went and how much is left to decide."""
from __future__ import annotations

from collections.abc import Collection, Sequence

from docqa.review.models import CheckState, ReviewFinding
from docqa.skills.llm import LLM_SKILLS, cross_references, defined_terms, party_names
from docqa.skills.rules import (
    font_and_size,
    heading_styles,
    leftover_markup,
    non_breaking_spaces,
    numbering_gaps,
    placeholders,
    spacing,
)

CHECKS = {  # in the order of the page
    non_breaking_spaces.SKILL: "Non-breaking spaces",
    spacing.SKILL: "Spacing",
    placeholders.SKILL: "Placeholders",
    font_and_size.SKILL: "Font and size",
    heading_styles.SKILL: "Heading styles",
    numbering_gaps.SKILL: "Clause numbers",
    leftover_markup.SKILL: "Tracked changes and comments",
    defined_terms.SKILL: "Defined terms",
    cross_references.SKILL: "Cross-references",
    party_names.SKILL: "Party names",
}


def check_states(findings: Sequence[ReviewFinding], failed_skills: Collection[str]) -> list[CheckState]:
    states = []
    for skill, name in CHECKS.items():
        found = [finding for finding in findings if finding.skill == skill]
        if skill in failed_skills:
            status = "not_checked"
        elif not found:
            status = "passed"
        elif any(finding.kind == "flag" for finding in found):
            status = "needs_you"
        else:
            status = "to_fix"
        states.append(CheckState(
            skill=skill, name=name, by_ai=skill in LLM_SKILLS, status=status, total=len(found),
            left=sum(finding.decision is None for finding in found)))
    return states
