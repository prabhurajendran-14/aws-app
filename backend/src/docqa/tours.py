"""The guided tour for visitors without the access code: a pass for one sample document, and how often.

The pass is a cookie with the ID of the run, the time it ends and a signature of both. Its key is random and made
when the app starts, so a restart ends every tour. A key made from the access code would last longer, but then every
visitor could test guesses of the code against their pass. Why: docs/decisions/0013-tour-without-the-code.md
"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import time
from collections.abc import Callable

from docqa.config import Limits

LASTS = 2 * 60 * 60  # seconds
HOUR, MINUTE = 60 * 60, 60
PASS = re.compile(r"([0-9a-f-]{36})\.([0-9]{1,12})\.([0-9a-f]{64})")


class TourLimit(Exception):
    """Not now. The message is safe to show to the visitor."""


class Recent:
    """How often something happened for each name in the last seconds. Kept in memory, so a restart forgets it."""

    def __init__(self, most: int, seconds: int, now: Callable[[], float]) -> None:
        self.most, self.seconds, self.now = most, seconds, now
        self.times: dict[str, list[float]] = {}

    def add(self, name: str) -> bool:
        """False, with nothing added, when it has already happened so often."""
        since = self.now() - self.seconds
        # Whoever did nothing lately is forgotten. The one with the oldest last time comes first.
        while self.times and self.times[oldest := next(iter(self.times))][-1] <= since:
            del self.times[oldest]
        recent = [at for at in self.times.get(name, []) if at > since]
        if len(recent) >= self.most:
            return False
        self.times.pop(name, None)
        self.times[name] = [*recent, self.now()]  # now the last one
        return True


class Tours:
    """It has no lock: only pass_for may be called outside the event loop."""

    def __init__(self, limits: Limits, now: Callable[[], float] = time.time) -> None:
        self.now = now
        self.key = secrets.token_bytes(32)
        self.started = Recent(limits.max_tours_per_hour, HOUR, now)
        self.asked = Recent(limits.max_tour_requests_per_minute, MINUTE, now)

    def start(self, visitor: str) -> None:
        """Before each tour. Raises TourLimit."""
        if not self.started.add(visitor):
            raise TourLimit(f"{self.started.most} tours were started from your network in the last hour. "
                            "Try again later, or enter the access code.")

    def request(self, run_id: str) -> None:
        """Before each request of a tour. Raises TourLimit."""
        if not self.asked.add(run_id):
            raise TourLimit("That was a lot in one minute. Wait a minute, then try again. "
                            "Everything you decided before is saved.")

    def pass_for(self, run_id: str) -> str:
        words = f"{run_id}.{int(self.now()) + LASTS}"
        return f"{words}.{self._signature(words)}"

    def run_of(self, cookie: str) -> str | None:
        """The run that this pass opens now. None when it has ended, or is not one of ours."""
        parts = PASS.fullmatch(cookie)
        if parts is None:
            return None
        run_id, end, signature = parts.groups()
        if not hmac.compare_digest(signature, self._signature(f"{run_id}.{end}")) or self.now() >= int(end):
            return None
        return run_id

    def _signature(self, words: str) -> str:
        return hmac.new(self.key, words.encode(), hashlib.sha256).hexdigest()
