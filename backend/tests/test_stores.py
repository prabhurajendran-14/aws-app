"""The original file and the history of decisions, behind their two interfaces.

The tests of the interfaces take the store from a fixture, so another version of a store can
be added to that fixture and pass the same tests.
"""
import sqlite3
import stat
import uuid

import pytest
from test_positions import OLD_DATABASE

from docqa import storage
from docqa.config import Settings, Storage
from docqa.llm_client import FakeBackend, LLMClient, LLMResponse, ToolCall
from docqa.models import CheckChoices
from docqa.review.models import HistoryEntry
from docqa.review.stores import FolderOriginalStore, HistoryChanged, SqliteRunStore
from docqa.run_logging import check_and_log

RUN = str(uuid.UUID(int=1))


@pytest.fixture
def settings(tmp_path):
    return Settings(storage=Storage(log_dir=str(tmp_path / "logs"), db_path=str(tmp_path / "test.db")))


@pytest.fixture
def originals(settings):
    return FolderOriginalStore(settings.storage.uploads())


@pytest.fixture
def connect(settings):
    opened = []

    def _connect():
        opened.append(storage.connect(settings.storage.database()))
        return opened[-1]
    yield _connect
    for conn in opened:
        conn.close()


@pytest.fixture
def run_id(settings, new_doc, tmp_path):
    """A checked document with one fix, one certain AI finding and two uncertain ones."""
    new_doc.add_paragraph("See Section 4. The Provider and the Purchaser agree.")
    path = tmp_path / "made-up.docx"
    new_doc.save(path)

    def reply(*findings):
        found = [{"paragraph_index": 0, "quote": quote, "issue": "x", "suggested_fix": "y",
                  "severity": "medium", "confidence": confidence} for quote, confidence in findings]
        call = ToolCall(id="c", name="report_findings", input={"findings": found})
        return LLMResponse(blocks=[call], stop_reason="tool_use", input_tokens=1, output_tokens=1)

    client = LLMClient(settings=settings.llm, sleep=lambda s: None, backend=FakeBackend(
        [reply(("Provider", 0.9), ("Purchaser", 0.5)), reply(("Section 4", 0.4)), reply()]))
    choices = CheckChoices(document_type="european", font="calibri_11")
    return check_and_log(path, settings, client, choices=choices)[1].run_id


def entry(number, action, *finding_ids, text=None):
    return HistoryEntry(number=number, action=action, finding_ids=list(finding_ids), text=text,
                        reviewer="Sam Example", at="2026-12-26T10:00:00+00:00")


# --- The original file --------------------------------------------------------------

def test_original_is_saved_once_and_never_changed(originals):
    originals.save(RUN, b"the original")
    with pytest.raises(FileExistsError):
        originals.save(RUN, b"something else")
    assert originals.read(RUN) == b"the original"


def test_unknown_original(originals):
    assert originals.read(RUN) is None


@pytest.mark.parametrize("unsafe", ["../outside", "", "a/b", "outside", "C:\\outside"])
def test_unsafe_run_id_is_never_used_as_a_path(originals, settings, unsafe):
    settings.storage.uploads().mkdir()
    (settings.storage.uploads() / "outside.docx").write_bytes(b"private")
    (settings.storage.uploads().parent / "outside.docx").write_bytes(b"private")
    assert originals.read(unsafe) is None
    with pytest.raises(ValueError):
        originals.save(unsafe, b"data")


def test_uploads_are_next_to_the_database_and_private(originals, settings):
    originals.save(RUN, b"data")
    folder = settings.storage.uploads()
    assert folder == settings.storage.database().parent / "uploads"
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700


# --- The checked run and its history --------------------------------------------------

