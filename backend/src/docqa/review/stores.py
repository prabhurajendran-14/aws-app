"""Where a review keeps its data, behind two small interfaces.

Here: a folder and SQLite. On AWS these become S3 and DynamoDB. Every call names the run, and
one decision is one record, so both fit. Nothing outside this file knows about paths or SQL.
"""
from __future__ import annotations

import sqlite3
import uuid
from pathlib import Path
from typing import Protocol

from docqa import storage
from docqa.review.models import CheckedRun, HistoryEntry


class HistoryChanged(Exception):
    """Someone else saved a decision with the same number first."""


class OriginalStore(Protocol):
    """The uploaded files. A file is written once and never changed."""

    def save(self, run_id: str, data: bytes) -> None:
        """Raises FileExistsError if the run already has a file."""

    def read(self, run_id: str) -> bytes | None: ...


class RunStore(Protocol):
    """Checked runs and the history of decisions on them."""

    def load(self, run_id: str) -> CheckedRun | None: ...

    def history(self, run_id: str) -> list[HistoryEntry]:
        """Oldest first."""

    def add(self, run_id: str, entry: HistoryEntry) -> None:
        """Raises HistoryChanged, with nothing saved, if the number is already taken."""


def is_run_id(run_id: str) -> bool:
    """Run IDs are UUIDs. Anything else could be a path that leads out of the folder."""
    try:
        return str(uuid.UUID(run_id)) == run_id
    except ValueError:
        return False


class FolderOriginalStore:
    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def save(self, run_id: str, data: bytes) -> None:
        if not is_run_id(run_id):
            raise ValueError("This is not a run ID.")
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)  # only the owner can look inside
        path = self.folder / f"{run_id}.docx"
        with open(path, "xb") as file:  # x: fails if the file exists
            file.write(data)

    def read(self, run_id: str) -> bytes | None:
        if not is_run_id(run_id):
            return None
        try:
            return (self.folder / f"{run_id}.docx").read_bytes()
        except FileNotFoundError:
            return None


class SqliteRunStore:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def load(self, run_id: str) -> CheckedRun | None:
        report = storage.run_report(self.conn, run_id)
        if report is None:
            return None
        findings = [row for row in storage.get_findings(self.conn, run_id)
                    if row["route"] in ("reported", "queued")]
        return CheckedRun.model_validate({**report, "findings": findings})

    def history(self, run_id: str) -> list[HistoryEntry]:
        return storage.get_history(self.conn, run_id)

    def add(self, run_id: str, entry: HistoryEntry) -> None:
        try:
            storage.add_history(self.conn, run_id, entry)
        except sqlite3.IntegrityError as error:
            if any(saved.number == entry.number for saved in self.history(run_id)):
                raise HistoryChanged from error
            raise
