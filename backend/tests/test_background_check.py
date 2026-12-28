"""A check runs after /check has answered. TestClient waits for it, so these tests look at the end of it,
or replace the check to look at the time before."""
from datetime import UTC, datetime, timedelta

import pytest
from api_setup import CHOICES, SECRET, UNKNOWN, later, says
from stored import everything_stored, saved_files, saved_runs
from word_xml import docx_with, paragraph, run

from docqa.checker import run_check
from docqa.review.stores import open_originals, open_runs

DATA = docx_with(paragraph(run(f"{SECRET} pays. See Section 4")))
STILL = "This document is still being checked."
STOPPED = "The check stopped before it was finished."
PATHS = ("", "/review", "/history", "/result", "/original", "/corrected")


def status(api):
    answer = api.http.get(f"{api.run}/status")
    assert answer.status_code == 200
    return answer.json()


def send(api, data=DATA, **options):
    """Uploads a document. Its check has ended too, unless the test has replaced it."""
    answer = api.upload(data, **options)
    assert answer.status_code == 202, answer.text
    assert list(answer.json()) == ["run_id"]
    api.run_id = answer.json()["run_id"]
    api.run = f"/runs/{api.run_id}"


@pytest.fixture
def never_run(monkeypatch):
    """The check is asked for, but does not begin, as when the server stops at that moment."""
    asked = []
    monkeypatch.setattr("docqa.api.run_check", lambda *args: asked.append(args))
    return asked


@pytest.fixture
def broken(monkeypatch):
    """The check stops with an unexpected error, until the test repairs it."""
    with monkeypatch.context() as patch:
        def stopped(*args, **kwargs):
            raise RuntimeError(f"{SECRET} in /home/someone/file.docx")
        patch.setattr("docqa.run_logging.check_document", stopped)
        yield patch


# --- The usual way -------------------------------------------------------------------------

def test_check_answers_before_the_check_starts(api, never_run, storage_settings):
    send(api)
    assert status(api) == {"state": "checking", "message": None}
    assert saved_files(storage_settings) == {f"{api.run_id}.docx": DATA}
    [(run_id, started, settings, client)] = never_run
    assert (run_id, settings) == (api.run_id, api.settings) and client is not None
    with open_runs(api.settings) as runs:
        assert runs.record(run_id).check_started_at == started


def test_a_finished_check_is_ready(api):
    send(api)
    assert status(api) == {"state": "ready", "message": None}
    assert len(api.review()["findings"]) == 1


def test_review_during_a_check_says_so(api, never_run):
    send(api)
    for path in PATHS:
        says(api.http.get(api.run + path), 409, STILL)
    says(api.decide("accept", 1), 409, STILL)
    says(api.http.post(f"{api.run}/preview", json={"finding_id": 1, "text": "x"}), 409, STILL)


def test_status_of_an_unknown_run(api):
    says(api.http.get(f"{UNKNOWN}/status"), 404, "Run not found.")
    says(api.http.post(f"{UNKNOWN}/check"), 404, "Run not found.")


# --- A check that is lost --------------------------------------------------------------------

def test_a_lost_check_is_failed_after_ten_minutes(api, never_run):
    send(api)
    later(api, minutes=9)
    assert status(api)["state"] == "checking"
    later(api, minutes=11)
    found = status(api)
    assert found["state"] == "failed" and found["message"].startswith(STOPPED)
    for path in PATHS:
        says(api.http.get(api.run + path), 409, STOPPED)


def test_check_again_needs_no_upload(api, broken):
    send(api)
    assert status(api)["state"] == "failed"
    broken.undo()
    answer = api.http.post(f"{api.run}/check")
    assert (answer.status_code, answer.json()) == (202, {"run_id": api.run_id})
    assert status(api) == {"state": "ready", "message": None}
    review = api.review()
    assert (review["document"], review["document_type"], review["font"]) == (
        "made-up.docx", CHOICES["document_type"], CHOICES["font"])
    assert len(review["findings"]) == 1


def test_check_again_starts_the_ten_minutes_again(api, never_run):
    send(api)
    later(api, minutes=11)
    assert api.http.post(f"{api.run}/check").status_code == 202
    assert status(api)["state"] == "checking"
    says(api.http.post(f"{api.run}/check"), 409, STILL)
    assert len(never_run) == 2 and never_run[0][1] != never_run[1][1]


def test_check_again_only_after_a_failed_check(api, never_run):
    send(api)
    says(api.http.post(f"{api.run}/check"), 409, STILL)
    run_check(*never_run[0])
    says(api.http.post(f"{api.run}/check"), 409, "This document has already been checked.")
    assert len(never_run) == 1


