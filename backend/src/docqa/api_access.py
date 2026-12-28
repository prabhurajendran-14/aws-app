"""Ask for the access code before anything else in the API.

A new address is closed unless it is added to OPEN here. The functions are async, so they all run in the event
loop, one after another, which Access needs.
"""
from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, StringConstraints
from starlette.requests import HTTPConnection
from starlette.types import ASGIApp, Receive, Scope, Send

from docqa.access import LASTS, Access, TooManyTries, UnclearVisitor, visitor_of
from docqa.api_errors import ErrorMessage, answer
from docqa.config import Settings

logger = logging.getLogger(__name__)

COOKIE = "docqa_access"
SHORTEST_ONLINE = 16
# /help says what the app checks and what it does not, and nothing about any document.
OPEN = {"/health", "/access", "/help", "/", "/index.html", "/favicon.svg"}
OPEN_FOLDER = "/assets/"  # the scripts, styles and fonts of the page

router = APIRouter()


class AccessCode(BaseModel):
    code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class AccessNeeded(BaseModel):
    needed: bool


def use_access_code(app: FastAPI, settings: Settings, now: Callable[[], float] = time.time) -> None:
    """At the start of the app. Until then every closed address gives an error."""
    code = settings.access_code.get_secret_value().strip() if settings.access_code else ""
    online = settings.storage.kind == "aws"
    if online and len(code) < SHORTEST_ONLINE:
        raise ValueError(f"DOCQA_STORAGE is aws, so DOCQA_ACCESS_CODE must have at least {SHORTEST_ONLINE} characters.")
    app.state.access, app.state.online = Access(code or None, now), online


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
        if scope["type"] != "http" or scope["path"] in OPEN or scope["path"].startswith(OPEN_FOLDER):
            await self.app(scope, receive, send)
            return
        connection = HTTPConnection(scope)
        try:
            allowed = is_allowed(connection)
        except (TooManyTries, UnclearVisitor) as error:
            await refusal(error)(scope, receive, send)
            return
        if allowed:
            await self.app(scope, receive, send)
            return
        response = answer(401, "Enter the access code first.")
        drop_bad_cookie(connection, response)
        await response(scope, receive, send)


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
