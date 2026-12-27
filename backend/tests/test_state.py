"""What a saved run is now: being checked, ready, failed or refused. Pure, so no storage is needed."""
from datetime import UTC, datetime, timedelta

import pytest

from docqa.review.models import RunRecord
from docqa.review.state import state_of

START = datetime(2026, 12, 27, 10, 0, tzinfo=UTC)


def record(status="checking"):
    return RunRecord(run_id="x", uploaded_at="2026-12-20T10:00:00+00:00", check_started_at=START.isoformat(),
                     status=status, document="a.docx", choices=None, log=None, findings=[], history=[])


@pytest.mark.parametrize("minutes, seconds, state", [
    (0, 0, "checking"), (9, 59, "checking"), (10, 0, "checking"), (10, 1, "failed"), (60 * 24, 0, "failed")])
def test_state_after_ten_minutes(minutes, seconds, state):
    """Counted from the start of the check, not from the upload."""
    assert state_of(record(), START + timedelta(minutes=minutes, seconds=seconds)) == state


@pytest.mark.parametrize("status, state", [
    ("failed", "failed"), ("rejected_input", "refused"), ("needs_review", "ready"), ("final", "ready")])
def test_a_finished_check_never_changes_its_state(status, state):
    for age in (timedelta(0), timedelta(days=9)):
        assert state_of(record(status), START + age) == state
