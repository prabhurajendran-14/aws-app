"""Tracing tests with the real Langfuse SDK, offline: spans go to an in-memory
OpenTelemetry exporter instead of the Langfuse cloud. The LLM is faked."""
import json
import uuid

import pytest
from langfuse import Langfuse
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from docqa import config, tracing
from docqa.config import LLMSettings, Settings, Storage, Tracing
from docqa.llm_client import FakeBackend, LLMClient, LLMResponse, ToolCall, TransientLLMError
from docqa.run_logging import check_and_log

DOC = "data/synthetic/dev/engagement_letter_19.docx"  # its outline includes "Ending the Engagement"
LLM = LLMSettings(api_retries=1, backoff_seconds=0)


def report(*findings):
    call = ToolCall(id="c", name="report_findings", input={"findings": list(findings)})
    return LLMResponse(blocks=[call], stop_reason="tool_use", input_tokens=1000, output_tokens=50)


def finding(index, quote, confidence):
    return {"paragraph_index": index, "quote": quote, "issue": "x", "suggested_fix": "y",
            "severity": "medium", "confidence": confidence}


def make_tracer(capture_content=False):
    exporter = InMemorySpanExporter()
    client = Langfuse(public_key=f"pk-lf-test-{uuid.uuid4()}", secret_key="sk-lf-test",
                      base_url="http://localhost:9", span_exporter=exporter)
    return tracing.LangfuseTracer(client, capture_content=capture_content), exporter


def run_traced(tmp_path, capture_content=False):
    tracer, exporter = make_tracer(capture_content)
    tracing.set_tracer(tracer)
    try:
        settings = Settings(llm=LLM, storage=Storage(db_path=str(tmp_path / "t.db"),
                                                     log_dir=str(tmp_path / "logs")))
        client = LLMClient(backend=FakeBackend([
            report(finding(13, "section 3", 0.9)),   # defined_terms
            TransientLLMError("429"), report(),      # cross_references: one retry
            report(),                                # party_names
        ]), settings=LLM, sleep=lambda s: None)
        _, log = check_and_log(DOC, settings, client)
        tracer.flush()
    finally:
        tracing.set_tracer(tracing.Tracer())
    return log, {span.name: span for span in exporter.get_finished_spans()}, exporter


def attrs(span) -> dict:
    return dict(span.attributes or {})


def test_a_run_is_one_trace_with_nested_steps(tmp_path):
    log, spans, exporter = run_traced(tmp_path)
    names = [s.name for s in exporter.get_finished_spans()]
    for step in ("parse", "rules", "llm_skills", "guardrails", "route", "report"):
        assert f"step.{step}" in spans
    assert names.count("cross_references.model_call") == 2  # the failed attempt and the retry

    # Everything belongs to one trace, and that trace is recorded in the run log.
    trace_ids = {format(s.context.trace_id, "032x") for s in exporter.get_finished_spans()}
    assert trace_ids == {log.trace_id}

    def parent(name):
        return spans[name].parent.span_id

    root = spans["check_document"].context.span_id
    assert parent("step.llm_skills") == root  # parallel LangGraph steps stay inside the run
    assert parent("step.rules") == root
    assert parent("skill.defined_terms") == spans["step.llm_skills"].context.span_id
    assert parent("defined_terms.model_call") == spans["skill.defined_terms"].context.span_id


def test_model_calls_carry_tokens_cost_and_errors(tmp_path):
    _, spans, exporter = run_traced(tmp_path)
    call = attrs(spans["defined_terms.model_call"])
    assert call["langfuse.observation.type"] == "generation"
    assert call["langfuse.observation.model.name"] == LLM.model
    assert json.loads(call["langfuse.observation.usage_details"]) == {"input": 1000, "output": 50}
    assert json.loads(call["langfuse.observation.cost_details"])["total"] > 0

    attempts = [attrs(s) for s in exporter.get_finished_spans()
                if s.name == "cross_references.model_call"]
    assert attempts[0]["langfuse.observation.level"] == "ERROR"
    assert "429" in attempts[0]["langfuse.observation.status_message"]

    summary = json.loads(attrs(spans["check_document"])["langfuse.observation.output"])
    assert summary["reported"] >= 3 and summary["status"] == "final"


def test_no_document_text_leaves_by_default(tmp_path):
    _, _, exporter = run_traced(tmp_path, capture_content=False)
    for span in exporter.get_finished_spans():
        for value in attrs(span).values():
            assert "Ending the Engagement" not in str(value), span.name


def test_the_trace_has_no_file_name(tmp_path):
    """It could not be deleted there. The run ID says which document it was."""
    log, _, exporter = run_traced(tmp_path)
    everything = str([(span.name, attrs(span)) for span in exporter.get_finished_spans()])
    assert "engagement_letter_19" not in everything and log.run_id in everything


def test_the_trace_has_nothing_of_a_refused_file_name(tmp_path):
    """The ending is part of the name, and the message for the user repeats it."""
    tracer, exporter = make_tracer()
    tracing.set_tracer(tracer)
    path = tmp_path / "Plan.Confidential Zebra"
    path.write_text("hello")
    settings = Settings(storage=Storage(db_path=str(tmp_path / "t.db"), log_dir=str(tmp_path / "logs")))
    report, log = check_and_log(path, settings, None)
    tracer.flush()
    assert "Zebra" in report.error and log.error == "Only .docx files are accepted."
    everything = str([(span.name, attrs(span)) for span in exporter.get_finished_spans()])
    assert "Only .docx" in everything and "Zebra" not in everything


def test_content_is_sent_only_when_enabled(tmp_path):
    _, spans, _ = run_traced(tmp_path, capture_content=True)
    sent = attrs(spans["defined_terms.model_call"])["langfuse.observation.input"]
    assert "Ending the Engagement" in sent  # the document outline went into the prompt


def test_tracing_is_off_without_keys(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "REPO_ROOT", tmp_path)  # no .env here
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("LANGFUSE_SECRET_KEY", raising=False)
    assert tracing.make_tracer(Settings()).enabled is False

    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", f"pk-lf-test-{uuid.uuid4()}")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-test")
    monkeypatch.setenv("LANGFUSE_BASE_URL", "http://localhost:9")
    assert tracing.make_tracer(Settings(tracing=Tracing(enabled=False))).enabled is False
    tracer = tracing.make_tracer(Settings())
    assert isinstance(tracer, tracing.LangfuseTracer) and tracer.capture_content is False


@pytest.fixture(autouse=True)
def no_tracer_leaks():
    yield
    tracing.set_tracer(tracing.Tracer())


def test_only_our_own_spans_are_exported():
    """The Anthropic SDK emits its own spans; exporting them would double-count cost."""
    from opentelemetry.sdk.trace import ReadableSpan
    from opentelemetry.sdk.util.instrumentation import InstrumentationScope

    def span(scope):
        return ReadableSpan(name="x", instrumentation_scope=InstrumentationScope(scope))

    assert tracing.only_our_spans(span("langfuse-sdk")) is True
    assert tracing.only_our_spans(span("com.anthropic.sdk.python")) is False


def test_the_filter_is_installed(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "REPO_ROOT", tmp_path)
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", f"pk-lf-test-{uuid.uuid4()}")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-test")
    monkeypatch.setenv("LANGFUSE_BASE_URL", "http://localhost:9")
    created = {}

    class Recorder:
        def __init__(self, **kwargs):
            created.update(kwargs)

    import langfuse
    monkeypatch.setattr(langfuse, "Langfuse", Recorder)
    tracing.make_tracer(Settings())
    assert created["should_export_span"] is tracing.only_our_spans
