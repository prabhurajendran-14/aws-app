"""Online, only a few checks run at once and so many a day. A laptop has no limits."""
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import UTC, datetime

import pytest
from api_setup import later, says
from stored import saved_files, saved_runs, table_items
from word_xml import docx_with, paragraph, run

from docqa.api import app, run_in_place
from docqa.check_limits import Places
from docqa.checker import run_check
from docqa.config import Limits, Settings, load_settings
from docqa.review.aws_stores import aws_client
from docqa.review.stores import open_runs

DATA = docx_with(paragraph(run("Paid.")))
BUSY = "Too many documents are being checked. Try again in a minute."
USED_UP = "All 50 checks for today have been used. Try again after midnight (UTC)."
MORNING = datetime(2026, 12, 27, 8, tzinfo=UTC)
aws_only = pytest.mark.parametrize("storage_settings", ["aws"], indirect=True)


@pytest.fixture(autouse=True)
def all_places_come_back():
    yield
    assert app.state.places.taken == 0


@contextmanager
def all_places_taken():
    """Two other checks are running."""
    places = app.state.places
    assert places.take(2) and places.take(2)
    yield
    places.give_back()
    places.give_back()


@pytest.fixture
def two_running():
    with all_places_taken():
        yield


@pytest.fixture
def stopped(monkeypatch):
    """Checks end with an unexpected error, until the test repairs them."""
    with monkeypatch.context() as patch:
        def stops(*args, **kwargs):
            raise RuntimeError("made up")
        patch.setattr("docqa.run_logging.check_document", stops)
        yield patch


def counted(api):
    """The number of checks that the table has for today, or 0."""
    return sum(int(item["checks"]) for item in table_items(api.storage) if item["run_id"] == "CHECKS-PER-DAY")


def use(api, count):
    """This many checks have already been used today."""
    with open_runs(api.settings) as runs:
        for _ in range(count):
            assert runs.count_check(datetime.now(UTC), 50)


def failed_run(api):
    answer = api.upload(DATA)
    assert answer.status_code == 202
    api.run = f"/runs/{answer.json()['run_id']}"
    assert api.http.get(f"{api.run}/status").json()["state"] == "failed"


def test_the_limits_that_the_owner_chose():
    for limits in (Limits(), load_settings().limits):
        assert (limits.max_checks_at_once, limits.max_checks_per_day, limits.max_unpacked_mb) == (2, 50, 50)


@pytest.mark.parametrize("name", ["max_checks_at_once", "max_checks_per_day"])
def test_a_limit_of_zero_is_a_mistake(name):
    with pytest.raises(ValueError, match=name):
        Limits(**{name: 0})


# --- At once ---------------------------------------------------------------------------------------

@aws_only
def test_an_upload_is_refused_when_all_places_are_taken(api, two_running):
    says(api.upload(DATA), 429, BUSY)
    assert (saved_runs(api.storage), saved_files(api.storage), counted(api)) == (set(), {}, 0)
    assert table_items(api.storage) == []


@aws_only
def test_a_place_is_free_again_after_each_check(api):
    for _ in range(3):
        assert api.upload(DATA).status_code == 202
    assert counted(api) == 3


@aws_only
def test_a_check_has_its_place_until_it_ends(api, monkeypatch):
    seen = []
    monkeypatch.setattr("docqa.api.run_check", lambda *args: seen.append(app.state.places.taken))
    api.upload(DATA)
    assert seen == [1]


@aws_only
def test_a_failed_check_gives_its_place_back(api, stopped):
    failed_run(api)
    assert app.state.places.taken == 0


def test_a_check_that_breaks_in_an_unknown_way_gives_its_place_back(monkeypatch):
    def breaks(*args):
        raise SystemExit
    monkeypatch.setattr("docqa.api.run_check", breaks)
    places = Places()
    places.take(1)
    with pytest.raises(SystemExit):
        run_in_place(places, "made-up", "made-up", Settings(), None)
    assert places.taken == 0


@aws_only
def test_deleting_during_a_check_gives_the_place_back_when_the_check_ends(api, monkeypatch):
    """Not earlier, because the check still uses the memory of the container."""
    taken = []

    def deleted_first(run_id, *args):
        assert api.http.delete(f"/runs/{run_id}").json() == {"state": "gone"}
        taken.append(app.state.places.taken)
        run_check(run_id, *args)
    monkeypatch.setattr("docqa.api.run_check", deleted_first)
    api.upload(DATA)
    assert taken == [1] and app.state.places.taken == 0


@aws_only
@pytest.mark.parametrize("broken", ["docqa.review.aws_stores.DynamoRunStore.count_check",
                                    "docqa.review.aws_stores.DynamoRunStore.start",
                                    "docqa.review.aws_stores.S3OriginalStore.save"])
def test_a_storage_error_gives_the_place_back(api, monkeypatch, broken):
    def fails(*args):
        raise OSError("made up")
    monkeypatch.setattr(broken, fails)
    says(api.upload(DATA), 500, "Something went wrong on the server.")
    assert app.state.places.taken == 0


