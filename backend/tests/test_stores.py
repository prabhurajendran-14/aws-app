"""The original file and the checked run, behind their two interfaces.

Every test runs on both versions, a laptop's and the one for AWS, unless it is marked for one of them.
"""
import base64
import gzip
import random
import sqlite3
import stat
import uuid
from datetime import datetime, timedelta

import boto3
import pytest
from boto3.dynamodb.types import Binary
from botocore.exceptions import ClientError
from stored import run_items, saved_files, saved_runs, table_items, unpacked
from test_positions import OLD_DATABASE

from docqa import storage
from docqa.config import Settings
from docqa.guardrails import BlockedFinding
from docqa.llm_client import FakeBackend, LLMClient, LLMResponse, ToolCall
from docqa.models import CheckChoices, DocumentMeta, Finding, SpaceFinding
from docqa.review import aws_stores
from docqa.review.models import HistoryEntry, StoredFinding
from docqa.review.report import checked_run, report_of
from docqa.review.stores import HistoryChanged, open_originals, open_runs
from docqa.run_logging import build_run_log, check_and_log
from docqa.workflow import Report

RUN = str(uuid.UUID(int=1))
CHOICES = CheckChoices(document_type="european", font="calibri_11")
STARTED = "2026-12-27T10:00:00+00:00"
local_only = pytest.mark.parametrize("storage_settings", ["local"], indirect=True)
aws_only = pytest.mark.parametrize("storage_settings", ["aws"], indirect=True)


@pytest.fixture
def settings(storage_settings):
    return Settings(storage=storage_settings)


@pytest.fixture
def originals(settings):
    return open_originals(settings)


@pytest.fixture
def runs(settings):
    with open_runs(settings) as store:
        yield store


@pytest.fixture
def connect(settings):
    """Straight to SQLite, for the tests about its tables."""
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
    return check_and_log(path, settings, client, choices=CHOICES)[1].run_id


def save_run(runs, report, uploaded_at=STARTED):
    """Saves a made-up report as the run RUN, and gives its log."""
    log = build_run_log(report, None, Settings(), 0.1, run_id=RUN, choices=CHOICES)
    runs.start(RUN, report.document, CHOICES, uploaded_at)
    assert runs.finish(RUN, uploaded_at, log, report) is True
    return log


def waiting(runs, run_id):
    """The uncertain findings that nobody has decided on, as the report gives them."""
    return report_of(runs.record(run_id))["pending_review"]


def entry(number, action, *finding_ids, text=None):
    return HistoryEntry(number=number, action=action, finding_ids=list(finding_ids), text=text,
                        reviewer="Sam Example", at="2026-12-26T10:00:00+00:00")


# --- The original file --------------------------------------------------------------

def test_original_is_saved_once_and_never_changed(originals):
    originals.save(RUN, b"the original")
    with pytest.raises(FileExistsError):
        originals.save(RUN, b"something else")
    assert originals.read(RUN) == b"the original"


@aws_only
def test_a_save_whose_answer_was_lost_is_a_success(originals):
    """boto3 then sends the file again, and S3 says that it is already there."""
    originals.save(RUN, b"the original")
    originals.save(RUN, b"the original")
    assert originals.read(RUN) == b"the original"


def test_unknown_original(originals):
    assert originals.read(RUN) is None


UNSAFE = pytest.mark.parametrize("unsafe", ["../outside", "", "a/b", "outside", "C:\\outside", "TO-DELETE"])


@UNSAFE
def test_only_a_run_id_names_a_file(originals, unsafe):
    assert originals.read(unsafe) is None
    with pytest.raises(ValueError):
        originals.save(unsafe, b"data")
    with pytest.raises(ValueError):
        originals.delete(unsafe)


