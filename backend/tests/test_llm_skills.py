"""LLM skill tests. Every test uses FakeBackend: no API key, no network, no cost."""
import pytest

from docqa.config import PROMPTS_DIR, LLMSettings, Settings, load_prompt, load_settings
from docqa.llm_client import (
    AnthropicBackend,
    FakeBackend,
    LLMClient,
    LLMResponse,
    TextBlock,
    ToolCall,
    TransientLLMError,
)
from docqa.models import Document, DocumentMeta, Paragraph
from docqa.pipeline import run_llm_skills
from docqa.skills.llm import LLM_SKILLS, defined_terms
from docqa.skills.llm.base import LLMSkillError, get_paragraphs, tool_definitions

SETTINGS = LLMSettings(input_price_per_mtok=1.0, output_price_per_mtok=5.0, max_tool_turns=3)


def reply(*calls, input_tokens=100, output_tokens=20):
    """Build a fake model response holding the given tool calls."""
    blocks = [ToolCall(id=f"call_{i}", name=name, input=args) for i, (name, args) in enumerate(calls)]
    return LLMResponse(blocks=blocks, stop_reason="tool_use",
                       input_tokens=input_tokens, output_tokens=output_tokens)


GOOD_FINDING = {
    "paragraph_index": 2,
    "quote": "supplier",
    "issue": "Defined term written in lower case.",
    "suggested_fix": "Use \"Supplier\".",
    "severity": "medium",
    "confidence": 0.8,
}


@pytest.fixture
def sample(new_doc, parse):
    new_doc.add_heading("Services Agreement", level=0)
    new_doc.add_paragraph('Made between Example Holdings Limited (the "Supplier") and a customer.')
    new_doc.add_paragraph("The supplier shall provide the services.")
    return parse(new_doc)


def test_tool_loop_reads_then_reports(sample):
    backend = FakeBackend([
        reply(("get_paragraphs", {"start": 0, "end": 10})),
        reply(("report_findings", {"findings": [GOOD_FINDING]})),
    ])
    client = LLMClient(backend=backend, settings=SETTINGS)

    findings = defined_terms.check(sample, client)

    assert len(findings) == 1
    assert findings[0].skill == "defined_terms"
    assert findings[0].quote == "supplier"
    # The second request carried the paragraph text back to the model as a tool result.
    tool_result = backend.requests[1]["messages"][-1]["content"][0]
    assert tool_result["type"] == "tool_result"
    assert "The supplier shall provide the services." in tool_result["content"]


def test_empty_report_means_no_findings(sample):
    client = LLMClient(backend=FakeBackend([reply(("report_findings", {"findings": []}))]),
                       settings=SETTINGS)
    assert defined_terms.check(sample, client) == []


def test_invalid_report_raises(sample):
    bad = dict(GOOD_FINDING, confidence=1.7)  # outside 0..1
    bad_reply = reply(("report_findings", {"findings": [bad]}))
    # One try plus SETTINGS.schema_retries (2) retries, all invalid.
    client = LLMClient(backend=FakeBackend([bad_reply] * 3), settings=SETTINGS)
    with pytest.raises(LLMSkillError, match="not in the right form, 3 times"):
        defined_terms.check(sample, client)


def test_text_reply_without_tool_raises(sample):
    response = LLMResponse(blocks=[TextBlock("Looks fine to me.")], stop_reason="end_turn",
                           input_tokens=10, output_tokens=5)
    client = LLMClient(backend=FakeBackend([response]), settings=SETTINGS)
    with pytest.raises(LLMSkillError, match="without calling a tool"):
        defined_terms.check(sample, client)


def test_too_many_turns_raises(sample):
    loop = [reply(("get_paragraphs", {"start": 0, "end": 1})) for _ in range(SETTINGS.max_tool_turns)]
    client = LLMClient(backend=FakeBackend(loop), settings=SETTINGS)
    with pytest.raises(LLMSkillError, match="no report"):
        defined_terms.check(sample, client)


