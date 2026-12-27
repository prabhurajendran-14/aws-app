"""The API with a fake LLM and temporary storage, for tests that send real HTTP requests.

TestClient waits for the check that /check starts, so a document is ready as soon as it is uploaded."""
from fastapi.testclient import TestClient
from review_setup import Checked
from word_xml import docx_with

from docqa.api import app
from docqa.config import LLMSettings, Settings

CHOICES = {"document_type": "european", "font": "calibri_11"}
LLM = LLMSettings(api_retries=0, backoff_seconds=0, schema_retries=0)
SECRET = "Confidential Zebra"  # stands for document text that must not leak
UNKNOWN = "/runs/11111111-1111-4111-8111-111111111111"


class Api:
    def __init__(self, folder, storage):
        self.folder = folder
        self.storage = storage
        self.settings = Settings(llm=LLM, storage=storage)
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


def says(response, status, words):
    """The error has this status, says this, and gives away no document text or path."""
    assert response.status_code == status, response.text
    detail = response.json()["detail"]
    assert isinstance(detail, str) and words in detail
    for private in (SECRET, "Zebra", "/tmp", "/home", "Traceback"):
        assert private not in response.text