@local_only
@UNSAFE
def test_unsafe_run_id_is_never_used_as_a_path(originals, settings, unsafe):
    settings.storage.uploads().mkdir()
    outside = [settings.storage.uploads() / "outside.docx", settings.storage.uploads().parent / "outside.docx"]
    for path in outside:
        path.write_bytes(b"private")
    assert originals.read(unsafe) is None
    with pytest.raises(ValueError):
        originals.save(unsafe, b"data")
    with pytest.raises(ValueError):
        originals.delete(unsafe)
    assert [path.read_bytes() for path in outside] == [b"private", b"private"]


def test_original_can_be_deleted(originals, settings):
    other = str(uuid.UUID(int=2))
    originals.save(RUN, b"one")
    originals.save(other, b"two")
    originals.delete(RUN)
    originals.delete(RUN)  # already gone, and that is no error
    assert originals.read(RUN) is None
    assert saved_files(settings.storage) == {f"{other}.docx": b"two"}


@local_only
def test_uploads_are_next_to_the_database_and_private(originals, settings):
    originals.save(RUN, b"data")
    folder = settings.storage.uploads()
    assert folder == settings.storage.database().parent / "uploads"
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700


# --- A checked run ----------------------------------------------------------------------

def test_a_run_that_is_being_checked(runs):
    runs.start(RUN, "a.docx", CHOICES, STARTED)
    record = runs.record(RUN)
    assert (record.run_id, record.document, record.choices, record.status) == (RUN, "a.docx", CHOICES, "checking")
    assert record.uploaded_at == record.check_started_at == STARTED
    assert (record.log, record.findings, record.history) == (None, [], [])


@pytest.mark.parametrize("choices", [CHOICES, None], ids=["chosen", "none"])
def test_a_run_comes_back_as_it_was_saved(runs, choices):
    text = "🙂 See Section 4 and\u00a0the  fee."
    common = {"issue": "x 🙂", "suggested_fix": "y\u00a0z", "severity": "low"}
    space = SpaceFinding(skill="placeholders", paragraph_index=3, quote="the  fee", confidence=1.0,
                         start_position=21, end_position=23, replacement="\u00a0", **common)
    queued = Finding(skill="party_names", paragraph_index=1, quote="Acme\u00a0Ltd", confidence=0.35, **common)
    dismissed = Finding(skill="party_names", paragraph_index=3, quote="fee", confidence=0.1, **common)
    blocked = Finding(skill="defined_terms", paragraph_index=99, quote="Nowhere", confidence=0.9, **common)
    report = Report(
        document="Vertrag für 🙂.docx", status="needs_review", findings=[space], review_queue=[queued],
        dismissed=[dismissed], blocked=[BlockedFinding(blocked, "paragraph 99 does not exist")],
        failed_skills={"cross_references": "LLM not configured"}, context={1: "Acme\u00a0Ltd pays.", 3: text},
        meta=DocumentMeta(title=None, author=None, paragraph_count=4, table_count=2, word_count=9))
    log = build_run_log(report, None, Settings(), 1.234, run_id=RUN, choices=choices)
    runs.start(RUN, report.document, choices, STARTED)
    assert runs.finish(RUN, STARTED, log, report) is True

    record = runs.record(RUN)
    assert (record.document, record.status, record.choices) == (report.document, "needs_review", choices)
    assert record.log == log
    assert record.findings == [  # by paragraph, and numbered in the order in which they were saved
        StoredFinding(id=2, route="queued", context="Acme\u00a0Ltd pays.", **queued.model_dump()),
        StoredFinding(id=1, route="reported", context=text, **space.model_dump()),
        StoredFinding(id=3, route="dismissed", context=text, **dismissed.model_dump()),
        StoredFinding(id=4, route="blocked", context=None, block_reason="paragraph 99 does not exist",
                      **blocked.model_dump())]


