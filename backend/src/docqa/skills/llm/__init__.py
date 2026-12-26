"""LLM skills: checks that need judgement. Same signature for all three:
check(doc, client, prompt_version) -> list[Finding]
"""
from __future__ import annotations

from docqa.skills.llm import cross_references, defined_terms, party_names

LLM_SKILLS = {
    module.SKILL: module.check
    for module in (defined_terms, cross_references, party_names)
}
