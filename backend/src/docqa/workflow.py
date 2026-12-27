"""The checker as a LangGraph workflow.

    START -> parse --(bad input)--------------------------------> END
               |
               +--> rules ------+
               |                +--> guardrails -> route -> report -> END
               +--> llm_skills -+

Each node is a function that reads the shared state and returns the keys it
changes. LangGraph runs rules and llm_skills in parallel, waits for both, then
continues. The graph makes the steps, the branch for bad input and the join
explicit, and it is where a later step (such as a re-check after review) plugs in.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from docqa import tracing
from docqa.config import Settings
from docqa.guardrails import BlockedFinding, InputError, evidence_check, without_ending
from docqa.llm_client import LLMClient
from docqa.models import CheckChoices, Document, DocumentMeta, Finding
from docqa.pipeline import load_document, run_llm_skills
from docqa.skills.rules import run_checklist, run_rules

Status = Literal["rejected_input", "needs_review", "final"]


@dataclass
class Report:
    document: str
    status: Status
    findings: list[Finding] = field(default_factory=list)      # in the report
    review_queue: list[Finding] = field(default_factory=list)  # waiting for a person
    blocked: list[BlockedFinding] = field(default_factory=list)
    dismissed: list[Finding] = field(default_factory=list)     # confidence below the floor
    failed_skills: dict[str, str] = field(default_factory=dict)
    error: str | None = None
    meta: DocumentMeta | None = None  # paragraph, table and word counts
    context: dict[int, str] = field(default_factory=dict)  # paragraph text, for reviewers

    @property
    def partial(self) -> bool:
        """Some skill did not run, so the report may be missing issues."""
        return bool(self.failed_skills)


class CheckState(TypedDict, total=False):
    path: str
    document: Document
    error: str
    rule_findings: list[Finding]
    llm_findings: list[Finding]
    failed_skills: dict[str, str]
    checked: list[Finding]
    blocked: list[BlockedFinding]
    confident: list[Finding]
    review_queue: list[Finding]
    dismissed: list[Finding]
    report: Report


def build_workflow(settings: Settings, client: LLMClient | None,
                   choices: CheckChoices | None = None):
    """Build and compile the graph. The arguments are captured by the node functions."""
    # Without choices (the evaluation, for example) the style in config.yaml applies.
    style = choices.house_style() if choices else settings.house_style

    def parse(state: CheckState) -> dict:
        try:
            return {"document": load_document(state["path"], settings)}
        except InputError as error:
            return {"error": str(error)}

    def after_parse(state: CheckState):
        return END if "error" in state else ["rules", "llm_skills"]

    def rules(state: CheckState) -> dict:
        findings = run_rules(state["document"], style, chosen_font=choices is not None)
        if choices:
            findings += run_checklist(state["document"], choices.document_type)
        return {"rule_findings": findings}

    def llm_skills(state: CheckState) -> dict:
        findings, failed = run_llm_skills(state["document"], client, settings)
        return {"llm_findings": findings, "failed_skills": failed}

    def guardrails(state: CheckState) -> dict:
        # The evidence check runs before routing, so an invented finding never
        # reaches the report or wastes a reviewer's time. Rules read the document
        # directly and cannot invent text, so only LLM findings are checked.
        kept, blocked = evidence_check(state["document"], state["llm_findings"])
        return {"checked": state["rule_findings"] + kept, "blocked": blocked}

    def route(state: CheckState) -> dict:
        # Three ways out: report (sure), review queue (unsure), dismissed (the model
        # rated it so low that it is effectively saying "this is not an issue").
        threshold = settings.routing.confidence_threshold
        floor = settings.routing.discard_below
        return {
            "confident": [f for f in state["checked"] if f.confidence >= threshold],
            "review_queue": [f for f in state["checked"] if floor <= f.confidence < threshold],
            "dismissed": [f for f in state["checked"] if f.confidence < floor],
        }

    def report(state: CheckState) -> dict:
        paragraphs = state["document"].paragraphs
        cited = {f.paragraph_index for f in state["checked"]}
        return {"report": Report(
            document=state["document"].name,
            status="needs_review" if state["review_queue"] else "final",
            findings=state["confident"],
            review_queue=state["review_queue"],
            blocked=state["blocked"],
            dismissed=state["dismissed"],
            failed_skills=state["failed_skills"],
            meta=state["document"].meta,
            context={i: paragraphs[i].text for i in sorted(cited)},
        )}

    def traced(node):
        """Run a node inside a tracing span named after it, recording what it produced."""
        def run(state: CheckState) -> dict:
            with tracing.current().span(f"step.{node.__name__}") as span:
                update = node(state)
                span.update(output=summarise(update))
                return update
        run.__name__ = node.__name__
        return run

    graph = StateGraph(CheckState)
    for node in (parse, rules, llm_skills, guardrails, route, report):
        graph.add_node(node.__name__, traced(node))
    graph.add_edge(START, "parse")
    graph.add_conditional_edges("parse", after_parse, ["rules", "llm_skills", END])
    graph.add_edge(["rules", "llm_skills"], "guardrails")  # waits for both branches
    graph.add_edge("guardrails", "route")
    graph.add_edge("route", "report")
    graph.add_edge("report", END)
    return graph.compile()


def summarise(update: dict) -> dict:
    """Counts only, never document text, so step spans are safe to send anywhere."""
    summary: dict = {}
    for key, value in update.items():
        if isinstance(value, list):
            summary[key] = len(value)
        elif isinstance(value, dict):
            summary[key] = sorted(value)
        elif key == "error":
            summary[key] = without_ending(value)
        elif key == "report":
            summary.update(status=value.status, reported=len(value.findings),
                           queued=len(value.review_queue), dismissed=len(value.dismissed),
                           blocked=len(value.blocked))
        elif key == "document":
            summary["paragraphs"] = len(value.paragraphs)
    return summary


def check_document(path: str, settings: Settings, client: LLMClient | None,
                   choices: CheckChoices | None = None) -> Report:
    """Check one .docx. Always returns a Report; bad input gives status 'rejected_input'."""
    state = build_workflow(settings, client, choices).invoke({"path": str(path)})
    if "error" in state:
        return Report(document=Path(path).name, status="rejected_input", error=state["error"])
    return state["report"]


def apply_review(report: Report, decisions: dict[int, bool]) -> Report:
    """Apply a reviewer's decisions: {queue position: accepted?}.

    Accepted findings join the report, rejected ones are dropped, undecided ones stay
    queued. The report becomes final only when the queue is empty.
    """
    accepted = [f for i, f in enumerate(report.review_queue) if decisions.get(i) is True]
    waiting = [f for i, f in enumerate(report.review_queue) if i not in decisions]
    return replace(
        report,
        findings=report.findings + accepted,
        review_queue=waiting,
        status="needs_review" if waiting else "final",
    )
