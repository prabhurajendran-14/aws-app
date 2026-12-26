"""Evaluation harness tests. The LLM is faked; nothing calls the API."""
import json
import sys

import pytest
import run_eval

from docqa.config import Settings, load_settings
from docqa.llm_client import FakeBackend, LLMClient, LLMResponse, ToolCall
from docqa.models import HouseStyle


def test_score_counts_per_skill_and_overall():
    gold = {("placeholders", "d1:3"), ("placeholders", "d2:5"), ("party_names", "d1:7")}
    predicted = {("placeholders", "d1:3"), ("placeholders", "d1:9"), ("party_names", "d1:7")}
    result = run_eval.score(gold, predicted, ["placeholders", "party_names"])
    p = result["per_skill"]["placeholders"]
    assert (p["tp"], p["fp"], p["fn"]) == (1, 1, 1)
    assert (p["precision"], p["recall"], p["f1"]) == (0.5, 0.5, 0.5)
    assert result["overall"]["tp"] == 2 and result["overall"]["recall"] == 0.667


def test_f1_edge_cases():
    assert run_eval.f1(None, 0.5) is None   # no predictions at all: precision undefined
    assert run_eval.f1(0.0, 0.0) == 0.0
    assert run_eval.f1(1.0, 0.5) == 0.667


class AlwaysEmpty(FakeBackend):
    """A fake model that always reports no issues, however often it is called."""

    def __init__(self):
        super().__init__([])

    def create(self, **kwargs):
        call = ToolCall(id="c", name="report_findings", input={"findings": []})
        return LLMResponse(blocks=[call], stop_reason="tool_use", input_tokens=100, output_tokens=10)


def test_rules_only_run_on_dev():
    results = run_eval.evaluate("dev", Settings(), lambda: None, run="A")
    labels = json.loads((run_eval.DATA_DIR / "dev" / "labels.json").read_text(encoding="utf-8"))
    rule_labels = sum(1 for info in labels.values() for f in info["findings"]
                      if f["skill"] in run_eval.RULE_SKILLS)
    assert results["documents_checked"] == 30
    assert results["surfaced"]["overall"]["tp"] == rule_labels
    assert results["skills_run"] == list(run_eval.RULE_SKILLS)
    assert "not run" in run_eval.to_markdown(results)


def test_evaluation_still_uses_calibri_and_gives_the_saved_results():
    settings = load_settings()
    assert settings.house_style == HouseStyle(body_font="Calibri", body_size=11)
    saved = json.loads((run_eval.RESULTS_DIR / "run_A_dev.json").read_text(encoding="utf-8"))
    now = run_eval.evaluate("dev", settings, lambda: None, run="A")
    assert now["surfaced"] == saved["surfaced"]
    assert [d["findings"] for d in now["documents"]] == [d["findings"] for d in saved["documents"]]


def test_run_with_fake_llm_counts_tokens_and_cost():
    settings = Settings()

    def make_client():
        return LLMClient(backend=AlwaysEmpty(), settings=settings.llm)

    results = run_eval.evaluate("dev", settings, make_client, run="fake")
    assert results["skills_run"] == run_eval.ALL_SKILLS
    assert results["failed_skill_runs"] == 0
    assert results["tokens"]["input"] == 30 * 3 * 100  # 30 docs x 3 skills x 1 call
    assert results["total_cost_usd"] > 0
    assert results["surfaced"]["per_skill"]["party_names"]["recall"] == 0.0


def test_test_split_needs_confirmation(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["run_eval.py", "--run", "A", "--split", "test", "--rules-only"])
    with pytest.raises(SystemExit, match="held out"):
        run_eval.main()
