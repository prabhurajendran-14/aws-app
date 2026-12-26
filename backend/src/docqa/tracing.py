"""Optional tracing to Langfuse, an open-source LLM observability platform.

The run log (run_logging.py) records one summary per document. Tracing adds the detail
underneath: one trace per run, a span for each workflow step and skill, and a
"generation" for each model call with its tokens, cost, latency and any error. Langfuse's
SDK is built on OpenTelemetry, so these are standard OTel spans.

Tracing is off unless LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY are set (in .env).
Without them every call below does nothing, so tests and CI never send anything.

Privacy: by default traces carry timings, counts, tokens and cost, never document text or
prompts. Set tracing.capture_content: true in config.yaml to include them, and only do
that for documents you are allowed to send to a third-party service.
"""
from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from dotenv import load_dotenv

from docqa import config


class _NoObservation:
    """Stands in for a span when tracing is off: accepts updates and ignores them."""

    def update(self, **kwargs: Any) -> None:
        pass


class Tracer:
    """The default tracer: does nothing. LangfuseTracer overrides every method."""

    enabled = False
    capture_content = False

    @contextmanager
    def span(self, name: str, *, metadata: dict | None = None, tags: list[str] | None = None,
             session_id: str | None = None) -> Iterator[Any]:
        yield _NoObservation()

    @contextmanager
    def generation(self, name: str, *, model: str, input: Any = None,
                   metadata: dict | None = None) -> Iterator[Any]:
        yield _NoObservation()

    def trace_id(self) -> str | None:
        return None

    def trace_url(self, trace_id: str | None) -> str | None:
        return None

    def flush(self) -> None:
        pass


class LangfuseTracer(Tracer):
    enabled = True

    def __init__(self, client: Any, capture_content: bool = False):
        self.client = client
        self.capture_content = capture_content

    @contextmanager
    def span(self, name, *, metadata=None, tags=None, session_id=None):
        from langfuse import propagate_attributes

        with self.client.start_as_current_observation(name=name, as_type="span",
                                                      metadata=metadata) as observation:
            if tags or session_id:
                # Tags and session apply to the whole trace: a session groups the runs of one
                # evaluation, so they can be compared side by side in Langfuse.
                with propagate_attributes(tags=tags, session_id=session_id):
                    yield observation
            else:
                yield observation

    @contextmanager
    def generation(self, name, *, model, input=None, metadata=None):
        with self.client.start_as_current_observation(
                name=name, as_type="generation", model=model, metadata=metadata,
                input=input if self.capture_content else None) as observation:
            yield observation

    def trace_id(self) -> str | None:
        return self.client.get_current_trace_id()

    def trace_url(self, trace_id: str | None) -> str | None:
        if not trace_id:
            return None
        try:
            return self.client.get_trace_url(trace_id=trace_id)
        except Exception:  # a missing URL must never break a check
            return None

    def flush(self) -> None:
        self.client.flush()


_current: Tracer = Tracer()


def current() -> Tracer:
    """The tracer in use. Code that traces calls this, so nothing needs a tracer passed in."""
    return _current


def set_tracer(tracer: Tracer) -> None:
    global _current
    _current = tracer


def only_our_spans(span: Any) -> bool:
    """Export only the spans this project creates.

    Libraries can emit OpenTelemetry spans of their own: the Anthropic SDK records every API
    call. Langfuse would collect those too, counting each call's tokens and cost twice and
    adding account IDs to the trace. Our model_call generations already carry the usage,
    plus the skill name, attempt number and any error.
    """
    from langfuse import is_langfuse_span

    return is_langfuse_span(span)


def make_tracer(settings: config.Settings) -> Tracer:
    """A Langfuse tracer if tracing is enabled and keys are set, otherwise the no-op tracer."""
    load_dotenv(config.REPO_ROOT / ".env")
    public = os.environ.get("LANGFUSE_PUBLIC_KEY", "").strip()
    secret = os.environ.get("LANGFUSE_SECRET_KEY", "").strip()
    if not (settings.tracing.enabled and public and secret):
        return Tracer()

    from langfuse import Langfuse

    base_url = os.environ.get("LANGFUSE_BASE_URL") or os.environ.get("LANGFUSE_HOST")
    client = Langfuse(public_key=public, secret_key=secret, base_url=base_url,
                      should_export_span=only_our_spans)
    return LangfuseTracer(client, capture_content=settings.tracing.capture_content)


def setup(settings: config.Settings) -> Tracer:
    """Create the tracer from settings and make it the current one."""
    tracer = make_tracer(settings)
    set_tracer(tracer)
    return tracer
