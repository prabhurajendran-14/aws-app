"""LLM skill: cross_references. The instructions live in prompts/cross_references_<version>.md."""
from __future__ import annotations

from docqa.llm_client import LLMClient
from docqa.models import Document, Finding
from docqa.skills.llm.base import run_llm_skill

SKILL = "cross_references"


def check(doc: Document, client: LLMClient, prompt_version: str = "v1") -> list[Finding]:
    return run_llm_skill(doc, SKILL, client, prompt_version)
