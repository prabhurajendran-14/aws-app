"""Error answers of the API: one plain sentence, without document text, input or file paths."""
from __future__ import annotations

import logging
import traceback
from pathlib import Path
from typing import get_args
from urllib.parse import quote

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from docqa.check_limits import LimitReached
from docqa.guardrails import InputError
from docqa.models import DocumentType, FontChoice
from docqa.review.decisions import DecisionRefused
from docqa.review.models import Action, Problem
from docqa.review.service import ReviewUnavailable, RunNotFound
from docqa.review.state import DELETED, DocumentDeleted
from docqa.review.stores import HistoryChanged
from docqa.review.typed_text import TypedTextError

logger = logging.getLogger(__name__)


class ErrorMessage(BaseModel):
    detail: str  # for the user
    finding_ids: list[int] = []  # the findings it is about


# What to say when a field of a request is missing or wrong. The input itself is never repeated.
FIELD_MESSAGES = {
    "file": "Choose a Word document to upload.",
    "document_type": f"Choose a document type: {' or '.join(get_args(DocumentType))}.",
    "font": f"Choose a font: {', '.join(get_args(FontChoice))}.",
    "action": f"The action must be one of: {', '.join(get_args(Action))}.",
    "finding_ids": "Choose at least one finding.",
    "reviewer": "Enter the name of the reviewer, with at most 100 characters.",
    "code": "Enter the access code.",
}
FAILED_CHECKS = {
    "same_words": "the words are not the same as in the original and the accepted changes",
    "same_document": "the formatting or another part of the document has changed",
    "checklist_again": "the corrected copy has a problem that the original did not have, or a fix did not work",
}


def answer(status: int, detail: str, finding_ids: list[int] | None = None) -> JSONResponse:
    return JSONResponse(status_code=status,
                        content=ErrorMessage(detail=detail, finding_ids=finding_ids or []).model_dump())


def blocked_download(problems: list[Problem]) -> JSONResponse:
    """The result has the place and the texts. This answer only says why there is no file."""
    reasons = " and ".join(dict.fromkeys(FAILED_CHECKS[problem.check] for problem in problems))
    causes = sorted({problem.finding_id for problem in problems if problem.finding_id is not None})
    advice = " Undo the change that caused it, then try again." if causes else ""
    return answer(409, f"The download is blocked, because a safety check failed: {reasons}.{advice}", causes)


def plain(error: dict) -> str:
    """One validation error in plain words."""
    if error["type"] == "json_invalid" or (error["loc"] == ("body",) and error["type"] != "value_error"):
        return "The request could not be read."
    if error["type"] == "value_error":  # one of our own sentences, from a model validator
        return str(error["ctx"]["error"])
    field = str(error["loc"][1]) if len(error["loc"]) > 1 else "request"
    return FIELD_MESSAGES.get(field, f"The value of {field} is missing or not valid.")


class UnexpectedErrors:
    """Answers when nothing else has caught an error, and logs its type and place, but not its words.

    An error that leaves the app is printed by the server with all its words, and those can quote the document.
    A handler for Exception does not stop that: Starlette raises the error again after it has answered.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":  # an error at the start, such as a wrong setting, must stop the server
            await self.app(scope, receive, send)
            return
        has_answered = False

        async def watched_send(message: Message) -> None:
            nonlocal has_answered
            has_answered = True
            await send(message)

        try:
            await self.app(scope, receive, watched_send)
        except Exception as error:
            place = traceback.extract_tb(error.__traceback__)[-1]
            logger.error("%s %s: %s at %s:%s", scope["method"], quote(scope["path"]), type(error).__name__,
                         Path(place.filename).name, place.lineno)
            if not has_answered:
                await answer(500, "Something went wrong on the server. Try again.")(scope, receive, send)


def add_error_handlers(app: FastAPI) -> None:
    app.add_middleware(UnexpectedErrors)

    @app.exception_handler(RequestValidationError)
    def badly_formed(request: Request, error: RequestValidationError) -> JSONResponse:
        return answer(422, " ".join(dict.fromkeys(plain(found) for found in error.errors())))

    @app.exception_handler(InputError)
    def file_refused(request: Request, error: InputError) -> JSONResponse:
        return answer(400, str(error))

    @app.exception_handler(LimitReached)
    def try_later(request: Request, error: LimitReached) -> JSONResponse:
        return answer(429, str(error))

    @app.exception_handler(TypedTextError)
    def text_not_allowed(request: Request, error: TypedTextError) -> JSONResponse:
        return answer(422, str(error))

    @app.exception_handler(RunNotFound)
    def not_found(request: Request, error: RunNotFound) -> JSONResponse:
        return answer(404, "Run not found.")

    @app.exception_handler(DocumentDeleted)
    def deleted(request: Request, error: DocumentDeleted) -> JSONResponse:
        return answer(410, DELETED)

    @app.exception_handler(ReviewUnavailable)
    def unavailable(request: Request, error: ReviewUnavailable) -> JSONResponse:
        return answer(409, str(error))

    @app.exception_handler(DecisionRefused)
    def refused(request: Request, error: DecisionRefused) -> JSONResponse:
        return answer(409, str(error), error.finding_ids)

    @app.exception_handler(HistoryChanged)
    def changed(request: Request, error: HistoryChanged) -> JSONResponse:
        return answer(409, "Someone else changed this document at the same moment. Try again.")
