"""The sample document of the tour: checked for real, with the AI's saved answers."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from review_setup import Checked
from stored import everything_stored, saved_files, saved_runs

from docqa import sample, storage
from docqa.api import app, get_client, get_settings
from docqa.config import LLMSettings, Settings
from docqa.llm_client import FakeBackend, LLMClient
from docqa.skills.llm import LLM_SKILLS

NAME = "engagement_letter_16.docx"


class NeverUsed:
    """Stands in for the real AI. Any use of it is a mistake."""

    def create(self, **request):
        raise AssertionError("The sample must not call the AI.")


@pytest.fixture
def settings(storage_settings):
    return Settings(llm=LLMSettings(api_retries=0), storage=storage_settings)


@pytest.fixture
def http(settings):
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_client] = lambda: None
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()


def use_ai(client):
    app.dependency_overrides[get_client] = lambda: client


def open_sample(http, **request):
    answer = http.post("/sample", **request)
    assert answer.status_code == 200 and list(answer.json()) == ["run_id"]
    return answer.json()["run_id"]


def review(http, run_id):
    return http.get(f"/runs/{run_id}/review").json()


def upload(http, data, name=NAME):
    return http.post("/check", files={"file": (name, data)}, data={"document_type": "us", "font": "arial_10"}).json()


def decide(http, run_id, action, ids, **more):
    return http.post(f"/runs/{run_id}/decisions", json={
        "action": action, "finding_ids": ids, "reviewer": "Sam Example", **more})


def without_ids(findings):
    return [{key: value for key, value in finding.items() if key != "id"} for finding in findings]


@pytest.mark.parametrize("client", [None, LLMClient(backend=NeverUsed(), settings=LLMSettings())])
def test_sample_has_its_ai_findings_without_calling_the_ai(http, client):
    use_ai(client)
    run_id = open_sample(http)
    shown = review(http, run_id)
    assert (shown["document"], shown["document_type"], shown["font"]) == (NAME, "us", "arial_10")
    assert shown["saved_ai_answers"] is True
    assert {check["skill"]: check["total"] for check in shown["checks"] if check["total"]} == {
        "non_breaking_spaces": 6, "font_and_size": 13, "defined_terms": 2, "cross_references": 1, "party_names": 1}
    assert not http.get(f"/runs/{run_id}").json()["partial"]


def test_every_start_is_a_new_document_with_the_same_findings(http):
    first, second = open_sample(http), open_sample(http)
    assert first != second
    before = review(http, second)
    assert without_ids(review(http, first)["findings"]) == without_ids(before["findings"])
    accept = [finding["id"] for finding in review(http, first)["findings"] if "accept" in finding["actions"]]
    assert decide(http, first, "accept", accept).status_code == 200
    assert review(http, second) == before


def test_sample_costs_nothing_in_the_log(http, settings, capsys):
    open_sample(http)
    local = settings.storage.kind == "local"  # online the log is the standard output
    lines = settings.storage.log_path().read_text() if local else capsys.readouterr().out
    [log] = [json.loads(line) for line in lines.splitlines()]
    totals = log["totals"]
    assert (totals["calls"], totals["input_tokens"], totals["output_tokens"], totals["cost_usd"]) == (0, 0, 0, 0)
    assert log["saved_ai_answers"] is True


@pytest.mark.parametrize("request_parts", [
    {"json": {"path": "../../secret.docx", "name": "board_minutes_02.docx"}},
    {"params": {"name": "board_minutes_02", "file": "/etc/passwd"}},
    {"files": {"file": ("other.docx", b"not a document")}},
])
def test_nothing_in_the_request_chooses_the_file(http, request_parts):
    assert review(http, open_sample(http, **request_parts))["document"] == NAME


def test_sample_address_takes_no_input(http):
    described = http.get("/openapi.json").json()["paths"]["/sample"]["post"]
    assert "requestBody" not in described and "parameters" not in described


# --- An uploaded file never gets the saved answers ---

def test_uploaded_file_with_the_same_name_and_content_uses_the_ordinary_ai(http):
    data = sample.DOCUMENT.read_bytes()
    open_sample(http)  # nothing of it may be left over for the upload
    replies = [Checked.reply([(7, "one contact")] if skill == "defined_terms" else []) for skill in LLM_SKILLS]
    ai = FakeBackend(replies)
    use_ai(LLMClient(backend=ai, settings=LLMSettings()))
    run_id = upload(http, data)["run_id"]
    assert len(ai.requests) == 3
    shown = review(http, run_id)
    assert shown["saved_ai_answers"] is False
    assert [f["quote"] for f in shown["findings"] if f["skill"] in LLM_SKILLS] == ["one contact"]


@pytest.mark.parametrize("name", [NAME, "other.docx"])
def test_uploaded_file_without_an_api_key_has_no_ai_findings(http, name):
    open_sample(http)
    run_id = upload(http, sample.DOCUMENT.read_bytes(), name)["run_id"]
    assert http.get(f"/runs/{run_id}").json()["partial"]
    shown = review(http, run_id)
    assert shown["saved_ai_answers"] is False
    assert {check["status"] for check in shown["checks"] if check["by_ai"]} == {"not_checked"}


@pytest.mark.parametrize("storage_settings", ["local"], indirect=True)
def test_document_checked_before_this_existed(http, settings):
    run_id = upload(http, sample.DOCUMENT.read_bytes())["run_id"]
    with storage.connect(settings.storage.database()) as conn:
        log = json.loads(conn.execute("SELECT data FROM runs").fetchone()["data"])
        del log["saved_ai_answers"]
        conn.execute("UPDATE runs SET data = ?", (json.dumps(log),))
    assert review(http, run_id)["saved_ai_answers"] is False


# --- The rest of the tour ---

def test_sample_has_what_the_tour_talks_about(http):
    run_id = open_sample(http)
    shown, result = review(http, run_id), http.get(f"/runs/{run_id}/result").json()
    [terms] = [check for check in shown["checks"] if check["name"] == "Defined terms"]
    assert (terms["status"], terms["left"]) == ("needs_you", 2)
    assert any("replace" in finding["actions"] for finding in shown["findings"] if finding["skill"] == terms["skill"])
    assert any(finding["font_after"] for finding in shown["findings"])  # a green line
    assert result["not_checked"][:2] == ["Tables are not checked.", "Headers, footers and footnotes are not checked."]


def test_sample_can_be_reviewed_to_the_end(http):
    files = [sample.DOCUMENT, sample.SAVED_ANSWERS]
    before = [file.read_bytes() for file in files]
    run_id = open_sample(http)
    findings = review(http, run_id)["findings"]
    assert http.get(f"/runs/{run_id}/result").json()["result"] == "draft"
    decide(http, run_id, "accept", [f["id"] for f in findings if "accept" in f["actions"]])
    [customer] = [f["id"] for f in findings if f["quote"] == "The Customer"]
    assert decide(http, run_id, "replace", [customer], text="The Client").status_code == 200
    rest = [f["id"] for f in findings if f["kind"] == "flag" and f["id"] != customer]
    decide(http, run_id, "correct_in_word", rest)
    result = http.get(f"/runs/{run_id}/result").json()
    assert (result["result"], result["problems"]) == ("ready", [])
    assert http.get(f"/runs/{run_id}/corrected").status_code == 200
    assert [file.read_bytes() for file in files] == before


def test_the_sample_is_deleted_by_the_same_rules(http, settings, tmp_path):
    run_id = open_sample(http)
    decide(http, run_id, "accept", [f["id"] for f in review(http, run_id)["findings"] if "accept" in f["actions"]])
    stored = everything_stored(tmp_path, settings.storage)
    texts = (NAME, "The Customer")
    assert all(text in stored for text in texts)
    assert http.delete(f"/runs/{run_id}").json() == {"state": "gone"}
    stored = everything_stored(tmp_path, settings.storage)
    assert not any(text in stored for text in texts)
    assert http.get(f"/runs/{run_id}/review").status_code == 410
    assert sample.DOCUMENT.exists() and review(http, open_sample(http))["document"] == NAME  # the tour goes on


@pytest.mark.parametrize("missing", ["DOCUMENT", "SAVED_ANSWERS"])
def test_missing_sample_file_gives_a_plain_error_and_saves_nothing(http, settings, monkeypatch, missing):
    monkeypatch.setattr(sample, missing, Path("/nowhere/gone"))
    answer = http.post("/sample")
    assert answer.status_code == 500
    assert answer.json()["detail"] == "Something went wrong on the server. Try again."
    assert saved_runs(settings.storage) == set() and saved_files(settings.storage) == {}
