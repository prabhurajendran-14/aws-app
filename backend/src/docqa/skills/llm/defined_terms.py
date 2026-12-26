"""LLM skill: defined_terms. The instructions live in prompts/defined_terms_<version>.md."""
from __future__ import annotations

from docqa.llm_client import LLMClient
from docqa.models import Document, Finding
from docqa.skills.llm.base import run_llm_skill

SKILL = "defined_terms"


def check(doc: Document, client: LLMClient, prompt_version: str = "v1") -> list[Finding]:
    return run_llm_skill(doc, SKILL, client, prompt_version)
