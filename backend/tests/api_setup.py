"""The API with a fake LLM and temporary storage, for tests that send real HTTP requests.

TestClient waits for the check that /check starts, so a document is ready as soon as it is uploaded."""
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from pydantic import SecretStr
from review_setup import Checked
from word_xml import docx_with

from docqa.api import app, get_review_service
from docqa.config import LLMSettings, Settings
from docqa.review.service import ReviewService
from docqa.review.stores import open_originals, open_runs

CHOICES = {"document_type": "european", "font": "calibri_11"}
LLM = LLMSettings(api_retries=0, backoff_seconds=0, schema_retries=0)
SECRET = "Confidential Zebra"  # stands for document text that must not leak
UNKNOWN = "/runs/11111111-1111-4111-8111-111111111111"


def addresses(routes=None):
    """Every method and path of the app, also of the routers in it, which FastAPI keeps in objects of their own."""
    found = set()
    for route in app.routes if routes is None else routes:
        if hasattr(route, "original_router"):
            found |= addresses(route.original_router.routes)
        elif getattr(route, "methods", None):
            found |= {(method, route.path) for method in route.methods if method != "HEAD"}
        else:
            assert route.name == "frontend", f"Nobody knows which addresses are in {route}."
    return found


class Api:
    def __init__(self, folder, storage):
        self.folder = folder
        self.storage = storage
        # The app asks for the code only once a test starts it. With aws it does not start without one.
        self.settings = Settings(llm=LLM, storage=storage, access_code=SecretStr("made-up-code-0001"))
        self.replies = []
        self.http = TestClient(app, raise_server_exceptions=False)

    def upload(self, data, name="made-up.docx", ai=(), **choices):
        """ai: {skill: [(paragraph, quote)]}, in any order."""
        found = dict(ai)
        self.replies[:] = [Checked.reply(found.get(skill, []))
                           for skill in ("defined_terms", "cross_references", "party_names")]
        return self.http.post("/check", data=CHOICES | choices, files={"file": (name, data)})

    def start(self, *paragraphs, **options):
        self.run = f"/runs/{self.upload(docx_with(*paragraphs), **options).json()['run_id']}"
        return self.review()

    def review(self):
        return self.http.get(f"{self.run}/review").json()

    def ids(self, action):
        return [f["id"] for f in self.review()["findings"] if action in f["actions"]]

    def decide(self, action, *ids, **more):
        return self.http.post(f"{self.run}/decisions", json={
            "action": action, "finding_ids": ids, "reviewer": "Sam Example", **more})


def use_clock(api, now):
    """The app asks this function for the time from now on."""
    def service():
        with open_runs(api.settings) as runs:
            yield ReviewService(runs, open_originals(api.settings), now=now)
    app.dependency_overrides[get_review_service] = service


def later(api, **time):
    """The app's clock is this much ahead from now on."""
    use_clock(api, lambda: datetime.now(UTC) + timedelta(**time))


def run_log(api, capsys):
    """The run log: a file on a laptop, and the standard output with aws."""
    if api.storage.kind == "aws":
        return capsys.readouterr().out
    return api.storage.log_path().read_text(encoding="utf-8")


def says(response, status, words):
    """The error has this status, says this, and gives away no document text or path."""
    assert response.status_code == status, response.text
    detail = response.json()["detail"]
    assert isinstance(detail, str) and words in detail
    for private in (SECRET, "Zebra", "/tmp", "/home", "Traceback"):
        assert private not in response.text
