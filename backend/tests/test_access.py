"""The shared access code: who gets in, who is stopped, and what the cookie can and cannot do."""
import logging

import pytest
from api_setup import addresses, says
from fastapi.testclient import TestClient
from pydantic import SecretStr
from word_xml import docx_with, paragraph, run

from docqa import config
from docqa.access import Access, UnclearVisitor, visitor_of
from docqa.api import app, get_settings
from docqa.api_access import COOKIE, use_access_code
from docqa.config import Settings, Storage, load_settings

CODE, NEW_CODE = "made-up-code-0001", "made-up-code-0002"
VISITOR, OTHER = "192.0.2.1", "192.0.2.2"
FIRST, WRONG, TOO_MANY = "Enter the access code first.", "This access code is not right.", "Too many wrong codes."
RUN = "11111111-1111-4111-8111-111111111111"
OPEN = {"/health", "/access", "/help"}


class Clock:
    def __init__(self):
        self.time = 1_800_000_000.0

    def __call__(self):
        return self.time

    def forward(self, **parts):
        self.time += parts.get("hours", 0) * 3600 + parts.get("minutes", 0) * 60 + parts.get("seconds", 0)


class Site:
    """The app with an access code. Each request says itself which visitor and which cookie it has."""

    def __init__(self, online, clock):
        self.online, self.clock = online, clock
        self.use(CODE)

    def use(self, code):
        """The app starts again, with this code."""
        storage = Storage(kind="aws", bucket="made-up", table="made-up") if self.online else Storage()
        settings = Settings(storage=storage, access_code=SecretStr(code) if code else None)
        app.dependency_overrides[get_settings] = lambda: settings
        use_access_code(app, settings, now=self.clock)

    def browser(self, visitor=VISITOR):
        """Keeps its cookies, like a real one."""
        if self.online:  # every request comes from CloudFront, which names the visitor
            return TestClient(app, base_url="https://testserver", client=("10.0.0.1", 40000),
                              headers={"CloudFront-Viewer-Address": f"{visitor}:46532"})
        return TestClient(app, client=(visitor, 40000))

    def enter(self, code, visitor=VISITOR):
        return self.browser(visitor).post("/access", json={"code": code})

    def ask(self, cookie=None, visitor=VISITOR, path="/openapi.json", **headers):
        if cookie is not None:
            headers["Cookie"] = f"{COOKIE}={cookie}"
        browser = self.browser(visitor)
        return browser.get(f"{browser.base_url}".rstrip("/") + path, headers=headers)  # whole, so // stays


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def online(clock):
    yield Site(True, clock)
    app.dependency_overrides.clear()


@pytest.fixture
def laptop(clock):
    yield Site(False, clock)
    app.dependency_overrides.clear()


@pytest.fixture(params=["laptop", "online"])
def site(request):
    return request.getfixturevalue(request.param)


def made_at(clock, hours_ago=0.0, code=CODE):
    """A cookie with a correct signature, from this long ago."""
    then = clock() - hours_ago * 3600
    return Access(code, lambda: then).enter(VISITOR, code)


# --- What is open ---------------------------------------------------------------------------------------------------

def closed_requests():
    """Taken from the app, so that a new address is tested too."""
    return [(method, path) for method, path in sorted(addresses())
            if path not in OPEN and (method, path) != ("POST", "/sample")]


def test_every_address_needs_the_code(site):
    requests = closed_requests()
    paths = {path for _, path in requests}
    assert {"/docs", "/openapi.json", "/check", "/runs/{run_id}/corrected",
            "/runs/{run_id}/original"} <= paths
    for method, path in requests:
        answer = site.browser().request(method, path.replace("{run_id}", RUN))
        assert answer.status_code == 401, (method, path)
        says(answer, 401, FIRST)


@pytest.mark.parametrize("path", ["/new", "/runs", "/health/", "/access/x", "/assets", "//openapi.json", "/assetsx/y",
                                  "/index.htmlx", "/HEALTH"])
