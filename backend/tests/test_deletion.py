"""Deleting a document: at once, after a day, and when a part of it fails.

What proves that the text is gone is a search through the raw bytes of everything that is stored, and the same
search must find the text before."""
import json
import os
import shutil
import sqlite3
import threading
import time
import uuid
from datetime import UTC, datetime, timedelta

import boto3
import pytest
from api_setup import LLM, SECRET, UNKNOWN, later, says, use_clock
from botocore.exceptions import ClientError
from fastapi.testclient import TestClient
from stored import contents, everything_stored, run_items, saved_files, saved_runs
from test_positions import OLD_DATABASE
from test_stores import CHOICES, RUN, STARTED, aws_only, entry, local_only
from word_xml import docx_with, paragraph, run

from docqa import storage
from docqa.api import app, get_client
from docqa.config import Settings
from docqa.llm_client import FakeBackend, LLMClient, LLMResponse, ToolCall
from docqa.models import Finding
from docqa.review import deletion
from docqa.review.deletion import delete_document, delete_due, prepare
from docqa.review.models import HistoryEntry
from docqa.review.state import DocumentDeleted
from docqa.review.stores import open_originals, open_runs
from docqa.run_logging import build_run_log
from docqa.workflow import Report

SECRETS = ("made-up.docx", SECRET, "the Supplier")  # the name, words of the document and typed text
GONE = "This document has been deleted."


def now():
    return datetime.now(UTC)


def stored(api):
    text = everything_stored(api.folder, api.storage)
    return [secret for secret in SECRETS if secret in text]


def reviewed(api):
    """A checked document with an accepted fix and a typed replacement."""
    api.start(paragraph(run(f"{SECRET} pays the Provider. See Section 4")),
              ai={"defined_terms": [(0, "the Provider")], "party_names": [(0, SECRET)]})
    assert api.decide("accept", *api.ids("accept")).status_code == 200
    assert api.decide("replace", api.ids("replace")[0], text="the Supplier").status_code == 200
    assert stored(api) == list(SECRETS)  # or the search below would prove nothing


def answers(api):
    """The status of every address that shows text or could begin to."""
    decision = {"action": "undo", "finding_ids": [1], "reviewer": "Sam Example"}
    return [answer.status_code for answer in (
        *(api.http.get(api.run + path) for path in ("", "/review", "/result", "/original", "/corrected")),
        api.http.post(f"{api.run}/preview", json={"finding_id": 1, "text": "x"}),
        api.http.post(f"{api.run}/decisions", json=decision), api.http.post(f"{api.run}/check"))]


def is_gone(api):
    assert set(answers(api)) == {410}
    assert api.http.get(f"{api.run}/status").json() == {"state": "gone", "message": GONE}


def nothing_to_do(api):
    with open_runs(api.settings) as runs:
        return runs.due(now() + timedelta(days=99)) == []


def uploaded_at(api):
    with open_runs(api.settings) as runs:
        return datetime.fromisoformat(runs.record(api.run.removeprefix("/runs/")).uploaded_at)


def fails_once(monkeypatch, api, name):
    """This step of the storage fails the next time, with an error that quotes the document."""
    with open_runs(api.settings) as runs:
        store = open_originals(api.settings) if name == "delete" else runs
    works, failed = getattr(type(store), name), []

    def step(*args):
        if failed:
            return works(*args)
        failed.append(True)
        raise RuntimeError(" ".join(SECRETS))
    monkeypatch.setattr(type(store), name, step)


# --- The whole way ---------------------------------------------------------------------------------

@pytest.mark.parametrize("how", ["delete now", "after 24 hours"])
def test_delete_leaves_no_text(api, how):
    reviewed(api)
    if how == "delete now":
        answer = api.http.delete(api.run)
        assert (answer.status_code, answer.json()) == (200, {"state": "gone"})
    else:
        delete_due(api.settings, uploaded_at(api) + timedelta(hours=23, minutes=59))
        assert stored(api) == list(SECRETS)
        delete_due(api.settings, uploaded_at(api) + timedelta(hours=24))
    assert stored(api) == [] and saved_files(api.storage) == {}
    is_gone(api)
    assert nothing_to_do(api)

    history = api.http.get(f"{api.run}/history").json()  # the decisions stay
    assert [(e["number"], e["action"], e["text"], e["reviewer"]) for e in history] == [
        (1, "accept", None, "Sam Example"), (2, "replace", None, "Sam Example")]
    with open_runs(api.settings) as runs:
        record = runs.record(api.run.removeprefix("/runs/"))
    assert (record.document, record.findings, record.status) == (None, [], "final")
    assert record.log.totals.reported == 3 and record.log.document == ""


