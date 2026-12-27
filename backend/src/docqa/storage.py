"""SQLite storage. One file, no server: right for a single-user tool and a demo.

Four tables:
  runs      one row per checked document (key numbers + the full RunLog as JSON)
  findings  every finding from a run, with where it went: reported, queued,
            dismissed or blocked, plus the paragraph text for reviewers. Findings on
            spaces also have their exact position in that text and the replacement
  reviews   the current decision on a queued finding
  history   every decision and undo in a run, in order. The table reviews follows from it

A run's status in the runs table is the live one: checking until its result is saved,
then for example needs_review, and final when the last queued finding is decided. It is
failed when the check stopped with an error.
The RunLog JSON records the run as it was when the check finished. Until then the
column data holds only the choices.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import TYPE_CHECKING

from docqa.models import CheckChoices, RunLog
from docqa.review.models import HistoryEntry, RunRecord, StoredFinding
from docqa.review.report import NOT_A_PROBLEM, report_of, status_after, stored_findings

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
    data            TEXT NOT NULL,
    check_started_at TEXT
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
ADDED_COLUMNS = {
    "findings": {"start_position": "INTEGER", "end_position": "INTEGER", "replacement": "TEXT"},
    "runs": {"check_started_at": "TEXT"},
}


def connect(db_path: str | Path) -> sqlite3.Connection:
    # check_same_thread=False: FastAPI may use the connection from a worker thread.
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row  # rows behave like dicts: row["status"]
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    if missing_columns(conn):
        add_columns(conn)
    return conn


def missing_columns(conn: sqlite3.Connection) -> list[tuple[str, str, str]]:
    """Table, name and type of each column that this database does not have yet."""
    missing = []
    for table, columns in ADDED_COLUMNS.items():
        present = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
        missing += [(table, name, kind) for name, kind in columns.items() if name not in present]
    return missing


def add_columns(conn: sqlite3.Connection) -> None:
    """Bring a database from an earlier version up to date, keeping its rows."""
    conn.execute("BEGIN IMMEDIATE")  # one request at a time; the others then find nothing missing
    with conn:  # commits, or rolls back on an error
        for table, name, kind in missing_columns(conn):
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {kind}")


# --- Writing a run ------------------------------------------------------------

def start_run(conn: sqlite3.Connection, run_id: str, document: str, choices: CheckChoices | None,
              now: str) -> None:
    with conn:  # commits, or rolls back on an error
        conn.execute(
            """INSERT INTO runs (run_id, timestamp, check_started_at, document, status, partial, reported, queued,
                                 blocked, dismissed, errors, input_tokens, output_tokens, cost_usd,
                                 latency_seconds, data)
               VALUES (?, ?, ?, ?, 'checking', 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, ?)""",
            (run_id, now, now, document, json.dumps({"choices": choices.model_dump() if choices else None})))


def finish_run(conn: sqlite3.Connection, run_id: str, started: str, log: RunLog, report: Report) -> bool:
    """Save the result of the check that began at this time. False, with nothing saved, if it no longer counts."""
    with conn:  # commits, or rolls back on an error
        updated = conn.execute(
            """UPDATE runs SET status = ?, partial = ?, model = ?, reported = ?, queued = ?, blocked = ?,
                               dismissed = ?, errors = ?, input_tokens = ?, output_tokens = ?, cost_usd = ?,
                               latency_seconds = ?, data = ?
               WHERE run_id = ? AND status = 'checking' AND check_started_at = ?""",
            (log.status, int(log.partial), log.model, log.totals.reported, log.totals.queued, log.totals.blocked,
             log.totals.dismissed, len(log.errors), log.totals.input_tokens, log.totals.output_tokens,
             log.totals.cost_usd, log.latency_seconds, log.model_dump_json(), run_id, started))
        if updated.rowcount == 0:
            return False
        conn.executemany(
            """INSERT INTO findings (run_id, route, skill, paragraph_index, quote, issue, suggested_fix,
                                     severity, confidence, block_reason, context, start_position,
                                     end_position, replacement)
               VALUES (:run_id, :route, :skill, :paragraph_index, :quote, :issue, :suggested_fix,
                       :severity, :confidence, :block_reason, :context, :start_position,
                       :end_position, :replacement)""",
            [{"run_id": run_id, **finding.model_dump(exclude={"id"})} for finding in stored_findings(report)])
    return True


def fail_run(conn: sqlite3.Connection, run_id: str, started: str) -> None:
    with conn:
        conn.execute("UPDATE runs SET status = 'failed' "
                     "WHERE run_id = ? AND status = 'checking' AND check_started_at = ?", (run_id, started))


def restart_run(conn: sqlite3.Connection, run_id: str, last_start: str, now: str) -> bool:
    with conn:
        updated = conn.execute(
            "UPDATE runs SET status = 'checking', check_started_at = ? "
            "WHERE run_id = ? AND status IN ('checking', 'failed') AND check_started_at = ?",
            (now, run_id, last_start))
    return updated.rowcount == 1


# --- Reading ------------------------------------------------------------------

def get_run(conn: sqlite3.Connection, run_id: str) -> RunLog | None:
    row = conn.execute("SELECT data FROM runs WHERE run_id = ?", (run_id,)).fetchone()
    return RunLog.model_validate(json.loads(row["data"])) if row else None


FINDING_COLUMNS = """f.id, f.run_id, f.route, f.skill, f.paragraph_index, f.quote, f.issue,
    f.suggested_fix, f.severity, f.confidence, f.block_reason, f.context,
    f.start_position, f.end_position, f.replacement,
    r.accepted, r.reviewer, r.decided_at"""


def get_findings(conn: sqlite3.Connection, run_id: str) -> list[dict]:
    rows = conn.execute(
        f"""SELECT {FINDING_COLUMNS} FROM findings f LEFT JOIN reviews r ON r.finding_id = f.id
            WHERE f.run_id = ? ORDER BY f.paragraph_index, f.id""", (run_id,)).fetchall()
    return [dict(row) for row in rows]


def get_record(conn: sqlite3.Connection, run_id: str) -> RunRecord | None:
    run = conn.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
    if run is None:
        return None
    data = json.loads(run["data"])
    return RunRecord(
        run_id=run_id, uploaded_at=run["timestamp"], document=run["document"], status=run["status"],
        check_started_at=run["check_started_at"] or run["timestamp"],
        choices=data.get("choices"),  # None for runs saved before choices existed
        log=RunLog.model_validate(data) if "run_id" in data else None,
        findings=[StoredFinding.model_validate(row) for row in get_findings(conn, run_id)],
        history=get_history(conn, run_id))


def run_report(conn: sqlite3.Connection, run_id: str) -> dict | None:
    record = get_record(conn, run_id)
    return report_of(record) if record else None


# --- Human review -------------------------------------------------------------

def get_history(conn: sqlite3.Connection, run_id: str) -> list[HistoryEntry]:
    rows = conn.execute("SELECT * FROM history WHERE run_id = ? ORDER BY number", (run_id,)).fetchall()
    return [HistoryEntry(**{**dict(row), "finding_ids": json.loads(row["finding_ids"])}) for row in rows]


def add_history(conn: sqlite3.Connection, run_id: str, entry: HistoryEntry) -> None:
    """Save one decision, and bring the table reviews and the run's status in line with it.

    Raises sqlite3.IntegrityError, with nothing saved, if the number is already taken.
    """
    record = get_record(conn, run_id)
    with conn:  # commits, or rolls back on an error
        conn.execute(
            """INSERT INTO history (run_id, number, action, finding_ids, text, reviewer, at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (run_id, entry.number, entry.action, json.dumps(entry.finding_ids), entry.text,
             entry.reviewer, entry.at))
        decided = sorted({f.id for f in record.findings if f.route == "queued"}.intersection(entry.finding_ids))
        conn.executemany("DELETE FROM reviews WHERE finding_id = ?", [(id,) for id in decided])
        if entry.action != "undo":
            accepted = int(entry.action not in NOT_A_PROBLEM)
            conn.executemany(
                "INSERT INTO reviews (finding_id, accepted, reviewer, decided_at) VALUES (?, ?, ?, ?)",
                [(id, accepted, entry.reviewer, entry.at) for id in decided])
        conn.execute("UPDATE runs SET status = ? WHERE run_id = ?", (status_after(record, entry), run_id))


def rejected_findings(conn: sqlite3.Connection) -> list[dict]:
    """Findings a reviewer rejected: hard negatives for the next evaluation round."""
    rows = conn.execute(
        f"""SELECT {FINDING_COLUMNS}, runs.document FROM findings f
            JOIN reviews r ON r.finding_id = f.id JOIN runs ON runs.run_id = f.run_id
            WHERE r.accepted = 0 ORDER BY r.decided_at""").fetchall()
    return [dict(row) for row in rows]
