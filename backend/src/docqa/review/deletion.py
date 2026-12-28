"""The one way to delete a document, and the work that deletes what is due.

"Delete document", the 24 hours and a refused document all end in delete_document. It first marks the run, and from
then on nobody can open the document. Then it deletes the text, the working copy and the file. If one of these
fails, or the server stops in between, the run stays on a list in the database, and the app tries again every
ten minutes and at each start. So the database and the files cannot disagree for good.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from docqa import storage
from docqa.config import Settings
from docqa.review.report import log_without_text
from docqa.review.stores import OriginalStore, RunStore, is_run_id, open_originals, open_runs

logger = logging.getLogger(__name__)
EVERY = timedelta(minutes=10)
UPLOAD_PREFIX = "upload-"  # of the folder in which an upload is looked at, among the working copies


def delete_document(run_id: str, runs: RunStore, originals: OriginalStore, working: Path, now: datetime) -> bool:
    """False: nobody can open the document any more, but a part of it is still to be deleted.

    Raises the error of the storage if the run could not be marked. Then nothing has been deleted.
    """
    runs.mark_deleted(run_id, now)
    done = attempt("text", run_id, lambda: runs.delete_text(run_id))
    if is_run_id(run_id):  # nothing else has a file, and no path may be made of it
        done &= attempt("working copy", run_id, lambda: remove_folder(working / run_id))
        done &= attempt("file", run_id, lambda: originals.delete(run_id))
    return done and attempt("entry on the list", run_id, lambda: runs.deletion_done(run_id))


def attempt(what: str, run_id: str, step: Callable[[], None]) -> bool:
    """One step. An error does not stop the others. It can quote the document, so only its type is logged."""
    try:
        step()
    except Exception as error:
        logger.error("The %s of run %s could not be deleted: %s", what, run_id, type(error).__name__)
        return False
    return True


def remove_folder(folder: Path) -> None:
    if folder.exists():
        shutil.rmtree(folder)


def delete_due(settings: Settings, now: datetime) -> None:
    """Deletes every document whose time has come. Never raises: the next round tries again."""
    try:
        with open_runs(settings) as runs:
            originals = open_originals(settings)
            for run_id in runs.due(now):
                try:
                    delete_document(run_id, runs, originals, settings.storage.working(), now)
                except Exception as error:
                    logger.error("Run %s could not be marked as deleted: %s", run_id, type(error).__name__)
            runs.forget_old(now)
    except Exception as error:
        logger.error("What is due could not be deleted: %s", type(error).__name__)


async def keep_deleting(settings: Settings) -> None:
    """For as long as the app runs. Not in the thread that answers requests, because a storage can be slow."""
    while True:
        try:
            await asyncio.to_thread(delete_due, settings, datetime.now(UTC))
        except Exception as error:
            logger.error("A round of deleting has failed: %s", type(error).__name__)
        await asyncio.sleep(EVERY.total_seconds())


# --- Before the app answers its first request --------------------------------------------------------------

def prepare(settings: Settings, now: datetime) -> None:
    """Removes the working copies that a crash has left. On a laptop it also puts the documents of an earlier
    version, which knew no deletion, on the list, and says how many of them will be deleted right away."""
    steps = [remove_working_copies]
    if settings.storage.kind == "local":
        steps += [list_older_documents, clean_log]
    for step in steps:
        try:
            step(settings, now)
        except Exception as error:
            logger.error("Preparing the start has failed: %s", type(error).__name__)


def remove_working_copies(settings: Settings, now: datetime) -> None:
    working = settings.storage.working()
    for folder in working.iterdir() if working.exists() else ():
        if is_run_id(folder.name) or folder.name.startswith(UPLOAD_PREFIX):
            remove_folder(folder)


def list_older_documents(settings: Settings, now: datetime) -> None:
    """Also files without a run. A file with another name than a run ID is not ours, and is left alone."""
    files = {path.stem: datetime.fromtimestamp(path.stat().st_mtime, UTC)
             for path in settings.storage.uploads().glob("*.docx") if is_run_id(path.stem)}
    conn = storage.connect(settings.storage.database())
    try:
        due = storage.complete_list(conn, files)
    finally:
        conn.close()
    if old := sum(at <= now for at in due):
        print(f"{old} {'document is' if old == 1 else 'documents are'} older than 24 hours and will be deleted now.",
              flush=True)


def clean_log(settings: Settings, now: datetime) -> None:
    """Takes the file names and the words of errors out of the lines that an earlier version wrote."""
    path = settings.storage.log_path()
    if not path.exists():
        return
    before = path.read_text(encoding="utf-8", errors="replace").splitlines()
    after = [json.dumps(log_without_text(log)) for log in map(as_log, before) if log is not None]
    if after == before:
        return
    new = path.with_suffix(".new")
    new.write_text("".join(f"{line}\n" for line in after), encoding="utf-8")
    os.replace(new, path)  # all or nothing


def as_log(line: str) -> dict | None:
    """None for a line that was cut off by a crash. It could hold a name, and nobody can read it any more."""
    try:
        log = json.loads(line)
    except json.JSONDecodeError:
        return None
    return log if isinstance(log, dict) else None