def test_only_this_document_is_deleted(api):
    reviewed(api)
    first = api.run
    api.start(paragraph(run("Another Walrus pays. See Section 4")), name="other.docx")
    before = api.review()
    api.http.delete(first)
    assert stored(api) == [] and api.review() == before
    assert "Another Walrus" in everything_stored(api.folder, api.storage)


def test_delete_twice(api):
    reviewed(api)
    for _ in range(2):
        answer = api.http.delete(api.run)
        assert (answer.status_code, answer.json()) == (200, {"state": "gone"})
    is_gone(api)
    assert nothing_to_do(api)


@pytest.mark.parametrize("unknown", [UNKNOWN, "/runs/TO-DELETE", "/runs/..%5cx"])
def test_an_unknown_document_cannot_be_deleted(api, unknown):
    assert api.http.delete(unknown).status_code == 404


# --- When a part of it fails ---------------------------------------------------------------------------

@pytest.mark.parametrize("broken, left", [("delete_text", 3), ("delete", 1), ("deletion_done", 0)],
                         ids=["text", "file", "to-do record"])
def test_a_half_failed_delete(api, monkeypatch, broken, left):
    reviewed(api)
    fails_once(monkeypatch, api, broken)
    answer = api.http.delete(api.run)
    assert (answer.status_code, answer.json()) == (202, {"state": "deleting"})
    is_gone(api)  # refused, although a part of it is still stored
    if broken == "delete_text":
        assert set(stored(api)) >= {"made-up.docx", "the Supplier"}
    assert (saved_files(api.storage) == {}) == (broken != "delete")  # each step is tried, whatever the other does
    assert [e["text"] for e in api.http.get(f"{api.run}/history").json()] == [None, None]
    assert not nothing_to_do(api)

    delete_due(api.settings, now())
    assert stored(api) == [] and nothing_to_do(api)
    is_gone(api)


def test_when_marking_fails_nothing_is_deleted(api, monkeypatch):
    reviewed(api)
    before = api.review()
    fails_once(monkeypatch, api, "mark_deleted")
    says(api.http.delete(api.run), 500, "Something went wrong on the server. Try again.")
    assert api.review() == before and len(saved_files(api.storage)) == 1
    assert api.http.delete(api.run).status_code == 200
    assert stored(api) == []


def test_one_failure_does_not_stop_the_others(api, monkeypatch, caplog):
    reviewed(api)
    api.start(paragraph(run(f"{SECRET} again")))
    fails_once(monkeypatch, api, "mark_deleted")
    delete_due(api.settings, now() + timedelta(hours=25))
    assert len(saved_files(api.storage)) == 1
    delete_due(api.settings, now() + timedelta(hours=25))
    assert stored(api) == [] and nothing_to_do(api)
    assert "RuntimeError" in caplog.text and SECRET not in caplog.text


def test_nothing_is_raised_when_the_storage_does_not_answer(api, monkeypatch, caplog):
    def down(settings):
        raise OSError(f"{SECRET} cannot be reached")
    monkeypatch.setattr("docqa.review.deletion.open_runs", down)
    delete_due(api.settings, now())
    assert "OSError" in caplog.text and SECRET not in caplog.text


# --- What is too old --------------------------------------------------------------------------------------

@pytest.mark.parametrize("age, is_open", [
    (timedelta(hours=23, minutes=59, seconds=59), True), (timedelta(hours=24, seconds=1), False)])
def test_the_app_refuses_what_is_older_than_a_day(api, age, is_open):
    """The text is still stored: AWS deletes late, and a laptop can have been off."""
    reviewed(api)
    then = uploaded_at(api) + age
    use_clock(api, lambda: then)
    assert stored(api) == list(SECRETS)
    if is_open:
        for path in ("", "/review", "/result", "/original", "/corrected"):
            assert api.http.get(api.run + path).status_code == 200
    else:
        is_gone(api)
        assert [e["text"] for e in api.http.get(f"{api.run}/history").json()] == [None, None]


