"""The tour without the access code: what a tour pass opens, for how long and how often."""
import logging
import re

import pytest
from api_setup import addresses, says
from fastapi.testclient import TestClient
from pydantic import SecretStr
from stored import saved_files, saved_runs, table_items
from test_access import Clock
from word_xml import docx_with, paragraph, run

from docqa import sample
from docqa.api import app, get_client
from docqa.api_access import COOKIE, IN_TOUR, TOUR_COOKIE, use_access_code
from docqa.config import Limits, load_settings

CODE = "made-up-code-0001"
VISITOR, OTHER = "192.0.2.1", "192.0.2.2"
FIRST = "Enter the access code first."
ENDED = "This tour has ended. Start a new tour, or enter the access code."
NOT_THIS = "Your tour opens only its own sample document. Start a new tour, or enter the access code."
UNKNOWN = "11111111-1111-4111-8111-111111111111"

# Every address of the app, and who may use it. An address that is in none of these fails the first test.
EVERYONE = {("GET", "/health"), ("GET", "/access"), ("POST", "/access"), ("GET", "/help"), ("POST", "/sample")}
WITH_A_PASS = {
    ("GET", "/runs/{run_id}"), ("DELETE", "/runs/{run_id}"), ("GET", "/runs/{run_id}/status"),
    ("GET", "/runs/{run_id}/review"), ("POST", "/runs/{run_id}/preview"), ("POST", "/runs/{run_id}/decisions"),
    ("GET", "/runs/{run_id}/history"), ("GET", "/runs/{run_id}/result"), ("GET", "/runs/{run_id}/original"),
    ("GET", "/runs/{run_id}/corrected"),
}
ONLY_WITH_THE_CODE = {
    ("POST", "/check"), ("POST", "/runs/{run_id}/check"), ("GET", "/docs"), ("GET", "/docs/oauth2-redirect"),
    ("GET", "/redoc"), ("GET", "/openapi.json"),
}


class Tour:
    """The app with an access code, for visitors who do not have it."""

    def __init__(self, api, clock):
        self.api, self.clock = api, clock
        self.online = api.storage.kind == "aws"
        self.start_app()

    def start_app(self, **limits):
        """The app starts, or starts again. limits: other numbers than the usual ones."""
        self.api.settings = self.api.settings.model_copy(update={
            "access_code": SecretStr(CODE), "limits": Limits(**limits)})
        use_access_code(app, self.api.settings, now=self.clock)

    def browser(self, visitor=VISITOR):
        address = {"CloudFront-Viewer-Address": f"{visitor}:46532"} if self.online else {}
        return TestClient(app, base_url="https://testserver", client=(visitor, 40000), headers=address,
                          raise_server_exceptions=False)

    def take(self, browser=None, visitor=VISITOR):
        """A browser with a tour, and the address of its run."""
        browser = browser or self.browser(visitor)
        answer = browser.post("/sample")
        assert answer.status_code == 200, answer.text
        return browser, f"/runs/{answer.json()['run_id']}"

    def inside(self, visitor=VISITOR):
        browser = self.browser(visitor)
        assert browser.post("/access", json={"code": CODE}).status_code == 200
        return browser


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def tour(api, clock):
    return Tour(api, clock)


def decide(browser, address, action, *ids, **more):
    return browser.post(f"{address}/decisions", json={
        "action": action, "finding_ids": ids, "reviewer": "Tour guest", **more})


def findings(browser, address, action):
    return [one for one in browser.get(f"{address}/review").json()["findings"] if action in one["actions"]]


def ask(browser, method, path, run_id, cookie=None):
    """Without a body, so nothing is decided. cookie: sent in place of what the browser has."""
    if cookie is not None:
        browser.cookies.clear()
        browser.cookies.set(*cookie)
    return browser.request(method, path.replace("{run_id}", run_id))


def changed(cookie):
    return cookie[:-1] + ("0" if cookie[-1] != "0" else "1")


# --- What a pass opens ----------------------------------------------------------------------------------------------

def test_every_address_has_a_choice():
    """A new address fails here, until somebody has decided whether a visitor without the code may use it."""
    assert addresses() == EVERYONE | WITH_A_PASS | ONLY_WITH_THE_CODE
    assert {(method, f"/runs/{{run_id}}{rest}") for method, rest in IN_TOUR} == WITH_A_PASS


