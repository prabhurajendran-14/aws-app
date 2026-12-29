"""Online, only a few checks run at once and so many a day, for everyone together. A laptop has no limits.

A few at once, because the container is small. They are counted in memory, so each container counts its own. A
release has two containers for a short time. So many a day, because the AI costs money. They are counted in the
table, so a restart changes nothing. The numbers are in config.yaml.
"""
from __future__ import annotations

import math
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from threading import Lock

from docqa.config import Settings
from docqa.review.stores import RunStore

BUSY = "Too many documents are being checked. Try again in a minute."
USED_UP = "All {} checks for today have been used. Try again after midnight (UTC)."
NO_TOURS = "All {} tours for today have been used. Try again after midnight (UTC), or enter the access code."


class LimitReached(Exception):
    """This check may not begin now. The message is safe to show to the user."""


class Places:
    """How many checks are running in this app. Requests are answered in several threads, hence the lock."""

    def __init__(self) -> None:
        self.lock = Lock()
        self.taken = 0

    def take(self, most: float) -> bool:
        with self.lock:
            if self.taken >= most:
                return False
            self.taken += 1
            return True

    def give_back(self) -> None:
        with self.lock:
            self.taken -= 1


@contextmanager
def room_for_check(places: Places, runs: RunStore, settings: Settings, now: datetime) -> Iterator[None]:
    """For the steps that begin a check. Raises LimitReached before the first of them.

    When a step fails, the place is given back here. After that the check has the place, and whoever runs it must
    give it back. The number of the day never goes down, so an error can use up a check, but never add one.
    """
    online = settings.storage.kind == "aws"
    if not places.take(settings.limits.max_checks_at_once if online else math.inf):
        raise LimitReached(BUSY)
    try:
        if not runs.count_check(now, settings.limits.max_checks_per_day):
            raise LimitReached(USED_UP.format(settings.limits.max_checks_per_day))
        yield
    except BaseException:
        places.give_back()
        raise


def count_tour(runs: RunStore, settings: Settings, now: datetime) -> None:
    """Before a visitor without the access code gets a tour. Raises LimitReached."""
    if not runs.count_tour(now, settings.limits.max_tours_per_day):
        raise LimitReached(NO_TOURS.format(settings.limits.max_tours_per_day))
