"""Shared runner for the LLM skills.

The model gets two tools:
  get_paragraphs(start, end)  -> it reads the document in ranges, instead of us
                                 pasting the whole document into the prompt
  report_findings(findings)   -> structured output: its answer must match the
                                 FindingsReport schema, which Pydantic then checks
The loop keeps answering get_paragraphs calls until the model calls report_findings.
If the report fails validation, the error is sent back so the model can correct it
(up to schema_retries times); after that the skill is marked as failed.
"""
from __future__ import annotations

from pydantic import ValidationError

from docqa.config import load_prompt
from docqa.guardrails import escape_document_text, unescape_model_text
from docqa.llm_client import LLMClient
from docqa.models import Document, Finding, FindingsReport

GET_PARAGRAPHS = "get_paragraphs"
REPORT_FINDINGS = "report_findings"


class LLMSkillError(Exception):
    """The skill could not produce a valid result."""


def tool_definitions(max_paragraphs: int) -> list[dict]:
    return [
        {
            "name": GET_PARAGRAPHS,
            "description": (
                f"Return paragraphs start..end (inclusive) of the document, at most "
                f"{max_paragraphs} at a time. Each paragraph shows its index and style."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "start": {"type": "integer", "minimum": 0},
                    "end": {"type": "integer", "minimum": 0},
                },
                "required": ["start", "end"],
            },
        },
        {
            "name": REPORT_FINDINGS,
            "description": "Report every issue found. Call this once, at the end. "
                           "Use an empty list if there are no issues.",
            "input_schema": FindingsReport.model_json_schema(),
        },
    ]


def get_paragraphs(doc: Document, start: int, end: int, max_paragraphs: int) -> str:
    """Document text wrapped in clear delimiters, so the model can tell data from instructions."""
    last = len(doc.paragraphs) - 1
    start = max(0, start)
    end = min(end, last, start + max_paragraphs - 1)
    if start > last or end < start:
        return f"No paragraphs in that range. Valid indexes are 0 to {last}."
    lines = ["<document_text>"]
    for p in doc.paragraphs[start:end + 1]:
        text = escape_document_text(p.text)
        lines.append(f'<paragraph index="{p.index}" style="{p.style}">{text}</paragraph>')
    lines.append("</document_text>")
    return "\n".join(lines)


def outline(doc: Document) -> str:
    headings = [f"  [{p.index}] {p.text}" for p in doc.paragraphs if p.is_heading]
    return (
        f"Document: {doc.name}\n"
        f"Paragraphs: 0 to {len(doc.paragraphs) - 1}\n"
        "Headings:\n" + ("\n".join(headings) if headings else "  (none)") + "\n\n"
        "Read the paragraphs you need with get_paragraphs, then call report_findings once."
    )


def run_llm_skill(doc: Document, skill: str, client: LLMClient, prompt_version: str) -> list[Finding]:
    system = load_prompt(skill, prompt_version)
    tools = tool_definitions(client.settings.max_paragraphs_per_fetch)
    messages: list[dict] = [{"role": "user", "content": outline(doc)}]
    schema_failures = 0

    for _ in range(client.settings.max_tool_turns):
        response = client.call(skill, system=system, messages=messages, tools=tools)

        if not response.tool_calls:
            raise LLMSkillError(f"{skill}: the model replied without calling a tool")

        # Replay the model's turn, then answer each of its tool calls.
        messages.append({"role": "assistant", "content": [
            {"type": "tool_use", "id": c.id, "name": c.name, "input": c.input}
            for c in response.tool_calls
        ]})
        results = []
        for call in response.tool_calls:
            if call.name == REPORT_FINDINGS:
                try:
                    parsed = FindingsReport.model_validate(call.input)
                except ValidationError as error:
                    schema_failures += 1
                    if schema_failures > client.settings.schema_retries:
                        times = "1 time" if schema_failures == 1 else f"{schema_failures} times"
                        # Without the details, because they quote the model's answer.
                        raise LLMSkillError(
                            f"{skill}: the AI's answer was not in the right form, {times}") from error
                    results.append({"type": "tool_result", "tool_use_id": call.id, "is_error": True,
                                    "content": f"Your report did not match the schema. Fix these "
                                               f"errors and call report_findings again:\n{error}"})
                    continue
                return [
                    Finding(skill=skill, **{**f.model_dump(), "quote": unescape_model_text(f.quote)})
                    for f in parsed.findings
                ]
            if call.name == GET_PARAGRAPHS:
                content = get_paragraphs(doc, int(call.input.get("start", 0)),
                                         int(call.input.get("end", 0)),
                                         client.settings.max_paragraphs_per_fetch)
            else:
                content = f"Unknown tool {call.name}."
            results.append({"type": "tool_result", "tool_use_id": call.id, "content": content})
        messages.append({"role": "user", "content": results})

    raise LLMSkillError(f"{skill}: no report after {client.settings.max_tool_turns} turns")
