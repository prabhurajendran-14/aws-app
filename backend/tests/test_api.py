"""API tests with FastAPI's TestClient: real HTTP requests to the app, in memory.
The settings point at a temp database and the LLM is faked, so nothing costs money."""
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from stored import saved_files, saved_runs
from word_xml import block_control, built_in_control, docx_with, paragraph, run

from docqa.api import app, get_client, get_settings
from docqa.config import LLMSettings, Settings
from docqa.llm_client import FakeBackend, LLMClient, LLMResponse, ToolCall

DOC = Path("data/synthetic/dev/engagement_letter_19.docx")  # fake heading (14), tracked change (18)
LLM = LLMSettings(api_retries=0, backoff_seconds=0)
CHOICES = {"document_type": "us", "font": "calibri_11"}  # the sample is in Calibri 11


def report(*findings):
    call = ToolCall(id="c", name="report_findings", input={"findings": list(findings)})
    return LLMResponse(blocks=[call], stop_reason="tool_use", input_tokens=100, output_tokens=10)


def finding(index, quote, confidence):
    return {"paragraph_index": index, "quote": quote, "issue": "x", "suggested_fix": "y",
            "severity": "medium", "confidence": confidence}


@pytest.fixture
def api(storage_settings):
    settings = Settings(llm=LLM, storage=storage_settings)
    scripted: list = []  # each test fills this with the fake model's replies

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_client] = lambda: LLMClient(
        backend=FakeBackend(scripted), settings=LLM, sleep=lambda s: None)
    yield TestClient(app), scripted
    app.dependency_overrides.clear()


def upload(client, path=DOC, name=None, content_type="application/octet-stream", choices=CHOICES):
    with open(path, "rb") as f:
        return client.post("/check", data=choices, files={"file": (name or path.name, f, content_type)})


def test_health(api):
    client, _ = api
    body = client.get("/health").json()
    assert body["status"] == "ok" and body["llm_configured"] is True


def test_check_returns_report_and_queue(api):
    client, scripted = api
    scripted += [report(finding(13, "section 3", 0.9)),   # defined_terms -> report
                 report(finding(4, "section 5", 0.4)),    # cross_references -> review queue
                 report(finding(3, "Halberd", 0.05))]     # party_names -> dismissed
    response = upload(client)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "needs_review" and not body["partial"]
    assert {f["skill"] for f in body["report"]} == {
        "heading_styles", "leftover_markup", "defined_terms", "non_breaking_spaces"}
    assert [f["quote"] for f in body["pending_review"]] == ["section 5"]
    assert body["pending_review"][0]["context"].startswith("Any additional work")
    assert [f["quote"] for f in body["dismissed"]] == ["Halberd"]

    # The same run can be fetched again later.
    again = client.get(f"/runs/{body['run_id']}").json()
    assert again == body


def test_review_flow_finalises_the_run(api):
    client, scripted = api
    scripted += [report(finding(13, "section 3", 0.5)), report(finding(4, "section 5", 0.4)), report()]
    body = upload(client).json()
    address = f"/runs/{body['run_id']}"
    ids = {f["quote"]: f["id"] for f in body["pending_review"]}
    assert set(ids) == {"section 3", "section 5"}

    def decide(action, quote):
        answer = client.post(f"{address}/decisions", json={
            "action": action, "finding_ids": [ids[quote]], "reviewer": "Sam Example"})
        assert answer.status_code == 200
        return client.get(address).json()

    assert decide("correct_in_word", "section 3")["status"] == "needs_review"
    run = decide("not_a_problem", "section 5")
    assert run["status"] == "final" and run["pending_review"] == []
    assert "section 3" in {f["quote"] for f in run["report"]}            # a real problem -> report
    assert [f["quote"] for f in run["rejected_by_reviewer"]] == ["section 5"]


