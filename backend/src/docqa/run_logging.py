"""Structured run logging: one record per checked document.

Every run is written twice:
  the log          one JSON object per line: easy to grep, tail or load into pandas. In logs/runs.jsonl
                   on a laptop, and on the standard output with AWS. Without the file name and the words
                   of an error, because nothing deletes them there
  the run store    SQLite or DynamoDB, and what the API reads

Plain JSON lines rather than free-text log messages, so every field can be
counted and charted later. That is what makes it observability, not just logging.
"""
from __future__ import annotations

import json
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

from docqa import tracing
from docqa.config import Settings, Storage
from docqa.guardrails import without_ending
from docqa.llm_client import LLMClient, ReplayClient
from docqa.models import CheckChoices, RunLog, RunTotals, SkillStats
from docqa.review.report import log_without_text
from docqa.review.stores import open_runs
from docqa.skills.llm import LLM_SKILLS
from docqa.skills.rules import CHECKLIST_SKILLS, RULE_SKILLS
from docqa.workflow import Report, check_document


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def build_run_log(report: Report, client: LLMClient | None, settings: Settings,
                  latency_seconds: float, run_id: str | None = None,
                  choices: CheckChoices | None = None) -> RunLog:
    # The checklist runs only with choices. Leaving it out otherwise keeps a check that
    # did not run from looking like one that found nothing.
    names = [*RULE_SKILLS, *(CHECKLIST_SKILLS if choices else ()), *LLM_SKILLS]
    skills = {name: SkillStats() for name in names}

    for finding in report.findings:
        skills[finding.skill].reported += 1
    for finding in report.review_queue:
        skills[finding.skill].queued += 1
    for finding in report.dismissed:
        skills[finding.skill].dismissed += 1
    for blocked in report.blocked:
        skills[blocked.finding.skill].blocked += 1
    for name, reason in report.failed_skills.items():
        skills[name].failed = reason

    if client is not None:
        for call in client.calls:
            stats = skills[call.skill]
            stats.calls += 1
            stats.input_tokens += call.input_tokens
            stats.output_tokens += call.output_tokens
            stats.cost_usd += call.cost_usd
            stats.latency_seconds += call.latency_seconds

    totals = RunTotals(
        **{key: sum(getattr(s, key) for s in skills.values())
           for key in ("reported", "queued", "dismissed", "blocked", "calls",
                       "input_tokens", "output_tokens")},
        cost_usd=round(sum(s.cost_usd for s in skills.values()), 6),
    )
    meta = report.meta
    return RunLog(
        run_id=run_id or str(uuid.uuid4()),
        timestamp=utc_now(),
        document=report.document,
        status=report.status,
        partial=report.partial,
        error=without_ending(report.error) if report.error else None,
        paragraph_count=meta.paragraph_count if meta else None,
        table_count=meta.table_count if meta else None,
        word_count=meta.word_count if meta else None,
        unreadable_font_count=meta.unreadable_font_count if meta else None,
        form_field_count=meta.form_field_count if meta else None,
        has_table_of_contents=meta.has_table_of_contents if meta else None,
        model=settings.llm.model if client is not None else None,
        saved_ai_answers=isinstance(client, ReplayClient),
        prompt_versions=settings.prompt_versions if client is not None else {},
        choices=choices,
        confidence_threshold=settings.routing.confidence_threshold,
        discard_below=settings.routing.discard_below,
        latency_seconds=round(latency_seconds, 3),
        skills=skills,
        totals=totals,
        errors=[{"skill": e.skill, "kind": e.kind, "attempt": e.attempt}
                for e in (client.errors if client is not None else [])],
    )


def write_log(log: RunLog, storage: Storage) -> None:
    line = json.dumps(log_without_text(log.model_dump()))
    if storage.kind == "aws":  # AWS collects the standard output. A file would be lost with the container
        print(line, flush=True)
        return
    path = storage.log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def check_document_run(path: str | Path, settings: Settings, client: LLMClient | None, run_id: str,
                       choices: CheckChoices | None, tags: list[str] | None = None,
                       session_id: str | None = None) -> tuple[Report, RunLog]:
    """Check a document and time it. Nothing is saved.

    With tracing on, the whole run is one trace; its ID and URL go into the run log so the
    API and the database both link to it.
    """
    tracer = tracing.current()
    # Without the file name, because the app cannot delete it from a trace.
    with tracer.span("check_document", metadata={"run_id": run_id},
                     tags=tags, session_id=session_id) as root:
        trace_id = tracer.trace_id()
        start = time.perf_counter()
        report = check_document(str(path), settings, client, choices)
        log = build_run_log(report, client, settings, time.perf_counter() - start,
                            run_id=run_id, choices=choices)
        log.trace_id, log.trace_url = trace_id, tracer.trace_url(trace_id)
        root.update(output={"status": log.status, "partial": log.partial,
                            "reported": log.totals.reported, "queued": log.totals.queued,
                            "dismissed": log.totals.dismissed, "blocked": log.totals.blocked,
                            "cost_usd": log.totals.cost_usd})
    return report, log


def check_and_log(path: str | Path, settings: Settings, client: LLMClient | None,
                  write: bool = True, tags: list[str] | None = None,
                  session_id: str | None = None,
                  choices: CheckChoices | None = None) -> tuple[Report, RunLog]:
    """Check a document and record the run in the JSON log and the run store."""
    run_id = str(uuid.uuid4())
    if not write:
        return check_document_run(path, settings, client, run_id, choices, tags, session_id)
    with open_runs(settings) as runs:
        started = utc_now()
        runs.start(run_id, Path(path).name, choices, started)
        report, log = check_document_run(path, settings, client, run_id, choices, tags, session_id)
        write_log(log, settings.storage)
        runs.finish(run_id, started, log, report)
    return report, log