def test_a_person_sees_only_some_of_the_findings(runs, run_id):
    run = checked_run(runs.record(run_id))
    assert (run.run_id, run.document, run.status) == (run_id, "made-up.docx", "needs_review")
    assert run.choices == CHOICES
    assert run.failed_skills == {} and "Tables are not checked." in run.not_checked
    assert [(f.skill, f.quote, f.route) for f in run.findings] == [
        ("non_breaking_spaces", "Section 4.", "reported"), ("defined_terms", "Provider", "reported"),
        ("defined_terms", "Purchaser", "queued"), ("cross_references", "Section 4", "queued")]
    assert (run.findings[0].start_position, run.findings[0].replacement) == (11, "\u00a0")
    assert run.findings[0].context == "See Section 4. The Provider and the Purchaser agree."


@pytest.mark.parametrize("unknown", [RUN, "", "not-a-run", "TO-DELETE"])
def test_unknown_run(runs, unknown):
    assert runs.record(unknown) is None


@aws_only
def test_a_list_in_the_same_table_is_never_opened_as_a_run(runs, settings):
    boto3.client("dynamodb").put_item(TableName=settings.storage.table, Item={
        "run_id": {"S": "TO-DELETE"}, "part": {"S": "RUN"}})
    assert runs.record("TO-DELETE") is None


def test_many_long_findings(runs, settings):
    letters = random.Random(1)
    texts = ["".join(letters.choices("abcdefghijklmnopqrstuvwxyz ", k=600)).strip() for _ in range(1500)]
    found = [Finding(skill="defined_terms", paragraph_index=index // 2, quote=texts[index // 2][:40], issue="x",
                     suggested_fix="y", severity="low", confidence=0.9) for index in range(3000)]
    save_run(runs, Report(document="long.docx", status="final", findings=found, context=dict(enumerate(texts))))
    assert runs.record(RUN).findings == [
        StoredFinding(id=number, route="reported", context=texts[f.paragraph_index], **f.model_dump())
        for number, f in enumerate(found, start=1)]
    if settings.storage.kind == "aws":  # it had to be cut, because one record holds at most 400 KB
        parts = [item["part"] for item in table_items(settings.storage)]
        assert len([part for part in parts if part.startswith("TEXT#FINDINGS#")]) > 1


TOO_MUCH_TEXT = "This document has too much text for this app. Split it and check each part."


def long_report(size):
    """100 paragraphs of random text, with one finding each. Compressed they take about this many bytes."""
    letters = base64.b64encode(random.Random(1).randbytes(size)).decode()
    length = len(letters) // 100
    texts = [letters[index * length:(index + 1) * length] for index in range(100)]
    found = [Finding(skill="defined_terms", paragraph_index=index, quote=text[:20], issue="x", suggested_fix="y",
                     severity="low", confidence=0.9) for index, text in enumerate(texts)]
    return Report(document="long.docx", status="final", findings=found, context=dict(enumerate(texts)))


def compressed_size(report):
    return len(gzip.compress("".join(report.context.values()).encode()))


def dynamodb_size(items):
    """As AWS counts it: the names and the values. moto does not look at the size of a transaction."""
    def size(value):
        return len(value.value) if isinstance(value, Binary) else len(str(value).encode())
    return sum(len(name) + size(value) for item in items for name, value in item.items())


@aws_only
def test_a_result_just_below_the_limit_is_saved(runs, settings):
    report = long_report(3_420_000)
    save_run(runs, report)
    record = runs.record(RUN)
    assert (record.status, len(record.findings)) == ("final", 100)
    assert [f.context for f in record.findings] == list(report.context.values())
    items = table_items(settings.storage)
    assert 3_400_000 < dynamodb_size(items) < 3_500_000 and len(items) <= 100
    assert max(dynamodb_size([item]) for item in items) < 400_000


@aws_only
def test_a_result_just_above_the_limit_is_refused(runs, settings):
    report = long_report(3_480_000)
    assert 3_500_000 < compressed_size(report) < 3_600_000
    refused(runs, settings, report)


@aws_only
def test_a_result_in_too_many_pieces_is_refused(runs, settings, monkeypatch):
    monkeypatch.setattr(aws_stores, "PIECE", 20)
    refused(runs, settings, long_report(3_000))