def test_usage_and_cost_are_recorded(sample):
    backend = FakeBackend([
        reply(("get_paragraphs", {"start": 0, "end": 2}), input_tokens=1000, output_tokens=100),
        reply(("report_findings", {"findings": []}), input_tokens=2000, output_tokens=200),
    ])
    client = LLMClient(backend=backend, settings=SETTINGS)
    defined_terms.check(sample, client)
    assert [c.input_tokens for c in client.calls] == [1000, 2000]
    # (3000 input x $1 + 300 output x $5) per million tokens
    assert client.total_cost == pytest.approx(0.0045)


def test_get_paragraphs_clamps_and_delimits(sample):
    text = get_paragraphs(sample, start=1, end=99, max_paragraphs=60)
    assert text.startswith("<document_text>") and text.endswith("</document_text>")
    assert '<paragraph index="1"' in text and '<paragraph index="2"' in text
    assert "No paragraphs" in get_paragraphs(sample, start=50, end=60, max_paragraphs=60)


def test_report_tool_schema_requires_every_field():
    report = next(t for t in tool_definitions(60) if t["name"] == "report_findings")
    finding_schema = report["input_schema"]["$defs"]["LLMFinding"]
    assert set(finding_schema["required"]) == {
        "paragraph_index", "quote", "issue", "suggested_fix", "severity", "confidence"}


def test_every_configured_prompt_exists():
    settings = load_settings()
    assert set(settings.prompt_versions) == set(LLM_SKILLS)
    for skill, version in settings.prompt_versions.items():
        assert (PROMPTS_DIR / f"{skill}_{version}.md").exists()
        assert "<document_text>" in load_prompt(skill, version)  # injection warning is present


def test_anthropic_backend_converts_sdk_response(monkeypatch):
    """Check the real backend's conversion code with a stubbed SDK call (no network)."""
    from anthropic.types import Message, ToolUseBlock, Usage

    backend = AnthropicBackend(model="test-model", api_key="not-a-real-key", timeout=5)
    sdk_message = Message(
        id="msg_1", type="message", role="assistant", model="test-model",
        content=[ToolUseBlock(type="tool_use", id="tu_1", name="report_findings",
                              input={"findings": []})],
        stop_reason="tool_use", stop_sequence=None,
        usage=Usage(input_tokens=12, output_tokens=3),
    )
    sent = {}

    def fake_create(**kwargs):
        sent.update(kwargs)
        return sdk_message

    monkeypatch.setattr(backend.client.messages, "create", fake_create)
    response = backend.create(system="s", messages=[], tools=[], max_tokens=10)

    assert sent["tool_choice"] == {"type": "any"}
    assert response.tool_calls[0].name == "report_findings"
    assert (response.input_tokens, response.output_tokens) == (12, 3)


def test_every_prompt_version_is_complete():
    for version in ("v1", "v2", "v3"):
        for skill in LLM_SKILLS:
            text = load_prompt(skill, version)
            assert "<document_text>" in text and "report_findings" in text
    # v2 adds exactly the "report only real issues" rule to v1.
    v1, v2 = load_prompt("party_names", "v1"), load_prompt("party_names", "v2")
    assert "Report only real issues" in v2 and "Report only real issues" not in v1


def test_replay_reproduces_a_recorded_run():
    """ReplayClient serves the LLM findings recorded in run E, with no API calls."""
    from docqa.config import Settings
    from docqa.llm_client import ReplayClient
    from docqa.workflow import check_document

    settings = Settings()
    client = ReplayClient.from_file("data/replay/run_E.json", settings.llm)
    report = check_document("data/synthetic/dev/engagement_letter_16.docx", settings, client)
    assert {(f.skill, f.paragraph_index) for f in report.findings} >= {
        ("defined_terms", 7), ("cross_references", 4), ("party_names", 3)}
    assert [(f.skill, f.paragraph_index) for f in report.review_queue] == [("defined_terms", 3)]
    assert len(client.calls) == 3 and client.total_cost > 0


def test_replay_of_an_unknown_document_falls_back_to_rules(new_doc, parse, tmp_path):
    from docqa.config import Settings
    from docqa.llm_client import ReplayClient
    from docqa.workflow import check_document

    path = tmp_path / "mine.docx"
    new_doc.add_paragraph("Fee: [INSERT AMOUNT].")
    new_doc.save(path)
    report = check_document(str(path), Settings(), ReplayClient({}, Settings().llm))
    assert report.partial and "no recorded run" in report.failed_skills["defined_terms"]
    assert [f.skill for f in report.findings] == ["placeholders"]