@pytest.mark.parametrize("method, path", sorted(WITH_A_PASS | ONLY_WITH_THE_CODE))
def test_every_address_with_every_kind_of_pass(tour, clock, method, path):
    browser, address = tour.take()
    own, right = address.rpartition("/")[2], browser.cookies[TOUR_COOKIE]
    _, others_address = tour.take(visitor=OTHER)
    other = others_address.rpartition("/")[2]
    in_tour, stranger = (method, path) in WITH_A_PASS, tour.browser()

    def refused(answer, words):
        says(answer, 401, words)
        assert answer.json().get("tour_over", False) == (words != FIRST)

    refused(ask(stranger, method, path, own), FIRST)  # no pass
    refused(ask(stranger, method, path, other, (TOUR_COOKIE, right)), NOT_THIS if in_tour else FIRST)
    for bad in (changed(right), right.replace(own, other), "nonsense", ""):
        for run_id in (own, other):
            refused(ask(stranger, method, path, run_id, (TOUR_COOKIE, bad)), ENDED if in_tour and bad else FIRST)
    refused(ask(stranger, method, path, own, (COOKIE, right)), FIRST)  # as the access cookie
    clock.time += 7201
    refused(ask(stranger, method, path, own, (TOUR_COOKIE, right)), ENDED if in_tour else FIRST)
    clock.time -= 7201
    answer = ask(browser, method, path, own)  # the right one, last because one of these deletes the run
    if in_tour:
        assert answer.status_code == (422 if method == "POST" else 200)  # 422: it was let in, and sent nothing
    else:
        refused(answer, FIRST)


def test_the_access_cookie_is_no_tour_pass(tour):
    _, address = tour.take()
    code = tour.inside().cookies[COOKIE]
    says(ask(tour.browser(), "GET", f"{address}/review", "", (TOUR_COOKIE, code)), 401, ENDED)


@pytest.mark.parametrize("path", ["/", "/reviews", "/review/", "/review/x", "/check", "/../../openapi.json", "//review",
                                  "%0a", "/review%0a", "/Review", "%2freview%2fx"])
def test_nothing_beside_the_list_is_open(tour, path):
    browser, address = tour.take()
    answer = browser.get(str(browser.base_url).rstrip("/") + address + path)
    assert answer.status_code == 401


def test_the_server_looks_whether_the_run_is_a_sample(tour):
    """Also when a pass for another document has a right signature, which the app never gives."""
    inside = tour.inside()
    data = docx_with(paragraph(run("Paid.")))
    run_id = inside.post("/check", data={"document_type": "us", "font": "arial_10"},
                         files={"file": ("own.docx", data)}).json()["run_id"]
    assert inside.get(f"/runs/{run_id}/review").status_code == 200
    visitor = tour.browser()
    visitor.cookies.set(TOUR_COOKIE, app.state.tours.pass_for(run_id))
    for method, path in WITH_A_PASS:
        body = {"json": {"finding_id": 1, "text": "x", "action": "replace", "finding_ids": [1], "reviewer": "x"}}
        answer = visitor.request(method, path.replace("{run_id}", run_id), **(body if method == "POST" else {}))
        says(answer, 404, "Run not found.")
    assert inside.get(f"/runs/{run_id}/review").status_code == 200  # still there


def test_a_whole_tour(tour):
    browser, address = tour.take()
    assert browser.get(f"{address}/status").json()["state"] == "ready"
    fixes, words = findings(browser, address, "accept"), findings(browser, address, "replace")
    assert decide(browser, address, "accept", *(one["id"] for one in fixes)).status_code == 200
    typed = {"finding_id": words[0]["id"], "text": "Harlow Example Ltd"}
    final = browser.post(f"{address}/preview", json=typed).json()["final_text"]
    assert decide(browser, address, "replace", words[0]["id"], text=final).status_code == 200
    assert browser.get(f"{address}/result").json()["result"] == "draft"
    assert len(browser.get(f"{address}/history").json()) == 2
    assert browser.get(f"{address}/corrected").content[:2] == b"PK"
    assert browser.delete(address).json() == {"state": "gone"}
    says(browser.get(f"{address}/review"), 410, "deleted")


def test_it_never_calls_the_ai(tour):
    def never():
        raise AssertionError("The tour must not ask for the AI.")
    app.dependency_overrides[get_client] = never
    browser, address = tour.take()
    assert browser.get(f"{address}/review").json()["saved_ai_answers"] is True


# --- The pass -------------------------------------------------------------------------------------------------------

def test_the_cookie(tour):
    answer = tour.browser().post("/sample")
    name, *parts = answer.headers["set-cookie"].split("; ")
    assert re.fullmatch(rf"{TOUR_COOKIE}={answer.json()['run_id']}\.\d+\.[0-9a-f]{{64}}", name)
    assert {part.lower() for part in parts} == {
        "httponly", "samesite=strict", "max-age=86400", "path=/", *(["secure"] if tour.online else [])}