def test_check_again_without_the_file(api, never_run):
    """The server stopped between saving the run and saving the file."""
    send(api)
    open_originals(api.settings).delete(api.run_id)
    later(api, minutes=11)
    says(api.http.post(f"{api.run}/check"), 404, "Run not found.")
    assert len(never_run) == 1


def test_an_older_check_cannot_change_a_newer_one(api, never_run, broken, capsys):
    """A laptop slept during a check, and someone pressed Check again. Then the first check goes on."""
    send(api)
    later(api, minutes=11)
    api.http.post(f"{api.run}/check")
    first, second = never_run
    run_check(*first)  # it fails
    assert status(api)["state"] == "checking"
    broken.undo()
    run_check(*first)  # it works, but too late
    assert status(api)["state"] == "checking"
    assert '"run_id"' not in capsys.readouterr().out and not (api.folder / "logs").exists()  # not in the log
    run_check(*second)
    assert status(api)["state"] == "ready"


# --- Errors ------------------------------------------------------------------------------------

def test_an_unexpected_error_marks_the_run_failed(api, broken, caplog):
    send(api)
    assert status(api)["state"] == "failed"
    [line] = [record.getMessage() for record in caplog.records if record.name.startswith("docqa")]
    assert api.run_id in line and "RuntimeError" in line
    assert SECRET not in caplog.text and "/home" not in caplog.text


def test_nothing_is_raised_when_the_storage_is_down_too(api, never_run, broken, monkeypatch, caplog):
    send(api)

    def down(settings):
        raise OSError(f"{SECRET} cannot be reached")
    monkeypatch.setattr("docqa.checker.open_runs", down)
    run_check(*never_run[0])
    assert "OSError" in caplog.text and api.run_id in caplog.text and SECRET not in caplog.text
    assert status(api)["state"] == "checking"  # until the ten minutes are over


@pytest.mark.parametrize("name, data, message", [
    ("notes.txt", b"hello", "Only .docx files are accepted, not '.txt'."),
    ("notes.docx", b"hello", "This is not a valid .docx file."),
    ("large.docx", b"x" * (1024 * 1024 + 1), "File is 1.0 MB; the limit is 1 MB."),
    ("unpacked.docx", docx_with(paragraph(run("x" * 2_000_000))),
     "This file unpacks to more than 1 MB, which is the limit."),
])
def test_a_wrong_file_is_refused_at_once(api, storage_settings, never_run, name, data, message):
    api.settings.limits.max_file_mb = api.settings.limits.max_unpacked_mb = 1
    says(api.upload(data, name=name), 400, message)
    assert (saved_runs(storage_settings), saved_files(storage_settings), never_run) == (set(), {}, [])


def test_a_document_refused_while_reading_keeps_no_file(api, storage_settings):
    send(api, docx_with(*(paragraph(run("Paid.")) for _ in range(2001))))
    assert status(api) == {"state": "refused", "message": "Document has 2001 paragraphs; the limit is 2000."}
    assert saved_files(storage_settings) == {}
    says(api.http.post(f"{api.run}/check"), 409, "it was refused")
    assert "made-up.docx" not in everything_stored(api.folder, storage_settings)
    with open_runs(api.settings) as runs:
        assert runs.due(datetime.now(UTC) + timedelta(days=9)) == []  # nothing is left to delete


# --- The working copy ----------------------------------------------------------------------------

def test_the_working_copy_is_private_and_removed(api, monkeypatch, tmp_path):
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path / "tmp"))
    (tmp_path / "tmp").mkdir()
    working, seen = api.settings.storage.working(), []

    def looks(path, *args, **kwargs):
        [copy] = working.glob("**/*.docx")
        assert (str(copy), copy.read_bytes()) == (path, DATA)
        seen.extend([copy.name, copy.relative_to(working).parts[0], working.stat().st_mode & 0o777])
        raise RuntimeError("Enough.")
    monkeypatch.setattr("docqa.run_logging.check_document", looks)
    send(api)
    assert seen == ["made-up.docx", api.run_id, 0o700]
    assert list(working.iterdir()) == []


def test_an_upload_is_looked_at_in_the_same_folder(api, monkeypatch, never_run):
    """So that a crash at that moment leaves nothing in a place that the app does not clean."""
    seen = []

    def looks(path, limits):
        seen.append(path.relative_to(api.settings.storage.working()).parts[0])
    monkeypatch.setattr("docqa.checker.validate_input", looks)
    send(api)
    [folder] = seen
    assert folder.startswith("upload-") and list(api.settings.storage.working().iterdir()) == []


def test_where_the_working_copies_are(api, monkeypatch, tmp_path):
    """Beside the uploads on a laptop. Online in the container's own temporary folder."""
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path / "tmp"))
    storage = api.settings.storage
    assert storage.working() == (
        storage.uploads().parent / "checking" if storage.kind == "local" else tmp_path / "tmp" / "docqa-checking")
