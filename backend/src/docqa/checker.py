"""Checks one document in the background, after /check has answered.

The check runs in the same process as the API. If the process stops, the check is lost, and the run
says so after ten minutes (review/state.py). The original is stored, so it can be checked again.
"""
from __future__ import annotations

import logging
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path

from docqa.config import Limits, Settings
from docqa.guardrails import validate_input
from docqa.llm_client import LLMClient
from docqa.review.stores import RunStore, open_originals, open_runs
from docqa.run_logging import check_document_run, write_jsonl

logger = logging.getLogger(__name__)


def validate_upload(name: str, data: bytes, limits: Limits) -> None:
    """Raises InputError for a wrong type, size or format, before anything is saved."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / name
        path.write_bytes(data)
        validate_input(path, limits)


def run_check(run_id: str, started: str, settings: Settings, client: LLMClient | None) -> None:
    """The check that began at this time, from the stored original to the saved result.

    It never raises, because nobody is waiting for it any more. An error can quote the document,
    so only its type is logged.
    """
    try:
        with open_runs(settings) as runs:
            try:
                check_and_save(run_id, started, settings, client, runs)
            except Exception as error:
                logger.error("The check of run %s failed: %s", run_id, type(error).__name__)
                runs.fail(run_id, started)
    except Exception as error:  # the storage does not answer. After ten minutes the run counts as failed
        logger.error("Run %s could not be marked as failed: %s", run_id, type(error).__name__)


def check_and_save(run_id: str, started: str, settings: Settings, client: LLMClient | None, runs: RunStore) -> None:
    originals = open_originals(settings)
    record, data = runs.record(run_id), originals.read(run_id)
    if record is None or record.document is None or data is None:
        raise LookupError(f"Run {run_id} has no document to check.")
    with working_copy(settings.storage.working(), run_id, record.document, data) as path:
        report, log = check_document_run(path, settings, client, run_id, record.choices)
    if not runs.finish(run_id, started, log, report):
        return  # another check of this document has begun since, so this result does not count
    saved = runs.record(run_id)  # as saved: the storage can refuse a result too
    if saved.status == "rejected_input":
        originals.delete(run_id)
    write_jsonl(saved.log, settings.storage.log_path())


@contextmanager
def working_copy(working: Path, run_id: str, name: str, data: bytes) -> Iterator[Path]:
    """The document as a file in <working>/<run_id>/, for the length of a with block. Each check has
    a folder of its own in there, so a late check cannot remove the file of a newer one."""
    working.mkdir(mode=0o700, parents=True, exist_ok=True)  # only the owner can look inside
    folder = working / run_id
    folder.mkdir(exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(dir=folder) as own:
            path = Path(own) / name
            path.write_bytes(data)
            yield path
    finally:
        with suppress(OSError):  # not empty: another check of this document is running
            folder.rmdir()
