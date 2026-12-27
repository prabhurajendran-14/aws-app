"""Talk to the LLM and record tokens, cost and latency for every call.

The client depends on a small "backend" interface rather than on the Anthropic
SDK directly. The real backend calls the API; tests use FakeBackend, which
replays scripted responses, so tests are free, fast and never touch the network.
"""
from __future__ import annotations

import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from docqa import tracing
from docqa.config import LLMSettings, get_api_key


class TransientLLMError(Exception):
    """A failure worth retrying: timeout, lost connection, rate limit or server error."""


class LLMUnavailableError(Exception):
    """The API kept failing after every retry."""


class CallBudgetExceeded(Exception):
    """The per-document cap on model calls was reached (the cost cap)."""


class CheckTimeExceeded(CallBudgetExceeded):
    """The AI checks of one document have used up their time."""


class CheckNotWanted(CallBudgetExceeded):
    """Nobody waits for this check any more, for example because the document is deleted."""


@dataclass
class ToolCall:
    id: str
    name: str
    input: dict[str, Any]


@dataclass
class TextBlock:
    text: str


@dataclass
class LLMResponse:
    """The parts of a model reply the checker needs, independent of any SDK."""

    blocks: list[ToolCall | TextBlock]
    stop_reason: str
    input_tokens: int
    output_tokens: int

    @property
    def tool_calls(self) -> list[ToolCall]:
        return [block for block in self.blocks if isinstance(block, ToolCall)]


@dataclass
class CallRecord:
    skill: str
    input_tokens: int
    output_tokens: int
    latency_seconds: float
    cost_usd: float


@dataclass
class ErrorRecord:
    skill: str
    kind: str  # exception class name
    message: str
    attempt: int


class Backend(Protocol):
    def create(self, *, system: str, messages: list[dict], tools: list[dict],
               max_tokens: int) -> LLMResponse: ...


class AnthropicBackend:
    def __init__(self, model: str, api_key: str, timeout: float):
        import anthropic  # imported here so tests never need a key or network

        # max_retries=0: retries are our own job (Phase 4), so we can log them.
        self.client = anthropic.Anthropic(api_key=api_key, timeout=timeout, max_retries=0)
        self.model = model

    def create(self, *, system, messages, tools, max_tokens) -> LLMResponse:
        import anthropic

        try:
            message = self.client.messages.create(
                model=self.model,
                system=system,
                messages=messages,
                tools=tools,
                tool_choice={"type": "any"},  # the model must call a tool, never reply in free text
                max_tokens=max_tokens,
            )
        except anthropic.APIConnectionError as error:  # includes timeouts
            raise TransientLLMError(str(error)) from error
        except anthropic.APIStatusError as error:
            if error.status_code == 429 or error.status_code >= 500:  # rate limit, overloaded, server
                raise TransientLLMError(f"HTTP {error.status_code}: {error}") from error
            raise  # 400, 401 and so on are our mistake: retrying will not help
        blocks: list[ToolCall | TextBlock] = []
        for block in message.content:
            if block.type == "tool_use":
                blocks.append(ToolCall(id=block.id, name=block.name, input=dict(block.input)))
            elif block.type == "text":
                blocks.append(TextBlock(text=block.text))
        return LLMResponse(
            blocks=blocks,
            stop_reason=message.stop_reason or "",
            input_tokens=message.usage.input_tokens,
            output_tokens=message.usage.output_tokens,
        )


class FakeBackend:
    """Replays scripted responses in order and keeps every request for inspection.

    A scripted item that is an exception is raised instead of returned, to simulate failures.
    """

    def __init__(self, responses: list[LLMResponse]):
        self.responses = list(responses)
        self.requests: list[dict] = []

    def create(self, *, system, messages, tools, max_tokens) -> LLMResponse:
        self.requests.append({"system": system, "messages": [dict(m) for m in messages],
                              "tools": tools, "max_tokens": max_tokens})
        if not self.responses:
            raise RuntimeError("FakeBackend ran out of scripted responses")
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


