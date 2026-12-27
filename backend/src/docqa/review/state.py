"""What a saved run is now. Pure: a check that was lost is seen by its age, so nothing has to notice the loss."""
from __future__ import annotations

from datetime import datetime, timedelta

from docqa.review.models import RunRecord, RunStatus, State

CHECK_LIMIT = timedelta(minutes=10)  # the AI checks begin no new request after 5 minutes
STILL_CHECKING = "This document is still being checked."
CHECK_STOPPED = ("The check stopped before it was finished. Check the document again. "
                 "You do not have to upload it again.")


def state_of(record: RunRecord, now: datetime) -> State:
    if record.status == "checking":
        is_lost = now - datetime.fromisoformat(record.check_started_at) > CHECK_LIMIT
        return "failed" if is_lost else "checking"
    if record.status == "failed":
        return "failed"
    return "refused" if record.status == "rejected_input" else "ready"


def status_of(record: RunRecord, now: datetime) -> RunStatus:
    """The state, and what to tell the user when there will be no result."""
    state = state_of(record, now)
    message = None
    if state == "failed":
        message = CHECK_STOPPED
    elif state == "refused" and record.log:
        message = record.log.error
    return RunStatus(state=state, message=message)
