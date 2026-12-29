"""Ask for the access code before anything else in the API. Without it, only the guided tour is open.

A new address is closed unless it is added to OPEN or IN_TOUR here. The functions are async, so they all run in the
event loop, one after another, which Access and Tours need.
"""
from __future__ import annotations

import logging
import re
import time
from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, StringConstraints
from starlette.requests import HTTPConnection
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from docqa.access import LASTS, Access, TooManyTries, UnclearVisitor, visitor_of
from docqa.api_errors import ErrorMessage, answer
from docqa.config import Settings
from docqa.tours import TourLimit, Tours

logger = logging.getLogger(__name__)

COOKIE = "docqa_access"
SHORTEST_ONLINE = 16
# /help says what the app checks and what it does not, and nothing about any document.
OPEN = {"/health", "/access", "/help", "/", "/index.html", "/favicon.svg"}
OPEN_FOLDER = "/assets/"  # the scripts, styles and fonts of the page

TOUR_COOKIE = "docqa_tour"
# Longer than the pass itself, so that the server can still say that a tour has ended.
TOUR_COOKIE_LASTS = 24 * 60 * 60
START_TOUR = ("POST", "/sample")
# What a tour pass opens of its own run: the method, and what follows /runs/{run_id}.
IN_TOUR = {
    ("GET", ""), ("DELETE", ""), ("GET", "/status"), ("GET", "/review"), ("POST", "/preview"), ("POST", "/decisions"),
    ("GET", "/history"), ("GET", "/result"), ("GET", "/original"), ("GET", "/corrected"),
}
RUN_ADDRESS = re.compile(r"/runs/([^/]+)(/[^/]+)?")
MOST_SENT = 20_000  # bytes, by a visitor without the code, and to /access

router = APIRouter()


class AccessCode(BaseModel):
    code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class AccessNeeded(BaseModel):
    needed: bool


class TourOver(ErrorMessage):
    """The visitor has a tour pass, but it does not open this document, or no longer."""

    tour_over: bool = True


def use_access_code(app: FastAPI, settings: Settings, now: Callable[[], float] = time.time) -> None:
    """At the start of the app. Until then every closed address gives an error."""
    code = settings.access_code.get_secret_value().strip() if settings.access_code else ""
    online = settings.storage.kind == "aws"
    if online and len(code) < SHORTEST_ONLINE:
        raise ValueError(f"DOCQA_STORAGE is aws, so DOCQA_ACCESS_CODE must have at least {SHORTEST_ONLINE} characters.")
    app.state.access, app.state.online = Access(code or None, now), online
    app.state.tours = Tours(settings.limits, now)


def refusal(error: TooManyTries | UnclearVisitor) -> JSONResponse:
    if isinstance(error, TooManyTries):
        return answer(429, "Too many wrong codes. Try again in 10 minutes.")
    logger.error("The address of a visitor is missing or not clear. Online, CloudFront must send exactly one "
                 "CloudFront-Viewer-Address header. On a laptop, open the app without a proxy.")
    return answer(500, "This app is not set up correctly. Tell the person who runs it.")


def is_allowed(connection: HTTPConnection) -> bool:
    """Whether this browser is in. Can raise TooManyTries and UnclearVisitor."""
    state = connection.app.state
    if state.access.code is None:
        return True
    return state.access.allows(visitor_of(connection.scope, state.online), connection.cookies.get(COOKIE))


def drop_bad_cookie(connection: HTTPConnection, response: Response) -> None:
    """For a browser that is not in: whatever cookie it sent is of no use."""
    if COOKIE in connection.cookies:
        response.delete_cookie(COOKIE, path="/", secure=connection.app.state.online, httponly=True, samesite="strict")