def test_an_unknown_address_is_closed(site, path):
    says(site.ask(path=path), 401, FIRST)


@pytest.mark.parametrize("path", ["/", "/index.html", "/favicon.svg", "/assets/index-1.js", "/health", "/access"])
def test_the_files_of_the_page_are_open(site, path):
    assert site.ask(path=path).status_code in (200, 404)  # 404: the page is not built on this computer


def test_help_is_open(site):
    """It says what the app checks, and nothing about any document."""
    answer = site.ask(path="/help")
    assert answer.status_code == 200
    assert set(answer.json()) == {"checks", "known_limits", "max_file_mb", "max_paragraphs"}
    says(site.ask(path="/help/"), 401, FIRST)


@pytest.mark.parametrize("path", ["/assets/../openapi.json",
                                  "/assets/%2e%2e/openapi.json", "/assets/..%2fopenapi.json"])
def test_an_open_address_leads_to_nothing_else(site, path):
    answer = site.ask(path=path)
    assert answer.status_code in (401, 404) and "openapi" not in answer.text


def test_the_code_opens_everything(api):
    settings = api.settings.model_copy(update={"access_code": SecretStr(CODE)})
    api.start(paragraph(run("See Section 4")))
    use_access_code(app, settings)
    api.http = TestClient(app, base_url="https://testserver", client=(VISITOR, 40000),
                          headers={"CloudFront-Viewer-Address": f"{VISITOR}:46532"})
    says(api.http.get(f"{api.run}/corrected"), 401, FIRST)
    assert api.http.get("/access").json() == {"needed": True}
    entered = api.http.post("/access", json={"code": f" {CODE} "})  # pasted with a space
    assert (entered.status_code, entered.json()) == (200, {"needed": False})
    assert api.http.get("/access").json() == {"needed": False}
    assert api.http.get("/openapi.json").status_code == 200
    assert api.http.get(f"{api.run}/corrected").status_code == 200  # a plain link: only the cookie is sent
    assert api.upload(docx_with(paragraph(run("See Section 4")))).status_code == 202


def test_off_by_default(laptop):
    laptop.use(None)
    assert laptop.ask(path="/access").json() == {"needed": False}
    assert laptop.ask().status_code == 200
    entered = laptop.enter("anything")
    assert entered.json() == {"needed": False} and "set-cookie" not in entered.headers


def test_an_empty_code_is_not_a_try(site):
    for _ in range(20):
        says(site.enter("  "), 422, "Enter the access code.")
    says(site.browser().post("/access", json={}), 422, "Enter the access code.")
    assert site.enter(CODE).status_code == 200


def test_nobody_can_send_much_to_the_form(site):
    def in_pieces():
        for _ in range(100):
            yield b"x" * 1000
    for body in (b"x" * 20_001, in_pieces()):  # with its size in the header, and without
        says(site.browser().post("/access", content=body), 413, "That is too long for an access code.")
    for _ in range(11):  # it is not a wrong try either
        site.browser().post("/access", content=b"x" * 20_001)
    assert site.enter(CODE).status_code == 200


def test_the_form_takes_up_to_the_limit(site):
    start, end = b'{"code": "', b'"}'
    longest = start + CODE.encode() + b" " * (20_000 - len(start + CODE.encode() + end)) + end
    assert len(longest) == 20_000
    json = {"Content-Type": "application/json"}
    assert site.browser().post("/access", content=longest, headers=json).status_code == 200
    one_more = site.browser().post("/access", content=longest + b" ", headers=json)
    says(one_more, 413, "That is too long for an access code.")


# --- Wrong tries ----------------------------------------------------------------------------------------------------

def codes(site, count, visitor=VISITOR):
    return [site.enter(f"wrong {number}", visitor).status_code for number in range(count)]


