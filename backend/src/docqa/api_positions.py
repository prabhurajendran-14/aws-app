"""Every position leaves the API counted the way JavaScript does, in UTF-16 units.

Inside the backend, positions count characters the way Python does. This is the only place
that converts them. Nothing is changed in place, because one finding can be in two lists.
"""
from __future__ import annotations

from docqa.review.models import ParagraphBlock, Problem, Result, Review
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


def review_for_javascript(review: Review) -> Review:
    texts = {block.index: block.text for block in review.blocks if isinstance(block, ParagraphBlock)}
    return review.model_copy(update={"findings": [
        finding.model_copy(update={
            key: to_javascript(texts[finding.paragraph_index], getattr(finding, key))
            for key in ("start", "end", "highlight_start", "highlight_end")})
        for finding in review.findings]})


def result_for_javascript(result: Result) -> Result:
    def convert(problem: Problem) -> Problem:
        if problem.original_text is None or problem.start is None or problem.end is None:
            return problem
        return problem.model_copy(update={"start": to_javascript(problem.original_text, problem.start),
                                          "end": to_javascript(problem.original_text, problem.end)})
    return result.model_copy(update={"problems": [convert(problem) for problem in result.problems]})