def test_after_30_days_the_run_is_unknown(api):
    reviewed(api)
    api.http.delete(api.run)
    later(api, days=30, seconds=1)
    for path in ("", "/status", "/review", "/history", "/result", "/original", "/corrected"):
        says(api.http.get(api.run + path), 404, "Run not found.")
    says(api.http.delete(api.run), 404, "Run not found.")
    assert saved_runs(api.storage)  # still there
    delete_due(api.settings, now() + timedelta(days=30, seconds=1))
    if api.storage.kind == "local":  # DynamoDB does this by itself
        assert saved_runs(api.storage) == set()
        conn = sqlite3.connect(api.storage.database())
        assert [conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                for table in ("findings", "history", "reviews", "to_delete")] == [0, 0, 0, 0]
        conn.close()


# --- During a check ----------------------------------------------------------------------------------------

def test_delete_during_a_check(api):
    """The document is deleted while the AI answers for the first time. The AI then wants to read on."""
    class Deletes(FakeBackend):
        def create(self, **request):
            if not self.requests:
                [run_id] = saved_runs(api.storage)
                api.run = f"/runs/{run_id}"
                assert SECRET in everything_stored(api.folder, api.storage)
                assert TestClient(app).delete(api.run).json() == {"state": "gone"}
            return super().create(**request)
    read_on = LLMResponse(blocks=[ToolCall(id="c", name="get_paragraphs", input={"start": 0, "end": 9})],
                          stop_reason="tool_use", input_tokens=1, output_tokens=1)
    backend = Deletes([read_on] * 9)
    app.dependency_overrides[get_client] = lambda: LLMClient(backend=backend, settings=LLM, sleep=lambda s: None)
    api.upload(docx_with(paragraph(run(f"{SECRET} pays the Provider. See Section 4"))))
    assert len(backend.requests) == 1  # no more text goes to the AI
    assert stored(api) == [] and nothing_to_do(api)
    assert list(api.storage.working().iterdir()) == []
    is_gone(api)


def test_nothing_is_saved_once_a_run_is_deleted(api):
    """Straight to the storage: the end of a check, checking again and a decision, each just too late."""
    with open_runs(api.settings) as runs:
        runs.start(RUN, "made-up.docx", CHOICES, STARTED)
        report = Report(document="made-up.docx", status="final", findings=[Finding(
            skill="party_names", paragraph_index=0, quote=SECRET, issue="x", suggested_fix="y", severity="low",
            confidence=0.9)])
        runs.mark_deleted(RUN, now())
        assert runs.record(RUN).status == "failed"
        assert runs.finish(RUN, STARTED, saved_log(report), report) is False
        assert runs.restart(RUN, STARTED, now().isoformat()) is False
        runs.fail(RUN, STARTED)
        delete_document(RUN, runs, open_originals(api.settings), api.storage.working(), now())
        assert stored(api) == []
        assert (runs.record(RUN).status, runs.record(RUN).findings) == ("failed", [])


def saved_log(report):
    return build_run_log(report, None, Settings(), 0.1, run_id=RUN, choices=CHOICES)


def test_a_decision_after_a_delete_saves_nothing(api, monkeypatch):
    """Someone deletes the document between the reading and the saving of a decision."""
    reviewed(api)
    run_id = api.run.removeprefix("/runs/")
    late = entry(3, "replace", 1, text="the Supplier")
    with open_runs(api.settings) as runs:
        before = runs.record(run_id)
        delete_document(run_id, runs, open_originals(api.settings), api.storage.working(), now())
        with pytest.raises(DocumentDeleted):
            runs.add(run_id, late)
        with monkeypatch.context() as patch:  # it was read before
            patch.setattr(runs, "record", lambda run_id: before)
            patch.setattr(storage, "get_record", lambda conn, run_id: before)
            with pytest.raises(DocumentDeleted):
                runs.add(run_id, late)
        assert [e.number for e in runs.record(run_id).history] == [1, 2]
        assert runs.record(run_id).status == before.status
    assert stored(api) == []


def test_that_late_decision_is_answered_plainly(api, monkeypatch):
    reviewed(api)

    def deleted(self, run_id: str, entry: HistoryEntry):
        raise DocumentDeleted(run_id)
    with open_runs(api.settings) as runs:
        monkeypatch.setattr(type(runs), "add", deleted)
    says(api.decide("undo", 1), 410, GONE)