def test_one_visitor_cannot_lock_out_another(site, clock):
    says(site.enter("wrong"), 401, WRONG)
    assert codes(site, 10) == [401] * 9 + [429]
    says(site.enter(CODE), 429, TOO_MANY)
    assert site.enter(CODE, OTHER).status_code == 200
    clock.forward(minutes=9, seconds=59)
    assert site.enter(CODE).status_code == 429
    clock.forward(seconds=1)
    assert site.enter(CODE).status_code == 200


def test_the_same_wrong_code_counts_each_time(site):
    assert [site.enter("wrong").status_code for _ in range(11)] == [401] * 10 + [429]


def test_made_up_cookies_count_as_wrong_codes(site, clock):
    end = int(clock()) + 1000
    assert [site.ask(f"{end}.{number:064x}").status_code for number in range(11)] == [401] * 10 + [429]
    says(site.ask("nonsense"), 429, TOO_MANY)
    assert site.enter(CODE).status_code == 429
    assert site.ask(made_at(clock)).status_code == 429  # a right cookie that this server has not seen yet


def test_a_stopped_visitor_learns_nothing_from_the_answers(site, clock):
    """Otherwise guessing could go on with cookies: sign an old time with each guess, and look at the answer."""
    codes(site, 10)
    answers = [site.ask(cookie) for cookie in (made_at(clock), made_at(clock, 13), made_at(clock, 13, NEW_CODE), "x")]
    assert {(answer.status_code, answer.text, answer.headers.get("set-cookie")) for answer in answers} == {
        (429, answers[0].text, None)}
    needed = [site.ask(cookie, path="/access").text for cookie in (made_at(clock), made_at(clock, 13), "x")]
    assert set(needed) == {'{"needed":true}'}


def test_an_expired_cookie_never_counts(site, clock):
    codes(site, 9)
    cookies = [made_at(clock, 13 + number) for number in range(20)]
    assert len(set(cookies)) == 20
    assert {site.ask(cookie).status_code for cookie in cookies for _ in range(5)} == {401}
    assert site.enter(CODE).status_code == 200


@pytest.mark.parametrize("wrong_codes, status", [(8, 200), (9, 429)])
def test_a_cookie_with_a_wrong_signature_counts_once(site, clock, wrong_codes, status):
    old = site.browser()
    old.post("/access", json={"code": CODE})
    cookie = old.cookies[COOKIE]
    site.use(NEW_CODE)
    assert {site.ask(cookie).status_code for _ in range(50)} == {401}
    assert codes(site, wrong_codes) == [401] * wrong_codes
    assert site.enter(NEW_CODE).status_code == status


def test_no_cookie_is_not_a_wrong_try(site):
    assert {site.ask().status_code for _ in range(50)} == {401}
    assert site.enter(CODE).status_code == 200


def test_a_colleague_who_is_in_stays_in(site):
    colleague = site.browser()
    assert colleague.post("/access", json={"code": CODE}).status_code == 200
    assert codes(site, 11)[-1] == 429
    assert colleague.get("/openapi.json").status_code == 200
    assert colleague.get("/access").json() == {"needed": False}


def test_old_tries_are_not_kept(clock):
    access = Access(CODE, clock)
    for number in range(100):
        access.enter(f"198.51.100.{number}", "wrong")
    clock.forward(minutes=10)
    access.enter(VISITOR, "wrong")
    assert list(access.tries) == [VISITOR]


# --- Who a visitor is -----------------------------------------------------------------------------------------------

def test_x_forwarded_for_changes_nothing(site):
    statuses = [site.browser().post("/access", json={"code": f"wrong {number}"},
                                    headers={"X-Forwarded-For": f"203.0.113.{number}"}).status_code
                for number in range(11)]
    assert statuses == [401] * 10 + [429]


@pytest.mark.parametrize("values", [
    [], ["nonsense"], [""], ["192.0.2.1"], ["192.0.2.1:x"], ["192.0.2.1:1", "192.0.2.9:1"],
    ["192.0.2.1:1, 192.0.2.9:1"]])