@dataclass
class LLMClient:
    backend: Backend
    settings: LLMSettings
    calls: list[CallRecord] = field(default_factory=list)
    errors: list[ErrorRecord] = field(default_factory=list)
    attempts: int = 0  # every request sent, including failed ones; the cost cap counts these
    sleep: Callable[[float], None] = time.sleep  # tests pass a fake so they never wait
    clock: Callable[[], float] = time.monotonic
    started: float | None = None  # when the first request was sent
    wanted: Callable[[], bool] = lambda: True  # asked before each request, because each one sends document text

    @classmethod
    def from_settings(cls, settings: LLMSettings) -> LLMClient:
        backend = AnthropicBackend(settings.model, get_api_key(), settings.timeout_seconds)
        return cls(backend=backend, settings=settings)

    def cost(self, input_tokens: int, output_tokens: int) -> float:
        return (input_tokens * self.settings.input_price_per_mtok
                + output_tokens * self.settings.output_price_per_mtok) / 1_000_000

    def call(self, skill: str, *, system: str, messages: list[dict], tools: list[dict]) -> LLMResponse:
        retries = self.settings.api_retries
        if self.started is None:
            self.started = self.clock()
        for attempt in range(retries + 1):
            if self.clock() - self.started >= self.settings.max_seconds_per_document:
                raise CheckTimeExceeded(
                    f"out of time: the AI checks may take {self.settings.max_seconds_per_document:g} seconds")
            if self.attempts >= self.settings.max_calls_per_document:
                raise CallBudgetExceeded(
                    f"reached the cap of {self.settings.max_calls_per_document} calls for this document")
            if not self.wanted():
                raise CheckNotWanted("stopped: the document is deleted, or is being checked again")
            self.attempts += 1
            start = time.perf_counter()
            tracer = tracing.current()
            with tracer.generation(f"{skill}.model_call", model=self.settings.model,
                                   input={"system": system, "messages": messages},
                                   metadata={"attempt": attempt + 1}) as generation:
                try:
                    response = self.backend.create(system=system, messages=messages, tools=tools,
                                                   max_tokens=self.settings.max_tokens)
                except TransientLLMError as error:
                    generation.update(level="ERROR", status_message=f"{type(error).__name__}: {error}")
                    self.errors.append(ErrorRecord(skill, type(error).__name__, str(error), attempt + 1))
                    if attempt == retries:
                        raise LLMUnavailableError(
                            f"{skill}: API still failing after {retries} retries") from error
                    self.sleep(self.settings.backoff_seconds * 2 ** attempt)  # 1, 2, 4 ... seconds
                    continue
                self.record(skill, response, time.perf_counter() - start)
                call = self.calls[-1]
                generation.update(
                    output=([{"tool": c.name, "input": c.input} for c in response.tool_calls]
                            if tracer.capture_content else {"tools": [c.name for c in response.tool_calls]}),
                    usage_details={"input": call.input_tokens, "output": call.output_tokens},
                    cost_details={"total": call.cost_usd},
                )
                return response
        raise AssertionError("unreachable")

    def record(self, skill: str, response: LLMResponse, latency: float) -> None:
        self.calls.append(CallRecord(
            skill=skill,
            input_tokens=response.input_tokens,
            output_tokens=response.output_tokens,
            latency_seconds=latency,
            cost_usd=self.cost(response.input_tokens, response.output_tokens),
        ))

    @property
    def total_cost(self) -> float:
        return sum(call.cost_usd for call in self.calls)


class ReplayClient(LLMClient):
    """Returns the LLM findings recorded in earlier real runs instead of calling the API.

    Used by the tour's sample and by scripts/build_showcase.py: real model output, no cost and
    no key. Rules, guardrails and routing still run for real; only the model's answers are saved.
    """

    def __init__(self, recordings: dict, settings: LLMSettings):
        super().__init__(backend=FakeBackend([]), settings=settings)
        self.recordings = recordings

    @classmethod
    def from_file(cls, path: str | Path, settings: LLMSettings) -> ReplayClient:
        with open(path, encoding="utf-8") as f:
            return cls(json.load(f)["documents"], settings)

    def call(self, skill: str, *, system: str, messages: list[dict], tools: list[dict]) -> LLMResponse:
        match = re.search(r"Document: (.+)", str(messages[0]["content"]))
        document = match.group(1).strip() if match else ""
        recorded = self.recordings.get(document)
        if recorded is None:
            raise LLMUnavailableError("replay mode has no recorded run for this document")
        findings = recorded["skills"].get(skill, [])
        # Spread the run's recorded cost over its three skills, as tokens at the configured prices.
        cost = recorded["cost_usd"] / 3
        input_tokens = 4700
        output_tokens = max(50, round((cost * 1_000_000 - input_tokens * self.settings.input_price_per_mtok)
                                      / self.settings.output_price_per_mtok))
        response = LLMResponse(
            blocks=[ToolCall(id=f"replay-{skill}", name="report_findings", input={"findings": findings})],
            stop_reason="tool_use", input_tokens=input_tokens, output_tokens=output_tokens)
        self.attempts += 1
        self.record(skill, response, 0.0)
        return response