def refused(runs, settings, report):
    log = save_run(runs, report)
    record = runs.record(RUN)
    assert (record.status, record.log.status, record.log.error) == ("rejected_input", "rejected_input", TOO_MUCH_TEXT)
    assert (record.document, record.findings, record.history) == ("long.docx", [], [])
    assert log.totals.reported == 100 and record.log.totals.reported == 0
    assert {stats.reported for stats in record.log.skills.values()} == {0}
    assert {item["part"] for item in run_items(settings.storage)} == {"RUN", "TEXT#NAME"}
    assert report_of(record)["error"] == TOO_MUCH_TEXT


@aws_only
def test_the_limit_counts_everything_that_is_sent(runs, monkeypatch):
    sent, send = [], runs.client.transact_write_items

    def watched(TransactItems):
        sent.append(sum(map(aws_stores.size_of, TransactItems)))
        return send(TransactItems=TransactItems)
    monkeypatch.setattr(runs.client, "transact_write_items", watched)
    report, statuses = long_report(3_000), []
    for number, less in ((1, None), (2, 0), (3, 1)):
        if less is not None:
            monkeypatch.setattr(aws_stores, "MOST_BYTES", sent[1] - less)
        run_id = str(uuid.UUID(int=number))
        log = build_run_log(report, None, Settings(), 0.1, run_id=run_id, choices=CHOICES)
        log.timestamp = STARTED
        runs.start(run_id, report.document, CHOICES, STARTED)
        assert runs.finish(run_id, STARTED, log, report) is True
        statuses.append(runs.record(run_id).status)
    assert statuses == ["final", "final", "rejected_input"]


@aws_only
def test_a_late_result_that_is_too_large_is_thrown_away_too(runs, monkeypatch):
    monkeypatch.setattr(aws_stores, "MOST_BYTES", 100)
    report = long_report(3_000)
    log = build_run_log(report, None, Settings(), 0.1, run_id=RUN, choices=CHOICES)
    runs.start(RUN, report.document, CHOICES, STARTED)
    assert runs.finish(RUN, "2026-12-27T09:00:00+00:00", log, report) is False
    assert runs.record(RUN).status == "checking"


def test_a_late_result_is_thrown_away(runs):
    report = Report(document="a.docx", status="final")
    log = build_run_log(report, None, Settings(), 0.1, run_id=RUN, choices=CHOICES)
    runs.start(RUN, "a.docx", CHOICES, STARTED)
    assert runs.finish(RUN, "2026-12-27T09:00:00+00:00", log, report) is False
    assert runs.record(RUN).status == "checking" and runs.record(RUN).log is None
    assert runs.finish(RUN, STARTED, log, report) is True
    changed = log.model_copy(update={"latency_seconds": 9.0})
    assert runs.finish(RUN, STARTED, changed, report) is False  # it is no longer being checked
    assert runs.record(RUN).log == log


LATER = "2026-12-27T10:11:00+00:00"


def test_two_people_press_check_again(runs):
    runs.start(RUN, "a.docx", CHOICES, STARTED)
    assert runs.restart(RUN, STARTED, LATER) is True
    assert runs.restart(RUN, STARTED, "2026-12-27T10:11:00.000001+00:00") is False
    record = runs.record(RUN)
    assert (record.status, record.check_started_at, record.uploaded_at) == ("checking", LATER, STARTED)
    assert (record.document, record.choices) == ("a.docx", CHOICES)


def test_a_failed_check_can_be_done_again(runs):
    report = Report(document="a.docx", status="final")
    log = build_run_log(report, None, Settings(), 0.1, run_id=RUN, choices=CHOICES)
    runs.start(RUN, "a.docx", CHOICES, STARTED)
    runs.fail(RUN, STARTED)
    assert runs.record(RUN).status == "failed"
    assert runs.finish(RUN, STARTED, log, report) is False  # it has already been reported as failed
    assert runs.restart(RUN, STARTED, LATER) is True
    runs.fail(RUN, STARTED)  # the first check, too late
    assert runs.record(RUN).status == "checking"
    assert runs.finish(RUN, LATER, log, report) is True
    assert runs.record(RUN).status == "final"


