"""The steps of a check, as plain functions. workflow.py wires them into a LangGraph graph.

Keeping the steps here, outside the graph, means each one can be tested on its own.
"""
from __future__ import annotations

from pathlib import Path

from docqa import tracing
from docqa.config import Settings
from docqa.guardrails import InputError, check_paragraph_limit, validate_input
from docqa.llm_client import CallBudgetExceeded, LLMClient, LLMUnavailableError
from docqa.models import Document, Finding
from docqa.parser import parse_docx
from docqa.skills.llm import LLM_SKILLS
from docqa.skills.llm.base import LLMSkillError


def load_document(path: Path, settings: Settings) -> Document:
    validate_input(path, settings.limits)
    try:
        doc = parse_docx(path)
    except Exception as error:  # python-docx raises many kinds of error on broken files
        raise InputError("The .docx file could not be read.") from error
    check_paragraph_limit(doc, settings.limits)
    return doc


def run_llm_skills(doc: Document, client: LLMClient | None,
                   settings: Settings) -> tuple[list[Finding], dict[str, str]]:
    findings: list[Finding] = []
    failed: dict[str, str] = {}
    if client is None:
        return [], {skill: "LLM not configured; rules-only report" for skill in LLM_SKILLS}
    longest = settings.llm.longest_document
    if len(doc.paragraphs) > longest:  # it would run out of turns, after paying for all of them
        return [], dict.fromkeys(LLM_SKILLS, f"too long: {len(doc.paragraphs)} paragraphs, limit {longest}")

    for skill, check in LLM_SKILLS.items():
        if failed and any("unavailable" in reason for reason in failed.values()):
            failed[skill] = "skipped: LLM unavailable"  # no point retrying a down API per skill
            continue
        version = settings.prompt_versions[skill]
        with tracing.current().span(f"skill.{skill}", metadata={"prompt_version": version}) as span:
            try:
                found = check(doc, client, version)
                findings.extend(found)
                span.update(output={"findings": len(found)})
            except LLMUnavailableError as error:
                failed[skill] = f"LLM unavailable: {error}"
            except (LLMSkillError, CallBudgetExceeded) as error:
                failed[skill] = str(error)
            except Exception as error:  # e.g. the API rejected the request (bad model ID or schema)
                # Only the kind of error: its message can quote the document or name a path.
                failed[skill] = f"unexpected error: {type(error).__name__}"
            if skill in failed:
                span.update(level="ERROR", status_message=failed[skill])
    return findings, failed