def test_checking_a_deleted_document_again_is_refused_without_a_check(api, monkeypatch):
    asked = []
    monkeypatch.setattr("docqa.api.run_check", lambda *args: asked.append(args))
    api.run = f"/runs/{api.upload(docx_with(paragraph(run('x')))).json()['run_id']}"
    api.http.delete(api.run)
    says(api.http.post(f"{api.run}/check"), 410, GONE)
    assert len(asked) == 1


# --- The list of what is to delete ------------------------------------------------------------------------

def test_a_new_run_is_due_after_a_day(api):
    with open_runs(api.settings) as runs:
        runs.start(RUN, "a.docx", CHOICES, STARTED)
        day = datetime.fromisoformat(STARTED) + timedelta(hours=24)
        assert runs.due(day - timedelta(microseconds=1)) == [] and runs.due(day) == [RUN]
        runs.deletion_done(RUN)
        assert runs.due(day) == []


def test_marking_makes_it_due_now_and_a_run_can_be_missing(api):
    """The file of a run that is already forgotten must still be deleted."""
    other = str(uuid.UUID(int=2))
    with open_runs(api.settings) as runs:
        runs.start(RUN, "a.docx", CHOICES, now().isoformat())
        assert runs.due(now()) == []
        runs.mark_deleted(RUN, now())
        runs.mark_deleted(other, now())
        assert sorted(runs.due(now())) == [RUN, other]
        assert runs.record(other) is None


@aws_only
@pytest.mark.parametrize("reason, tries, works", [
    ("TransactionConflict", 1, True), ("ConditionalCheckFailed", 1, True), ("TransactionConflict", 99, False),
    ("ThrottlingError", 1, False)])
def test_marking_at_the_moment_of_another_change(api, monkeypatch, reason, tries, works):
    monkeypatch.setattr("docqa.review.aws_stores.sleep", lambda seconds: None)
    with open_runs(api.settings) as runs:
        runs.start(RUN, "a.docx", CHOICES, STARTED)
        send, sent = runs.client.transact_write_items, []

        def busy(**request):
            sent.append(request)
            if len(sent) <= tries:
                raise ClientError({"Error": {"Code": "TransactionCanceledException", "Message": "x"},
                                   "CancellationReasons": [{"Code": reason}, {"Code": "None"}]}, "TransactWriteItems")
            return send(**request)
        with monkeypatch.context() as patch:
            patch.setattr(runs.client, "transact_write_items", busy)
            if works:
                runs.mark_deleted(RUN, now())
            else:
                with pytest.raises(ClientError):
                    runs.mark_deleted(RUN, now())
        assert (runs.record(RUN).document is None) == works


@aws_only
def test_what_is_to_delete_has_no_end_on_aws(api):
    """If AWS deleted this list by itself, a file that could not be deleted would be forgotten."""
    reviewed(api)
    [item] = [item for item in boto3.client("dynamodb").scan(TableName=api.storage.table)["Items"]
              if item["run_id"]["S"] == "TO-DELETE"]
    assert set(item) == {"run_id", "part", "due"} and f"/runs/{item['part']['S']}" == api.run


@aws_only
def test_text_that_aws_has_deleted_in_part_is_no_error(api):
    reviewed(api)
    for item in run_items(api.storage):
        if item["part"].startswith("TEXT#FINDINGS"):
            boto3.client("dynamodb").delete_item(TableName=api.storage.table, Key={
                "run_id": {"S": item["run_id"]}, "part": {"S": item["part"]}})
    later(api, hours=25)
    is_gone(api)
    assert api.http.delete(api.run).status_code == 200 and stored(api) == []


# --- SQLite keeps old bytes unless it is told not to ------------------------------------------------------------

def marker(number):
    return f"Zebra{number:03}x"


def fill(settings, count):
    """Documents with much text, so that SQLite splits and joins its pages."""
    with open_runs(settings) as runs:
        for number in range(count):
            run_id, text = str(uuid.UUID(int=number + 1)), f"{marker(number)} " * (5 + 40 * (number % 7))
            found = [Finding(skill="party_names", paragraph_index=index, quote=f"{marker(number)} {index}", issue="x",
                             suggested_fix=text[:200], severity="low", confidence=0.9) for index in range(12)]
            report = Report(document=f"{marker(number)}.docx", status="final", findings=found,
                            context=dict.fromkeys(range(12), text))
            runs.start(run_id, report.document, CHOICES, STARTED)
            log = saved_log(report).model_copy(update={"run_id": run_id})
            assert runs.finish(run_id, STARTED, log, report)
            runs.add(run_id, entry(1, "replace", 1, text=text))


