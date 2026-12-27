"""The one sample document of the guided tour.

The rules, the guardrails and the review run for real. Only the AI's answers are saved ones, from
evaluation run E, so the sample needs no API key, costs nothing and gives the same result every
time. An uploaded document never comes through here.
"""
from __future__ import annotations

from docqa.config import REPO_ROOT, Settings
from docqa.llm_client import LLMResponse, ReplayClient
from docqa.models import CheckChoices
from docqa.run_logging import check_and_log

DOCUMENT = REPO_ROOT / "data" / "synthetic" / "dev" / "engagement_letter_16.docx"
SAVED_ANSWERS = REPO_ROOT / "data" / "replay" / "run_E.json"
CHOICES = CheckChoices(document_type="us", font="arial_10")


class FreeReplay(ReplayClient):
    """Logs no calls, tokens or cost, because nothing is sent to the AI."""

    def record(self, skill: str, response: LLMResponse, latency: float) -> None:
        pass


def check_sample(settings: Settings) -> tuple[str, bytes]:
    """Check the sample as a new document. Gives its run ID and the file, to be kept as the original."""
    data = DOCUMENT.read_bytes()  # first, so that nothing is saved when a file is missing
    client = FreeReplay.from_file(SAVED_ANSWERS, settings.llm)
    _, log = check_and_log(DOCUMENT, settings, client, choices=CHOICES)
    return log.run_id, data