def test_a_finished_run_neither_fails_nor_starts_again(runs, run_id):
    before = runs.record(run_id)
    runs.fail(run_id, before.check_started_at)
    assert runs.restart(run_id, before.check_started_at, LATER) is False
    assert runs.record(run_id) == before


def test_an_unknown_run_neither_fails_nor_starts_again(runs, settings):
    runs.fail(RUN, STARTED)
    assert runs.restart(RUN, STARTED, LATER) is False
    assert saved_runs(settings.storage) == set()


def test_a_result_for_an_unknown_run_is_thrown_away(runs, settings):
    report = Report(document="a.docx", status="final")
    log = build_run_log(report, None, Settings(), 0.1, run_id=RUN)
    assert runs.finish(RUN, STARTED, log, report) is False
    assert saved_runs(settings.storage) == set()


# --- Decisions ----------------------------------------------------------------------------

def test_history_keeps_every_entry_in_order(settings, run_id):
    entries = [entry(1, "accept", 1), entry(2, "replace", 2, text="the Supplier\u00a0🙂"), entry(3, "undo", 1, 2)]
    entries += [entry(number, "accept" if number % 2 == 0 else "undo", 1) for number in range(4, 13)]
    for item in entries:
        with open_runs(settings) as runs:
            runs.add(run_id, item)
    with open_runs(settings) as runs:
        assert runs.record(run_id).history == entries


def test_two_people_at_the_same_moment(settings, run_id):
    with open_runs(settings) as first, open_runs(settings) as second:
        first.add(run_id, entry(1, "accept", 1))
        with pytest.raises(HistoryChanged):
            second.add(run_id, entry(1, "not_a_problem", 3))
        assert second.record(run_id).history == [entry(1, "accept", 1)]
        assert [f["quote"] for f in waiting(second, run_id)] == ["Purchaser", "Section 4"]  # nothing half saved


@aws_only
@pytest.mark.parametrize("reasons, error", [
    (["TransactionConflict", "None"], HistoryChanged), (["None", "TransactionConflict"], HistoryChanged),
    (["None", "ThrottlingError"], ClientError),
])
def test_two_decisions_that_reach_aws_together(runs, run_id, monkeypatch, reasons, error):
    def cancelled(**request):
        raise ClientError({"Error": {"Code": "TransactionCanceledException", "Message": "x"},
                           "CancellationReasons": [{"Code": code} for code in reasons]}, "TransactWriteItems")
    monkeypatch.setattr(runs.client, "transact_write_items", cancelled)
    with pytest.raises(error):
        runs.add(run_id, entry(1, "accept", 1))


@pytest.mark.parametrize("action, listed", [
    ("correct_in_word", "report"), ("replace", "report"), ("not_a_problem", "rejected_by_reviewer")])
def test_a_decision_moves_an_uncertain_finding(runs, run_id, action, listed):
    runs.add(run_id, entry(1, action, 3, text="Buyer" if action == "replace" else None))
    report = report_of(runs.record(run_id))
    [found] = [f for f in report[listed] if f["id"] == 3]
    assert (found["accepted"], found["reviewer"], found["decided_at"]) == (
        int(listed == "report"), "Sam Example", "2026-12-26T10:00:00+00:00")
    assert report["status"] == "needs_review"  # the other one is still waiting

    runs.add(run_id, entry(2, "not_a_problem", 4))
    assert runs.record(run_id).status == "final"
    runs.add(run_id, entry(3, "undo", 3, 4))
    assert runs.record(run_id).status == "needs_review"
    assert [f["id"] for f in waiting(runs, run_id)] == [3, 4]


