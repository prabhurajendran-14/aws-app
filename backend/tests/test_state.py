"""What a saved run is now: being checked, ready, failed, refused or gone. Pure, so no storage is needed."""
from datetime import UTC, datetime, timedelta

import pytest

from docqa.review.models import RunRecord
from docqa.review.state import is_forgotten, state_of, status_of

START = datetime(2026, 12, 27, 10, 0, tzinfo=UTC)


UPLOADED = START - timedelta(hours=1)
STATUSES = [("failed", "failed"), ("rejected_input", "refused"), ("needs_review", "ready"), ("final", "ready")]


def record(status="checking", document="a.docx"):
    return RunRecord(run_id="x", uploaded_at=UPLOADED.isoformat(), check_started_at=START.isoformat(),
                     status=status, document=document, choices=None, log=None, findings=[], history=[])


@pytest.mark.parametrize("minutes, seconds, state", [
    (0, 0, "checking"), (9, 59, "checking"), (10, 0, "checking"), (10, 1, "failed"), (60 * 22, 0, "failed")])
def test_state_after_ten_minutes(minutes, seconds, state):
    """Counted from the start of the check, not from the upload."""
    assert state_of(record(), START + timedelta(minutes=minutes, seconds=seconds)) == state


@pytest.mark.parametrize("status, state", STATUSES)
def test_a_finished_check_never_changes_its_state(status, state):
    for age in (timedelta(0), timedelta(hours=22)):
        assert state_of(record(status), START + age) == state


@pytest.mark.parametrize("status", ["checking", *dict(STATUSES)])
def test_every_document_is_gone_a_day_after_the_upload(status):
    """By its age alone, whatever is still stored."""
    a_day = UPLOADED + timedelta(hours=24)
    assert state_of(record(status), a_day - timedelta(seconds=1)) != "gone"
    assert state_of(record(status), a_day) == "gone"


@pytest.mark.parametrize("status, state", [
    ("failed", "gone"), ("needs_review", "gone"), ("final", "gone"), ("rejected_input", "refused")])
def test_a_document_without_its_text_is_gone(status, state):
    """A refused document is deleted at once, but its user must still be able to read why it was refused."""
    assert state_of(record(status, document=None), START) == state


def test_what_the_user_reads_about_a_deleted_document():
    assert status_of(record("final", document=None), START).message == "This document has been deleted."


def test_a_run_is_forgotten_after_30_days():
    end = UPLOADED + timedelta(days=30)
    assert not is_forgotten(record(), end - timedelta(seconds=1)) and is_forgotten(record(), end)
