"""Guardrails: checks that stop bad input or bad model output reaching the report.

Here: input limits, the evidence check, and escaping of document text.
Elsewhere: schema retries (skills/llm/base.py), API retries and the cost cap
(llm_client.py), and the rules-only fallback (pipeline.py).
"""
from __future__ import annotations

import html
import re
import sys
import zipfile
import zlib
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

MB = 1024 * 1024
CHUNK = 64 * 1024  # bytes unpacked at a time
WORD_USES = {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}
NOT_VALID, NOT_READABLE = "This is not a valid .docx file.", "The .docx file could not be read."


def validate_input(path: Path, limits: Limits) -> None:
    """Reject wrong file types, oversized files and files that are not real .docx."""
    path = Path(path)
    if path.suffix.lower() != ".docx":
        raise InputError(f"Only .docx files are accepted, not '{path.suffix or 'no extension'}'.")
    if not path.is_file():
        raise InputError("File not found.")
    size_mb = path.stat().st_size / MB
    if size_mb > limits.max_file_mb:
        raise InputError(f"File is {size_mb:.1f} MB; the limit is {limits.max_file_mb:g} MB.")
    # A .docx is a zip archive with word/document.xml inside. Renamed files fail here.
    if not zipfile.is_zipfile(path):
        raise InputError(NOT_VALID)
    try:
        with zipfile.ZipFile(path) as archive:
            if "word/document.xml" not in archive.namelist():
                raise InputError(NOT_VALID)
            check_unpacked_size(archive, limits)
    # RuntimeError: a part has a password, or is packed in a way that Python does not know.
    except (zipfile.BadZipFile, zlib.error, EOFError, RuntimeError, UnicodeDecodeError) as error:
        raise InputError(NOT_READABLE) from error


def check_unpacked_size(archive: zipfile.ZipFile, limits: Limits) -> None:
    """Refuse a small file that would fill the memory once it is unpacked.

    First by the sizes that the file gives. They can be false, so every part is then unpacked in small pieces,
    which are counted and thrown away, and a part must have the size it gives.
    """
    too_large = f"This file unpacks to more than {limits.max_unpacked_mb:g} MB, which is the limit."
    room = int(limits.max_unpacked_mb * MB)
    parts = archive.infolist()
    if sum(part.file_size for part in parts) > room:
        raise InputError(too_large)
    if any(part.compress_type not in WORD_USES for part in parts):  # Python cannot unpack others in small pieces
        raise InputError(NOT_VALID)
    for part in parts:
        given, part.file_size = part.file_size, sys.maxsize  # Python would stop at the given size
        size = 0
        with archive.open(part) as file:
            while piece := file.read(CHUNK):
                size += len(piece)
                if size > room:
                    raise InputError(too_large)
        if size != given:
            raise InputError(NOT_READABLE)
        room -= size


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