@local_only
def test_no_page_of_the_database_keeps_old_text(api):
    fill(api.settings, 30)
    gone = range(0, 30, 2)
    with open_runs(api.settings) as runs:
        for number in gone:
            assert delete_document(str(uuid.UUID(int=number + 1)), runs, open_originals(api.settings),
                                   api.storage.working(), now())
        text = everything_stored(api.folder, api.storage)  # while the database is still open
        assert [marker(number) in text for number in range(30)] == [number % 2 == 1 for number in range(30)]
        assert len(runs.record(str(uuid.UUID(int=2))).findings) == 12


@local_only
def test_text_that_an_earlier_version_left_in_free_pages_goes_too(api):
    """Earlier versions did not overwrite what they changed, so old text can be in unused parts of the file."""
    fill(api.settings, 6)
    conn = sqlite3.connect(api.storage.database())
    conn.execute("PRAGMA secure_delete = OFF")
    with conn:
        for table in ("reviews", "history", "findings", "to_delete", "runs"):
            conn.execute(f"DELETE FROM {table}")
    conn.close()
    assert marker(3) in everything_stored(api.folder, api.storage)
    reviewed(api)
    api.http.delete(api.run)
    text = everything_stored(api.folder, api.storage)
    assert not any(marker(number) in text for number in range(6))


@local_only
def test_a_database_with_a_write_ahead_log(api):
    """The app does not switch it on, but the setting stays in the file when another program does."""
    storage.connect(api.storage.database()).execute("PRAGMA journal_mode = WAL")
    reviewed(api)
    other = storage.connect(api.storage.database())  # as long as it is open, SQLite keeps the -wal file
    assert other.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 1
    assert list(api.folder.glob("*-wal"))
    assert api.http.delete(api.run).json() == {"state": "gone"}
    assert stored(api) == []

    reviewed(api)
    reading = other.execute("SELECT * FROM findings")  # another program is in the middle of reading
    reading.fetchone()
    assert api.http.delete(api.run).json() == {"state": "deleting"}
    is_gone(api)
    reading.close()
    delete_due(api.settings, now())
    assert stored(api) == [] and nothing_to_do(api)
    other.close()


# --- The logs --------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("broken", [None, "save", "read", "start", "finish", "add", "record", "mark_deleted",
                                    "delete_text", "delete", "check"])
def test_the_logs_never_have_text(api, caplog, capsys, monkeypatch, broken):
    """An error can quote the document. One that leaves the app is printed by uvicorn with all its words, so
    none may leave it: this client raises what uvicorn would print."""
    caplog.set_level("DEBUG")
    api.http = TestClient(app, raise_server_exceptions=True)
    api.replies[:] = []

    def fails(*args, **kwargs):
        raise RuntimeError(" ".join(SECRETS))
    if broken == "check":
        monkeypatch.setattr("docqa.run_logging.check_document", fails)
    elif broken:
        with open_runs(api.settings) as runs:
            store = open_originals(api.settings) if broken in ("save", "read", "delete") else runs
            monkeypatch.setattr(type(store), broken, fails)
    sent = api.upload(docx_with(paragraph(run(f"{SECRET} pays the Provider. See Section 4"))),
                      ai={"defined_terms": [(0, "the Provider")]})
    if sent.status_code == 202:
        api.run = f"/runs/{sent.json()['run_id']}"
        api.decide("replace", 2, text="the Supplier")
        api.http.get(f"{api.run}/corrected")
        api.http.delete(api.run)
        delete_due(api.settings, now() + timedelta(hours=25))
    printed = capsys.readouterr()
    logs = printed.out + printed.err + caplog.text
    if api.storage.kind == "local" and api.storage.log_path().exists():
        logs += api.storage.log_path().read_text()
    assert not [secret for secret in SECRETS if secret in logs]
    assert ("RuntimeError" in logs) == (broken is not None)
    if broken is None:
        assert '"run_id"' in logs and '"reported"' in logs