def test_two_threads_cannot_take_the_last_place():
    places, ready = Places(), threading.Barrier(16)

    def take(_):
        ready.wait()
        return places.take(2)
    with ThreadPoolExecutor(16) as threads:
        assert sum(threads.map(take, range(16))) == 2


# --- Per day ---------------------------------------------------------------------------------------

@aws_only
def test_the_last_check_of_the_day(api):
    use(api, 49)
    assert api.upload(DATA).status_code == 202
    before = saved_runs(api.storage), saved_files(api.storage)
    says(api.upload(DATA), 429, USED_UP)
    assert (saved_runs(api.storage), saved_files(api.storage)) == before
    assert counted(api) == 50 and app.state.places.taken == 0


@aws_only
def test_a_new_day_begins_at_midnight_utc(storage_settings):
    with open_runs(Settings(storage=storage_settings)) as runs:
        late = datetime.fromisoformat("2026-12-28T00:30:00+01:00")  # 23:30 UTC, so still the 27th
        assert runs.count_check(MORNING, 2) and runs.count_check(late, 2)
        assert not runs.count_check(datetime(2026, 12, 27, 23, 59, 59, tzinfo=UTC), 2)
        assert runs.count_check(datetime(2026, 12, 28, tzinfo=UTC), 2)


@aws_only
def test_the_record_of_a_day(storage_settings):
    """Terraform and the plan name these keys. A lower limit works at once, also for a day that has begun."""
    with open_runs(Settings(storage=storage_settings)) as runs:
        assert [runs.count_check(MORNING, most) for most in (3, 3, 2)] == [True, True, False]
    [item] = table_items(storage_settings)
    assert item == {"run_id": "CHECKS-PER-DAY", "part": "2026-12-27", "checks": 2,
                    "expires_at": int(datetime(2027, 1, 26, 8, tzinfo=UTC).timestamp())}


@aws_only
def test_the_table_compares_and_adds_in_one_step(storage_settings, monkeypatch):
    """So two uploads cannot take the last check together. The stand-in for AWS has no such promise between threads,
    so this looks at what is asked: one change with a condition, and nothing read before it."""
    client, asked = aws_client("dynamodb"), []
    real = client._make_api_call

    def watched(name, request):
        asked.append((name, request.get("ConditionExpression")))
        return real(name, request)
    monkeypatch.setattr(client, "_make_api_call", watched)
    with open_runs(Settings(storage=storage_settings)) as runs:
        runs.count_check(MORNING, 1)
        runs.count_check(MORNING, 1)
    assert asked == [("UpdateItem", "attribute_not_exists(checks) OR checks < :most")] * 2


# --- What counts -----------------------------------------------------------------------------------

@aws_only
def test_a_wrong_file_uses_up_nothing(api, two_running):
    """It is also told what is wrong with it, and not that it should come back later."""
    says(api.upload(b"hello"), 400, "not a valid .docx")
    assert counted(api) == 0


@aws_only
def test_check_again_counts(api, stopped):
    failed_run(api)
    stopped.undo()
    assert api.http.post(f"{api.run}/check").status_code == 202
    assert counted(api) == 2


@aws_only
def test_check_again_is_refused_and_can_be_tried_later(api, stopped):
    failed_run(api)
    before = table_items(api.storage)
    with all_places_taken():
        says(api.http.post(f"{api.run}/check"), 429, BUSY)
    assert table_items(api.storage) == before
    use(api, 49)
    says(api.http.post(f"{api.run}/check"), 429, USED_UP)
    assert api.http.get(f"{api.run}/status").json()["state"] == "failed"


@aws_only
def test_check_again_of_a_document_that_needs_none_uses_up_nothing(api):
    address = f"/runs/{api.upload(DATA).json()['run_id']}/check"
    says(api.http.post(address), 409, "This document has already been checked.")
    later(api, hours=25)
    says(api.http.post(address), 410, "This document has been deleted.")
    assert counted(api) == 1


@aws_only
def test_the_tour_does_not_count(api, two_running):
    use(api, 50)
    assert api.http.post("/sample").status_code == 200
    assert counted(api) == 50


@pytest.mark.parametrize("storage_settings", ["local"], indirect=True)
def test_a_laptop_has_no_limits(api, two_running):
    api.settings.limits = Limits(max_checks_at_once=1, max_checks_per_day=1)
    for _ in range(3):
        assert api.upload(DATA).status_code == 202


@aws_only
def test_the_number_of_a_day_is_not_a_run(api):
    use(api, 1)
    for path in ("/status", "/review", "/history", "", "/corrected"):
        says(api.http.get(f"/runs/CHECKS-PER-DAY{path}"), 404, "Run not found.")
    says(api.http.delete("/runs/CHECKS-PER-DAY"), 404, "Run not found.")
    assert counted(api) == 1
