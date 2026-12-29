"""Where a review keeps its data, behind two small interfaces.

Two versions of each: a folder and SQLite here, for a laptop, and S3 and DynamoDB in aws_stores.py.
The setting storage.kind chooses the pair. Every call names the run, and one decision is one record,
so both fit. Nothing outside these files knows about paths, SQL or AWS.
"""
from __future__ import annotations

import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from docqa import storage
from docqa.config import Settings
from docqa.models import CheckChoices, RunLog
from docqa.review.models import HistoryEntry, RunRecord

if TYPE_CHECKING:
    from docqa.workflow import Report


class HistoryChanged(Exception):
    """Someone else saved a decision with the same number first."""


class OriginalStore(Protocol):
    """The uploaded files. A file is written once and never changed."""

    def save(self, run_id: str, data: bytes) -> None:
        """Raises FileExistsError if the run already has another file."""

    def read(self, run_id: str) -> bytes | None: ...

    def delete(self, run_id: str) -> None:
        """No error if there is no file."""


class RunStore(Protocol):
    """Checked runs and the history of decisions on them."""

    def start(self, run_id: str, document: str, choices: CheckChoices | None, now: str) -> None:
        """A new run, which is being checked from now on. Its text is on the list of what to delete, for a day later."""

    def finish(self, run_id: str, started: str, log: RunLog, report: Report) -> bool:
        """Saves the result of the check that began at this time. A result that is too large to keep
        is saved as refused, with the reason and without its findings.

        False, with nothing saved, if the run is not being checked any more, or another check of it
        has begun since."""

    def fail(self, run_id: str, started: str) -> None:
        """The check that began at this time has stopped without a result. Does nothing if it no longer counts."""

    def restart(self, run_id: str, last_start: str, now: str) -> bool:
        """Begins another check of a run without a result. False, with nothing saved, if the run has a
        result, or if its last check did not begin at last_start: then someone else was first."""

    def record(self, run_id: str) -> RunRecord | None: ...

    def add(self, run_id: str, entry: HistoryEntry) -> None:
        """Raises HistoryChanged, with nothing saved, if the number is already taken, and DocumentDeleted if the
        run is marked as deleted."""

    def count_check(self, now: datetime, most: int) -> bool:
        """Adds one to the checks of this day (UTC), all in one step. False, with nothing added, if there are
        already so many. Only online: a laptop has no limit and does not count."""

    def count_tour(self, now: datetime, most: int) -> bool:
        """The same for the tours that visitors start without the access code."""

    # Deleting a document, in this order. review/deletion.py is the only caller. Every step can be repeated.

    def mark_deleted(self, run_id: str, now: datetime) -> None:
        """All or nothing: from here on the run has no text for anyone, a running check of it has failed, and it is
        on the list to be deleted now. Nothing is deleted yet. An unknown run is put on the list too."""

    def delete_text(self, run_id: str) -> None:
        """Deletes the file name, the words of the findings and typed text. The facts and decisions stay."""

    def deletion_done(self, run_id: str) -> None:
        """Takes the run off the list."""

    def due(self, now: datetime) -> list[str]:
        """The runs on the list whose time has come."""

    def forget_old(self, now: datetime) -> None:
        """Deletes the runs that are older than 30 days."""


def open_originals(settings: Settings) -> OriginalStore:
    if settings.storage.kind == "aws":
        from docqa.review import aws_stores  # here, so that a laptop never loads boto3
        return aws_stores.S3OriginalStore(aws_stores.aws_client("s3"), settings.storage.bucket)
    return FolderOriginalStore(settings.storage.uploads())


@contextmanager
def open_runs(settings: Settings) -> Iterator[RunStore]:
    if settings.storage.kind == "aws":
        from docqa.review import aws_stores
        yield aws_stores.DynamoRunStore(aws_stores.aws_client("dynamodb"), settings.storage.table)
        return
    conn = storage.connect(settings.storage.database())
    try:
        yield SqliteRunStore(conn)
    finally:
        conn.close()


def storage_problems(settings: Settings) -> list[str]:
    """What of the storage cannot be used, in words that are safe to log. A laptop makes its own when it needs it."""
    if settings.storage.kind == "aws":
        from docqa.review import aws_stores
        return aws_stores.storage_problems(settings.storage.bucket, settings.storage.table)
    return []


def is_run_id(run_id: str) -> bool:
    """Run IDs are UUIDs. Anything else could be a path that leads out of the folder."""
    try:
        return str(uuid.UUID(run_id)) == run_id
    except ValueError:
        return False


def file_name(run_id: str) -> str:
    if not is_run_id(run_id):
        raise ValueError("This is not a run ID.")
    return f"{run_id}.docx"


class FolderOriginalStore:
    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def save(self, run_id: str, data: bytes) -> None:
        path = self.folder / file_name(run_id)
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)  # only the owner can look inside
        with open(path, "xb") as file:  # x: fails if the file exists
            file.write(data)

    def read(self, run_id: str) -> bytes | None:
        if not is_run_id(run_id):
            return None
        try:
            return (self.folder / file_name(run_id)).read_bytes()
        except FileNotFoundError:
            return None

    def delete(self, run_id: str) -> None:
        (self.folder / file_name(run_id)).unlink(missing_ok=True)


class SqliteRunStore:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def start(self, run_id: str, document: str, choices: CheckChoices | None, now: str) -> None:
        storage.start_run(self.conn, run_id, document, choices, now)

    def finish(self, run_id: str, started: str, log: RunLog, report: Report) -> bool:
        return storage.finish_run(self.conn, run_id, started, log, report)

    def fail(self, run_id: str, started: str) -> None:
        storage.fail_run(self.conn, run_id, started)

    def restart(self, run_id: str, last_start: str, now: str) -> bool:
        return storage.restart_run(self.conn, run_id, last_start, now)

    def record(self, run_id: str) -> RunRecord | None:
        return storage.get_record(self.conn, run_id)

    def count_check(self, now: datetime, most: int) -> bool:
        return True

    def count_tour(self, now: datetime, most: int) -> bool:
        return True

    def mark_deleted(self, run_id: str, now: datetime) -> None:
        storage.mark_deleted(self.conn, run_id, now)

    def delete_text(self, run_id: str) -> None:
        storage.delete_text(self.conn, run_id)

    def deletion_done(self, run_id: str) -> None:
        storage.deletion_done(self.conn, run_id)

    def due(self, now: datetime) -> list[str]:
        return storage.due(self.conn, now)

    def forget_old(self, now: datetime) -> None:
        storage.forget_old(self.conn, now)

    def add(self, run_id: str, entry: HistoryEntry) -> None:
        try:
            storage.add_history(self.conn, run_id, entry)
        except sqlite3.IntegrityError as error:
            if any(saved.number == entry.number for saved in storage.get_history(self.conn, run_id)):
                raise HistoryChanged from error
            raise