def test_an_unexpected_error_is_logged_with_its_place(api, monkeypatch, caplog):
    def fails(*args):
        raise RuntimeError(SECRET)
    monkeypatch.setattr("docqa.api.help_page", fails)
    says(TestClient(app, raise_server_exceptions=True).get("/help"), 500, "Something went wrong on the server.")
    [line] = [record.getMessage() for record in caplog.records if record.name.startswith("docqa")]
    assert "GET /help" in line and "RuntimeError" in line and "test_deletion.py" in line


@aws_only
def test_online_the_run_log_goes_to_the_standard_output(api, capsys):
    reviewed(api)
    [line] = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert f"/runs/{line['run_id']}" == api.run
    assert "document" not in line and "error" not in line
    assert not (api.folder / "logs").exists()


# --- When the app starts --------------------------------------------------------------------------------------------

def start(api):
    prepare(api.settings, now())
    delete_due(api.settings, now())


def as_before_deletion(api, ages):
    """The database, uploads and log as an earlier version left them, with runs of these ages in hours."""
    names = []
    for number, hours in enumerate(ages):
        names.append(f"{marker(number)}.docx")
        api.start(paragraph(run(f"{marker(number)} pays. See Section 4")), name=names[-1])
        at = (now() - timedelta(hours=hours)).isoformat(timespec="seconds")
        conn = sqlite3.connect(api.storage.database())
        with conn:
            run_id = api.run.removeprefix("/runs/")
            conn.execute("UPDATE runs SET timestamp = ? WHERE run_id = ?", (at, run_id))
            [data] = conn.execute("SELECT data FROM runs WHERE run_id = ?", (run_id,)).fetchone()
            log = json.loads(data)
            log["skills"]["party_names"]["failed"] = f"unexpected error: ValueError: {marker(number)}"
            conn.execute("UPDATE runs SET data = ? WHERE run_id = ?", (json.dumps(log), log["run_id"]))
        conn.close()
    conn = sqlite3.connect(api.storage.database())
    conn.execute("PRAGMA secure_delete = OFF")
    conn.executescript("DROP TABLE to_delete; ALTER TABLE runs DROP COLUMN has_text;")
    logs = [json.loads(data) for [data] in conn.execute("SELECT data FROM runs ORDER BY timestamp")]
    conn.close()
    refused = {**logs[0], "status": "rejected_input", "error": "Only .docx files are accepted, not '.Zebra000x'."}
    lines = [json.dumps(log) for log in (*logs, refused)] + [f'{{"document": "{marker(0)} torn li']
    api.storage.log_path().write_text("\n".join(lines) + "\n", encoding="utf-8")
    return names


@local_only
def test_first_start_with_old_documents(api, capsys):
    as_before_deletion(api, [25, 25.5, 1])
    uploads = api.storage.uploads()
    lost, young, other = (uploads / f"{uuid.UUID(int=9)}.docx", uploads / f"{uuid.UUID(int=8)}.docx",
                          uploads / "not ours.docx")
    for path in (lost, young, other):
        path.write_bytes(docx_with(paragraph(run("A file without a run"))))
    old = time.time() - 30 * 3600
    os.utime(lost, (old, old))
    os.utime(other, (old, old))
    capsys.readouterr()

    prepare(api.settings, now())
    said = capsys.readouterr().out
    assert said == "3 documents are older than 24 hours and will be deleted now.\n"
    assert lost.exists() and len(saved_files(api.storage)) == 6  # it is said before anything is deleted
    delete_due(api.settings, now())
    start(api)
    assert capsys.readouterr().out == ""  # only once

    text = everything_stored(api.folder, api.storage)
    assert [marker(number) in text for number in range(3)] == [False, False, True]
    assert not lost.exists() and young.exists() and other.exists()
    assert len(api.review()["findings"]) == 1  # the young one is still there
    lines = [json.loads(line) for line in api.storage.log_path().read_text().splitlines()]
    assert len(lines) == 4 and not any("document" in line or "error" in line for line in lines)
    assert not any(marker(number) in api.storage.log_path().read_text() for number in range(3))
    assert lines[0]["skills"]["party_names"]["failed"] == "unexpected error: ValueError"
    assert lines[0]["totals"]["reported"] == 1

    with open_runs(api.settings) as runs:
        assert runs.due(now() + timedelta(hours=23, minutes=1)) != []


