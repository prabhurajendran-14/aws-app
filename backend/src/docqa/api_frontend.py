"""Serve the built React page from the same address as the API, so one program is enough."""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from docqa.config import REPO_ROOT


def frontend_folder() -> Path:
    """Where `npm run build` puts the page, or DOCQA_FRONTEND_DIR when it is somewhere else."""
    return Path(os.environ.get("DOCQA_FRONTEND_DIR") or REPO_ROOT.parent / "frontend" / "dist")


def serve_frontend(app: FastAPI, folder: Path) -> None:
    """Call this after every route: the page gets each address that no route has taken.
    Without a built page nothing is added, and the API works on its own."""
    if (folder / "index.html").is_file():
        app.mount("/", StaticFiles(directory=folder, html=True), name="frontend")
