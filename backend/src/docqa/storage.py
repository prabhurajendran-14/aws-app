"""SQLite storage. One file, no server: right for a single-user tool and a demo.

Four tables:
  runs      one row per checked document (key numbers + the full RunLog as JSON)
  findings  every finding from a run, with where it went: reported, queued,
            dismissed or blocked, plus the paragraph text for reviewers. Findings on
            spaces also have their exact position in that text and the replacement
  reviews   the current decision on a queued finding
  history   every decision and undo in a run, in order. The table reviews follows from it

A run's status in the runs table is the live one: it changes from needs_review
to final when the last queued finding is decided. The RunLog JSON records the
run as it was when the check finished.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

from docqa.display import group_font_findings, not_checked
from docqa.models import RunLog, SpaceFinding
from docqa.review.models import HistoryEntry

if TYPE_CHECKING:
    from docqa.workflow import Report

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    run_id          TEXT PRIMARY KEY,
    timestamp       TEXT NOT NULL,
    document        TEXT NOT NULL,
    status          TEXT NOT NULL,
    partial         INTEGER NOT NULL,
    model           TEXT,
    reported        INTEGER NOT NULL,
    queued          INTEGER NOT NULL,
    blocked         INTEGER NOT NULL,
    dismissed       INTEGER NOT NULL,
    errors          INTEGER NOT NULL,
    input_tokens    INTEGER NOT NULL,
    output_tokens   INTEGER NOT NULL,
    cost_usd        REAL NOT NULL,
    latency_seconds REAL NOT NULL,
    data            TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS findings (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id          TEXT NOT NULL REFERENCES runs(run_id),
    route           TEXT NOT NULL CHECK (route IN ('reported', 'queued', 'dismissed', 'blocked')),
    skill           TEXT NOT NULL,
    paragraph_index INTEGER NOT NULL,
    quote           TEXT NOT NULL,
    issue           TEXT NOT NULL,
    suggested_fix   TEXT NOT NULL,
    severity        TEXT NOT NULL,
    confidence      REAL NOT NULL,
    block_reason    TEXT,
    context         TEXT,
    start_position  INTEGER,
    end_position    INTEGER,
    replacement     TEXT
);
CREATE TABLE IF NOT EXISTS reviews (
    finding_id      INTEGER PRIMARY KEY REFERENCES findings(id),
    accepted        INTEGER NOT NULL,
    reviewer        TEXT NOT NULL,
    decided_at      TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS history (
    run_id          TEXT NOT NULL REFERENCES runs(run_id),
    number          INTEGER NOT NULL,
    action          TEXT NOT NULL,
    finding_ids     TEXT NOT NULL,
    text            TEXT,
    reviewer        TEXT NOT NULL,
    at              TEXT NOT NULL,
    PRIMARY KEY (run_id, number)
);
CREATE INDEX IF NOT EXISTS findings_by_run ON findings(run_id);
"""


# Columns added after the first version. NULL in rows saved before they existed.
ADDED_FINDING_COLUMNS = {"start_position": "INTEGER", "end_position": "INTEGER", "replacement": "TEXT"}


class ReviewError(Exception):
    """A review decision that cannot be recorded (unknown, not queued, or already decided)."""


def connect(db_path: str | Path) -> sqlite3.Connection:
    # check_same_thread=False: FastAPI may use the connection from a worker thread.
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row  # rows behave like dicts: row["status"]
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    if missing_finding_columns(conn):
        add_finding_columns(conn)
    return conn


def missing_finding_columns(conn: sqlite3.Connection) -> list[str]:
    present = {row["name"] for row in conn.execute("PRAGMA table_info(findings)")}
    return [name for name in ADDED_FINDING_COLUMNS if name not in present]


def add_finding_columns(conn: sqlite3.Connection) -> None:
    """Bring a database from an earlier version up to date, keeping its rows."""
    conn.execute("BEGIN IMMEDIATE")  # one request at a time; the others then find nothing missing
    with conn:  # commits, or rolls back on an error
        for name in missing_finding_columns(conn):
            conn.execute(f"ALTER TABLE findings ADD COLUMN {name} {ADDED_FINDING_COLUMNS[name]}")


# --- Writing a run ------------------------------------------------------------