def test_decision_on_a_reported_finding_leaves_the_queue_alone(runs, run_id):
    runs.add(run_id, entry(1, "accept", 1))
    assert len(waiting(runs, run_id)) == 2
    assert runs.record(run_id).status == "needs_review"


# --- SQLite only: an uncertain finding also has its decision in the table reviews --------------

@local_only
@pytest.mark.parametrize("action, accepted", [("correct_in_word", 1), ("replace", 1), ("not_a_problem", 0)])
def test_queued_finding_agrees_in_both_places(runs, connect, run_id, action, accepted):
    runs.add(run_id, entry(1, action, 3, text="Buyer" if action == "replace" else None))
    [row] = [f for f in storage.get_findings(connect(), run_id) if f["id"] == 3]
    assert (row["accepted"], row["reviewer"]) == (accepted, "Sam Example")
    runs.add(run_id, entry(2, "undo", 3))
    assert connect().execute("SELECT COUNT(*) FROM reviews").fetchone()[0] == 0


@local_only
def test_older_database_still_opens(settings, connect):
    conn = sqlite3.connect(settings.storage.database())
    conn.executescript(OLD_DATABASE)
    conn.close()
    with open_runs(settings) as runs:
        old = runs.record("old-run")
        assert (old.choices, old.history) == (None, [])
        assert old.check_started_at == old.uploaded_at == "2026-12-25T10:00:00+00:00"
        [queued] = waiting(runs, "old-run")
        decision = entry(1, "correct_in_word", queued["id"])
        runs.add("old-run", decision)
        assert runs.record("old-run").history == [decision]
        assert runs.record("old-run").status == "final"


# --- AWS only: what the table holds ----------------------------------------------------------

@aws_only
def test_text_is_kept_apart_from_what_stays(runs, run_id, settings):
    runs.add(run_id, entry(1, "replace", 3, text="the Supplier"))
    items = run_items(settings.storage)
    text = [item for item in items if item["part"].startswith("TEXT#")]
    kept = [item for item in items if not item["part"].startswith("TEXT#")]
    for secret in ("made-up.docx", "Purchaser", "the Supplier"):  # the name, a quote and the typed text
        assert secret in unpacked(text) and secret not in unpacked(kept)
    assert {item["part"] for item in kept} == {"RUN", "FACTS#001", "DECISION#00001"}

    uploaded = datetime.fromisoformat(runs.record(run_id).uploaded_at)
    assert {item["expires_at"] for item in text} == {int((uploaded + timedelta(hours=24)).timestamp())}
    assert {item["expires_at"] for item in kept} == {int((uploaded + timedelta(days=30)).timestamp())}


@aws_only
@pytest.mark.parametrize("expired", ["TEXT#", "TEXT#NAME", "TEXT#FINDINGS"])
def test_a_run_without_its_text_still_has_its_facts(runs, run_id, settings, expired):
    """AWS deletes the text after a day, and the rest after 30. It deletes one record at a time and in any
    order, so a run whose text is only partly there counts as one without text."""
    runs.add(run_id, entry(1, "replace", 3, text="the Supplier"))
    for item in run_items(settings.storage):
        if item["part"].startswith(expired):
            boto3.client("dynamodb").delete_item(TableName=settings.storage.table, Key={
                "run_id": {"S": item["run_id"]}, "part": {"S": item["part"]}})
    record = runs.record(run_id)
    assert (record.document, record.findings, record.status) == (None, [], "needs_review")
    assert [(e.action, e.finding_ids, e.text) for e in record.history] == [("replace", [3], None)]
    assert record.log.totals.queued == 2 and record.log.document == ""


@aws_only
def test_every_aws_call_has_a_time_limit(runs, originals):
    for client in (runs.client, originals.client):
        config = client.meta.config
        assert (config.connect_timeout, config.read_timeout) == (5, 10)
        assert config.retries["total_max_attempts"] == 3


# --- The tests themselves -----------------------------------------------------------------

def test_no_test_can_use_a_real_aws_login():
    assert boto3.Session().get_credentials().access_key == "testing"
