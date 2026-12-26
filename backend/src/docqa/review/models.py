"""The data shapes of a review."""
from __future__ import annotations

from pydantic import BaseModel


class TextEdit(BaseModel, frozen=True):
    """Replace text[start:end] of one paragraph. Positions count characters the way Python does."""

    finding_id: int
    paragraph_index: int
    start: int
    end: int  # equal to start for an insertion
    replacement: str
    spaces_only: bool  # True for the checks on spaces, False for text the user typed