def test_without_a_clear_address_nobody_gets_in(online, caplog, values):
    inside = online.browser()
    inside.post("/access", json={"code": CODE})
    http = TestClient(app, base_url="https://testserver", client=("10.0.0.1", 40000))
    headers = [("CloudFront-Viewer-Address", value) for value in values]
    cookie = ("Cookie", f"{COOKIE}={inside.cookies[COOKIE]}")
    for answer in (http.post("/access", json={"code": CODE}, headers=headers), http.get("/access", headers=headers),
                   http.get("/openapi.json", headers=headers), http.get("/openapi.json", headers=[*headers, cookie])):
        says(answer, 500, "This app is not set up correctly.")
        assert "set-cookie" not in answer.headers
    assert "CloudFront-Viewer-Address" in caplog.text and "192.0.2" not in caplog.text
    assert http.get("/health", headers=headers).status_code == 200  # the load balancer asks without the header


def scope(client=None, *headers):
    raw = [(name.lower().encode(), value.encode()) for name, value in headers]
    return {"type": "http", "client": client, "headers": raw}


@pytest.mark.parametrize("header, visitor", [
    ("198.51.100.10:46532", "198.51.100.10"),
    ("2001:db8:1:2:3:4:5:6:46532", "2001:db8:1:2::/64"),
    ("2001:db8:1:2::9:46532", "2001:db8:1:2::/64"),
    ("::ffff:198.51.100.10:46532", "198.51.100.10"),  # an old address in the new form, and not one for everybody
])
def test_visitor_address(header, visitor):
    assert visitor_of(scope(("10.0.0.1", 1), ("CloudFront-Viewer-Address", header)), online=True) == visitor
    direct = scope((header.rpartition(":")[0], 1), ("CloudFront-Viewer-Address", "203.0.113.1:1"))
    assert visitor_of(direct, online=False) == visitor


def test_a_laptop_without_an_address_is_unclear():
    with pytest.raises(UnclearVisitor):
        visitor_of(scope(None), online=False)


# --- The cookie -----------------------------------------------------------------------------------------------------

def test_the_cookie(site):
    parts = site.enter(CODE).headers["set-cookie"].split("; ")
    assert parts[0].startswith(f"{COOKIE}=") and CODE not in parts[0]
    assert {part.lower() for part in parts[1:]} == {
        "httponly", "samesite=strict", "max-age=43200", "path=/", *(["secure"] if site.online else [])}


@pytest.mark.parametrize("bad", ["expired", "wrong signature", "nonsense"])
def test_the_browser_is_told_to_delete_a_bad_cookie(site, clock, bad):
    cookie = {"expired": made_at(clock, 13), "wrong signature": made_at(clock, 0, NEW_CODE), "nonsense": "x"}[bad]
    for path in ("/openapi.json", "/access"):
        browser = site.browser()
        browser.cookies.set(COOKIE, cookie, domain="testserver.local", path="/")
        parts = [part.lower() for part in browser.get(path).headers["set-cookie"].split("; ")]
        assert parts[0] in (f"{COOKIE}=", f'{COOKIE}=""')
        assert {"max-age=0", "path=/", "httponly", "samesite=strict"} <= set(parts)
        assert ("secure" in parts) == site.online
        assert COOKIE not in browser.cookies


def test_a_restart_does_not_ask_again(site):
    browser = site.browser()
    browser.post("/access", json={"code": CODE})
    site.use(CODE)
    assert browser.get("/openapi.json").status_code == 200


def test_a_new_code_signs_everyone_out(site):
    browser = site.browser()
    browser.post("/access", json={"code": CODE})
    site.use(NEW_CODE)
    assert browser.get("/openapi.json").status_code == 401
    assert browser.post("/access", json={"code": NEW_CODE}).status_code == 200
    assert browser.get("/openapi.json").status_code == 200


