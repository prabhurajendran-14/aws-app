"""The report of a run, worked out from what is saved. Pure, so it is the same for every version of the storage."""
from __future__ import annotations

from typing import TYPE_CHECKING

from docqa.display import group_font_findings, not_checked
from docqa.models import RunLog, SpaceFinding
from docqa.review.decisions import current
from docqa.review.models import CheckedRun, HistoryEntry, RunRecord, SavedFinding, StoredFinding

if TYPE_CHECKING:
    from docqa.workflow import Report

NOT_A_PROBLEM = ("not_a_problem", "reject")


def stored_findings(report: Report) -> list[StoredFinding]:
    """Every finding of a check with where it went, numbered from 1 in the order in which they are saved."""
    routed = [("reported", f, None) for f in report.findings]
    routed += [("queued", f, None) for f in report.review_queue]
    routed += [("dismissed", f, None) for f in report.dismissed]
    routed += [("blocked", b.finding, b.reason) for b in report.blocked]
    return [
        StoredFinding(
            id=number, route=route, block_reason=reason, context=report.context.get(f.paragraph_index),
            skill=f.skill, paragraph_index=f.paragraph_index, quote=f.quote, issue=f.issue,
            suggested_fix=f.suggested_fix, severity=f.severity, confidence=f.confidence,
            **({"start_position": f.start_position, "end_position": f.end_position, "replacement": f.replacement}
               if isinstance(f, SpaceFinding) else {}))
        for number, (route, f, reason) in enumerate(routed, start=1)]


def in_document_order(findings: list[StoredFinding]) -> list[StoredFinding]:
    return sorted(findings, key=lambda f: (f.paragraph_index, f.id))


def status_after(record: RunRecord, entry: HistoryEntry) -> str:
    """The status once this decision is added: final when no uncertain finding is waiting any more."""
    queued = {f.id for f in record.findings if f.route == "queued"}
    if queued.isdisjoint(entry.finding_ids):
        return record.status
    return "final" if queued <= current([*record.history, entry]).keys() else "needs_review"


def refused_log(log: RunLog, reason: str) -> RunLog:
    """The log of a check whose result cannot be kept: no findings, but what the AI cost is still true."""
    nothing = {"reported": 0, "queued": 0, "dismissed": 0, "blocked": 0}
    return log.model_copy(update={
        "status": "rejected_input", "error": reason, "totals": log.totals.model_copy(update=nothing),
        "skills": {name: stats.model_copy(update=nothing) for name, stats in log.skills.items()}})


def log_without_text(log: dict) -> dict:
    """A saved run log without the file name and the error. Earlier versions also put the words of an error into
    the reason why a check did not run, always after a second colon. Those could quote the document."""
    kept = {name: value for name, value in log.items() if name not in ("document", "error")}
    kept["skills"] = {
        name: {**stats, "failed": ":".join(stats["failed"].split(":")[:2])} if stats.get("failed") else stats
        for name, stats in log.get("skills", {}).items()}
    return kept


def failed_skills(log: RunLog) -> dict[str, str]:
    return {name: stats.failed for name, stats in log.skills.items() if stats.failed}


def what_was_not_checked(record: RunRecord, log: RunLog) -> list[str]:
    return not_checked(record.status, log.table_count, log.unreadable_font_count or 0, bool(record.choices),
                       failed_skills(log), log.form_field_count or 0, bool(log.has_table_of_contents))


def checked_run(record: RunRecord) -> CheckedRun:
    """The run as a review needs it. Only for a run whose check has finished and whose text is there."""
    return CheckedRun(
        run_id=record.run_id, timestamp=record.uploaded_at, document=record.document, status=record.status,
        choices=record.choices, saved_ai_answers=record.log.saved_ai_answers,
        failed_skills=failed_skills(record.log), not_checked=what_was_not_checked(record, record.log),
        findings=[SavedFinding(**f.model_dump(exclude={"block_reason"}))
                  for f in record.findings if f.route in ("reported", "queued")])


def report_of(record: RunRecord) -> dict:
    """The run as a reader sees it now: confident findings plus those a reviewer accepted.

    Only for a run whose check has finished.
    """
    log = record.log
    decided = current(record.history)
    findings = []
    for saved in record.findings:
        entry = decided.get(saved.id) if saved.route == "queued" else None
        findings.append({
            **saved.model_dump(), "run_id": record.run_id,
            "accepted": None if entry is None else int(entry.action not in NOT_A_PROBLEM),
            "reviewer": entry.reviewer if entry else None,
            "decided_at": entry.at if entry else None,
        })
    report = [f for f in findings if f["route"] == "reported" or f["accepted"] == 1]
    return {
        "run_id": record.run_id,
        "timestamp": record.uploaded_at,
        "document": record.document,
        "status": record.status,
        "partial": log.partial,
        "error": log.error,
        "choices": record.choices.model_dump() if record.choices else None,  # None before choices existed
        "saved_ai_answers": log.saved_ai_answers,
        "failed_skills": failed_skills(log),
        "not_checked": what_was_not_checked(record, log),
        "report": report,
        "font_groups": group_font_findings(report),  # the font findings again, grouped for display
        "pending_review": [f for f in findings if f["route"] == "queued" and f["accepted"] is None],
        "rejected_by_reviewer": [f for f in findings if f["accepted"] == 0],
        "dismissed": [f for f in findings if f["route"] == "dismissed"],
        "blocked": [f for f in findings if f["route"] == "blocked"],
        "cost_usd": log.totals.cost_usd,
        "latency_seconds": log.latency_seconds,
        "trace_url": log.trace_url,
    }