@pytest.mark.parametrize("storage_settings", ["local"], indirect=True)
def test_decisions_saved_by_an_earlier_version_still_show(api, storage_settings):
    """An earlier version also saved decisions one at a time. These are the rows it wrote."""
    client, scripted = api
    scripted += [report(finding(13, "section 3", 0.5)), report(finding(4, "section 5", 0.4)), report()]
    body = upload(client).json()
    run_id, at = body["run_id"], "2026-12-26T18:00:00+00:00"
    ids = {f["quote"]: f["id"] for f in body["pending_review"]}
    saved = [("section 3", "correct_in_word", 1), ("section 5", "not_a_problem", 0)]
    conn = sqlite3.connect(storage_settings.database())
    with conn:
        for number, (quote, action, accepted) in enumerate(saved, start=1):
            conn.execute("INSERT INTO history VALUES (?, ?, ?, ?, NULL, ?, ?)",
                         (run_id, number, action, f"[{ids[quote]}]", "Alex Example", at))
            conn.execute("INSERT INTO reviews VALUES (?, ?, ?, ?)", (ids[quote], accepted, "Alex Example", at))
        conn.execute("UPDATE runs SET status = 'final' WHERE run_id = ?", (run_id,))
    conn.close()

    history = client.get(f"/runs/{run_id}/history").json()
    assert [(e["number"], e["action"], e["finding_ids"], e["reviewer"], e["at"]) for e in history] == [
        (1, "correct_in_word", [ids["section 3"]], "Alex Example", at),
        (2, "not_a_problem", [ids["section 5"]], "Alex Example", at)]
    # The change report takes the decision of each finding from the review.
    decisions = {f["quote"]: f["decision"] for f in client.get(f"/runs/{run_id}/review").json()["findings"]}
    for quote, action, _ in saved:
        assert decisions[quote] == {"action": action, "text": None, "reviewer": "Alex Example", "at": at}
    assert ids["section 3"] in client.get(f"/runs/{run_id}/result").json()["correct_in_word"]


def test_bad_upload_is_rejected_and_logged(api, tmp_path):
    client, _ = api
    notes = tmp_path / "notes.txt"
    notes.write_text("hello")
    response = upload(client, notes)
    assert response.status_code == 400
    body = response.json()
    assert body["status"] == "rejected_input" and "Only .docx" in body["error"]
    assert client.get(f"/runs/{body['run_id']}").json()["status"] == "rejected_input"


def test_upload_name_cannot_escape_the_temp_folder(api):
    client, scripted = api
    scripted += [report(), report(), report()]
    body = upload(client, name="../../evil.docx").json()
    assert body["document"] == "evil.docx"


def test_unknown_run_is_404(api):
    client, _ = api
    assert client.get("/runs/not-a-run").status_code == 404


def test_works_rules_only_without_a_key(api):
    client, _ = api
    app.dependency_overrides[get_client] = lambda: None
    assert client.get("/health").json()["llm_configured"] is False
    body = upload(client).json()
    assert body["partial"] and len(body["failed_skills"]) == 3
    assert {f["skill"] for f in body["report"]} == {
        "heading_styles", "leftover_markup", "non_breaking_spaces"}


@pytest.mark.parametrize("choices", [
    {},
    {"document_type": "us"},
    {"font": "calibri_11"},
    {"document_type": "us", "font": "georgia_11"},
    {"document_type": "uk", "font": "calibri_11"},
], ids=["none", "no font", "no document type", "unknown font", "unknown document type"])
def test_upload_needs_both_choices(api, storage_settings, choices):
    client, _ = api
    assert upload(client, choices=choices).status_code == 422
    assert saved_runs(storage_settings) == set() and saved_files(storage_settings) == {}


def test_choices_are_returned(api):
    client, _ = api
    app.dependency_overrides[get_client] = lambda: None
    choices = {"document_type": "european", "font": "arial_10"}
    body = upload(client, choices=choices).json()
    assert body["choices"] == choices
    assert client.get(f"/runs/{body['run_id']}").json()["choices"] == choices


def test_font_choice_reaches_the_font_check(api, new_doc, tmp_path):
    client, _ = api
    app.dependency_overrides[get_client] = lambda: None
    new_doc.add_paragraph("The fee is due.")  # Calibri 11
    path = tmp_path / "font.docx"
    new_doc.save(path)
    found = {font: [f["skill"] for f in upload(client, path, choices=CHOICES | {"font": font}).json()["report"]]
             for font in ("calibri_11", "arial_10")}
    assert found == {"calibri_11": [], "arial_10": ["font_and_size"]}


@pytest.mark.parametrize("document_type, expected", [
    ("us", ["ends. The", "follows: the", "the  fee."]),
    ("european", ["short.  It", "the  fee."]),
])
def test_document_type_changes_the_spacing_result(api, new_doc, tmp_path, document_type, expected):
    client, _ = api
    app.dependency_overrides[get_client] = lambda: None
    new_doc.add_paragraph("One ends. The next is short.  It is as follows: the  fee.")
    path = tmp_path / "spacing.docx"
    new_doc.save(path)
    body = upload(client, path, choices=CHOICES | {"document_type": document_type}).json()
    assert [f["quote"] for f in body["report"] if f["skill"] == "spacing"] == expected


