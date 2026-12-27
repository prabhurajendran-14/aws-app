"""Data models shared by the whole checker.

Pydantic models validate their fields when created, so a malformed Finding
(for example a confidence of 1.7) raises an error instead of slipping through.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Run(BaseModel):
    """A stretch of text with the same formatting, after resolving style inheritance."""

    text: str
    font_name: str | None  # None means the font could not be worked out
    font_size: float | None  # in points
    direct_font_name: str | None = None  # set by hand on this text, None when it comes from a style
    direct_font_size: float | None = None
    character_style: str | None = None
    character_style_font_name: str | None = None
    character_style_font_size: float | None = None
    bold: bool
    highlight: bool
    inserted: bool  # inside an unaccepted tracked insertion


class Paragraph(BaseModel):
    index: int  # position in python-docx's document.paragraphs
    text: str  # visible text, including unaccepted tracked insertions
    style: str
    style_font_name: str | None = None  # what the style and the document defaults give
    style_font_size: float | None = None
    heading_level: int | None  # 0 for Title, 1+ for Heading 1+, None for body text
    runs: list[Run]
    inserted_text: list[str] = []
    deleted_text: list[str] = []
    moved_away_text: list[str] = []  # a tracked move is in the visible text at both places
    moved_here_text: list[str] = []
    reformatted_text: list[str] = []
    comments: list[str] = []

    @property
    def is_heading(self) -> bool:
        return self.heading_level is not None

    @property
    def is_body(self) -> bool:
        return not self.is_heading and bool(self.text.strip())

    @property
    def has_unreadable_font(self) -> bool:
        return any(run.font_name is None or run.font_size is None for run in self.runs if run.text.strip())


class DocumentMeta(BaseModel):
    title: str | None
    author: str | None
    paragraph_count: int
    table_count: int
    word_count: int
    unreadable_font_count: int = 0  # body paragraphs with text whose font or size could not be worked out
    form_field_count: int = 0  # content controls around whole paragraphs, whose text is not read
    has_table_of_contents: bool = False  # an automatic one, which is not counted as a form field


class Document(BaseModel):
    name: str
    paragraphs: list[Paragraph]
    tables: list[list[list[str]]]  # table -> row -> cell text
    meta: DocumentMeta


class Finding(BaseModel):
    """One issue reported by a skill. Every skill, rule or LLM, returns these."""

    skill: str
    paragraph_index: int = Field(ge=0)
    quote: str = Field(min_length=1)  # exact text from the document
    issue: str
    suggested_fix: str
    severity: Literal["low", "medium", "high"]
    confidence: float = Field(ge=0.0, le=1.0)


class SpaceFinding(Finding):
    """A finding that replaces one gap between words, with its exact place.

    These fields are not on Finding because the evaluation saves every field of a Finding.
    """

    start_position: int = Field(ge=0)  # characters from the start of Paragraph.text
    end_position: int = Field(ge=0)  # the first character after the gap
    replacement: str


class LLMFinding(BaseModel):
    """What the model reports for one issue. Our code adds the skill name afterwards."""

    paragraph_index: int = Field(ge=0, description="Index of the paragraph containing the quote.")
    quote: str = Field(min_length=1, description="The problem text, copied exactly from the paragraph.")
    issue: str = Field(min_length=1, description="What is wrong, in one sentence.")
    suggested_fix: str = Field(min_length=1, description="How to fix it, in one sentence.")
    severity: Literal["low", "medium", "high"]
    confidence: float = Field(ge=0.0, le=1.0, description="How sure you are that this is a real issue.")


class FindingsReport(BaseModel):
    """The input of the report_findings tool: every issue found, or an empty list."""

    findings: list[LLMFinding]


class HouseStyle(BaseModel):
    """The house style documents are checked against."""

    body_font: str = "Calibri"
    body_size: float = 11.0


DocumentType = Literal["us", "european"]  # european covers European, financial and marketing
FontChoice = Literal["arial_10", "times_new_roman_12", "calibri_11"]

FONT_STYLES: dict[FontChoice, HouseStyle] = {
    "arial_10": HouseStyle(body_font="Arial", body_size=10),
    "times_new_roman_12": HouseStyle(body_font="Times New Roman", body_size=12),
    "calibri_11": HouseStyle(body_font="Calibri", body_size=11),
}


class CheckChoices(BaseModel):
    """The two answers the user gives before a check."""

    document_type: DocumentType
    font: FontChoice

    def house_style(self) -> HouseStyle:
        return FONT_STYLES[self.font]


class SkillStats(BaseModel):
    """What one skill did in one run."""

    reported: int = 0
    queued: int = 0
    dismissed: int = 0
    blocked: int = 0
    failed: str | None = None  # reason, if the skill did not run
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    latency_seconds: float = 0.0  # time spent waiting for the model


class RunTotals(BaseModel):
    reported: int = 0
    queued: int = 0
    dismissed: int = 0
    blocked: int = 0
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


class RunLog(BaseModel):
    """One record per checked document: the observability data for the run."""

    run_id: str
    timestamp: str  # ISO 8601, UTC
    document: str
    status: str
    partial: bool
    error: str | None = None
    paragraph_count: int | None = None
    table_count: int | None = None
    word_count: int | None = None
    unreadable_font_count: int | None = None  # None for runs saved before it was counted
    form_field_count: int | None = None  # the same
    has_table_of_contents: bool | None = None  # the same
    model: str | None = None  # None for a rules-only run
    saved_ai_answers: bool = False  # the AI's answers came from an earlier run, not from the API
    prompt_versions: dict[str, str] = {}
    choices: CheckChoices | None = None  # None when the config.yaml style was used
    confidence_threshold: float
    discard_below: float
    latency_seconds: float  # whole run, wall clock
    skills: dict[str, SkillStats]
    totals: RunTotals
    errors: list[dict] = []  # API errors that were retried: skill, kind, attempt
    trace_id: str | None = None   # Langfuse trace for this run, when tracing is on
    trace_url: str | None = None
