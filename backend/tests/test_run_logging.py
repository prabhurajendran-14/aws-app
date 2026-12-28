"""Run logging tests: JSON lines and SQLite, written to a temp folder. Fake LLM only."""
import json

import pytest
from docx.shared import Pt

from docqa import storage
from docqa.config import LLMSettings, Settings, Storage
from docqa.llm_client import FakeBackend, LLMClient, LLMResponse, ToolCall, TransientLLMError
from docqa.models import CheckChoices
from docqa.run_logging import check_and_log

DOC = "data/synthetic/dev/engagement_letter_19.docx"  # fake heading (14), tracked change (18)
LLM = LLMSettings(api_retries=1, backoff_seconds=0, input_price_per_mtok=1.0, output_price_per_mtok=5.0)


def report(*findings, input_tokens=1000, output_tokens=100):
    call = ToolCall(id="c", name="report_findings", input={"findings": list(findings)})
    return LLMResponse(blocks=[call], stop_reason="tool_use",
                       input_tokens=input_tokens, output_tokens=output_tokens)


def finding(index, quote, confidence):
    return {"paragraph_index": index, "quote": quote, "issue": "x", "suggested_fix": "y",
            "severity": "medium", "confidence": confidence}


@pytest.fixture
def settings(tmp_path):
    return Settings(llm=LLM, storage=Storage(log_dir=str(tmp_path / "logs"),
                                             db_path=str(tmp_path / "test.db")))


def client(*responses):
    return LLMClient(backend=FakeBackend(list(responses)), settings=LLM, sleep=lambda s: None)


def test_run_log_counts_per_skill(settings):
    fake = client(
        report(finding(13, "section 3", 0.9)),                   # defined_terms: reported
        TransientLLMError("429"),                                # cross_references: one retry...
        report(finding(4, "section 5", 0.4), finding(4, "Nope", 0.9)),  # ...then queued + blocked
        report(finding(3, "Halberd Lane", 0.05), input_tokens=500),     # party_names: dismissed
    )
    _, log = check_and_log(DOC, settings, fake)

    assert log.status == "needs_review" and not log.partial
    assert log.model == LLM.model and log.paragraph_count == 20
    assert log.skills["heading_styles"].reported == 1
    assert log.skills["defined_terms"].reported == 1
    assert (log.skills["cross_references"].queued, log.skills["cross_references"].blocked) == (1, 1)
    assert log.skills["party_names"].dismissed == 1
    assert log.skills["party_names"].input_tokens == 500
    assert log.totals.calls == 3 and log.totals.input_tokens == 2500
    # (2500 in x $1 + 300 out x $5) per million tokens
    assert log.totals.cost_usd == pytest.approx(0.004)
    assert log.errors == [{"skill": "cross_references", "kind": "TransientLLMError", "attempt": 1}]


def test_run_is_written_to_jsonl_and_sqlite(settings):
    _, first = check_and_log(DOC, settings, client=None)
    _, second = check_and_log(DOC, settings, client=None)

    lines = settings.storage.log_path().read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["run_id"] for line in lines] == [first.run_id, second.run_id]

    conn = storage.connect(settings.storage.database())
    assert storage.get_record(conn, first.run_id).log == first  # full record round-trips
    rows = conn.execute("SELECT * FROM runs ORDER BY rowid").fetchall()
    assert [row["run_id"] for row in rows] == [first.run_id, second.run_id]
    assert rows[0]["reported"] == 2 and rows[0]["model"] is None
    conn.close()


def test_rules_only_run_is_marked(settings):
    _, log = check_and_log(DOC, settings, client=None, write=False)
    assert log.partial and log.model is None and log.prompt_versions == {}
    assert log.skills["party_names"].failed.startswith("LLM not configured")
    assert log.totals.cost_usd == 0.0