@pytest.mark.parametrize("restarted", [False, True])
def test_the_cookie_ends_after_12_hours(site, clock, restarted):
    browser = site.browser()
    browser.post("/access", json={"code": CODE})
    cookie = browser.cookies[COOKIE]
    if restarted:
        site.use(CODE)
    clock.forward(hours=11, minutes=59, seconds=59)
    assert site.ask(cookie).status_code == 200
    clock.forward(seconds=2)
    assert site.ask(cookie).status_code == 401
    end, signature = cookie.split(".")
    assert site.ask(f"{int(end) + 3600}.{signature}").status_code == 401


# --- The setting ----------------------------------------------------------------------------------------------------

def test_the_code_is_in_no_log_answer_or_setting(site, caplog):
    caplog.set_level(logging.DEBUG)
    answers = [site.enter(CODE), site.enter(f"{CODE}x"), site.ask("x"),
               site.browser().post("/access", content=f'{{"code": "{CODE}"'),
               site.browser().post("/access", json={"code": [CODE]})]
    for text in (*(f"{answer.text} {answer.headers}" for answer in answers), caplog.text, repr(get()), str(get()),
                 get().model_dump_json()):
        assert CODE not in text


def get():
    return app.dependency_overrides[get_settings]()


@pytest.fixture
def aws(monkeypatch):
    for name, value in {"DOCQA_STORAGE": "aws", "DOCQA_BUCKET": "made-up", "DOCQA_TABLE": "made-up"}.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr("docqa.api.stop_if_not_ready", lambda settings: None)  # there is no table
    monkeypatch.setattr("docqa.api.prepare", lambda settings, now: None)

    async def nothing(settings):
        pass
    monkeypatch.setattr("docqa.api.keep_deleting", nothing)


@pytest.mark.parametrize("code, starts", [
    (None, False), ("", False), ("x" * 15, False), (f" {'x' * 15} ", False), ("x" * 16, True)])
def test_online_needs_a_proper_code(aws, monkeypatch, code, starts):
    if code is not None:
        monkeypatch.setenv("DOCQA_ACCESS_CODE", code)
    if starts:
        with TestClient(app, base_url="https://testserver") as http:
            assert http.get("/health").status_code == 200
        return
    words = "DOCQA_ACCESS_CODE must have at least 16 characters"
    with pytest.raises(ValueError, match=words) as error, TestClient(app):
        pass
    assert "xxx" not in str(error.value)


def test_the_code_of_the_environment_is_used(monkeypatch):
    monkeypatch.setenv("DOCQA_ACCESS_CODE", "short")  # enough on a laptop
    with TestClient(app, client=(VISITOR, 40000)) as http:
        says(http.get("/openapi.json"), 401, FIRST)
        assert http.post("/access", json={"code": "short"}).status_code == 200
        assert http.get("/openapi.json").status_code == 200


def test_the_code_can_be_in_the_env_file(monkeypatch, nothing_of_this_computer):
    """Beside the API key. Ignoring it there would leave an app open that someone believes to be closed."""
    (nothing_of_this_computer / ".env").write_text("DOCQA_ACCESS_CODE=from-the-file\n")
    assert load_settings().access_code.get_secret_value() == "from-the-file"
    monkeypatch.setenv("DOCQA_ACCESS_CODE", "")
    assert load_settings().access_code is None  # the environment comes first


def test_the_code_cannot_be_in_the_public_settings_file(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text(f"access_code: {CODE}\n")
    with pytest.raises(ValueError, match="DOCQA_ACCESS_CODE") as error:
        load_settings(path)
    assert CODE not in str(error.value)
    assert "access_code" not in config.CONFIG_PATH.read_text()


def test_without_a_start_the_app_stays_closed(monkeypatch):
    """No code has been read yet, so nobody can say that none is needed."""
    monkeypatch.delattr(app.state, "access")
    assert TestClient(app, raise_server_exceptions=False).get("/openapi.json").status_code == 500
