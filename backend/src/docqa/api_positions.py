"""Every position leaves the API counted the way JavaScript does, in UTF-16 units.

Inside the backend, positions count characters the way Python does. This is the only place
that converts them. Nothing is changed in place, because one finding can be in two lists.
"""
from __future__ import annotations

from docqa.review.models import (
    Original,
    ParagraphBlock,
    PlaceholderBlock,
    Problem,
    Result,
    Review,
    ReviewFinding,
    TextChange,
)
from docqa.review.places import to_javascript


def finding_for_javascript(finding: dict) -> dict:
    """A saved finding, as in the report of a run."""
    if finding["start_position"] is None or finding["end_position"] is None:
        return finding
    return finding | {key: to_javascript(finding["context"], finding[key])
                      for key in ("start_position", "end_position")}


def report_for_javascript(report: dict) -> dict:
    lists = ("report", "pending_review", "rejected_by_reviewer", "dismissed", "blocked")
    return report | {name: [finding_for_javascript(finding) for finding in report[name]] for name in lists} | {
        "font_groups": [group | {"findings": [finding_for_javascript(finding) for finding in group["findings"]]}
                        for group in report["font_groups"]]}


def block_for_javascript(block: ParagraphBlock | PlaceholderBlock) -> ParagraphBlock | PlaceholderBlock:
    if not isinstance(block, ParagraphBlock):
        return block
    fonts, end = [], 0
    for piece in block.fonts:  # each starts where the one before it ends
        start, end = end, end + to_javascript(block.text[piece.start:piece.end], piece.end - piece.start)
        fonts.append(piece.model_copy(update={"start": start, "end": end}))
    return block.model_copy(update={"fonts": fonts})


def review_for_javascript(review: Review) -> Review:
    texts = {block.index: block.text for block in review.blocks if isinstance(block, ParagraphBlock)}

    def convert(part: ReviewFinding | TextChange, text: str, *keys: str) -> dict[str, int]:
        return {key: to_javascript(text, getattr(part, key)) for key in keys}

    findings = []
    for finding in review.findings:
        text = texts[finding.paragraph_index]
        changes = [change.model_copy(update=convert(change, text, "start", "end")) for change in finding.changes]
        findings.append(finding.model_copy(update={
            "changes": changes, **convert(finding, text, "start", "end", "highlight_start", "highlight_end")}))
    return review.model_copy(update={
        "findings": findings, "blocks": [block_for_javascript(block) for block in review.blocks]})


def original_for_javascript(original: Original) -> Original:
    return Original(blocks=[block_for_javascript(block) for block in original.blocks])


def result_for_javascript(result: Result) -> Result:
    def convert(problem: Problem) -> Problem:
        if problem.original_text is None or problem.start is None or problem.end is None:
            return problem
        return problem.model_copy(update={"start": to_javascript(problem.original_text, problem.start),
                                          "end": to_javascript(problem.original_text, problem.end)})

    texts = {block.index: block.text for block in result.blocks if isinstance(block, ParagraphBlock)}
    marks = [mark.model_copy(update={key: to_javascript(texts[mark.paragraph_index], getattr(mark, key))
                                     for key in ("start", "end")}) for mark in result.marks]
    return result.model_copy(update={
        "problems": [convert(problem) for problem in result.problems], "marks": marks,
        "blocks": [block_for_javascript(block) for block in result.blocks]})
