"""Reviewing through the API: real HTTP requests, a fake LLM and temporary storage."""
import io
import logging
import uuid
import zipfile
from datetime import datetime
from urllib.parse import unquote

import pytest
from api_setup import CHOICES, SECRET, UNKNOWN, run_log, says
from docx import Document
from review_setup import Checked
from stored import saved_files
from word_xml import docx_with, in_font, inserted, link, paragraph, real, run, show

from docqa.api import app, get_review_service
from docqa.llm_client import LLMResponse
from docqa.review.stores import HistoryChanged, open_originals


def javascript_slice(text, start, end):
    """What text.slice(start, end) gives in JavaScript, which counts UTF-16 units."""
    return text.encode("utf-16-le")[start * 2:end * 2].decode("utf-16-le")


# --- The whole flow ---------------------------------------------------------------------

def test_review_and_download(api):
    review = api.start(paragraph(run("See Section 4 within 30 days [INSERT DATE]")))
    assert [b["type"] for b in review["blocks"]] == ["paragraph"]
    assert review["fixes_per_check"] == {"non_breaking_spaces": 2}

    first, second = api.ids("accept")
    after = api.decide("accept", first, second)
    assert after.status_code == 200 and after.json() == api.review()
    assert api.http.get(f"{api.run}/result").json()["result"] == "draft"
    api.decide("undo", second)
    api.decide("reject", second)
    api.decide("correct_in_word", *api.ids("correct_in_word"))
    result = api.http.get(f"{api.run}/result").json()
    assert (result["result"], len(result["correct_in_word"])) == ("ready", 1)

    download = api.http.get(f"{api.run}/corrected")
    assert download.status_code == 200
    assert download.headers["content-type"] == (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    [p] = Document(io.BytesIO(download.content)).paragraphs
    assert p.text == real("See Section°4 within 30 days [INSERT DATE]")
    history = api.http.get(f"{api.run}/history").json()
    assert [(e["number"], e["action"], e["reviewer"]) for e in history] == [
        (1, "accept", "Sam Example"), (2, "undo", "Sam Example"), (3, "reject", "Sam Example"),
        (4, "correct_in_word", "Sam Example")]


def test_typed_text_is_shown_before_it_is_saved(api):
    api.start(paragraph(run("under "), run("the terms", bold=True)), ai={"defined_terms": [(0, "the terms")]})
    [id] = api.ids("replace")
    preview = api.http.post(f"{api.run}/preview", json={"finding_id": id, "text": "Section  4 and the terms"})
    assert preview.json() == {"final_text": real("Section°4 and the terms")}
    assert api.http.get(f"{api.run}/history").json() == []
    api.decide("replace", id, text="Section  4 and the terms")
    assert api.review()["findings"][0]["decision"]["text"] == preview.json()["final_text"]
    [p] = Document(io.BytesIO(api.http.get(f"{api.run}/corrected").content)).paragraphs
    assert show(p._p) == "[under ]B[Section°4 and the terms]"


def test_original_is_kept_once_and_unchanged(api):
    data = docx_with(paragraph(run("See Section 4")))
    run_id = api.upload(data).json()["run_id"]
    api.run = f"/runs/{run_id}"
    api.decide("accept", *api.ids("accept"))
    api.http.get(f"{api.run}/corrected")
    assert saved_files(api.storage) == {f"{run_id}.docx": data}


# --- Positions ----------------------------------------------------------------------------

EMOJI = "🙂 See Section 4 and 😀 the Provider within 30 days"


def test_positions_work_in_javascript(api):
    review = api.start(paragraph(run(EMOJI)), ai={"defined_terms": [(0, "the Provider")]})
    [block] = review["blocks"]
    assert [javascript_slice(block["text"], f["start"], f["end"]) for f in review["findings"]] == [
        " ", " ", "the Provider"]
    assert [javascript_slice(block["text"], f["highlight_start"], f["highlight_end"])
            for f in review["findings"]] == ["Section 4", "30 days", "the Provider"]
    starts = [EMOJI.encode("utf-16-le").index(real(words).encode("utf-16-le")) // 2
              for words in (" 4", " days", "the Provider")]
    assert [f["start"] for f in review["findings"]] == starts

    accepted = api.decide("accept", *api.ids("accept")).json()["findings"][:2]
    assert [javascript_slice(block["text"], change["start"], change["end"])
            for f in accepted for change in f["changes"]] == [" ", " "]
    assert [f["changes"][0]["start"] for f in accepted] == starts[:2]

    spaces = [f for f in api.http.get(api.run).json()["report"] if f["skill"] == "non_breaking_spaces"]
    assert [(f["start_position"], f["end_position"]) for f in spaces] == [(start, start + 1) for start in starts[:2]]
    assert all(javascript_slice(f["context"], f["start_position"], f["end_position"]) == " " for f in spaces)


def test_position_of_a_problem_works_in_javascript(api, monkeypatch):
    api.start(paragraph(run("🙂 See Section 4")))
    api.decide("accept", *api.ids("accept"))
    monkeypatch.setattr("docqa.review.service.corrected_docx", lambda original, edits, fonts: original)
    [problem] = api.http.get(f"{api.run}/result").json()["problems"]
    assert javascript_slice(problem["original_text"], problem["start"], problem["end"]) == " "
    assert (problem["start"], problem["end"]) == (14, 15)


def test_review_says_when_the_document_was_checked(api):
    checked_at = api.start(paragraph(run("Text")))["checked_at"]
    assert checked_at == api.http.get(api.run).json()["timestamp"]
    assert datetime.fromisoformat(checked_at).tzinfo is not None  # or the browser would guess the time zone


# --- Errors ---------------------------------------------------------------------------------

def test_blocked_download_says_why(api, monkeypatch):
    api.start(paragraph(run(f"{SECRET} See Section 4")))
    [fix] = api.ids("accept")
    api.decide("accept", fix)
    monkeypatch.setattr("docqa.review.service.corrected_docx", lambda original, edits, fonts: docx_with(
        paragraph(run(f"{SECRET} See Sectionx4"))))
    blocked = api.http.get(f"{api.run}/corrected")
    says(blocked, 409, "The download is blocked, because a safety check failed")
    assert blocked.json()["finding_ids"] == [fix]
    # The place and both texts are in the result, where the screen shows them next to the document.
    result = api.http.get(f"{api.run}/result").json()
    [problem] = result["problems"]
    assert (result["result"], problem["check"], problem["finding_id"]) == ("blocked", "same_words", fix)
    assert (problem["original_text"], problem["new_text"]) == (
        f"{SECRET} See Section 4", f"{SECRET} See Sectionx4")


def test_the_original_is_shown_without_building_the_copy(api, monkeypatch):
    before = api.start(paragraph(run("🙂 See Section 4 "), in_font("Georgia", 9, "😀 now")))["blocks"]
    api.decide("accept", *api.ids("accept"))
    assert api.review()["blocks"] != before  # the page shows the accepted font

    def not_needed(*args):
        raise AssertionError("The corrected file was built.")
    monkeypatch.setattr("docqa.review.service.corrected_docx", not_needed)
    answer = api.http.get(f"{api.run}/original")
    assert (answer.status_code, answer.json()) == (200, {"blocks": before})  # with JavaScript's positions


@pytest.mark.parametrize("method, path, body", [
    ("GET", "", None), ("GET", "/review", None), ("GET", "/history", None), ("GET", "/result", None),
    ("GET", "/original", None), ("GET", "/corrected", None), ("POST", "/preview", {"finding_id": 1, "text": "x"}),
    ("POST", "/decisions", {"action": "accept", "finding_ids": [1], "reviewer": "Sam"}),
], ids=["run", "review", "history", "result", "original", "corrected", "preview", "decisions"])
def test_unknown_run(api, method, path, body):
    says(api.http.request(method, UNKNOWN + path, json=body), 404, "Run not found.")


def test_document_without_a_saved_original_cannot_be_reviewed(api):
    api.start(paragraph(run(SECRET)))
    open_originals(api.settings).delete(api.run.removeprefix("/runs/"))
    says(api.http.get(f"{api.run}/review"), 409, "Upload it again.")


def test_refused_decision_names_the_findings(api):
    api.start(paragraph(run(f"{SECRET} in Section 4 [INSERT ZEBRA]")))
    [fix], [flag] = api.ids("accept"), api.ids("not_a_problem")
    refused = api.decide("accept", fix, flag)
    says(refused, 409, "This action is not possible")
    assert refused.json()["finding_ids"] == [flag]
    api.decide("accept", fix)
    says(api.decide("reject", fix), 409, "Undo that first")
    says(api.decide("accept", 99), 409, "not part of this document")


def test_two_people_at_the_same_moment(api, monkeypatch):
    api.start(paragraph(run("See Section 4")))
    [fix] = api.ids("accept")

    def taken(self, run_id, entry):
        raise HistoryChanged
    store = {"local": "docqa.review.stores.SqliteRunStore", "aws": "docqa.review.aws_stores.DynamoRunStore"}
    monkeypatch.setattr(f"{store[api.storage.kind]}.add", taken)
    says(api.decide("accept", fix), 409,
         "Someone else changed this document at the same moment. Try again.")


@pytest.mark.parametrize("text, words", [
    ("", "cannot be empty"), (SECRET * 40, "at most 500 characters"), (f"{SECRET}\nx", "one line"),
    (f"{SECRET} TBC", "contains a placeholder"), (f"{SECRET} 30", "outside the highlighted words"),
], ids=["empty", "too long", "two lines", "placeholder", "space outside"])
def test_typed_text_that_is_not_allowed(api, text, words):
    api.start(paragraph(run("within some days")), ai={"defined_terms": [(0, "some")]})
    [id] = api.ids("replace")
    says(api.http.post(f"{api.run}/preview", json={"finding_id": id, "text": text}), 422, words)
    says(api.decide("replace", id, text=text), 422, words)
    assert api.http.get(f"{api.run}/history").json() == []


@pytest.mark.parametrize("change, words", [
    ({"finding_ids": []}, "Choose at least one finding."),
    ({"finding_ids": [SECRET]}, "Choose at least one finding."),
    ({"finding_ids": [1, 1]}, "in the list twice"),
    ({"reviewer": ""}, "Enter the name of the reviewer"),
    ({"reviewer": SECRET * 9}, "Enter the name of the reviewer"),
    ({"action": SECRET}, "The action must be one of"),
    ({"action": "replace"}, "a replacement needs it"),
    ({"text": SECRET}, "Typed text belongs to a replacement"),
], ids=["no finding", "not a number", "twice", "no name", "long name", "unknown action", "no text", "extra text"])
def test_badly_formed_decision(api, change, words):
    api.start(paragraph(run("See Section 4")))
    body = {"action": "accept", "finding_ids": [1], "reviewer": "Sam"} | change
    says(api.http.post(f"{api.run}/decisions", json=body), 422, words)


def test_request_that_is_not_json(api):
    api.start(paragraph(run("See Section 4")))
    says(api.http.post(f"{api.run}/decisions", content=f"{{{SECRET}",
                       headers={"content-type": "application/json"}), 422, "The request could not be read.")


def test_badly_formed_upload(api):
    data = docx_with(paragraph(run(SECRET)))
    says(api.upload(data, document_type=SECRET), 422, "Choose a document type")
    says(api.upload(data, font=SECRET), 422, "Choose a font")
    says(api.http.post("/check", data=CHOICES), 422, "Choose a Word document")


def test_document_refused_while_reading_is_not_kept_and_shows_no_path(api, capsys):
    broken = io.BytesIO()
    with zipfile.ZipFile(broken, "w") as archive:
        archive.writestr("word/document.xml", SECRET)  # this is all that is looked at before the check
    api.run = f"/runs/{api.upload(broken.getvalue()).json()['run_id']}"
    refused = api.http.get(api.run)
    assert (refused.json()["document"], refused.json()["status"]) == (None, "rejected_input")
    assert refused.json()["error"] == "The .docx file could not be read."
    assert str(api.folder) not in refused.text and "/tmp" not in refused.text
    assert saved_files(api.storage) == {}
    says(api.http.get(f"{api.run}/review"), 409, "Upload it again.")
    log = run_log(api, capsys)
    assert '"status": "rejected_input"' in log and "made-up" not in log and "/tmp" not in log


@pytest.mark.parametrize("storage_settings", ["aws"], indirect=True)
def test_document_with_too_much_text_is_refused(api, monkeypatch, capsys):
    monkeypatch.setattr("docqa.review.aws_stores.MOST_BYTES", 100)
    refused = f"/runs/{api.upload(docx_with(paragraph(run(f'{SECRET} See Section 4')))).json()['run_id']}"
    message = "This document has too much text for this app. Split it and check each part."
    assert api.http.get(f"{refused}/status").json() == {"state": "refused", "message": message}
    report = api.http.get(refused).json()
    assert (report["error"], report["status"]) == (message, "rejected_input")
    assert saved_files(api.storage) == {}
    assert api.http.get(f"{refused}/history").json() == []
    for path in ("/review", "/result", "/original", "/corrected"):
        says(api.http.get(refused + path), 409, "it was refused")
    [log] = run_log(api, capsys).splitlines()
    assert '"status": "rejected_input"' in log and SECRET not in log


@pytest.mark.parametrize("name", ["..", "a" * 300 + ".docx", "ä" * 200 + ".docx", "a\x00b.docx"],
                         ids=["dots", "long", "long with accents", "null"])
def test_strange_file_names_do_not_break_the_upload(api, name):
    response = api.upload(docx_with(paragraph(run("See Section 4"))), name=name)
    if name == "..":
        says(response, 400, "Only .docx files are accepted")
        return
    assert response.status_code == 202, response.text
    assert api.http.get(f"/runs/{response.json()['run_id']}/review").json()["document"].endswith(".docx")


def test_unexpected_error_is_plain(api):
    class Broken:
        def review(self, run_id):
            raise RuntimeError(f"{SECRET} in /home/someone/file.docx")
    app.dependency_overrides[get_review_service] = Broken
    says(api.http.get(f"{UNKNOWN}/review"), 500, "Something went wrong on the server. Try again.")


def test_failed_ai_check_does_not_quote_the_document(api, capsys):
    bad = Checked.reply([(0, SECRET, 7)])  # a confidence of 7 is not valid
    api.upload(docx_with(paragraph(run(SECRET))))
    api.replies[:] = [bad, LLMResponse(blocks=[], stop_reason="end_turn", input_tokens=1, output_tokens=1)]
    # The third reply is missing, so the third check fails with an unexpected error.
    response = api.http.post("/check", data=CHOICES,
                             files={"file": ("made-up.docx", docx_with(paragraph(run(SECRET))))})
    failed = api.http.get(f"/runs/{response.json()['run_id']}").json()["failed_skills"]
    assert failed == {
        "defined_terms": "defined_terms: the AI's answer was not in the right form, 1 time",
        "cross_references": "cross_references: the model replied without calling a tool",
        "party_names": "unexpected error: RuntimeError"}
    log = run_log(api, capsys)
    assert SECRET not in log and all(reason in log for reason in failed.values())  # still useful


# --- Who can find a document ---------------------------------------------------------------------

def test_no_address_gives_away_a_document(api):
    run_id = api.upload(docx_with(paragraph(run("See Section 4")))).json()["run_id"]
    assert api.http.get("/runs").status_code == 404
    for address in ("/health", "/help", "/openapi.json", UNKNOWN, f"{UNKNOWN}/review"):
        assert run_id not in api.http.get(address).text
    assert uuid.UUID(run_id).version == 4  # random


def test_the_original_is_saved_before_the_check(api, monkeypatch):
    """So a check that is lost can be done again without another upload."""
    data, seen = docx_with(paragraph(run(SECRET))), []

    def stopped(*args, **kwargs):
        seen.extend(saved_files(api.storage).items())
        raise RuntimeError(f"{SECRET} stopped the check")
    monkeypatch.setattr("docqa.run_logging.check_document", stopped)
    run_id = api.upload(data).json()["run_id"]
    assert seen == [(f"{run_id}.docx", data)] == list(saved_files(api.storage).items())


# --- The download and the logs ------------------------------------------------------------------

@pytest.mark.parametrize("name", ["Vertrag für Müller.docx", 'the "final" one; v2.docx', "合同.docx",
                                  "plain.docx", "UPPER.DOCX"])
def test_file_name_is_kept(api, name):
    api.start(paragraph(run("See Section 4")), name=name)
    document = api.review()["document"]
    download = api.http.get(f"{api.run}/corrected")
    assert download.status_code == 200
    kept = unquote(download.headers["content-disposition"].split("filename*=UTF-8''")[1])
    assert kept == document.rsplit(".", 1)[0] + " (draft).docx"
    api.decide("reject", *api.ids("reject"))
    ready = api.http.get(f"{api.run}/corrected").headers["content-disposition"]
    assert unquote(ready.split("filename*=UTF-8''")[1]) == document.rsplit(".", 1)[0] + " (corrected).docx"
    if '"' not in name:  # an HTTP client escapes quotes in an upload in its own way
        assert document == name


def test_logs_hold_no_document_or_typed_text(api, caplog, capsys):
    caplog.set_level(logging.DEBUG)
    api.start(paragraph(run(f"{SECRET} pays "), link(run("the Provider")), run(" in 30 days"),
                        inserted(run(" now"))), ai={"defined_terms": [(0, "the Provider")]})
    api.decide("accept", *api.ids("accept"))
    assert api.decide("replace", *api.ids("replace"), text="Typed Walrus").status_code == 200
    assert api.http.get(f"{api.run}/corrected").status_code == 200
    written = run_log(api, capsys)
    log = written + caplog.text
    assert written
    for private in (SECRET, "the Provider", "Typed Walrus"):
        assert private not in log


def test_answers_are_described_in_the_api_documentation(api):
    paths = api.http.get("/openapi.json").json()["paths"]

    def answer(method, path, status="200"):
        content = paths[f"/runs/{{run_id}}/{path}"][method]["responses"][status]["content"]
        return str(content["application/json"]["schema"])
    assert "Review" in answer("get", "review") and "Review" in answer("post", "decisions")
    assert "Result" in answer("get", "result") and "HistoryEntry" in answer("get", "history")
    assert "ErrorMessage" in answer("post", "decisions", "409") and "ErrorMessage" in answer("get", "review", "404")


def test_font_fix_through_the_api(api):
    review = api.start(paragraph(run("The fee is "), run("due", bold=True)), font="arial_10")
    assert review["fixes_per_check"] == {"font_and_size": 1}
    [fix] = review["findings"]
    assert (fix["kind"], fix["after"]) == ("fix", fix["quote"])
    assert api.decide("accept", fix["id"]).status_code == 200
    download = api.http.get(f"{api.run}/corrected")
    assert download.status_code == 200
    [p] = Document(io.BytesIO(download.content)).paragraphs
    assert [(r.text, r.font.name, r.font.size.pt, r.bold) for r in p.runs] == [
        ("The fee is ", "Arial", 10, None), ("due", "Arial", 10, True)]