def test_it_ends_after_two_hours(tour, clock):
    browser, address = tour.take()
    clock.forward(hours=1, minutes=59, seconds=59)
    assert browser.get(f"{address}/review").status_code == 200
    clock.forward(seconds=1)
    says(browser.get(f"{address}/review"), 401, ENDED)
    says(browser.get(f"{address}/review"), 401, ENDED)  # the same again: the browser still has the cookie
    run_id, end, signature = browser.cookies[TOUR_COOKIE].split(".")
    longer = f"{run_id}.{int(end) + 3600}.{signature}"
    says(ask(tour.browser(), "GET", f"{address}/review", "", (TOUR_COOKIE, longer)), 401, ENDED)


def test_a_restart_ends_it_and_a_new_tour_helps(tour):
    browser, address = tour.take()
    tour.start_app()
    says(browser.get(f"{address}/review"), 401, ENDED)
    browser, address = tour.take(browser)
    assert browser.get(f"{address}/review").status_code == 200


def test_a_second_tour_takes_the_place_of_the_first(tour):
    browser, first = tour.take()
    browser, second = tour.take(browser)
    says(browser.get(f"{first}/review"), 401, NOT_THIS)
    assert browser.get(f"{second}/review").status_code == 200


def test_with_the_code_there_is_no_pass_and_no_limit(tour):
    tour.start_app(max_tours_per_hour=1, max_tours_per_day=1, max_tour_requests_per_minute=1, max_tour_decisions=1,
                   max_tour_characters=1)
    inside = tour.inside()
    for _ in range(3):
        answer = inside.post("/sample")
        assert answer.status_code == 200 and "set-cookie" not in answer.headers
    address = f"/runs/{answer.json()['run_id']}"
    for _ in range(3):
        assert decide(inside, address, "accept", findings(inside, address, "accept")[0]["id"]).status_code == 200
    words = findings(inside, address, "replace")[0]["id"]
    assert inside.post(f"{address}/preview", json={"finding_id": words, "text": "Longer"}).status_code == 200


def test_a_visitor_who_enters_the_code_goes_on_with_the_tour(tour, clock):
    browser, address = tour.take()
    first, second = (one["id"] for one in findings(browser, address, "accept")[:2])
    assert decide(browser, address, "accept", first).status_code == 200
    assert browser.get("/access").json() == {"needed": True}
    assert browser.post("/access", json={"code": CODE}).status_code == 200
    clock.forward(hours=3)  # the pass has ended, and does not matter any more
    assert decide(browser, address, "accept", second).status_code == 200
    assert len(browser.get(f"{address}/history").json()) == 2
    assert browser.get("/openapi.json").status_code == 200


def test_wrong_codes_do_not_end_a_tour(tour):
    browser, address = tour.take()
    assert [browser.post("/access", json={"code": "wrong"}).status_code for _ in range(11)][-1] == 429
    browser.cookies.set(COOKIE, "made-up", domain="testserver.local")
    assert browser.get(f"{address}/review").status_code == 200
    says(browser.get("/openapi.json"), 429, "Too many wrong codes.")


def test_without_a_code_in_the_settings_nothing_changes(tour, api):
    api.settings = api.settings.model_copy(update={"access_code": None, "storage": api.settings.storage})
    app.state.access.code = None
    browser, address = tour.take()
    assert TOUR_COOKIE not in browser.cookies and browser.get(f"{address}/review").status_code == 200


def test_the_pass_is_in_no_log(tour, caplog):
    caplog.set_level(logging.DEBUG)
    browser, address = tour.take()
    signature = browser.cookies[TOUR_COOKIE].rpartition(".")[2]
    ask(tour.browser(), "GET", f"{address}/review", "", (TOUR_COOKIE, f"x{signature}"))
    assert signature not in caplog.text


# --- The limits -----------------------------------------------------------------------------------------------------

def test_the_usual_limits():
    limits = load_settings().limits
    assert limits == Limits()
    assert (limits.max_tours_per_hour, limits.max_tours_per_day, limits.max_tour_requests_per_minute,
            limits.max_tour_decisions, limits.max_tour_characters) == (10, 200, 120, 200, 500)


def test_ten_tours_in_an_hour_for_one_visitor(tour, clock):
    for _ in range(10):
        tour.take()
        clock.forward(minutes=1)
    before = saved_runs(tour.api.storage), saved_files(tour.api.storage)
    refused = tour.browser().post("/sample")
    says(refused, 429, "10 tours were started from your network in the last hour. "
                       "Try again later, or enter the access code.")
    assert "set-cookie" not in refused.headers
    assert (saved_runs(tour.api.storage), saved_files(tour.api.storage)) == before
    tour.take(visitor=OTHER)
    assert tour.inside().post("/sample").status_code == 200  # the same address, with the code
    clock.forward(minutes=50)  # an hour after the first one
    tour.take()
    says(tour.browser().post("/sample"), 429, "10 tours were started")


