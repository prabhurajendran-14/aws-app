"""FastAPI also serves the built React page, without getting in the way of the API."""
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from docqa.api import app, get_client, get_settings
from docqa.api_frontend import frontend_folder, serve_frontend
from docqa.config import Settings, Storage

PAGE = "<!doctype html><title>AI Document QA</title>"


@pytest.fixture
def built(tmp_path):
    folder = tmp_path / "dist"
    (folder / "assets").mkdir(parents=True)
    (folder / "index.html").write_text(PAGE)
    (folder / "assets" / "index-1.js").write_text("console.log(1)")
    (tmp_path / "secret.txt").write_text("secret")
    return folder


@pytest.fixture
def http(tmp_path, monkeypatch):
    """The real API with this page, whether or not a page was built on this computer."""
    monkeypatch.setattr(app.router, "routes", [r for r in app.router.routes if getattr(r, "name", "") != "frontend"])
    settings = Settings(storage=Storage(log_dir=str(tmp_path / "logs"), db_path=str(tmp_path / "t.db")))
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_client] = lambda: None
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_page_and_its_files_are_served(http, built):
    serve_frontend(app, built)
    page, script = http.get("/"), http.get("/assets/index-1.js")
    assert (page.status_code, page.text, script.text) == (200, PAGE, "console.log(1)")
    assert page.headers["content-type"].startswith("text/html")


def test_api_answers_as_before(http, built):
    paths = ["/health", "/docs", "/openapi.json", "/runs/unknown", "/runs/unknown/review", "/runs/unknown/result"]
    before = [(answer.status_code, answer.text) for answer in map(http.get, paths)]
    serve_frontend(app, built)
    assert [(answer.status_code, answer.text) for answer in map(http.get, paths)] == before
    assert http.get("/runs/unknown/review").json()["detail"] == "Run not found."


def test_only_files_of_the_page_are_served(http, built):
    serve_frontend(app, built)
    for path in ("/nothing.js", "/../secret.txt", "/%2e%2e/secret.txt", "/assets/..%2f..%2fsecret.txt"):
        answer = http.get(path)
        assert answer.status_code == 404 and "secret" not in answer.text


def test_api_works_without_a_built_page(http, tmp_path):
    serve_frontend(app, tmp_path / "not-built")
    assert http.get("/").status_code == 404
    assert http.get("/health").status_code == 200


def test_folder_can_be_set(monkeypatch):
    monkeypatch.delenv("DOCQA_FRONTEND_DIR", raising=False)
    assert frontend_folder().parts[-2:] == ("frontend", "dist")
    monkeypatch.setenv("DOCQA_FRONTEND_DIR", "/srv/page")
    assert frontend_folder() == Path("/srv/page")


def test_page_is_the_last_route(built):
    """The page takes every address that is left, so a route after it would never be reached."""
    api = FastAPI()
    serve_frontend(api, built)
    assert api.router.routes[-1].name == "frontend"