# --- Limits on the AI checks: the length of the document, and the time ----------------------

EMPTY_REPORT = reply(("report_findings", {"findings": []}))


def document_of(count):
    paragraphs = [Paragraph(index=i, text=f"Made-up paragraph {i}.", style="Normal", heading_level=None, runs=[])
                  for i in range(count)]
    return Document(name="made-up.docx", paragraphs=paragraphs, tables=[],
                    meta=DocumentMeta(title=None, author=None, paragraph_count=count, table_count=0, word_count=0))


def reading_all(count):
    """The replies of an AI that reads the whole document in the largest blocks, then reports."""
    blocks = [reply(("get_paragraphs", {"start": start, "end": start + 59})) for start in range(0, count, 60)]
    return [*blocks, EMPTY_REPORT]


def test_the_longest_document_can_be_read_to_the_end():
    settings = load_settings()
    assert settings.llm.longest_document == 420
    backend = FakeBackend(reading_all(420) * 3)
    found, failed = run_llm_skills(document_of(420), LLMClient(backend=backend, settings=settings.llm), settings)
    assert (found, failed, backend.responses) == ([], {}, [])
    last_block = backend.requests[-1]["messages"][-1]["content"][0]["content"]
    assert "Made-up paragraph 419." in last_block


def test_a_document_that_is_too_long_never_reaches_the_ai():
    backend = FakeBackend(reading_all(421) * 3)
    found, failed = run_llm_skills(document_of(421), LLMClient(backend=backend, settings=LLMSettings()), Settings())
    assert found == [] and backend.requests == []  # so it costs nothing
    assert failed == dict.fromkeys(LLM_SKILLS, "too long: 421 paragraphs, limit 420")


class Clock:
    def __init__(self):
        self.seconds = 1000.0

    def __call__(self):
        return self.seconds


class SlowBackend(FakeBackend):
    """Each request takes this many seconds."""

    def __init__(self, responses, clock, seconds):
        super().__init__(responses)
        self.clock, self.seconds = clock, seconds

    def create(self, **request):
        self.clock.seconds += self.seconds
        return super().create(**request)


@pytest.mark.parametrize("seconds, not_run", [
    (299, {"party_names"}),  # the second check may still start, the third may not
    (300, {"cross_references", "party_names"}),
])
def test_a_slow_check_stops_and_keeps_what_it_has(seconds, not_run):
    clock = Clock()
    backend = SlowBackend([reply(("report_findings", {"findings": [GOOD_FINDING]}))] * 3, clock, seconds)
    client = LLMClient(backend=backend, settings=LLMSettings(), clock=clock)
    found, failed = run_llm_skills(document_of(3), client, Settings())
    assert found[0].skill == "defined_terms"
    assert set(failed) == not_run and all("out of time" in reason for reason in failed.values())
    assert len(backend.requests) == 3 - len(not_run)


def test_retries_stop_when_the_time_is_over():
    clock = Clock()
    backend = SlowBackend([TransientLLMError("busy")] * 4, clock, 300)
    client = LLMClient(backend=backend, settings=LLMSettings(), clock=clock, sleep=lambda s: None)
    _, failed = run_llm_skills(document_of(3), client, Settings())
    assert len(backend.requests) == 1 and all("out of time" in reason for reason in failed.values())


@pytest.mark.parametrize("first_answer", ["a request for text", "an error worth retrying"])
def test_no_request_after_the_document_is_deleted(first_answer):
    """The document is deleted while the AI answers for the first time."""
    wanted = [True]

    class Deletes(FakeBackend):
        def create(self, **request):
            wanted[0] = False
            return super().create(**request)
    answer = reply(("get_paragraphs", {"start": 0, "end": 1}))
    backend = Deletes([TransientLLMError("429") if first_answer.startswith("an error") else answer, answer, answer])
    client = LLMClient(backend=backend, settings=LLMSettings(), sleep=lambda s: None, wanted=lambda: wanted[0])
    findings, failed = run_llm_skills(document_of(3), client, Settings())
    assert (findings, set(failed), len(backend.requests)) == ([], set(LLM_SKILLS), 1)
