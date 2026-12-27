"""The shared access code: who gets in, for how long, and when a visitor has guessed too often.

Whoever types the right code gets a cookie. It holds the time it ends and a signature of that time, so nobody can
make it last longer. The key for the signature comes from the code. So a restart does not ask again, and a new code
signs everyone out. Why it works like this: docs/decisions/0010-access-code-and-cookie.md
"""
from __future__ import annotations

import hashlib
import hmac
import time
from collections.abc import Callable
from ipaddress import IPv6Address, IPv6Network, ip_address

from starlette.types import Scope

LASTS = 12 * 60 * 60  # seconds
MOST_TRIES, TRIES_COUNT_FOR = 10, 10 * 60  # seconds
VIEWER_ADDRESS = b"cloudfront-viewer-address"


class TooManyTries(Exception):
    """This visitor is stopped for now, also with the right code. Otherwise guessing could go on."""


class UnclearVisitor(Exception):
    """Nobody can say which visitor this is, so wrong tries could not be counted."""


class Access:
    """Everything is kept in memory, so each container counts for itself and forgets when it stops.
    It has no lock: call it only from the event loop."""

    def __init__(self, code: str | None, now: Callable[[], float] = time.time) -> None:
        self.code, self.now = code, now
        # For each visitor, the time of every wrong try, and the hash of the cookie if it was one.
        # The visitor with the oldest last try comes first.
        self.tries: dict[str, list[tuple[float, bytes | None]]] = {}
        self.accepted: dict[str, int] = {}  # cookies that this server has let in, and when they end
        if code is not None:  # slow on purpose, so that a signature is of little help for guessing the code
            self.key = hashlib.scrypt(code.encode(), salt=b"docqa access cookie", n=2**14, r=8, p=1, dklen=32)

    def enter(self, visitor: str, code: str) -> str | None:
        """The cookie for the right code, and None for a wrong one."""
        if self.code is None:
            return None
        self._stop_if_too_many(visitor)
        if not hmac.compare_digest(code.encode(), self.code.encode()):
            self._count(visitor, None)
            return None
        end = int(self.now()) + LASTS
        cookie = f"{end}.{self._signature(str(end))}"
        self._accept(cookie, end)
        return cookie

    def allows(self, visitor: str, cookie: str | None) -> bool:
        if self.code is None:
            return True
        if not cookie:
            return False  # nothing was tried
        if self.now() < self.accepted.get(cookie, 0):
            return True  # also when a colleague with the same address has been stopped
        self._stop_if_too_many(visitor)
        end, _, signature = cookie.partition(".")
        if not hmac.compare_digest(signature.encode(), self._signature(end).encode()):
            # It could be a guess, because the key comes from the code. A browser sends the same one again and again.
            mark = hashlib.sha256(cookie.encode()).digest()
            if all(mark != earlier for _, earlier in self.tries.get(visitor, [])):
                self._count(visitor, mark)
            return False
        if self.now() >= int(end):
            return False  # not a wrong try: the signature proves that this visitor had the right code
        self._accept(cookie, int(end))
        return True

    def _signature(self, end: str) -> str:
        return hmac.new(self.key, end.encode(), hashlib.sha256).hexdigest()

    def _accept(self, cookie: str, end: int) -> None:
        now = self.now()
        self.accepted = {kept: its_end for kept, its_end in self.accepted.items() if now < its_end} | {cookie: end}

    def _recent(self, visitor: str) -> list[tuple[float, bytes | None]]:
        since = self.now() - TRIES_COUNT_FOR
        return [(at, mark) for at, mark in self.tries.get(visitor, []) if at > since]

    def _stop_if_too_many(self, visitor: str) -> None:
        recent = self._recent(visitor)
        if visitor in self.tries:
            self.tries[visitor] = recent
        if len(recent) >= MOST_TRIES:
            raise TooManyTries

    def _count(self, visitor: str, mark: bytes | None) -> None:
        now = self.now()
        recent = self._recent(visitor)
        self.tries.pop(visitor, None)
        self.tries[visitor] = [*recent, (now, mark)]  # now the last one
        while True:  # forget visitors whose tries are all too old
            oldest = next(iter(self.tries))
            if self._recent(oldest):
                break
            del self.tries[oldest]


def visitor_of(scope: Scope, online: bool) -> str:
    """The address that wrong tries are counted for. Online CloudFront says it, and on a laptop the connection does.
    X-Forwarded-For is never read, because a visitor can write anything into it."""
    if online:
        values = [value for name, value in scope["headers"] if name == VIEWER_ADDRESS]
        if len(values) != 1:
            raise UnclearVisitor
        host, _, port = values[0].decode("latin-1").rpartition(":")
        if not (port.isascii() and port.isdigit()):
            raise UnclearVisitor
    else:
        host = scope["client"][0] if scope.get("client") else ""
    try:
        address = ip_address(host)
    except ValueError:
        raise UnclearVisitor from None  # the text of the error has the address
    if not isinstance(address, IPv6Address):
        return str(address)
    if address.ipv4_mapped:
        return str(address.ipv4_mapped)
    return str(IPv6Network((int(address), 64), strict=False))  # one visitor usually has all addresses in it