def save_run(conn: sqlite3.Connection, log: RunLog) -> None:
    conn.execute(
        """INSERT INTO runs (run_id, timestamp, document, status, partial, model, reported, queued,
                             blocked, dismissed, errors, input_tokens, output_tokens, cost_usd,
                             latency_seconds, data)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (log.run_id, log.timestamp, log.document, log.status, int(log.partial), log.model,
         log.totals.reported, log.totals.queued, log.totals.blocked, log.totals.dismissed,
         len(log.errors), log.totals.input_tokens, log.totals.output_tokens, log.totals.cost_usd,
         log.latency_seconds, log.model_dump_json()),
    )
    conn.commit()


def save_findings(conn: sqlite3.Connection, run_id: str, report: Report) -> None:
    rows = []
    routed = [("reported", f, None) for f in report.findings]
    routed += [("queued", f, None) for f in report.review_queue]
    routed += [("dismissed", f, None) for f in report.dismissed]
    routed += [("blocked", b.finding, b.reason) for b in report.blocked]
    for route, f, reason in routed:
        place = ((f.start_position, f.end_position, f.replacement) if isinstance(f, SpaceFinding)
                 else (None, None, None))
        rows.append((run_id, route, f.skill, f.paragraph_index, f.quote, f.issue, f.suggested_fix,
                     f.severity, f.confidence, reason, report.context.get(f.paragraph_index), *place))
    conn.executemany(
        """INSERT INTO findings (run_id, route, skill, paragraph_index, quote, issue, suggested_fix,
                                 severity, confidence, block_reason, context, start_position,
                                 end_position, replacement)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", rows)
    conn.commit()


# --- Reading ------------------------------------------------------------------

def get_run(conn: sqlite3.Connection, run_id: str) -> RunLog | None:
    row = conn.execute("SELECT data FROM runs WHERE run_id = ?", (run_id,)).fetchone()
    return RunLog.model_validate(json.loads(row["data"])) if row else None


def list_runs(conn: sqlite3.Connection, limit: int = 100) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM runs ORDER BY timestamp DESC, rowid DESC LIMIT ?", (limit,)).fetchall()


FINDING_COLUMNS = """f.id, f.run_id, f.route, f.skill, f.paragraph_index, f.quote, f.issue,
    f.suggested_fix, f.severity, f.confidence, f.block_reason, f.context,
    f.start_position, f.end_position, f.replacement,
    r.accepted, r.reviewer, r.decided_at"""


def get_findings(conn: sqlite3.Connection, run_id: str) -> list[dict]:
    rows = conn.execute(
        f"""SELECT {FINDING_COLUMNS} FROM findings f LEFT JOIN reviews r ON r.finding_id = f.id
            WHERE f.run_id = ? ORDER BY f.paragraph_index, f.id""", (run_id,)).fetchall()
    return [dict(row) for row in rows]


def run_report(conn: sqlite3.Connection, run_id: str) -> dict | None:
    """The run as a reader sees it now: confident findings plus those a reviewer accepted."""
    run = conn.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
    if run is None:
        return None
    findings = get_findings(conn, run_id)
    log = json.loads(run["data"])
    failed_skills = {name: s["failed"] for name, s in log["skills"].items() if s["failed"]}
    report = [f for f in findings if f["route"] == "reported"
              or (f["route"] == "queued" and f["accepted"] == 1)]
    return {
        "run_id": run_id,
        "timestamp": run["timestamp"],
        "document": run["document"],
        "status": run["status"],
        "partial": bool(run["partial"]),
        "error": log.get("error"),
        "choices": log.get("choices"),  # None for runs saved before choices existed
        "saved_ai_answers": log.get("saved_ai_answers", False),
        "failed_skills": failed_skills,
        "not_checked": not_checked(run["status"], log.get("table_count"),
                                   log.get("unreadable_font_count") or 0, bool(log.get("choices")),
                                   failed_skills, log.get("form_field_count") or 0,
                                   bool(log.get("has_table_of_contents"))),
        "report": report,
        "font_groups": group_font_findings(report),  # the font findings again, grouped for display
        "pending_review": [f for f in findings if f["route"] == "queued" and f["accepted"] is None],
        "rejected_by_reviewer": [f for f in findings if f["route"] == "queued" and f["accepted"] == 0],
        "dismissed": [f for f in findings if f["route"] == "dismissed"],
        "blocked": [f for f in findings if f["route"] == "blocked"],
        "cost_usd": run["cost_usd"],
        "latency_seconds": run["latency_seconds"],
        "trace_url": log.get("trace_url"),
    }


def review_queue(conn: sqlite3.Connection) -> list[dict]:
    """Every queued finding still waiting for a decision, oldest run first."""
    rows = conn.execute(
        f"""SELECT {FINDING_COLUMNS}, runs.document, runs.timestamp
            FROM findings f
            JOIN runs ON runs.run_id = f.run_id
            LEFT JOIN reviews r ON r.finding_id = f.id
            WHERE f.route = 'queued' AND r.finding_id IS NULL
            ORDER BY runs.timestamp, f.id""").fetchall()
    return [dict(row) for row in rows]


# --- Human review -------------------------------------------------------------

def record_decision(conn: sqlite3.Connection, finding_id: int, accepted: bool,
                    reviewer: str) -> str:
    """Save a decision and return the run's status afterwards.

    The run becomes final when none of its queued findings is still undecided.
    """
    row = conn.execute(
        """SELECT f.run_id, f.route, r.finding_id AS decided
           FROM findings f LEFT JOIN reviews r ON r.finding_id = f.id WHERE f.id = ?""",
        (finding_id,)).fetchone()
    if row is None:
        raise ReviewError(f"Finding {finding_id} does not exist.")
    if row["route"] != "queued":
        raise ReviewError(f"Finding {finding_id} is not in the review queue.")
    if row["decided"] is not None:
        raise ReviewError(f"Finding {finding_id} has already been reviewed.")

    run_id = row["run_id"]
    entry = HistoryEntry(number=len(get_history(conn, run_id)) + 1,
                         action="correct_in_word" if accepted else "not_a_problem",
                         finding_ids=[finding_id], reviewer=reviewer,
                         at=datetime.now(UTC).isoformat(timespec="seconds"))
    try:
        add_history(conn, run_id, entry)
    except sqlite3.IntegrityError as error:
        raise ReviewError("Someone else changed this document at the same moment. Try again.") from error
    return conn.execute("SELECT status FROM runs WHERE run_id = ?", (run_id,)).fetchone()["status"]


def get_history(conn: sqlite3.Connection, run_id: str) -> list[HistoryEntry]:
    rows = conn.execute("SELECT * FROM history WHERE run_id = ? ORDER BY number", (run_id,)).fetchall()
    return [HistoryEntry(**{**dict(row), "finding_ids": json.loads(row["finding_ids"])}) for row in rows]


def add_history(conn: sqlite3.Connection, run_id: str, entry: HistoryEntry) -> None:
    """Save one decision, and bring the review queue and the run's status in line with it.

    Raises sqlite3.IntegrityError, with nothing saved, if the number is already taken.
    """
    with conn:  # commits, or rolls back on an error
        conn.execute(
            """INSERT INTO history (run_id, number, action, finding_ids, text, reviewer, at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (run_id, entry.number, entry.action, json.dumps(entry.finding_ids), entry.text,
             entry.reviewer, entry.at))
        queued = {row["id"] for row in conn.execute(
            "SELECT id FROM findings WHERE run_id = ? AND route = 'queued'", (run_id,))}
        decided = sorted(queued.intersection(entry.finding_ids))
        if not decided:
            return
        conn.executemany("DELETE FROM reviews WHERE finding_id = ?", [(id,) for id in decided])
        if entry.action != "undo":
            accepted = int(entry.action not in ("not_a_problem", "reject"))
            conn.executemany(
                "INSERT INTO reviews (finding_id, accepted, reviewer, decided_at) VALUES (?, ?, ?, ?)",
                [(id, accepted, entry.reviewer, entry.at) for id in decided])
        waiting = conn.execute(
            """SELECT COUNT(*) FROM findings f LEFT JOIN reviews r ON r.finding_id = f.id
               WHERE f.run_id = ? AND f.route = 'queued' AND r.finding_id IS NULL""",
            (run_id,)).fetchone()[0]
        conn.execute("UPDATE runs SET status = ? WHERE run_id = ?",
                     ("needs_review" if waiting else "final", run_id))


def rejected_findings(conn: sqlite3.Connection) -> list[dict]:
    """Findings a reviewer rejected: hard negatives for the next evaluation round."""
    rows = conn.execute(
        f"""SELECT {FINDING_COLUMNS}, runs.document FROM findings f
            JOIN reviews r ON r.finding_id = f.id JOIN runs ON runs.run_id = f.run_id
            WHERE r.accepted = 0 ORDER BY r.decided_at""").fetchall()
    return [dict(row) for row in rows]
