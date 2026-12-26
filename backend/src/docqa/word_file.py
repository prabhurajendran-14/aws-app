"""Opening Word files.

The parts of an opened file refer to each other, so Python frees them only when its garbage
collector runs. Each small document then holds about 5 MB, and a server that opens several for
every request runs out of memory. Closing the file here breaks those links, which frees it at once.
"""
from __future__ import annotations

import io
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from docx import Document as open_docx
from docx.document import Document


@contextmanager
def open_word(source: bytes | Path) -> Iterator[Document]:
    """Open a .docx for the length of a with block. XML elements taken from it stay valid."""
    document = open_docx(io.BytesIO(source) if isinstance(source, bytes) else str(source))
    try:
        yield document
    finally:
        package = document.part.package
        for linked in (*package.iter_parts(), package, document):
            vars(linked).clear()
