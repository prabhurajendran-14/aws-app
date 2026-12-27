"""Guardrails: checks that stop bad input or bad model output reaching the report.

Here: input limits, the evidence check, and escaping of document text.
Elsewhere: schema retries (skills/llm/base.py), API retries and the cost cap
(llm_client.py), and the rules-only fallback (pipeline.py).
"""
from __future__ import annotations

import html
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path

from docqa.config import Limits
from docqa.models import Document, Finding


class InputError(ValueError):
    """The uploaded file cannot be checked. The message is safe to show to the user."""


def without_ending(message: str) -> str:
    """The message of an InputError without the file's ending, which is part of its name. For logs and traces."""
    return re.sub(r", not '.*'\.$", ".", message, flags=re.DOTALL)


# --- Input limits -------------------------------------------------------------

def validate_input(path: Path, limits: Limits) -> None:
    """Reject wrong file types, oversized files and files that are not real .docx."""
    path = Path(path)
    if path.suffix.lower() != ".docx":
        raise InputError(f"Only .docx files are accepted, not '{path.suffix or 'no extension'}'.")
    if not path.is_file():
        raise InputError("File not found.")
    size_mb = path.stat().st_size / (1024 * 1024)
    if size_mb > limits.max_file_mb:
        raise InputError(f"File is {size_mb:.1f} MB; the limit is {limits.max_file_mb:g} MB.")
    # A .docx is a zip archive with word/document.xml inside. Renamed files fail here.
    if not zipfile.is_zipfile(path):
        raise InputError("This is not a valid .docx file.")
    with zipfile.ZipFile(path) as archive:
        if "word/document.xml" not in archive.namelist():
            raise InputError("This is not a valid .docx file.")


def check_paragraph_limit(doc: Document, limits: Limits) -> None:
    if len(doc.paragraphs) > limits.max_paragraphs:
        raise InputError(f"Document has {len(doc.paragraphs)} paragraphs; "
                         f"the limit is {limits.max_paragraphs}.")


# --- Prompt-injection hygiene -------------------------------------------------

def escape_document_text(text: str) -> str:
    """Escape <, > and & so document text cannot fake our <paragraph> or
    </document_text> delimiters and break out of the data section."""
    return html.escape(text, quote=False)


def unescape_model_text(text: str) -> str:
    """Undo the escaping in text the model copies back, so quotes match the document."""
    return html.unescape(text)


# --- Evidence check -----------------------------------------------------------

QUOTE_MARKS = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"'})


def normalise(text: str) -> str:
    """Forgive differences in quote marks and spacing, never in words."""
    return re.sub(r"\s+", " ", text.translate(QUOTE_MARKS)).strip()


@dataclass
class BlockedFinding:
    finding: Finding
    reason: str


def evidence_check(doc: Document, findings: list[Finding]) -> tuple[list[Finding], list[BlockedFinding]]:
    """Keep a finding only if its quote really appears in the paragraph it cites.

    This is the main defence against hallucination: a model can invent an issue,
    but it cannot make invented text appear in the document.
    """
    kept: list[Finding] = []
    blocked: list[BlockedFinding] = []
    for finding in findings:
        if finding.paragraph_index >= len(doc.paragraphs):
            blocked.append(BlockedFinding(finding, f"paragraph {finding.paragraph_index} does not exist"))
            continue
        paragraph = doc.paragraphs[finding.paragraph_index]
        sources = [paragraph.text, *paragraph.deleted_text]
        quote = normalise(finding.quote)
        if quote and any(quote in normalise(source) for source in sources):
            kept.append(finding)
        else:
            blocked.append(BlockedFinding(
                finding, f"quote not found in paragraph {finding.paragraph_index}"))
    return kept, blocked