class AccessCodeFirst:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and (scope["method"], scope["path"]) == ("POST", "/access"):
            await self.with_limit(scope, receive, send, "That is too long for an access code.")
            return
        if scope["type"] != "http" or scope["path"] in OPEN or scope["path"].startswith(OPEN_FOLDER):
            await self.app(scope, receive, send)
            return
        connection = HTTPConnection(scope)
        stopped = None
        try:
            allowed = is_allowed(connection)
        except UnclearVisitor as error:
            await refusal(error)(scope, receive, send)
            return
        except TooManyTries as error:  # wrong codes do not end a tour
            allowed, stopped = False, error
        scope.setdefault("state", {})["has_code"] = allowed
        if allowed:
            await self.app(scope, receive, send)
            return
        response = tour_refusal(connection)
        if response is None:
            await self.with_limit(scope, receive, send, "That is too much text for the tour.")
            return
        if response.status_code == 401 and stopped:
            response = refusal(stopped)
        elif response.status_code == 401:
            drop_bad_cookie(connection, response)
        await response(scope, receive, send)

    async def with_limit(self, scope: Scope, receive: Receive, send: Send, too_much: str) -> None:
        """Anyone can send something here, so it is read here first, up to a limit. too_much: the answer above it."""
        sent, more = b"", True
        while more:
            message = await receive()
            if message["type"] != "http.request":
                return  # the browser has gone
            sent, more = sent + message.get("body", b""), message.get("more_body", False)
            if len(sent) > MOST_SENT:
                await answer(413, too_much)(scope, receive, send)
                return
        is_read = False

        async def again() -> Message:
            nonlocal is_read
            if is_read:
                return await receive()
            is_read = True
            return {"type": "http.request", "body": sent, "more_body": False}

        await self.app(scope, again, send)


def tour_refusal(connection: HTTPConnection) -> JSONResponse | None:
    """Why the tour does not open this address to somebody without the code. None when it does."""
    tours: Tours = connection.app.state.tours
    method, path = connection.scope["method"], connection.scope["path"]
    first = answer(401, "Enter the access code first.")
    try:
        if (method, path) == START_TOUR:
            tours.start(visitor_of(connection.scope, connection.app.state.online))
            return None
        address, cookie = RUN_ADDRESS.fullmatch(path), connection.cookies.get(TOUR_COOKIE)
        if address is None or (method, address[2] or "") not in IN_TOUR or not cookie:
            return first
        run_id = tours.run_of(cookie)
        if run_id == address[1]:
            tours.request(run_id)
            return None
    except TourLimit as error:
        return answer(429, str(error))
    why = "This tour has ended." if run_id is None else "Your tour opens only its own sample document."
    over = TourOver(detail=f"{why} Start a new tour, or enter the access code.")
    return JSONResponse(status_code=401, content=over.model_dump())


def has_code(request: Request) -> bool:
    """Whether this person gave the access code, or needs none. If not, they are in only for the tour."""
    return getattr(request.state, "has_code", False)


def give_tour_pass(request: Request, response: Response, run_id: str) -> None:
    state = request.app.state
    response.set_cookie(TOUR_COOKIE, state.tours.pass_for(run_id), max_age=TOUR_COOKIE_LASTS, path="/",
                        secure=state.online, httponly=True, samesite="strict")


@router.get("/access")
async def access_needed(request: Request, response: Response) -> AccessNeeded:
    """Whether this browser still has to send the access code."""
    try:
        needed = not is_allowed(request)
    except TooManyTries:
        return AccessNeeded(needed=True)
    if needed:
        drop_bad_cookie(request, response)
    return AccessNeeded(needed=needed)


@router.post("/access", responses={401: {"model": ErrorMessage}, 429: {"model": ErrorMessage}})
async def enter(request: Request, response: Response, sent: AccessCode) -> AccessNeeded:
    """Send the access code. The answer sets a cookie, which lasts 12 hours."""
    state = request.app.state
    if state.access.code is not None:
        cookie = state.access.enter(visitor_of(request.scope, state.online), sent.code)
        if cookie is None:
            return answer(401, "This access code is not right.")
        response.set_cookie(COOKIE, cookie, max_age=LASTS, path="/", secure=state.online, httponly=True,
                            samesite="strict")
    return AccessNeeded(needed=False)


def add_access_code(app: FastAPI) -> None:
    """Call this before add_error_handlers, so that an error in here is caught too."""
    app.add_middleware(AccessCodeFirst)
    app.include_router(router)

    @app.exception_handler(TooManyTries)
    @app.exception_handler(UnclearVisitor)
    def refused(request: Request, error: TooManyTries | UnclearVisitor) -> JSONResponse:
        return refusal(error)