@pytest.mark.parametrize("storage_settings", ["aws"], indirect=True)
def test_so_many_tours_in_a_day_for_everyone(tour):
    tour.start_app(max_tours_per_day=2)
    tour.take()
    tour.take(visitor=OTHER)
    tour.start_app(max_tours_per_day=2)  # a restart does not forget it
    before = saved_files(tour.api.storage)
    refused = tour.browser("192.0.2.3").post("/sample")
    says(refused, 429, "All 2 tours for today have been used. "
                       "Try again after midnight (UTC), or enter the access code.")
    assert "set-cookie" not in refused.headers and saved_files(tour.api.storage) == before
    assert tour.inside().post("/sample").status_code == 200
    [day] = [item for item in table_items(tour.api.storage) if item["run_id"] == "TOURS-PER-DAY"]
    assert day["tours"] == 2 and set(day) == {"run_id", "part", "tours", "expires_at"}
    assert not [item for item in table_items(tour.api.storage) if item["run_id"] == "CHECKS-PER-DAY"]


def test_a_limit_of_requests_loses_nothing(tour, clock):
    tour.start_app(max_tour_requests_per_minute=4)
    browser, address = tour.take()
    first, second = (one["id"] for one in findings(browser, address, "accept")[:2])
    assert decide(browser, address, "accept", first).status_code == 200
    for _ in range(2):
        assert browser.get(f"{address}/status").status_code == 200
    for _ in range(5):
        says(decide(browser, address, "accept", second), 429,
             "Wait a minute, then try again. Everything you decided before is saved.")
    others, others_address = tour.take(visitor=OTHER)
    assert others.get(f"{others_address}/review").status_code == 200
    clock.forward(minutes=1)
    assert [entry["finding_ids"] for entry in browser.get(f"{address}/history").json()] == [[first]]
    assert decide(browser, address, "accept", second).status_code == 200


def test_a_limit_of_decisions(tour):
    tour.start_app(max_tour_decisions=2)
    browser, address = tour.take()
    ids = [one["id"] for one in findings(browser, address, "accept")]
    assert decide(browser, address, "accept", *ids).status_code == 200  # all of them are one decision
    assert decide(browser, address, "undo", ids[0]).status_code == 200
    says(decide(browser, address, "accept", ids[0]), 429,
         "This tour has reached its 2 decisions. All of them are saved.")
    assert len(browser.get(f"{address}/history").json()) == 2
    assert browser.get(f"{address}/corrected").status_code == 200


def test_a_limit_for_typed_wording(tour):
    browser, address = tour.take()
    finding = findings(browser, address, "replace")[0]["id"]
    words = "In the tour, your wording can have at most 500 characters."
    says(browser.post(f"{address}/preview", json={"finding_id": finding, "text": "x" * 501}), 422, words)
    says(decide(browser, address, "replace", finding, text="x" * 501), 422, words)
    assert decide(browser, address, "replace", finding, text="x" * 500).status_code == 200


def test_a_visitor_cannot_send_much(tour):
    browser, address = tour.take()

    def in_pieces():
        for _ in range(100):
            yield b"x" * 1000
    for body in (b"x" * 20_001, in_pieces()):  # with its size in the header, and without
        says(browser.post(f"{address}/decisions", content=body), 413, "too much text")
    says(tour.browser().post("/sample", content=b"x" * 20_001), 413, "too much text")
    assert browser.get(f"{address}/history").json() == []


def test_old_visitors_are_not_kept(tour, clock):
    for number in range(5):
        app.state.tours.start(f"198.51.100.{number}")
        app.state.tours.request(f"run {number}")
    clock.forward(hours=1)
    app.state.tours.start(VISITOR)
    app.state.tours.request("run")
    assert list(app.state.tours.started.times) == [VISITOR] and list(app.state.tours.asked.times) == ["run"]


def test_without_a_clear_address_there_is_no_tour(tour):
    if tour.online:
        http = TestClient(app, base_url="https://testserver", client=("10.0.0.1", 1))
        says(http.post("/sample"), 500, "This app is not set up correctly.")


def test_a_failed_sample_gives_no_pass(tour, monkeypatch):
    def broken(settings):
        raise RuntimeError("made up")
    monkeypatch.setattr(sample, "check_sample", broken)
    answer = tour.browser().post("/sample")
    assert answer.status_code == 500 and "set-cookie" not in answer.headers