@pytest.mark.parametrize("tables, line", [
    (0, "Tables are not checked."),
    (1, "1 table was not checked."),
    (2, "2 tables were not checked."),
])
def test_report_says_what_was_not_checked(api, new_doc, tmp_path, tables, line):
    client, scripted = api
    scripted += [report(), report(), report()]
    new_doc.add_paragraph("The fee is due.")
    for _ in range(tables):
        new_doc.add_table(rows=1, cols=1)
    path = tmp_path / "tables.docx"
    new_doc.save(path)
    body = upload(client, path).json()
    assert body["status"] == "final"
    assert body["not_checked"] == [
        line,
        "Headers, footers and footnotes are not checked.",
        "Headings are not checked for font or spacing.",
    ]
    assert client.get(f"/runs/{body['run_id']}").json()["not_checked"] == body["not_checked"]


@pytest.mark.parametrize("fields, lines", [
    (0, []),
    (1, ["1 form field was not checked."]),
    (2, ["2 form fields were not checked."]),
])
def test_report_says_how_many_form_fields_were_not_checked(api, tmp_path, fields, lines):
    client, scripted = api
    scripted += [report(), report(), report()]
    path = tmp_path / "form.docx"
    path.write_bytes(docx_with(paragraph(run("The fee is due.")), *(block_control("Hidden") for _ in range(fields))))
    body = upload(client, path).json()
    assert body["not_checked"][3:] == lines
    assert client.get(f"/runs/{body['run_id']}").json()["not_checked"] == body["not_checked"]


def test_report_says_once_that_the_table_of_contents_was_not_checked(api, tmp_path):
    client, scripted = api
    scripted += [report(), report(), report()]
    contents = [built_in_control("Table of Contents", "1. Fees") for _ in range(2)]
    path = tmp_path / "contents.docx"
    path.write_bytes(docx_with(*contents, paragraph(run("The fee is due.")), block_control("Hidden")))
    body = upload(client, path).json()
    assert body["not_checked"][3:] == ["The table of contents was not checked.", "1 form field was not checked."]


def test_report_names_each_ai_check_that_did_not_run(api):
    client, scripted = api
    scripted += [report(), LLMResponse(blocks=[], stop_reason="max_tokens", input_tokens=1, output_tokens=1),
                 report()]
    body = upload(client).json()
    assert body["status"] == "final" and set(body["failed_skills"]) == {"cross_references"}
    assert body["not_checked"][3:] == [
        "Cross-references were not checked, because the AI's answer could not be used."]

    app.dependency_overrides[get_client] = lambda: None
    body = upload(client).json()
    assert body["status"] == "final"
    assert body["not_checked"][3:] == [
        "Defined terms, cross-references and party names were not checked, "
        "because the AI service is not connected."]


def test_a_document_too_long_for_the_ai_still_gets_the_other_checks(api, new_doc, tmp_path):
    client, _ = api  # the fake AI has no replies, so a request would give another reason
    for _ in range(421):
        new_doc.add_paragraph("Payment is due within 30 days.")
    path = tmp_path / "long.docx"
    new_doc.save(path)
    response = upload(client, path)
    assert response.status_code == 200
    body = response.json()
    assert body["not_checked"][3:] == [
        "Defined terms, cross-references and party names were not checked, "
        "because the document is too long for the AI checks."]
    assert {f["skill"] for f in body["report"]} == {"non_breaking_spaces"}
    assert body["partial"] and body["cost_usd"] == 0
    assert client.get(f"/runs/{body['run_id']}/result").json()["result"] == "draft"  # never Ready


def test_refused_file_says_nothing_was_checked(api, tmp_path):
    client, _ = api
    notes = tmp_path / "notes.txt"
    notes.write_text("hello")
    assert upload(client, notes).json()["not_checked"] == ["Nothing was checked, because the file was refused."]


def test_docs_page_offers_the_choices_as_lists(api):
    client, _ = api
    schemas = client.get("/openapi.json").json()["components"]["schemas"]
    [form] = [s for name, s in schemas.items() if name.startswith("Body_check")]
    assert form["properties"]["document_type"]["enum"] == ["us", "european"]
    assert form["properties"]["font"]["enum"] == ["arial_10", "times_new_roman_12", "calibri_11"]
    assert {"file", "document_type", "font"} <= set(form["required"])
