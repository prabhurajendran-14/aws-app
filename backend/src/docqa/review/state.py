"""What a saved run is now, and how long it is kept. Pure: a check that was lost, or a document that is too old,
is seen by its age. So nothing has to notice the loss, and a late deletion shows nothing to anyone."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

from docqa.review.models import RunRecord, RunStatus, State

TEXT_KEPT, RUN_KEPT = timedelta(hours=24), timedelta(days=30)  # after the upload
CHECK_LIMIT = timedelta(minutes=10)  # the AI checks begin no new request after 5 minutes
STILL_CHECKING = "This document is still being checked."
CHECK_STOPPED = ("The check stopped before it was finished. Check the document again. "
                 "You do not have to upload it again.")
DELETED = "This document has been deleted."


class DocumentDeleted(Exception):
    """The run is still known, but its document is deleted or too old to be shown."""


def due_at(uploaded_at: str) -> datetime:
    """When the text of a document must be deleted."""
    return datetime.fromisoformat(uploaded_at) + TEXT_KEPT


def moment(at: datetime) -> str:
    """For the list of what to delete: always in the same form and in UTC, so that two can be compared as text."""
    return at.astimezone(UTC).isoformat(timespec="microseconds")


def is_forgotten(record: RunRecord, now: datetime) -> bool:
    return now >= datetime.fromisoformat(record.uploaded_at) + RUN_KEPT


def state_of(record: RunRecord, now: datetime) -> State:
    if now >= due_at(record.uploaded_at):
        return "gone"
    if record.status == "rejected_input":
        return "refused"  # its text is already deleted, but the user still has to read why
    if record.document is None:
        return "gone"
    if record.status == "checking":
        is_lost = now - datetime.fromisoformat(record.check_started_at) > CHECK_LIMIT
        return "failed" if is_lost else "checking"
    return "failed" if record.status == "failed" else "ready"


def status_of(record: RunRecord, now: datetime) -> RunStatus:
    """The state, and what to tell the user when there will be no result."""
    state = state_of(record, now)
    message = None
    if state == "failed":
        message = CHECK_STOPPED
    elif state == "gone":
        message = DELETED
    elif state == "refused" and record.log:
        message = record.log.error
    return RunStatus(state=state, message=message)
