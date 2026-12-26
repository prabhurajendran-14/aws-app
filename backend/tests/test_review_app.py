"""Review app tests with Streamlit's AppTest: the script runs headless and we click its widgets.
A temp database is filled with a fake-LLM run first, so nothing calls the API."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from docqa import config, storage
from docqa.config import LLMSettings, Settings, Storage
from docqa.display import highlight
from docqa.llm_client import FakeBackend, LLMClient, LLMResponse, ToolCall
from docqa.models import CheckChoices
from docqa.run_logging import check_and_log

APP = str(Path(__file__).resolve().parents[1] / "app" / "review_app.py")
DOC = "data/synthetic/dev/engagement_letter_19.docx"
LLM = LLMSettings(api_retries=0, backoff_seconds=0)


def report(*findings):
    call = ToolCall(id="c", name="report_findings", input={"findings": list(findings)})
    return LLMResponse(blocks=[call], stop_reason="tool_use", input_tokens=100, output_tokens=10)


def finding(index, quote, confidence):
    return {"paragraph_index": index, "quote": quote, "issue": "Check this reference.",
            "suggested_fix": "Fix it.", "severity": "medium", "confidence": confidence}


def no_key(monkeypatch, tmp_path):
    """Hide any real API key: no environment variable, and look for .env in an empty folder."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(config, "REPO_ROOT", tmp_path)


@pytest.fixture
def db(tmp_path, monkeypatch):
    """Point the app at a temp database holding one run with one queued finding."""
    monkeypatch.setenv("DOCQA_DB_PATH", str(tmp_path / "app.db"))
    monkeypatch.setenv("DOCQA_LOG_DIR", str(tmp_path / "logs"))
    no_key(monkeypatch, tmp_path)
    settings = Settings(llm=LLM, storage=Storage(db_path=str(tmp_path / "app.db"),
                                                 log_dir=str(tmp_path / "logs")))
    fake = LLMClient(backend=FakeBackend([report(), report(finding(4, "section 5", 0.4)), report()]),
                     settings=LLM, sleep=lambda s: None)
    _, log = check_and_log(DOC, settings, fake)
    return tmp_path / "app.db", log.run_id


def open_app():
    return AppTest.from_file(APP, default_timeout=30).run()


def test_review_queue_accept_finalises_run(db):
    db_path, run_id = db
    at = open_app()
    at.sidebar.radio(key="page").set_value("Review queue").run()
    page = " ".join(m.value for m in at.markdown)
    assert "<mark>section 5</mark>" in page          # quote highlighted in its paragraph
    assert at.button(key=[b.key for b in at.button if b.key.startswith("accept-")][0]).disabled

    at.sidebar.text_input(key="reviewer").input("Prabhu").run()
    accept = next(b for b in at.button if b.key.startswith("accept-"))
    accept.click().run()

    assert at.sidebar.radio(key="page").value == "Review queue"  # stayed on the page
    assert any("Nothing waiting" in s.value for s in at.success)
    conn = storage.connect(db_path)
    assert storage.run_report(conn, run_id)["status"] == "final"
    conn.close()


def test_report_shows_wrong_fonts_as_one_line_with_the_findings_underneath(db):
    db_path, _ = db
    settings = Settings(storage=Storage(db_path=str(db_path), log_dir=str(db_path.parent / "logs")))
    choices = CheckChoices(document_type="us", font="arial_10")
    report, log = check_and_log(DOC, settings, client=None, choices=choices)
    fonts = [f for f in report.findings if f.skill == "font_and_size"]
    assert len(fonts) > 1

    at = AppTest.from_file(APP, default_timeout=30)
    at.session_state["last_run"] = log.run_id
    at.run()
    assert not at.exception
    [line] = at.expander
    assert line.label.startswith(f"{len(fonts)} paragraphs: Body text is in Calibri 11.0 pt")
    assert sum("**font_and_size**" in m.value for m in line.markdown) == len(fonts)
    assert sum("**font_and_size**" in m.value for m in at.main.markdown) == len(fonts)  # not listed twice


def test_report_page_says_what_was_not_checked(db, new_doc, tmp_path):
    db_path, _ = db
    settings = Settings(storage=Storage(db_path=str(db_path), log_dir=str(db_path.parent / "logs")))
    new_doc.add_paragraph("The fee is due.")
    new_doc.add_table(rows=1, cols=1)
    new_doc.add_table(rows=1, cols=1)
    path = tmp_path / "tables.docx"
    new_doc.save(path)
    _, log = check_and_log(path, settings, client=None)

    at = AppTest.from_file(APP, default_timeout=30)
    at.session_state["last_run"] = log.run_id
    at.run()
    assert not at.exception
    page = "\n".join(m.value for m in at.main.markdown)
    for text in ("### Not checked", "2 tables were not checked.", "Headers, footers and footnotes",
                 "Headings are not checked for font or spacing.",
                 "The AI check for party names did not run: LLM not configured"):
        assert text in page
    assert "**Status:** 🟢 final" in page


def test_metrics_page_shows_numbers(db):
    at = open_app()
    at.sidebar.radio(key="page").set_value("Runs and metrics").run()
    assert not at.exception
    labels = {m.label: m.value for m in at.metric}
    assert labels["Runs"] == "1"
    assert labels["Review rate"] == "33%"  # 1 queued out of 3 surfaced
    assert len(at.dataframe) == 2          # per-skill table and recent runs


def test_check_page_without_key_is_rules_only(db):
    at = open_app()
    assert not at.exception
    assert any("only the rule skills" in i.value for i in at.info)
    assert at.checkbox[0].value is True and at.checkbox[0].disabled


def test_empty_database(tmp_path, monkeypatch):
    monkeypatch.setenv("DOCQA_DB_PATH", str(tmp_path / "empty.db"))
    no_key(monkeypatch, tmp_path)
    at = open_app()
    at.sidebar.radio(key="page").set_value("Runs and metrics").run()
    assert any("No runs yet" in i.value for i in at.info)


def test_highlight_escapes_document_text():
    html = highlight('Pay <script>x</script> within "30 days".', "within")
    assert "<script>" not in html and "<mark>within</mark>" in html
    assert highlight("He said \u201chello\u201d.", 'said "hello"').count("<mark>") == 1
    assert highlight(None, "XX") == "<mark>XX</mark>"