@local_only
@pytest.mark.parametrize("ages, said", [
    ([], ""), ([1], ""), ([25], "1 document is older than 24 hours and will be deleted now.\n")])
def test_what_the_first_start_says(api, capsys, ages, said):
    if ages:
        as_before_deletion(api, ages)
    capsys.readouterr()
    start(api)
    assert capsys.readouterr().out == said


@local_only
def test_a_document_of_an_older_version_that_ran_in_between_is_found(api, capsys):
    """Someone runs an older branch after the first start. It does not write the list."""
    start(api)
    reviewed(api)
    conn = sqlite3.connect(api.storage.database())
    with conn:
        conn.execute("DELETE FROM to_delete")
    conn.close()
    start(api)
    assert not nothing_to_do(api) and stored(api) == list(SECRETS)
    delete_due(api.settings, now() + timedelta(hours=25))
    assert stored(api) == [] and nothing_to_do(api)


@local_only
def test_a_run_without_a_proper_id_is_emptied_and_no_path_is_made_of_it(api):
    conn = sqlite3.connect(api.storage.database())
    conn.executescript(OLD_DATABASE.replace("old-run", "../outside").replace("old.docx", "made-up.docx"))
    conn.close()
    outside = api.storage.uploads().parent.parent / "outside.docx"
    start(api)
    assert not outside.exists() and stored(api) == [] and nothing_to_do(api)


def test_working_copies_left_by_a_crash_are_removed_at_the_start(api):
    working = api.storage.working()
    for name in (RUN, "upload-abc", "somebody's folder"):
        (working / name / "x").mkdir(parents=True)
        (working / name / "x" / "made-up.docx").write_bytes(b"text")
    prepare(api.settings, now())
    assert [path.name for path in working.iterdir()] == ["somebody's folder"]
    shutil.rmtree(working)
    prepare(api.settings, now())  # no folder is no error


@local_only
def test_an_error_while_preparing_does_not_stop_the_app(api, monkeypatch, caplog):
    as_before_deletion(api, [25])

    def fails(*args):
        raise OSError(marker(0))
    monkeypatch.setattr("docqa.review.deletion.clean_log", fails)
    prepare(api.settings, now())
    assert "OSError" in caplog.text and marker(0) not in caplog.text
    delete_due(api.settings, now())
    assert saved_files(api.storage) == {}


# --- The work that goes on while the app runs ------------------------------------------------------------------------

def wait_until(condition):
    end = time.monotonic() + 20
    while not condition():
        assert time.monotonic() < end
        time.sleep(0.02)


def test_the_running_app_deletes_what_is_due(api, monkeypatch):
    """At the start, and then again and again, also after a round that failed."""
    reviewed(api)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "made-up")  # with aws the app does not start without one
    monkeypatch.setattr("docqa.api.get_settings", lambda: api.settings)
    monkeypatch.setattr(deletion, "EVERY", timedelta(seconds=0.05))
    rounds, real = [], deletion.delete_due

    def round(settings, at):
        rounds.append(threading.current_thread() is threading.main_thread())
        if len(rounds) == 2:
            raise RuntimeError(SECRET)
        real(settings, at + timedelta(hours=25 if len(rounds) > 2 else 0))
    monkeypatch.setattr(deletion, "delete_due", round)
    with TestClient(app):
        wait_until(lambda: len(rounds) > 3)
    assert stored(api) == [] and saved_files(api.storage) == {}
    assert not any(rounds)  # never in the thread that answers requests
    count = len(rounds)
    time.sleep(0.2)
    assert len(rounds) == count  # it ends with the app


def test_a_failed_delete_survives_a_restart(api, monkeypatch):
    reviewed(api)
    fails_once(monkeypatch, api, "delete")
    assert api.http.delete(api.run).json() == {"state": "deleting"}
    monkeypatch.setenv("ANTHROPIC_API_KEY", "made-up")  # with aws the app does not start without one
    monkeypatch.setattr("docqa.api.get_settings", lambda: api.settings)
    with TestClient(app):  # a new start of the app
        wait_until(lambda: nothing_to_do(api))  # a run leaves this list last, when its file is gone
    assert stored(api) == [] and saved_files(api.storage) == {}


def test_the_word_file_was_really_there():
    """The search looks into Word files, because their text is compressed."""
    data = docx_with(paragraph(run(SECRET)))
    assert SECRET.encode() not in data and any(SECRET in part for part in contents(data))