def test_rejected_input_is_logged_too(settings, tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("hello")
    _, log = check_and_log(path, settings, client=None)
    assert log.status == "rejected_input" and "Only .docx" in log.error
    assert log.paragraph_count is None
    conn = storage.connect(settings.storage.database())
    assert storage.run_report(conn, log.run_id)["status"] == "rejected_input"
    conn.close()


@pytest.mark.parametrize("choices", [CheckChoices(document_type="european", font="arial_10"), None],
                         ids=["chosen", "none"])
def test_choices_are_saved_with_the_run(settings, choices):
    _, log = check_and_log(DOC, settings, client=None, choices=choices)
    assert log.choices == choices
    conn = storage.connect(settings.storage.database())
    saved = storage.run_report(conn, log.run_id)["choices"]
    conn.close()
    assert saved == ({"document_type": "european", "font": "arial_10"} if choices else None)


def test_new_checks_appear_in_the_run_log(settings):
    choices = CheckChoices(document_type="us", font="arial_10")
    report, log = check_and_log(DOC, settings, client=None, choices=choices)
    found = [f for f in report.findings if f.skill == "non_breaking_spaces"]
    assert found and log.skills["non_breaking_spaces"].reported == len(found)
    assert "spacing" in log.skills

    _, log = check_and_log(DOC, settings, client=None)
    assert not {"non_breaking_spaces", "spacing"} & set(log.skills)  # not run, so must not look clean


def test_same_wrong_fonts_are_grouped_with_a_count(new_doc, tmp_path, settings):
    for text, font, size in [("One.", "Arial", 10), ("Two.", "Georgia", 11), ("Three.", "Arial", 10),
                             ("Four.", "Arial", 12), ("Five.", "Calibri", 11)]:
        run = new_doc.add_paragraph().add_run(text)
        run.font.name, run.font.size = font, Pt(size)
    path = tmp_path / "fonts.docx"
    new_doc.save(path)
    choices = CheckChoices(document_type="us", font="calibri_11")
    _, log = check_and_log(path, settings, client=None, choices=choices)

    conn = storage.connect(settings.storage.database())
    saved = storage.run_report(conn, log.run_id)
    conn.close()
    groups = saved["font_groups"]
    assert [g["summary"] for g in groups] == [
        "2 paragraphs: Body text is in Arial 10 pt; house style is Calibri 11 pt.",
        "1 paragraph: Body text is in Georgia 11 pt; house style is Calibri 11 pt.",
        "1 paragraph: Body text is in Arial 12 pt; house style is Calibri 11 pt.",
    ]
    assert [g["count"] for g in groups] == [2, 1, 1]
    assert [[f["quote"] for f in g["findings"]] for g in groups] == [["One.", "Three."], ["Two."], ["Four."]]
    assert len(saved["report"]) == 4  # the separate findings are all still there


def test_run_without_choices_says_the_space_checks_did_not_run(settings):
    _, log = check_and_log(DOC, settings, client=None)
    conn = storage.connect(settings.storage.database())
    not_checked = storage.run_report(conn, log.run_id)["not_checked"]
    conn.close()
    assert ("Non-breaking spaces and spacing were not checked, because no document type was chosen."
            in not_checked)


def test_run_saved_before_form_fields_and_contents_were_recorded_still_opens(settings):
    _, log = check_and_log(DOC, settings, client=None)
    conn = storage.connect(settings.storage.database())
    saved = json.loads(conn.execute("SELECT data FROM runs").fetchone()["data"])
    del saved["form_field_count"], saved["has_table_of_contents"]
    conn.execute("UPDATE runs SET data = ?", (json.dumps(saved),))
    old = storage.get_record(conn, log.run_id).log
    assert (old.form_field_count, old.has_table_of_contents) == (None, None)
    assert not any("form field" in line or "table of contents" in line
                   for line in storage.run_report(conn, log.run_id)["not_checked"])
    conn.close()


def test_no_font_findings_means_no_groups(settings):
    _, log = check_and_log(DOC, settings, client=None)
    conn = storage.connect(settings.storage.database())
    assert storage.run_report(conn, log.run_id)["font_groups"] == []
    conn.close()
