"""A checked document, ready for review: the real check with a fake LLM, a temporary database
and a temporary uploads folder."""
from datetime import UTC, datetime
from pathlib import Path

from docqa import storage
from docqa.config import LLMSettings, Settings, Storage
from docqa.llm_client import FakeBackend, LLMClient, LLMResponse, ToolCall
from docqa.models import CheckChoices
from docqa.review.models import DecisionRequest
from docqa.review.report import checked_run
from docqa.review.service import ReviewService
from docqa.review.stores import FolderOriginalStore, SqliteRunStore
from docqa.run_logging import check_and_log
from docqa.skills.llm import LLM_SKILLS

NOW = datetime(2026, 12, 26, 10, 0, tzinfo=UTC)


class Checked:
    """ai: {skill: [(paragraph, quote) or (paragraph, quote, confidence)]}, or None without an LLM."""

    def __init__(self, folder: Path, data: bytes, document_type="european", font="calibri_11", ai=()):
        self.path = folder / "made-up.docx"
        self.path.write_bytes(data)
        self.data = data
        llm = LLMSettings(api_retries=0, backoff_seconds=0)
        settings = Settings(llm=llm, storage=Storage(log_dir=str(folder / "logs"), db_path=str(folder / "t.db")))
        client = None
        if ai is not None:
            replies = [self.reply(dict(ai).get(skill, [])) for skill in LLM_SKILLS]
            client = LLMClient(backend=FakeBackend(replies), settings=llm, sleep=lambda s: None)
        _, log = check_and_log(self.path, settings, client,
                               choices=CheckChoices(document_type=document_type, font=font))
        self.run_id = log.run_id
        self.conn = storage.connect(settings.storage.database())
        self.runs = SqliteRunStore(self.conn)
        self.originals = FolderOriginalStore(settings.storage.uploads())
        self.originals.save(self.run_id, data)
        self.service = ReviewService(self.runs, self.originals, now=lambda: NOW)

    @staticmethod
    def reply(findings):
        found = [{"paragraph_index": index, "quote": quote, "issue": "x", "suggested_fix": "y",
                  "severity": "medium", "confidence": rest[0] if rest else 0.9}
                 for index, quote, *rest in findings]
        call = ToolCall(id="c", name="report_findings", input={"findings": found})
        return LLMResponse(blocks=[call], stop_reason="tool_use", input_tokens=1, output_tokens=1)

    def checked_run(self):
        return checked_run(self.runs.record(self.run_id))

    def review(self):
        return self.service.review(self.run_id)

    def finding(self, id):
        return next(f for f in self.review().findings if f.id == id)

    def ids(self, skill=None, action=None):
        return [f.id for f in self.review().findings
                if skill in (None, f.skill) and (action is None or action in f.actions)]

    def decide(self, action, *ids, text=None):
        return self.service.decide(self.run_id, DecisionRequest(
            action=action, finding_ids=ids, reviewer="Sam Example", text=text))
