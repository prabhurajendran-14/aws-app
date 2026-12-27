"""Every finding on a space keeps its exact position and replacement, from the check to the API."""
import sqlite3
import threading

import pytest
from fastapi.testclient import TestClient

from docqa import storage
from docqa.api import app, get_client, get_settings
from docqa.config import Settings, Storage
from docqa.models import CheckChoices
from docqa.review.models import HistoryEntry
from docqa.run_logging import check_and_log

US = CheckChoices(document_type="us", font="calibri_11")

# The findings table as it was before positions were stored, with one reported and one queued finding.
OLD_DATABASE = """
CREATE TABLE runs (run_id TEXT PRIMARY KEY, timestamp TEXT NOT NULL, document TEXT NOT NULL,
    status TEXT NOT NULL, partial INTEGER NOT NULL, model TEXT, reported INTEGER NOT NULL,
    queued INTEGER NOT NULL, blocked INTEGER NOT NULL, dismissed INTEGER NOT NULL,
    errors INTEGER NOT NULL, input_tokens INTEGER NOT NULL, output_tokens INTEGER NOT NULL,
    cost_usd REAL NOT NULL, latency_seconds REAL NOT NULL, data TEXT NOT NULL);
CREATE TABLE findings (id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL REFERENCES runs(run_id),
    route TEXT NOT NULL CHECK (route IN ('reported', 'queued', 'dismissed', 'blocked')),
    skill TEXT NOT NULL, paragraph_index INTEGER NOT NULL, quote TEXT NOT NULL, issue TEXT NOT NULL,
    suggested_fix TEXT NOT NULL, severity TEXT NOT NULL, confidence REAL NOT NULL, block_reason TEXT,
    context TEXT);
CREATE TABLE reviews (finding_id INTEGER PRIMARY KEY REFERENCES findings(id), accepted INTEGER NOT NULL,
    reviewer TEXT NOT NULL, decided_at TEXT NOT NULL);
INSERT INTO runs VALUES ('old-run', '2026-12-25T10:00:00+00:00', 'old.docx', 'needs_review', 1, NULL,
    1, 1, 0, 0, 0, 0, 0, 0.0, 0.1, '{"run_id": "old-run",
    "timestamp": "2026-12-25T10:00:00+00:00", "document": "old.docx", "status": "needs_review", "partial": true,
    "confidence_threshold": 0.7, "discard_below": 0.2, "latency_seconds": 0.1, "skills": {}, "totals": {},
    "table_count": 0}');
INSERT INTO findings (run_id, route, skill, paragraph_index, quote, issue, suggested_fix, severity,
                      confidence, context)
VALUES ('old-run', 'reported', 'non_breaking_spaces', 0, 'Section 4', 'x', 'y', 'low', 1.0, 'See Section 4.'),
       ('old-run', 'queued', 'cross_references', 0, 'Section 4', 'x', 'y', 'low', 0.5, 'See Section 4.');
"""


@pytest.fixture
def settings(tmp_path):
    return Settings(storage=Storage(log_dir=str(tmp_path / "logs"), db_path=str(tmp_path / "test.db")))


@pytest.fixture
def old_database(settings):
    path = settings.storage.database()
    conn = sqlite3.connect(path)
    conn.executescript(OLD_DATABASE)
    conn.close()
    return path


@pytest.fixture
def save(new_doc, tmp_path):
    def _save(*paragraphs):
        for text in paragraphs:
            new_doc.add_paragraph(text)
        path = tmp_path / "sample.docx"
        new_doc.save(path)
        return path
    return _save


def positions(findings):
    return [(f["start_position"], f["end_position"], f["replacement"]) for f in findings]


def test_same_reference_twice_has_two_positions_in_the_api(settings, save):
    path = save("See Section 4 here and Section 4 there")
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_client] = lambda: None
    try:
        client = TestClient(app)
        with open(path, "rb") as f:
            body = client.post("/check", data=US.model_dump(), files={"file": (path.name, f)}).json()
        again = client.get(f"/runs/{body['run_id']}").json()
    finally:
        app.dependency_overrides.clear()
    assert [f["quote"] for f in body["report"]] == ["Section 4", "Section 4"]
    assert positions(body["report"]) == [(11, 12, "\u00a0"), (30, 31, "\u00a0")]
    assert again["report"] == body["report"]


def test_applying_the_saved_positions_gives_the_corrected_text(settings, save):
    text = "Dr.  Smith paid. It is due: see Section  4,  or 30 days.\tThe  end 🙂 of  it."
    _, log = check_and_log(save("First.", text), settings, client=None, choices=US)
    conn = storage.connect(settings.storage.database())
    findings = storage.run_report(conn, log.run_id)["report"]
    conn.close()
    assert {f["skill"] for f in findings} == {"non_breaking_spaces", "spacing"}

    corrected = text
    for f in sorted(findings, key=lambda f: f["start_position"], reverse=True):
        assert f["context"] == text  # positions count characters in this text
        start, end = f["start_position"], f["end_position"]
        assert text[start:end].strip(" ") == "" and start < end
        corrected = corrected[:start] + f["replacement"] + corrected[end:]
    assert corrected == ("Dr.\u00a0Smith paid.  It is due:  see Section\u00a04, or 30\u00a0days."
                         "\tThe end 🙂 of it.")


def test_other_findings_have_no_position(settings, save):
    _, log = check_and_log(save("Fee: [INSERT AMOUNT]."), settings, client=None)
    conn = storage.connect(settings.storage.database())
    [finding] = storage.run_report(conn, log.run_id)["report"]
    conn.close()
    assert finding["skill"] == "placeholders"
    assert positions([finding]) == [(None, None, None)]


def test_database_from_before_positions_still_works(settings, old_database, save):
    conn = storage.connect(old_database)
    old = storage.run_report(conn, "old-run")
    assert [f["quote"] for f in old["report"]] == ["Section 4"]
    assert positions(old["report"]) == [(None, None, None)]
    [queued] = old["pending_review"]
    storage.add_history(conn, "old-run", HistoryEntry(
        number=1, action="correct_in_word", finding_ids=[queued["id"]], reviewer="Sam Example",
        at="2026-12-26T10:00:00+00:00"))
    assert storage.run_report(conn, "old-run")["status"] == "final"
    conn.close()

    _, log = check_and_log(save("See Section 4."), settings, client=None, choices=US)
    conn = storage.connect(old_database)  # opening it again changes nothing
    assert positions(storage.run_report(conn, log.run_id)["report"]) == [(11, 12, "\u00a0")]
    assert storage.run_report(conn, "old-run")["status"] == "final"
    conn.close()


def test_old_database_can_be_opened_by_several_requests_at_once(old_database):
    errors = []
    barrier = threading.Barrier(8)

    def open_it():
        barrier.wait()
        try:
            storage.connect(old_database).close()
        except sqlite3.Error as error:
            errors.append(error)

    threads = [threading.Thread(target=open_it) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