def test_load_gives_the_findings_a_person_can_see(connect, run_id):
    run = SqliteRunStore(connect()).load(run_id)
    assert (run.run_id, run.document, run.status) == (run_id, "made-up.docx", "needs_review")
    assert run.choices == CheckChoices(document_type="european", font="calibri_11")
    assert run.failed_skills == {} and "Tables are not checked." in run.not_checked
    assert [(f.skill, f.quote, f.route) for f in run.findings] == [
        ("non_breaking_spaces", "Section 4.", "reported"), ("defined_terms", "Provider", "reported"),
        ("defined_terms", "Purchaser", "queued"), ("cross_references", "Section 4", "queued")]
    assert (run.findings[0].start_position, run.findings[0].replacement) == (11, "\u00a0")
    assert run.findings[0].context == "See Section 4. The Provider and the Purchaser agree."


def test_unknown_run(connect):
    assert SqliteRunStore(connect()).load(RUN) is None
    assert SqliteRunStore(connect()).history(RUN) == []


def test_history_keeps_every_entry_in_order(connect, run_id):
    entries = [entry(1, "accept", 1), entry(2, "replace", 2, text="the Supplier\u00a0🙂"), entry(3, "undo", 1, 2)]
    for item in entries:
        SqliteRunStore(connect()).add(run_id, item)
    assert SqliteRunStore(connect()).history(run_id) == entries


def test_two_people_at_the_same_moment(connect, run_id):
    first, second = SqliteRunStore(connect()), SqliteRunStore(connect())
    first.add(run_id, entry(1, "accept", 1))
    with pytest.raises(HistoryChanged):
        second.add(run_id, entry(1, "not_a_problem", 3))
    assert second.history(run_id) == [entry(1, "accept", 1)]
    assert [f["quote"] for f in storage.review_queue(connect())] == ["Purchaser", "Section 4"]  # nothing half saved


# --- Uncertain findings are also in the older review queue ------------------------------

@pytest.mark.parametrize("action, accepted", [("correct_in_word", 1), ("replace", 1), ("not_a_problem", 0)])
def test_queued_finding_agrees_in_both_places(connect, run_id, action, accepted):
    conn = connect()
    store = SqliteRunStore(conn)
    store.add(run_id, entry(1, action, 3, text="Buyer" if action == "replace" else None))
    [row] = [f for f in storage.get_findings(conn, run_id) if f["id"] == 3]
    assert (row["accepted"], row["reviewer"]) == (accepted, "Sam Example")
    assert store.load(run_id).status == "needs_review"  # the other one is still waiting

    store.add(run_id, entry(2, "not_a_problem", 4))
    assert store.load(run_id).status == "final"
    store.add(run_id, entry(3, "undo", 3, 4))
    assert store.load(run_id).status == "needs_review"
    assert [f["id"] for f in storage.review_queue(conn)] == [3, 4]


def test_decision_on_a_reported_finding_leaves_the_queue_alone(connect, run_id):
    conn = connect()
    SqliteRunStore(conn).add(run_id, entry(1, "accept", 1))
    assert len(storage.review_queue(conn)) == 2
    assert conn.execute("SELECT COUNT(*) FROM reviews").fetchone()[0] == 0


def test_older_review_is_in_the_history(connect, run_id):
    conn = connect()
    assert storage.record_decision(conn, 3, True, "Alex") == "needs_review"
    assert storage.record_decision(conn, 4, False, "Alex") == "final"
    assert [(e.number, e.action, e.finding_ids, e.reviewer) for e in SqliteRunStore(conn).history(run_id)] == [
        (1, "correct_in_word", [3], "Alex"), (2, "not_a_problem", [4], "Alex")]


def test_older_database_still_opens(settings, connect):
    conn = sqlite3.connect(settings.storage.database())
    conn.executescript(OLD_DATABASE)
    conn.close()
    store = SqliteRunStore(connect())
    assert store.load("old-run").choices is None
    assert store.history("old-run") == []
    [queued] = storage.review_queue(connect())
    storage.record_decision(connect(), queued["id"], True, "Alex")
    assert len(store.history("old-run")) == 1
